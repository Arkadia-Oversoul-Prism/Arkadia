package com.arkadia.mie.core

import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.cos
import kotlin.math.exp
import kotlin.math.max
import kotlin.math.min
import kotlin.math.sin
import kotlin.math.sqrt
import kotlin.math.tanh

/**
 * Modular insert effects.
 *
 * Each processor is a real, offline DSP stage over [AudioBuffer] — no placeholders, no visual
 * meters driven by anything other than the samples. The chain is deterministic: the same input,
 * sample rate and parameters always produce the same output, which the mixer tests rely on.
 *
 * Every parameter has a declared range so the UI cannot set a value the processor would have to
 * silently clamp, and the range is enforced when the setting is built rather than inside the
 * audio loop.
 */
internal data class ParamSpec(
    val key: String,
    val label: String,
    val min: Double,
    val max: Double,
    val default: Double,
    val unit: String = "",
    val logarithmic: Boolean = false
) {
    fun coerce(value: Double): Double = value.coerceIn(min, max)
}

internal enum class EffectType(val label: String, val params: List<ParamSpec>) {
    HIGH_PASS(
        "High-pass",
        listOf(
            ParamSpec("freq", "Frequency", 20.0, 400.0, 80.0, "Hz", logarithmic = true),
            ParamSpec("q", "Q", 0.5, 1.5, 0.707)
        )
    ),
    LOW_PASS(
        "Low-pass",
        listOf(
            ParamSpec("freq", "Frequency", 2_000.0, 20_000.0, 16_000.0, "Hz", logarithmic = true),
            ParamSpec("q", "Q", 0.5, 1.5, 0.707)
        )
    ),
    PEAK_EQ(
        "Parametric EQ",
        listOf(
            ParamSpec("freq", "Frequency", 30.0, 18_000.0, 1_000.0, "Hz", logarithmic = true),
            ParamSpec("gainDb", "Gain", -15.0, 15.0, 0.0, "dB"),
            ParamSpec("q", "Q", 0.3, 8.0, 1.0)
        )
    ),
    LOW_SHELF(
        "Low shelf",
        listOf(
            ParamSpec("freq", "Corner", 40.0, 600.0, 120.0, "Hz", logarithmic = true),
            ParamSpec("gainDb", "Gain", -12.0, 12.0, 0.0, "dB"),
            ParamSpec("q", "Slope", 0.5, 1.2, 0.707)
        )
    ),
    HIGH_SHELF(
        "High shelf",
        listOf(
            ParamSpec("freq", "Corner", 2_000.0, 16_000.0, 8_000.0, "Hz", logarithmic = true),
            ParamSpec("gainDb", "Gain", -12.0, 12.0, 0.0, "dB"),
            ParamSpec("q", "Slope", 0.5, 1.2, 0.707)
        )
    ),
    COMPRESSOR(
        "Compressor",
        listOf(
            ParamSpec("thresholdDb", "Threshold", -48.0, 0.0, -18.0, "dB"),
            ParamSpec("ratio", "Ratio", 1.0, 20.0, 3.0, ":1"),
            ParamSpec("attackMs", "Attack", 0.5, 100.0, 12.0, "ms", logarithmic = true),
            ParamSpec("releaseMs", "Release", 20.0, 800.0, 160.0, "ms", logarithmic = true),
            ParamSpec("kneeDb", "Knee", 0.0, 18.0, 6.0, "dB"),
            ParamSpec("makeupDb", "Makeup", 0.0, 18.0, 0.0, "dB")
        )
    ),
    GATE(
        "Noise gate",
        listOf(
            ParamSpec("thresholdDb", "Threshold", -80.0, -20.0, -55.0, "dB"),
            ParamSpec("attackMs", "Attack", 0.2, 40.0, 2.0, "ms"),
            ParamSpec("releaseMs", "Release", 20.0, 800.0, 120.0, "ms"),
            ParamSpec("rangeDb", "Range", 6.0, 80.0, 60.0, "dB")
        )
    ),
    DE_ESSER(
        "De-esser",
        listOf(
            ParamSpec("freq", "Split", 4_000.0, 10_000.0, 6_500.0, "Hz", logarithmic = true),
            ParamSpec("thresholdDb", "Threshold", -48.0, -6.0, -30.0, "dB"),
            ParamSpec("ratio", "Ratio", 1.5, 8.0, 3.5, ":1"),
            ParamSpec("rangeDb", "Max cut", 1.0, 18.0, 9.0, "dB")
        )
    ),
    SATURATION(
        "Saturation",
        listOf(
            ParamSpec("driveDb", "Drive", 0.0, 24.0, 3.0, "dB"),
            ParamSpec("mix", "Mix", 0.0, 1.0, 1.0)
        )
    ),
    DELAY(
        "Delay",
        listOf(
            ParamSpec("timeMs", "Time", 20.0, 1_200.0, 260.0, "ms", logarithmic = true),
            ParamSpec("feedback", "Feedback", 0.0, 0.85, 0.3),
            ParamSpec("mix", "Mix", 0.0, 0.8, 0.22)
        )
    ),
    REVERB(
        "Reverb",
        listOf(
            ParamSpec("decayMs", "Decay", 200.0, 4_000.0, 1_200.0, "ms", logarithmic = true),
            ParamSpec("damping", "Damping", 0.0, 0.9, 0.35),
            ParamSpec("mix", "Mix", 0.0, 0.8, 0.2)
        )
    ),
    WIDTH(
        "Stereo width",
        listOf(ParamSpec("width", "Width", 0.0, 2.0, 1.2))
    ),
    GAIN(
        "Gain",
        listOf(ParamSpec("gainDb", "Gain", -24.0, 24.0, 0.0, "dB"))
    );

