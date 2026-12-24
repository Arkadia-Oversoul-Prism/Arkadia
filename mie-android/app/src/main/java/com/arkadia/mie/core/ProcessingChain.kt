package com.arkadia.mie.core

internal data class EqBand(
    val frequencyHz: Double,
    val gainDb: Double,
    val q: Double = 0.7071
) {
    fun describe(kind: String): String =
        "$kind ${formatDecimals(frequencyHz, 0)} Hz, ${signed(gainDb)} dB, Q ${formatDecimals(q, 2)}"

    fun toJson(): Map<String, Any?> = mapOf(
        "frequencyHz" to frequencyHz,
        "gainDb" to gainDb,
        "q" to q
    )

    private fun signed(value: Double) = if (value >= 0) "+${formatDecimals(value, 1)}" else formatDecimals(value, 1)

    companion object {
        fun fromJson(value: Any?): EqBand? {
            val map = Json.objectOrNull(value) ?: return null
            return EqBand(
                frequencyHz = Json.double(map, "frequencyHz", 1000.0),
                gainDb = Json.double(map, "gainDb", 0.0),
                q = Json.double(map, "q", 0.7071)
            )
        }
    }
}

/**
 * The finishing chain parameters.
 *
 * Order is fixed and part of the contract (see [ProcessingChain.STAGE_ORDER]); a candidate
 * records both the settings and the executed stage list so a later revision of this class
 * cannot silently reinterpret an accepted version.
 */
internal data class ProcessingSettings(
    val inputGainDb: Double = 0.0,
    val highPassHz: Double = 0.0,
    val highPassQ: Double = 0.7071,
    val lowShelf: EqBand? = null,
    val presence: EqBand? = null,
    val highShelf: EqBand? = null,
    val compressor: CompressorSettings? = null,
    val outputGainDb: Double = 0.0,
    val fadeInMs: Double = 0.0,
    val fadeOutMs: Double = 0.0,
    val limiterEnabled: Boolean = true,
    val limiterCeilingDb: Double = -1.0,
    val dcOffsetRemoval: Boolean = false
) {
    fun toJson(): Map<String, Any?> = mapOf(
        "inputGainDb" to inputGainDb,
        "highPassHz" to highPassHz,
        "highPassQ" to highPassQ,
        "lowShelf" to lowShelf?.toJson(),
        "presence" to presence?.toJson(),
        "highShelf" to highShelf?.toJson(),
        "compressor" to compressor?.toJson(),
        "outputGainDb" to outputGainDb,
        "fadeInMs" to fadeInMs,
        "fadeOutMs" to fadeOutMs,
        "limiterEnabled" to limiterEnabled,
        "limiterCeilingDb" to limiterCeilingDb,
        "dcOffsetRemoval" to dcOffsetRemoval
    )

    /** Clamps user-driven values to the ranges the engine is designed and tested for. */
    fun sanitised(): ProcessingSettings = copy(
        inputGainDb = inputGainDb.coerceIn(-24.0, 24.0),
        outputGainDb = outputGainDb.coerceIn(-24.0, 24.0),
        highPassHz = if (highPassHz <= 0.0) 0.0 else highPassHz.coerceIn(20.0, 500.0),
        highPassQ = highPassQ.coerceIn(0.3, 2.0),
        fadeInMs = fadeInMs.coerceIn(0.0, 10_000.0),
        fadeOutMs = fadeOutMs.coerceIn(0.0, 10_000.0),
        limiterCeilingDb = limiterCeilingDb.coerceIn(-12.0, 0.0),
        lowShelf = lowShelf?.sanitised(),
        presence = presence?.sanitised(),
        highShelf = highShelf?.sanitised(),
        compressor = compressor?.copy(
            thresholdDb = compressor.thresholdDb.coerceIn(-48.0, 0.0),
            ratio = compressor.ratio.coerceIn(1.0, 20.0),
            attackMs = compressor.attackMs.coerceIn(0.5, 200.0),
            releaseMs = compressor.releaseMs.coerceIn(20.0, 2000.0),
            kneeDb = compressor.kneeDb.coerceIn(0.0, 24.0),
            makeupDb = compressor.makeupDb.coerceIn(-12.0, 24.0)
        )
    )

    companion object {
        fun fromJson(map: Map<String, Any?>): ProcessingSettings = ProcessingSettings(
            inputGainDb = Json.double(map, "inputGainDb", 0.0),
            highPassHz = Json.double(map, "highPassHz", 0.0),
            highPassQ = Json.double(map, "highPassQ", 0.7071),
            lowShelf = EqBand.fromJson(map["lowShelf"]),
            presence = EqBand.fromJson(map["presence"]),
            highShelf = EqBand.fromJson(map["highShelf"]),
            compressor = CompressorSettings.fromJson(map["compressor"]),
            outputGainDb = Json.double(map, "outputGainDb", 0.0),
            fadeInMs = Json.double(map, "fadeInMs", 0.0),
            fadeOutMs = Json.double(map, "fadeOutMs", 0.0),
            limiterEnabled = Json.boolean(map, "limiterEnabled", true),
            limiterCeilingDb = Json.double(map, "limiterCeilingDb", -1.0),
            dcOffsetRemoval = Json.boolean(map, "dcOffsetRemoval", false)
        )

        val NEUTRAL = ProcessingSettings(limiterEnabled = true, limiterCeilingDb = -1.0)
    }
}

