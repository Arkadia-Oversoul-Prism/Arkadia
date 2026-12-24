package com.arkadia.mie

import android.media.AudioAttributes
import android.media.AudioFormat
import android.media.AudioTrack
import com.arkadia.mie.core.AudioBuffer
import com.arkadia.mie.core.Metronome

/**
 * Plays a synthesised click track.
 *
 * The click is rendered once per tempo/bar setting into a buffer, then streamed from a second
 * [AudioTrack] so it can run alongside the mix or a recording without touching either. It is a
 * monitoring aid only: nothing it produces is ever written into a project.
 */
internal class MetronomePlayer {

    private var track: AudioTrack? = null
    private var buffer: AudioBuffer? = null
    private var feeding: Thread? = null

    @Volatile private var running = false

    var onError: ((String) -> Unit)? = null

    fun prepare(sampleRate: Int, bpm: Double, beatsPerBar: Int, seconds: Double = 60.0) {
        stop()
        val beats = (seconds * bpm / 60.0).toInt().coerceIn(1, 4_000)
        buffer = Metronome.render(sampleRate, bpm, beats, beatsPerBar)
    }

    fun isPrepared(): Boolean = buffer != null

    fun start(sampleRate: Int, fromMs: Double = 0.0) {
        val source = buffer ?: return
        stop()
        val channelMask = AudioFormat.CHANNEL_OUT_MONO
        val minBuffer = AudioTrack.getMinBufferSize(
            sampleRate,
            channelMask,
            AudioFormat.ENCODING_PCM_16BIT
        ).coerceAtLeast(4_096)
        val audio = try {
            AudioTrack.Builder()
                .setAudioAttributes(
                    AudioAttributes.Builder()
                        .setUsage(AudioAttributes.USAGE_MEDIA)
                        .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                        .build()
                )
                .setAudioFormat(
                    AudioFormat.Builder()
                        .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                        .setSampleRate(sampleRate)
                        .setChannelMask(channelMask)
                        .build()
                )
                .setBufferSizeInBytes(minBuffer * 2)
                .setTransferMode(AudioTrack.MODE_STREAM)
                .build()
        } catch (e: Throwable) {
            onError?.invoke("Metronome unavailable: ${e.message}")
            return
        }
        track = audio
        running = true
        val startFrame = (fromMs * sampleRate / 1000.0).toInt().coerceIn(0, source.frames)
        feeding = Thread({
            try {
                audio.play()
                val data = source.channelData[0]
                val chunk = ShortArray(1024)
                var index = startFrame
                while (running && index < data.size) {
                    val count = minOf(chunk.size, data.size - index)
                    for (i in 0 until count) {
                        chunk[i] = (data[index + i].coerceIn(-1f, 1f) * 32_000f).toInt().toShort()
                    }
                    val written = audio.write(chunk, 0, count)
                    if (written < 0) break
                    index += count
                }
            } catch (e: Throwable) {
                onError?.invoke("Metronome stopped: ${e.message}")
            }
        }, "mie-metronome").apply { isDaemon = true; start() }
    }

    fun stop() {
        running = false
        feeding?.interrupt()
        feeding = null
        track?.let { audio ->
            runCatching { if (audio.playState == AudioTrack.PLAYSTATE_PLAYING) audio.stop() }
            runCatching { audio.release() }
        }
        track = null
    }
}