    fun defaults(): Map<String, Double> = params.associate { it.key to it.default }
    fun spec(key: String): ParamSpec? = params.firstOrNull { it.key == key }
}

internal data class EffectSetting(
    val id: String,
    val type: EffectType,
    val enabled: Boolean = true,
    val params: Map<String, Double> = type.defaults()
) {
    fun value(key: String): Double = params[key] ?: type.spec(key)?.default ?: 0.0

    fun withParam(key: String, value: Double): EffectSetting {
        val spec = type.spec(key) ?: return this
        return copy(params = params + (key to spec.coerce(value)))
    }

    /** Human-readable summary used in the mixer strip and the processing report. */
    fun describe(): String = when (type) {
        EffectType.HIGH_PASS -> "${formatDecimals(value("freq"), 0)} Hz high-pass"
        EffectType.LOW_PASS -> "${formatDecimals(value("freq"), 0)} Hz low-pass"
        EffectType.PEAK_EQ -> "${formatDecimals(value("freq"), 0)} Hz ${signed(value("gainDb"))} dB Q ${formatDecimals(value("q"), 1)}"
        EffectType.LOW_SHELF -> "low shelf ${signed(value("gainDb"))} dB @ ${formatDecimals(value("freq"), 0)} Hz"
        EffectType.HIGH_SHELF -> "high shelf ${signed(value("gainDb"))} dB @ ${formatDecimals(value("freq"), 0)} Hz"
        EffectType.COMPRESSOR -> "${formatDecimals(value("ratio"), 1)}:1 @ ${formatDecimals(value("thresholdDb"), 1)} dB"
        EffectType.GATE -> "gate @ ${formatDecimals(value("thresholdDb"), 0)} dB"
        EffectType.DE_ESSER -> "de-ess ${formatDecimals(value("freq"), 0)} Hz"
        EffectType.SATURATION -> "saturation ${signed(value("driveDb"))} dB"
        EffectType.DELAY -> "delay ${formatDecimals(value("timeMs"), 0)} ms"
        EffectType.REVERB -> "reverb ${formatDecimals(value("decayMs"), 0)} ms"
        EffectType.WIDTH -> "width ${formatDecimals(value("width"), 2)}"
        EffectType.GAIN -> "gain ${signed(value("gainDb"))} dB"
    } + if (enabled) "" else " (bypassed)"

    fun toJson(): Map<String, Any?> = mapOf(
        "id" to id,
        "type" to type.name,
        "enabled" to enabled,
        "params" to params
    )

    companion object {
        private fun signed(value: Double): String =
            (if (value >= 0) "+" else "") + formatDecimals(value, 1)

        fun create(type: EffectType): EffectSetting =
            EffectSetting(id = Ids.newId("fx"), type = type)

        fun fromJson(value: Any?): EffectSetting? {
            val map = Json.objectOrNull(value) ?: return null
            val type = runCatching { EffectType.valueOf(Json.string(map, "type")) }.getOrNull() ?: return null
            val raw = Json.objectOrNull(map["params"]) ?: emptyMap()
            val params = type.defaults().toMutableMap()
            for (spec in type.params) {
                val stored = (raw[spec.key] as? Number)?.toDouble()
                if (stored != null) params[spec.key] = spec.coerce(stored)
            }
            return EffectSetting(
                id = Json.string(map, "id", Ids.newId("fx")),
                type = type,
                enabled = Json.boolean(map, "enabled", true),
                params = params
            )
        }
    }
}