private fun EqBand.sanitised(): EqBand = copy(
    frequencyHz = frequencyHz.coerceIn(20.0, 20_000.0),
    gainDb = gainDb.coerceIn(-18.0, 18.0),
    q = q.coerceIn(0.3, 8.0)
)

internal data class AppliedStage(
    val name: String,
    val detail: String
) {
    fun toJson(): Map<String, Any?> = mapOf("name" to name, "detail" to detail)

    companion object {
        fun fromJson(value: Any?): AppliedStage? {
            val map = Json.objectOrNull(value) ?: return null
            return AppliedStage(Json.string(map, "name"), Json.string(map, "detail"))
        }
    }
}

internal class ProcessingResult(
    val output: AudioBuffer,
    val stages: List<AppliedStage>,
    val maxCompressorReductionDb: Double,
    val maxLimiterReductionDb: Double,
    val limiterClampedSamples: Int,
    val dcOffsets: DoubleArray
)

/**
 * The deterministic finishing chain.
 *
 * The order is fixed: DC removal → input gain → high-pass → low shelf → presence peak →
 * high shelf → compressor → output gain → fades → limiter. Fades sit before the limiter so
 * the final peak bound covers every sample including the fade ramps, and the limiter is last
 * because nothing downstream may raise the level again.
 */
internal object ProcessingChain {

    val STAGE_ORDER: List<String> = listOf(
        "DC offset removal",
        "Input gain",
        "High-pass filter",
        "Low shelf EQ",
        "Presence EQ",
        "High shelf EQ",
        "Compressor",
        "Output gain",
        "Fade in",
        "Fade out",
        "Limiter"
    )

    /** How many stages will report progress for these settings, so a fraction is exact. */
    fun plannedStages(settings: ProcessingSettings): Int {
        val s = settings.sanitised()
        var count = 0
        if (s.dcOffsetRemoval) count++
        if (s.inputGainDb != 0.0) count++
        if (s.highPassHz > 0.0) count++
        if (s.lowShelf != null) count++
        if (s.presence != null) count++
        if (s.highShelf != null) count++
        if (s.compressor != null) count++
        if (s.outputGainDb != 0.0) count++
        if (s.fadeInMs > 0.0) count++
        if (s.fadeOutMs > 0.0) count++
        if (s.limiterEnabled) count++
        return count
    }

    fun apply(input: AudioBuffer, requested: ProcessingSettings): ProcessingResult =
        apply(input, requested, null, null)

