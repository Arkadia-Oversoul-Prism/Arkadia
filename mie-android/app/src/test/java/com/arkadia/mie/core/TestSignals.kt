package com.arkadia.mie.core

import java.io.File
import kotlin.math.PI
import kotlin.math.sin
import kotlin.random.Random

/** Deterministic signal generators shared by the engine tests. */
internal object TestSignals {

    fun sine(
        frequencyHz: Double,
        amplitude: Double,
        sampleRate: Int = 44_100,
        frames: Int = 44_100,
        channels: Int = 1
    ): AudioBuffer {
        val data = Array(channels) { FloatArray(frames) }
        for (c in 0 until channels) {
            for (i in 0 until frames) {
                data[c][i] = (amplitude * sin(2.0 * PI * frequencyHz * i / sampleRate)).toFloat()
            }
        }
        return AudioBuffer(sampleRate, data)
    }

    fun silence(sampleRate: Int = 44_100, frames: Int = 1000, channels: Int = 1): AudioBuffer =
        AudioBuffer.silence(sampleRate, channels, frames)

    fun noise(amplitude: Double, sampleRate: Int = 44_100, frames: Int = 44_100, seed: Int = 7): AudioBuffer {
        val random = Random(seed)
        val data = FloatArray(frames) { (random.nextDouble(-amplitude, amplitude)).toFloat() }
        return AudioBuffer(sampleRate, arrayOf(data))
    }

    /** Alternating full-scale samples: a clipped square, i.e. real clipping rather than a hot sine. */
    fun clippedSquare(sampleRate: Int = 44_100, frames: Int = 4410): AudioBuffer {
        val data = FloatArray(frames) { if (it % 2 == 0) 1f else -1f }
        return AudioBuffer(sampleRate, arrayOf(data))
    }

    fun withDcOffset(amplitude: Double, offset: Double, frames: Int = 44_100): AudioBuffer {
        val base = sine(440.0, amplitude, frames = frames)
        for (i in 0 until frames) base.channelData[0][i] = (base.channelData[0][i] + offset).toFloat()
        return base
    }

    fun writeWav(file: File, buffer: AudioBuffer): File {
        WavCodec.writePcm16(file, buffer)
        return file
    }

    fun tempDir(prefix: String): File {
        val dir = File.createTempFile(prefix, "")
        dir.delete()
        dir.mkdirs()
        return dir
    }

    /** RMS of a slice, used to assert steady-state gain rather than attack transients. */
    fun rms(buffer: AudioBuffer, channel: Int = 0, fromFrame: Int = 0, toFrame: Int = buffer.frames): Double {
        val data = buffer.channelData[channel]
        val end = minOf(toFrame, data.size)
        if (end <= fromFrame) return 0.0
        var sum = 0.0
        for (i in fromFrame until end) sum += data[i].toDouble() * data[i].toDouble()
        return kotlin.math.sqrt(sum / (end - fromFrame))
    }
}