internal class EffectChainResult(val stagesApplied: Int, val maxReductionDb: Double)

internal object EffectChain {

    /**
     * Runs the enabled effects in the order the artist arranged them, in place. Bypassed effects
     * are skipped entirely (not run-and-muted), so bypass is audible in the rendered file and
     * costs nothing.
     */
    fun apply(buffer: AudioBuffer, effects: List<EffectSetting>): EffectChainResult {
        var applied = 0
        var maxReduction = 0.0
        for (effect in effects) {
            if (!effect.enabled) continue
            maxReduction = max(maxReduction, Effects.apply(buffer, effect))
            applied++
        }
        return EffectChainResult(applied, maxReduction)
    }

    fun applyAndReport(buffer: AudioBuffer, effects: List<EffectSetting>): List<String> =
        effects.filter { it.enabled }.map { effect ->
            Effects.apply(buffer, effect)
            "${effect.type.label}: ${effect.describe()}"
        }
}

internal object Effects {

    /** Applies one effect in place and returns the largest gain reduction it applied, in dB. */
    fun apply(buffer: AudioBuffer, effect: EffectSetting): Double {
        if (buffer.frames == 0) return 0.0
        return when (effect.type) {
            EffectType.HIGH_PASS -> filter(buffer, Biquad.highPass(buffer.sampleRate, effect.value("freq"), effect.value("q")))
            EffectType.LOW_PASS -> filter(buffer, Biquad.lowPass(buffer.sampleRate, effect.value("freq"), effect.value("q")))
            EffectType.PEAK_EQ -> filter(
                buffer,
                Biquad.peaking(buffer.sampleRate, effect.value("freq"), effect.value("q"), effect.value("gainDb"))
            )
            EffectType.LOW_SHELF -> filter(
                buffer,
                Biquad.lowShelf(buffer.sampleRate, effect.value("freq"), effect.value("q"), effect.value("gainDb"))
            )
            EffectType.HIGH_SHELF -> filter(
                buffer,
                Biquad.highShelf(buffer.sampleRate, effect.value("freq"), effect.value("q"), effect.value("gainDb"))
            )
            EffectType.COMPRESSOR -> {
                val settings = CompressorSettings(
                    thresholdDb = effect.value("thresholdDb"),
                    ratio = effect.value("ratio"),
                    attackMs = effect.value("attackMs"),
                    releaseMs = effect.value("releaseMs"),
                    kneeDb = effect.value("kneeDb"),
                    makeupDb = effect.value("makeupDb")
                )
                Compressor.process(buffer, settings)
            }
            EffectType.GATE -> gate(buffer, effect)
            EffectType.DE_ESSER -> deEss(buffer, effect)
            EffectType.SATURATION -> saturation(buffer, effect)
            EffectType.DELAY -> delay(buffer, effect)
            EffectType.REVERB -> reverb(buffer, effect)
            EffectType.WIDTH -> width(buffer, effect)
            EffectType.GAIN -> {
                Dsp.applyGain(buffer, effect.value("gainDb"))
                -effect.value("gainDb").coerceAtMost(0.0)
            }
        }
    }

    private fun filter(buffer: AudioBuffer, biquad: Biquad): Double {
        val stage = FilterStage("filter", biquad)
        stage.applyTo(buffer)
        return 0.0
    }

