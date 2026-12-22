package com.arkadia.mie

import android.media.AudioAttributes
import android.media.AudioFormat
import android.media.AudioTrack
import com.arkadia.mie.core.AudioBuffer
import kotlin.math.roundToInt

/**
 * Streams a rendered buffer to the device output.
 *
 * Conversion to PCM16 happens in 4096-frame chunks inside the writer thread, so a long take
 * never needs a second full-size copy in memory and the UI thread is never blocked. Position
 * is tracked in frames actually written, which is what the playhead and seek use.
 */
internal class PlaybackEngine {

    private var track: AudioTrack? = null
    private var writer: Thread? = null
    private var buffer: AudioBuffer? = null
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
        this.buffer = buffer
        this.label = label
        startFrame = 0
        framesWritten = 0
    }

    fun currentLabel(): String = label

    fun positionMs(): Int {
        val b = buffer ?: return 0
        return (framesWritten * 1000.0 / b.sampleRate).roundToInt()
    }

    fun totalMs(): Int {
        val b = buffer ?: return 0
        return (b.frames * 1000.0 / b.sampleRate).roundToInt()
    }

    fun seekTo(positionMs: Int) {
        val b = buffer ?: return
        val frame = (positionMs * b.sampleRate / 1000.0).roundToInt().coerceIn(0, b.frames)
        startFrame = frame
        framesWritten = frame
        if (playing) {
            stop()
            play()
        }
    }

    fun play() {
        val b = buffer ?: return
        if (b.frames == 0) return
        if (playing) return
        if (startFrame >= b.frames) startFrame = 0
        framesWritten = startFrame
        val channelMask = if (b.channels >= 2) AudioFormat.CHANNEL_OUT_STEREO else AudioFormat.CHANNEL_OUT_MONO
        val minBuffer = AudioTrack.getMinBufferSize(b.sampleRate, channelMask, AudioFormat.ENCODING_PCM_16BIT)
        val bufferBytes = maxOf(minBuffer, b.sampleRate * b.channels * 2 / 2)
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
                    .setSampleRate(b.sampleRate)
                    .setChannelMask(channelMask)
                    .build()
            )
            .setBufferSizeInBytes(bufferBytes)
            .setTransferMode(AudioTrack.MODE_STREAM)
            .build()
        if (audioTrack.state != AudioTrack.STATE_INITIALIZED) {
            audioTrack.release()
            onError?.invoke("Audio output could not be initialised at ${b.sampleRate} Hz")
            return
        }
        track = audioTrack
        playing = true
        audioTrack.play()
        val channels = if (b.channels >= 2) 2 else 1
        writer = Thread {
            val chunkFrames = 4096
            val pcm = ShortArray(chunkFrames * channels)
            var frame = startFrame
            try {
                while (playing && frame < b.frames) {
                    val count = minOf(chunkFrames, b.frames - frame)
                    var index = 0
                    for (i in 0 until count) {
                        for (c in 0 until channels) {
                            val source = if (c < b.channels) b.channelData[c][frame + i] else 0f
                            val clamped = source.coerceIn(-1f, 1f)
                            pcm[index++] = (clamped * 32767f).roundToInt().toShort()
                        }
                    }
                    val written = audioTrack.write(pcm, 0, count * channels)
                    if (written <= 0) break
                    frame += count
                    framesWritten = frame
                    onProgress?.invoke(
                        (frame * 1000.0 / b.sampleRate).roundToInt(),
                        (b.frames * 1000.0 / b.sampleRate).roundToInt()
                    )
                }
            } catch (e: Exception) {
                onError?.invoke("Playback stopped: ${e.message}")
            } finally {
                val finished = frame >= b.frames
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
        buffer = null
    }
}
