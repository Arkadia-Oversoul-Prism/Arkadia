package com.arkadia.mie

import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaRecorder
import java.io.File
import java.io.RandomAccessFile

/**
 * Microphone capture to a WAV take.
 *
 * Samples are streamed to disk as they arrive (no in-memory accumulation), so a long take
 * does not grow the heap. A take is written to a fresh file and only registered as a project
 * asset after the header has been finalised, which is what makes "never overwrite an existing
 * recording" true even if the app is killed mid-take: an unfinished file is not an asset.
 */
internal class Recorder(private val sampleRate: Int = 44_100) {

    class Take(val file: File, val frames: Int, val durationMs: Double)

    private var recorder: AudioRecord? = null
    private var writer: RandomAccessFile? = null
    private var worker: Thread? = null
    private var target: File? = null
    private var framesWritten = 0

    @Volatile private var recording = false
    @Volatile private var lastError: String? = null

    val isRecording: Boolean get() = recording

    fun start(directory: File): String? {
        if (recording) return "A recording is already running"
        directory.mkdirs()
        val minBuffer = AudioRecord.getMinBufferSize(
            sampleRate,
            AudioFormat.CHANNEL_IN_MONO,
            AudioFormat.ENCODING_PCM_16BIT
        )
        if (minBuffer <= 0) return "This device cannot record at $sampleRate Hz"
        // The caller checks RECORD_AUDIO, but the permission is revocable at any time, so a
        // refusal here must be reported rather than crashing the workstation mid-session.
        val audio = try {
            AudioRecord(
                MediaRecorder.AudioSource.MIC,
                sampleRate,
                AudioFormat.CHANNEL_IN_MONO,
                AudioFormat.ENCODING_PCM_16BIT,
                maxOf(minBuffer * 2, sampleRate / 2)
            )
        } catch (e: SecurityException) {
            return "Microphone permission is not granted"
        }
        if (audio.state != AudioRecord.STATE_INITIALIZED) {
            audio.release()
            return "Microphone is unavailable (in use, or not permitted)"
        }
        val file = File(directory, "take-${System.currentTimeMillis()}.wav")
        val out = try {
            WavFile.begin(file, sampleRate)
        } catch (e: Exception) {
            audio.release()
            return "Could not create the recording file: ${e.message}"
        }
        recorder = audio
        writer = out
        target = file
        framesWritten = 0
        lastError = null
        recording = true
        audio.startRecording()
        worker = Thread {
            val buffer = ByteArray(8192)
            try {
                while (recording) {
                    val read = audio.read(buffer, 0, buffer.size)
                    if (read > 0) {
                        synchronized(out) { out.write(buffer, 0, read) }
                        framesWritten += read / 2
                    } else if (read < 0) {
                        lastError = "Microphone read failed (${read})"
                        recording = false
                    }
                }
            } catch (e: Exception) {
                lastError = "Recording stopped: ${e.message}"
                recording = false
            }
        }.apply { name = "MIE-Recorder"; start() }
        return null
    }

    /** Stops capture and returns the finished take, or null when nothing usable was captured. */
    fun stop(): Take? {
        if (!recording && worker == null) return null
        recording = false
        worker?.join(1_500)
        worker = null
        runCatching { recorder?.stop() }
        runCatching { recorder?.release() }
        recorder = null
        val file = target
        target = null
        val out = writer
        writer = null
        if (out != null) {
            try {
                synchronized(out) { WavFile.finish(out, sampleRate) }
            } catch (_: Exception) {
                runCatching { out.close() }
            }
        }
        val frames = framesWritten
        framesWritten = 0
        if (file == null || !file.isFile || frames <= 0) {
            file?.delete()
            return null
        }
        return Take(file, frames, frames * 1000.0 / sampleRate)
    }

    fun error(): String? = lastError

    fun cancel() {
        recording = false
        worker?.join(1_000)
        worker = null
        runCatching { recorder?.stop() }
        runCatching { recorder?.release() }
        recorder = null
        runCatching { writer?.close() }
        writer = null
        target?.delete()
        target = null
        framesWritten = 0
    }
}