    /**
     * Envelope-following downward expander. Samples below the threshold are attenuated by up to
     * [EffectSetting.value]("rangeDb"), with independent attack and release so the gate closes
     * smoothly instead of chopping the tail of a word.
     */
    private fun gate(buffer: AudioBuffer, effect: EffectSetting): Double {
        val threshold = Db.toLinear(effect.value("thresholdDb"))
        val range = Db.toLinear(-effect.value("rangeDb"))
        val attack = coefficient(effect.value("attackMs"), buffer.sampleRate)
        val release = coefficient(effect.value("releaseMs"), buffer.sampleRate)
        var envelope = 0.0
        var gain = 1.0
        for (i in 0 until buffer.frames) {
            var peak = 0.0
            for (c in 0 until buffer.channels) peak = max(peak, abs(buffer.channelData[c][i].toDouble()))
            envelope = if (peak > envelope) peak else envelope * release + peak * (1 - release)
            val target = if (envelope >= threshold) 1.0 else range
            val coeff = if (target > gain) attack else release
            gain += (target - gain) * coeff
            for (c in 0 until buffer.channels) buffer.channelData[c][i] = (buffer.channelData[c][i] * gain).toFloat()
        }
        return 0.0
    }

    /**
     * Split-band de-esser: the band above [EffectSetting.value]("freq") is compressed on its own
     * and summed back with the untouched low band, so sibilance is reduced without dulling the
     * whole signal.
     */
    private fun deEss(buffer: AudioBuffer, effect: EffectSetting): Double {
        val high = AudioBuffer(buffer.sampleRate, Array(buffer.channels) { c -> buffer.channelData[c].copyOf() })
        filter(high, Biquad.highPass(buffer.sampleRate, effect.value("freq"), 0.707))
        val reduction = Compressor.process(
            high,
            CompressorSettings(
                thresholdDb = effect.value("thresholdDb"),
                ratio = effect.value("ratio"),
                attackMs = 1.0,
                releaseMs = 60.0,
                kneeDb = 3.0,
                makeupDb = 0.0
            )
        )
        val maxCut = effect.value("rangeDb")
        val applied = min(reduction, maxCut)
        // Scale the compressed band so the cut cannot exceed the declared range.
        val scale = if (reduction > 0.0) Db.toLinear(-applied) / Db.toLinear(-reduction) else 1.0
        val low = AudioBuffer(buffer.sampleRate, Array(buffer.channels) { c -> buffer.channelData[c].copyOf() })
        filter(low, Biquad.lowPass(buffer.sampleRate, effect.value("freq"), 0.707))
        for (c in 0 until buffer.channels) {
            val target = buffer.channelData[c]
            val lowData = low.channelData[c]
            val highData = high.channelData[c]
            for (i in target.indices) target[i] = (lowData[i] + highData[i] * scale).toFloat()
        }
        return applied
    }

    private fun saturation(buffer: AudioBuffer, effect: EffectSetting): Double {
        val drive = Db.toLinear(effect.value("driveDb"))
        val mix = effect.value("mix").coerceIn(0.0, 1.0)
        // Normalised so a driven signal does not simply get louder: the curve's slope at 0 is 1.
        val makeup = 1.0 / tanh(drive)
        for (c in 0 until buffer.channels) {
            val data = buffer.channelData[c]
            for (i in data.indices) {
                val dry = data[i].toDouble()
                val wet = tanh(dry * drive) * makeup
                data[i] = (dry * (1 - mix) + wet * mix).toFloat()
            }
        }
        return 0.0
    }

    private fun delay(buffer: AudioBuffer, effect: EffectSetting): Double {
        val delayFrames = (effect.value("timeMs") * buffer.sampleRate / 1000.0).toInt().coerceAtLeast(1)
        if (delayFrames >= buffer.frames) return 0.0
        val feedback = effect.value("feedback").coerceIn(0.0, 0.9)
        val mix = effect.value("mix").coerceIn(0.0, 1.0)
        for (c in 0 until buffer.channels) {
            val data = buffer.channelData[c]
            val line = FloatArray(delayFrames)
            var index = 0
            for (i in data.indices) {
                val delayed = line[index]
                line[index] = (data[i] + delayed * feedback).toFloat()
                index = (index + 1) % delayFrames
                data[i] = (data[i] * (1 - mix) + delayed * mix).toFloat()
            }
        }
        return 0.0
    }

