package com.arkadia.mie

import android.media.AudioAttributes
import android.media.AudioFormat
import android.media.AudioTrack
import com.arkadia.mie.core.AudioBuffer
import com.arkadia.mie.core.WavCodec
import java.io.File
import kotlin.math.roundToInt

/**
 * Streams audio to the device output.
 *
 * Audio can come from an in-memory buffer (the studio's rendered mix) or straight from a WAV
 * file on disk. File playback is the important one for the finishing desk: holding the original
 * and the candidate as float buffers costs hundreds of megabytes for a long take, and the
 * resulting OutOfMemoryError cannot be caught as an Exception. A [WavCodec.WavStream] reads a
 * few kilobytes at a time instead, so A/B auditioning has the same memory cost as silence.
 *
 * Conversion to PCM16 happens in 4096-frame chunks inside the writer thread, so the UI thread
 * is never blocked. Position is tracked in frames actually written.
 */
internal class PlaybackEngine {

    /** One readable audio source, either a decoded buffer or a file-backed stream. */
    private interface Source {
        val sampleRate: Int
        val channels: Int
        val frames: Int
        fun seekToFrame(frame: Int)

        /** Fills [into] with up to `framesWanted` frames and returns how many were read. */
        fun read(into: Array<FloatArray>, framesWanted: Int): Int
        fun close()
    }

    private class BufferSource(private val buffer: AudioBuffer) : Source {
        override val sampleRate: Int get() = buffer.sampleRate
        override val channels: Int get() = buffer.channels
        override val frames: Int get() = buffer.frames
        private var position = 0

        override fun seekToFrame(frame: Int) {
            position = frame.coerceIn(0, buffer.frames)
        }

        override fun read(into: Array<FloatArray>, framesWanted: Int): Int {
            val count = minOf(framesWanted, buffer.frames - position)
            if (count <= 0) return 0
            for (c in 0 until buffer.channels) {
                if (c < into.size) buffer.channelData[c].copyInto(into[c], 0, position, position + count)
            }
            position += count
            return count
        }

        override fun close() = Unit
    }

    private class FileSource(private val stream: WavCodec.WavStream) : Source {
        override val sampleRate: Int get() = stream.sampleRate
        override val channels: Int get() = stream.channels
        override val frames: Int get() = stream.frames
        override fun seekToFrame(frame: Int) = stream.seekToFrame(frame)
        override fun read(into: Array<FloatArray>, framesWanted: Int): Int = stream.read(into, framesWanted)
        override fun close() = stream.close()
    }

    private var track: AudioTrack? = null
    private var writer: Thread? = null
    private var source: Source? = null
    private var startFrame = 0

    @Volatile private var playing = false
    @Volatile private var framesWritten = 0
    @Volatile private var label: String = ""

    var onProgress: ((positionMs: Int, totalMs: Int) -> Unit)? = null
    var onComplete: (() -> Unit)? = null
    var onError: ((String) -> Unit)? = null

    val isPlaying: Boolean get() = playing

    fun load(buffer: AudioBuffer, label: String) {
        stop()
        closeSource()
        source = BufferSource(buffer)
        this.label = label
        startFrame = 0
        framesWritten = 0
    }

    /** Plays a WAV file without decoding it into memory. */
    fun loadFile(file: File, label: String) {
        stop()
        closeSource()
        source = FileSource(WavCodec.openStream(file))
        this.label = label
        startFrame = 0
        framesWritten = 0
    }

    fun currentLabel(): String = label

    fun positionMs(): Int {
        val s = source ?: return 0
        return (framesWritten * 1000.0 / s.sampleRate).roundToInt()
    }

    fun totalMs(): Int {
        val s = source ?: return 0
        return (s.frames * 1000.0 / s.sampleRate).roundToInt()
    }

    fun seekTo(positionMs: Int) {
        val s = source ?: return
        val frame = (positionMs * s.sampleRate / 1000.0).roundToInt().coerceIn(0, s.frames)
        startFrame = frame
        framesWritten = frame
        if (playing) {
            stop()
            play()
        }
    }

    fun play() {
        val s = source ?: return
        if (s.frames == 0) return
        if (playing) return
        if (startFrame >= s.frames) startFrame = 0
        s.seekToFrame(startFrame)
        framesWritten = startFrame
        val channelMask = if (s.channels >= 2) AudioFormat.CHANNEL_OUT_STEREO else AudioFormat.CHANNEL_OUT_MONO
        val minBuffer = AudioTrack.getMinBufferSize(s.sampleRate, channelMask, AudioFormat.ENCODING_PCM_16BIT)
        val bufferBytes = maxOf(minBuffer, s.sampleRate * s.channels * 2 / 2)
        val audioTrack = AudioTrack.Builder()
            .setAudioAttributes(
                AudioAttributes.Builder()
                    .setUsage(AudioAttributes.USAGE_MEDIA)
                    .setContentType(AudioAttributes.CONTENT_TYPE_MUSIC)
                    .build()
            )
            .setAudioFormat(
                AudioFormat.Builder()
                    .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                    .setSampleRate(s.sampleRate)
                    .setChannelMask(channelMask)
                    .build()
            )
            .setBufferSizeInBytes(bufferBytes)
            .setTransferMode(AudioTrack.MODE_STREAM)
            .build()
        if (audioTrack.state != AudioTrack.STATE_INITIALIZED) {
            audioTrack.release()
            onError?.invoke("Audio output could not be initialised at ${s.sampleRate} Hz")
            return
        }
        track = audioTrack
        playing = true
        audioTrack.play()
        val channels = if (s.channels >= 2) 2 else 1
        writer = Thread {
            val chunkFrames = 4096
            val pcm = ShortArray(chunkFrames * channels)
            val chunk = Array(channels) { FloatArray(chunkFrames) }
            var frame = startFrame
            try {
                while (playing && frame < s.frames) {
                    val wanted = minOf(chunkFrames, s.frames - frame)
                    val count = s.read(chunk, wanted)
                    if (count <= 0) break
                    var index = 0
                    for (i in 0 until count) {
                        for (c in 0 until channels) {
                            val value = chunk[c][i].coerceIn(-1f, 1f)
                            pcm[index++] = (value * 32767f).roundToInt().toShort()
                        }
                    }
                    val written = audioTrack.write(pcm, 0, count * channels)
                    if (written <= 0) break
                    frame += count
                    framesWritten = frame
                    onProgress?.invoke(
                        (frame * 1000.0 / s.sampleRate).roundToInt(),
                        (s.frames * 1000.0 / s.sampleRate).roundToInt()
                    )
                }
            } catch (e: Exception) {
                onError?.invoke("Playback stopped: ${e.message}")
            } finally {
                val finished = frame >= s.frames
                playing = false
                runCatching { audioTrack.stop() }
                runCatching { audioTrack.release() }
                if (track === audioTrack) track = null
                if (finished) {
                    framesWritten = 0
                    startFrame = 0
                    onComplete?.invoke()
                }
            }
        }.apply { name = "MIE-Playback"; start() }
    }

    fun pause() {
        if (!playing) return
        playing = false
        writer?.join(500)
        writer = null
        // Resume from where the write loop stopped rather than from the previous seek point.
        startFrame = framesWritten
    }

    fun stop() {
        playing = false
        writer?.join(500)
        writer = null
        track?.let {
            runCatching { it.pause() }
            runCatching { it.flush() }
            runCatching { it.release() }
        }
        track = null
        startFrame = 0
        framesWritten = 0
    }

    fun release() {
        stop()
        closeSource()
    }

    private fun closeSource() {
        runCatching { source?.close() }
        source = null
    }
}