    /**
     * Runs the chain, reporting progress after each stage and checking [cancellation] between
     * them. The stage list is fixed, so the fraction is exact rather than estimated: it is the
     * number of stages finished over the number of stages that will run.
     */
    fun apply(
        input: AudioBuffer,
        requested: ProcessingSettings,
        onStage: ((done: Int, total: Int, stage: String) -> Unit)?,
        cancellation: Cancellation?
    ): ProcessingResult {
        require(input.frames >= 0) { "invalid buffer" }
        val settings = requested.sanitised()
        cancellation?.check()
        val buffer = input.copy()
        var stagesDone = 0
        val planned = plannedStages(settings)
        fun stage(name: String) {
            cancellation?.check()
            stagesDone++
            onStage?.invoke(stagesDone, planned, name)
        }
        val stages = ArrayList<AppliedStage>()
        val sampleRate = buffer.sampleRate

        var dcOffsets = DoubleArray(buffer.channels)
        if (settings.dcOffsetRemoval) {
            dcOffsets = Dsp.removeDcOffset(buffer)
            val worst = dcOffsets.maxOfOrNull { kotlin.math.abs(it) } ?: 0.0
            stages += AppliedStage("DC offset removal", "removed up to ${formatDecimals(worst * 1000, 2)} milli-full-scale")
            stage("DC offset removal")
        }
        if (settings.inputGainDb != 0.0) {
            Dsp.applyGain(buffer, settings.inputGainDb)
            stages += AppliedStage("Input gain", "${formatDecimals(settings.inputGainDb, 1)} dB")
            stage("Input gain")
        }
        if (settings.highPassHz > 0.0) {
            FilterStage(
                "High-pass filter",
                Biquad.highPass(sampleRate, settings.highPassHz, settings.highPassQ)
            ).applyTo(buffer)
            stages += AppliedStage(
                "High-pass filter",
                "${formatDecimals(settings.highPassHz, 0)} Hz, Q ${formatDecimals(settings.highPassQ, 2)}"
            )
            stage("High-pass filter")
        }
        settings.lowShelf?.let { band ->
            FilterStage("Low shelf EQ", Biquad.lowShelf(sampleRate, band.frequencyHz, band.q, band.gainDb))
                .applyTo(buffer)
            stages += AppliedStage("Low shelf EQ", band.describe("Low shelf"))
            stage("Low shelf EQ")
        }
        settings.presence?.let { band ->
            FilterStage("Presence EQ", Biquad.peaking(sampleRate, band.frequencyHz, band.q, band.gainDb))
                .applyTo(buffer)
            stages += AppliedStage("Presence EQ", band.describe("Peaking"))
            stage("Presence EQ")
        }
        settings.highShelf?.let { band ->
            FilterStage("High shelf EQ", Biquad.highShelf(sampleRate, band.frequencyHz, band.q, band.gainDb))
                .applyTo(buffer)
            stages += AppliedStage("High shelf EQ", band.describe("High shelf"))
            stage("High shelf EQ")
        }
        var compressorReduction = 0.0
        settings.compressor?.let { compressor ->
            compressorReduction = Compressor.process(buffer, compressor)
            stages += AppliedStage(
                "Compressor",
                compressor.describe() + " (max ${formatDecimals(compressorReduction, 1)} dB reduction)"
            )
            stage("Compressor")
        }
        if (settings.outputGainDb != 0.0) {
            Dsp.applyGain(buffer, settings.outputGainDb)
            stages += AppliedStage("Output gain", "${formatDecimals(settings.outputGainDb, 1)} dB")
            stage("Output gain")
        }
        if (settings.fadeInMs > 0.0) {
            Dsp.applyFadeIn(buffer, settings.fadeInMs)
            stages += AppliedStage("Fade in", "${formatDecimals(settings.fadeInMs, 0)} ms linear")
            stage("Fade in")
        }
        if (settings.fadeOutMs > 0.0) {
            Dsp.applyFadeOut(buffer, settings.fadeOutMs)
            stages += AppliedStage("Fade out", "${formatDecimals(settings.fadeOutMs, 0)} ms linear")
            stage("Fade out")
        }
        var limiterReduction = 0.0
        var clamped = 0
        if (settings.limiterEnabled) {
            val result = Limiter.process(buffer, LimiterSettings(ceilingDb = settings.limiterCeilingDb))
            limiterReduction = result.maxReductionDb
            clamped = result.clampedSamples
            stages += AppliedStage(
                "Limiter",
                "ceiling ${formatDecimals(settings.limiterCeilingDb, 1)} dBFS, max " +
                    "${formatDecimals(limiterReduction, 1)} dB reduction, $clamped clamped samples"
            )
            stage("Limiter")
        }
        cancellation?.check()
        return ProcessingResult(buffer, stages, compressorReduction, limiterReduction, clamped, dcOffsets)
    }
}