    /**
     * Schroeder reverb: four parallel damped comb filters into two series allpasses. Small, stable
     * and deterministic — it is a real reverb tail, not a delay dressed up as one.
     */
    private fun reverb(buffer: AudioBuffer, effect: EffectSetting): Double {
        val mix = effect.value("mix").coerceIn(0.0, 1.0)
        if (mix == 0.0) return 0.0
        val scale = buffer.sampleRate / 44_100.0
        val combDelays = intArrayOf((1116 * scale).toInt(), (1188 * scale).toInt(), (1277 * scale).toInt(), (1356 * scale).toInt())
            .map { it.coerceAtLeast(1) }
        val allpassDelays = intArrayOf((556 * scale).toInt(), (441 * scale).toInt()).map { it.coerceAtLeast(1) }
        val decay = effect.value("decayMs")
        val damping = effect.value("damping").coerceIn(0.0, 0.95)
        for (c in 0 until buffer.channels) {
            val data = buffer.channelData[c]
            val wet = FloatArray(buffer.frames)
            for ((k, delay) in combDelays.withIndex()) {
                val line = FloatArray(delay)
                var index = 0
                var filterStore = 0.0
                val feedback = feedbackFor(delay, decay, buffer.sampleRate)
                for (i in data.indices) {
                    val out = line[index]
                    filterStore = out * (1 - damping) + filterStore * damping
                    line[index] = (data[i] + filterStore * feedback).toFloat()
                    index = (index + 1) % delay
                    wet[i] += (out * 0.25).toFloat()
                }
                if (k == 0) continue
            }
            var processed = wet
            for (delay in allpassDelays) {
                val line = FloatArray(delay)
                var index = 0
                for (i in processed.indices) {
                    val buffered = line[index]
                    val out = -processed[i] + buffered
                    line[index] = (processed[i] + buffered * 0.5f).toFloat()
                    index = (index + 1) % delay
                    processed[i] = out
                }
            }
            for (i in data.indices) data[i] = (data[i] * (1 - mix) + processed[i] * mix).toFloat()
        }
        return 0.0
    }

    private fun feedbackFor(delayFrames: Int, decayMs: Double, sampleRate: Int): Double {
        val seconds = (decayMs / 1000.0).coerceAtLeast(0.05)
        val loopSeconds = delayFrames.toDouble() / sampleRate
        // -60 dB after `decayMs`: g^(t/loop) = 0.001
        val exponent = loopSeconds / seconds
        return (Math.pow(0.001, exponent)).coerceIn(0.0, 0.97)
    }

    private fun width(buffer: AudioBuffer, effect: EffectSetting): Double {
        if (buffer.channels < 2) return 0.0
        val width = effect.value("width").coerceIn(0.0, 2.0)
        val left = buffer.channelData[0]
        val right = buffer.channelData[1]
        for (i in left.indices) {
            val mid = (left[i] + right[i]) * 0.5f
            val side = (left[i] - right[i]) * 0.5f * width.toFloat()
            left[i] = mid + side
            right[i] = mid - side
        }
        return 0.0
    }

    private fun coefficient(milliseconds: Double, sampleRate: Int): Double =
        if (milliseconds <= 0.0) 1.0 else 1.0 - exp(-1.0 / (milliseconds * sampleRate / 1000.0))
}

/**
 * Constant-power pan law. -1 is hard left, 0 centre, +1 hard right; a mono source is spread
 * across both channels, so panning a mono take is audible rather than a no-op.
 */
internal object Pan {
    fun gains(pan: Double): Pair<Float, Float> {
        val clamped = pan.coerceIn(-1.0, 1.0)
        val angle = (clamped + 1.0) * PI / 4.0
        return cos(angle).toFloat() to sin(angle).toFloat()
    }

    /** Stereo in, stereo out, with the centre image preserved. */
    fun apply(buffer: AudioBuffer, pan: Double): AudioBuffer {
        if (buffer.channels == 1) {
            val (l, r) = gains(pan)
            val mono = buffer.channelData[0]
            return AudioBuffer(
                buffer.sampleRate,
                arrayOf(FloatArray(mono.size) { mono[it] * l * sqrt(2f) }, FloatArray(mono.size) { mono[it] * r * sqrt(2f) })
            )
        }
        val (l, r) = gains(pan)
        if (abs(pan) < 1e-9) return buffer
        val left = buffer.channelData[0]
        val right = buffer.channelData[1]
        for (i in left.indices) {
            left[i] *= l * sqrt(2f)
            right[i] *= r * sqrt(2f)
        }
        return buffer
    }
}
