package com.arkadia.mie.core

import kotlin.math.PI
import kotlin.math.exp
import kotlin.math.sin

/**
 * Metronome and count-in.
 *
 * The click is synthesised, not sampled, so there is no bundled audio and no licence question: a
 * short decaying sine at 1.5 kHz on the beat, 2 kHz on the first beat of a bar. It is rendered as a
 * buffer so it can be monitored during recording and mixed into a guide track if the artist wants
 * one — it never touches the recording itself.
 */
internal object Metronome {

    const val BEAT_HZ = 1_500.0
    const val ACCENT_HZ = 2_000.0

    /** One click: an exponentially damped sine with a 2 ms attack. */
    fun click(sampleRate: Int, accent: Boolean, durationMs: Double = 35.0, levelDb: Double = -12.0): AudioBuffer {
        val frames = (durationMs * sampleRate / 1000.0).toInt().coerceAtLeast(1)
        val frequency = if (accent) ACCENT_HZ else BEAT_HZ
        val amplitude = Db.toLinear(levelDb).toFloat()
        val attackFrames = (0.002 * sampleRate).toInt().coerceAtLeast(1)
        val decay = 6.0 / frames
        val data = FloatArray(frames) { i ->
            val envelope = exp(-decay * i) * if (i < attackFrames) i.toDouble() / attackFrames else 1.0
            (sin(2.0 * PI * frequency * i / sampleRate) * envelope * amplitude).toFloat()
        }
        return AudioBuffer(sampleRate, arrayOf(data))
    }

    /**
     * A bar-aligned click track of [beats] beats. [offsetMs] shifts the grid so a click track can
     * line up with material that does not start on a bar.
     */
    fun render(
        sampleRate: Int,
        bpm: Double,
        beats: Int,
        beatsPerBar: Int = 4,
        offsetMs: Double = 0.0,
        levelDb: Double = -12.0
    ): AudioBuffer {
        if (beats <= 0) return AudioBuffer.silence(sampleRate, 1, 0)
        val beatMs = Timing.msPerBeat(bpm)
        val totalMs = offsetMs + beatMs * beats + 40.0
        val totalFrames = (totalMs * sampleRate / 1000.0).toInt().coerceAtLeast(1)
        val out = FloatArray(totalFrames)
        for (beat in 0 until beats) {
            val accent = beat % beatsPerBar.coerceAtLeast(1) == 0
            val start = ((offsetMs + beat * beatMs) * sampleRate / 1000.0).toInt()
            // The downbeat is 6 dB louder so the bar is audible, not merely a different pitch.
            val one = click(sampleRate, accent, levelDb = if (accent) levelDb + 6.0 else levelDb).channelData[0]
            for (i in one.indices) {
                val index = start + i
                if (index in out.indices) out[index] += one[i]
            }
        }
        return AudioBuffer(sampleRate, arrayOf(out))
    }

    /**
     * A count-in: [bars] bars of clicks before the recording starts. Returned separately from the
     * click track so the recorder can play it and then begin capture on the downbeat.
     */
    fun countIn(sampleRate: Int, bpm: Double, bars: Int, beatsPerBar: Int = 4, levelDb: Double = -10.0): AudioBuffer =
        render(sampleRate, bpm, beats = bars.coerceAtLeast(1) * beatsPerBar, beatsPerBar = beatsPerBar, levelDb = levelDb)

    fun countInDurationMs(bpm: Double, bars: Int, beatsPerBar: Int = 4): Double =
        Timing.msPerBeat(bpm) * bars.coerceAtLeast(1) * beatsPerBar.coerceAtLeast(1)
}
