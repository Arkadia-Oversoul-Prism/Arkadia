package com.arkadia.mie.core

/**
 * A named starting point. Every profile is a concrete [ProcessingSettings] value that is
 * exercised by the engine tests; none of them claims to "master" a recording, and the UI
 * presents them as starting points to be adjusted by ear.
 */
internal data class Profile(
    val id: String,
    val name: String,
    val summary: String,
    val settings: ProcessingSettings
)

internal object Profiles {

    val BALANCED = Profile(
        id = "balanced",
        name = "Balanced mix",
        summary = "Gentle glue: 30 Hz high-pass, light 2:1 compression, -1 dBFS ceiling.",
        settings = ProcessingSettings(
            highPassHz = 30.0,
            presence = EqBand(2500.0, 1.0, 0.9),
            compressor = CompressorSettings(thresholdDb = -20.0, ratio = 2.0, attackMs = 20.0, releaseMs = 220.0, kneeDb = 6.0),
            limiterEnabled = true,
            limiterCeilingDb = -1.0
        )
    )

    val VOCAL = Profile(
        id = "vocal",
        name = "Vocal",
        summary = "90 Hz high-pass, 3 kHz presence lift, 3:1 control, de-mud cut at 350 Hz.",
        settings = ProcessingSettings(
            highPassHz = 90.0,
            lowShelf = EqBand(350.0, -2.0, 0.9),
            presence = EqBand(3000.0, 2.5, 1.0),
            highShelf = EqBand(9000.0, 1.0, 0.7071),
            compressor = CompressorSettings(thresholdDb = -22.0, ratio = 3.0, attackMs = 10.0, releaseMs = 150.0, kneeDb = 6.0),
            limiterEnabled = true,
            limiterCeilingDb = -1.0
        )
    )

    val RAP = Profile(
        id = "rap",
        name = "Rap vocal",
        summary = "100 Hz high-pass, 4 kHz bite, faster 4:1 control, -0.8 dBFS ceiling.",
        settings = ProcessingSettings(
            highPassHz = 100.0,
            lowShelf = EqBand(300.0, -2.5, 0.9),
            presence = EqBand(4000.0, 3.0, 1.1),
            highShelf = EqBand(10000.0, 1.5, 0.7071),
            compressor = CompressorSettings(thresholdDb = -24.0, ratio = 4.0, attackMs = 5.0, releaseMs = 120.0, kneeDb = 4.0),
            limiterEnabled = true,
            limiterCeilingDb = -0.8
        )
    )

    val ACOUSTIC = Profile(
        id = "acoustic",
        name = "Acoustic",
        summary = "50 Hz high-pass, wide gentle tone shaping, 1.8:1 soft control.",
        settings = ProcessingSettings(
            highPassHz = 50.0,
            lowShelf = EqBand(120.0, 1.0, 0.7),
            presence = EqBand(2000.0, 1.2, 0.8),
            highShelf = EqBand(8000.0, 1.5, 0.7071),
            compressor = CompressorSettings(thresholdDb = -18.0, ratio = 1.8, attackMs = 30.0, releaseMs = 300.0, kneeDb = 8.0),
            limiterEnabled = true,
            limiterCeilingDb = -1.0
        )
    )

    val all: List<Profile> = listOf(BALANCED, VOCAL, RAP, ACOUSTIC)

    fun byId(id: String): Profile? = all.firstOrNull { it.id == id }
}

internal data class Finding(
    val id: String,
    val headline: String,
    val evidence: String,
    val severity: Severity
) {
    enum class Severity { INFO, ATTENTION, PROBLEM }
}

internal data class Suggestion(
    val id: String,
    val title: String,
    val rationale: String,
    val settings: ProcessingSettings
)

internal class FinishingPlan(
    val findings: List<Finding>,
    val suggestions: List<Suggestion>,
    val suggestedProfile: Profile
)

/**
 * Deterministic finishing advisor.
 *
 * This is not a model and does not pretend to be one: every recommendation is a fixed rule
 * applied to a measured value, and every rule carries the measurement that triggered it in
 * the [Finding] it produces. Given the same analysis it always returns the same plan, which
 * is what makes the recommendation auditable and testable.
 */
internal object Advisor {

    /** Conservative loudness target; a starting point, not a delivery specification. */
    const val TARGET_LOUDNESS_LUFS = -14.0
    private const val MAX_SUGGESTED_GAIN_DB = 12.0
    private const val HOT_PEAK_DB = -0.5
    private const val QUIET_PEAK_DB = -12.0

    fun plan(analysis: Analysis): FinishingPlan {
        val findings = ArrayList(findings(analysis))
        val profile = profileFor(analysis)
        val suggestions = ArrayList<Suggestion>()

        if (analysis.silent || analysis.frames == 0) {
            return FinishingPlan(
                findings = findings + Finding(
                    "silent",
                    "No usable audio",
                    "Peak level is below -120 dBFS, so there is nothing to finish.",
                    Finding.Severity.PROBLEM
                ),
                suggestions = emptyList(),
                suggestedProfile = profile
            )
        }

        if (analysis.clippingDetected) {
            suggestions += Suggestion(
                id = "repair-clipping",
                title = "Pull the level down before anything else",
                rationale = "${analysis.clippingSamples} samples sit at or above full scale " +
                    "(${formatDecimals(analysis.clippingPercent, 3)} % of all samples). Reducing input gain " +
                    "first keeps the limiter from having to hide distortion that is already in the file.",
                settings = ProcessingSettings(
                    inputGainDb = -(analysis.peakDb + 1.5).coerceIn(0.5, 12.0),
                    limiterEnabled = true,
                    limiterCeilingDb = -1.0
                )
            )
        }

        if (analysis.peakDb > HOT_PEAK_DB && !analysis.clippingDetected) {
            suggestions += Suggestion(
                id = "headroom",
                title = "Leave 1 dB of headroom",
                rationale = "Peak is ${Db.format(analysis.peakDb)}, which leaves no room for the " +
                    "inter-sample peaks that conversion and playback can add.",
                settings = ProcessingSettings(
                    inputGainDb = -(analysis.peakDb + 1.0),
                    limiterEnabled = true,
                    limiterCeilingDb = -1.0
                )
            )
        }

        if (analysis.integratedLoudnessLufs < TARGET_LOUDNESS_LUFS - 3.0) {
            val lift = (TARGET_LOUDNESS_LUFS - analysis.integratedLoudnessLufs)
                .coerceAtMost(MAX_SUGGESTED_GAIN_DB)
            suggestions += Suggestion(
                id = "raise-level",
                title = "Bring the take up to a usable level",
                rationale = "Integrated loudness measures ${formatDecimals(analysis.integratedLoudnessLufs, 1)} LUFS " +
                    "against a ${formatDecimals(TARGET_LOUDNESS_LUFS, 0)} LUFS starting target. " +
                    "${formatDecimals(lift, 1)} dB of lift with the limiter at -1 dBFS keeps the " +
                    "increase bounded instead of clipping.",
                settings = ProcessingSettings(
                    inputGainDb = lift,
                    compressor = CompressorSettings(thresholdDb = -18.0, ratio = 2.0, attackMs = 20.0, releaseMs = 200.0),
                    limiterEnabled = true,
                    limiterCeilingDb = -1.0
                )
            )
        }

        if (analysis.lowBandPercent > 55.0 && analysis.lowBandPercent > analysis.midBandPercent) {
            suggestions += Suggestion(
                id = "trim-lows",
                title = "Tighten the low end",
                rationale = "${formatDecimals(analysis.lowBandPercent, 0)} % of the spectral energy sits " +
                    "below 250 Hz. A 90 Hz high-pass and a small 200 Hz shelf cut removes rumble " +
                    "that the compressor would otherwise react to.",
                settings = ProcessingSettings(
                    highPassHz = 90.0,
                    lowShelf = EqBand(200.0, -2.5, 0.8),
                    limiterEnabled = true,
                    limiterCeilingDb = -1.0
                )
            )
        }

        if (analysis.spectralCentroidHz > 0 && analysis.spectralCentroidHz < 900.0 && analysis.highBandPercent < 8.0) {
            suggestions += Suggestion(
                id = "add-air",
                title = "Open the top end",
                rationale = "Spectral centroid is ${formatDecimals(analysis.spectralCentroidHz, 0)} Hz and only " +
                    "${formatDecimals(analysis.highBandPercent, 1)} % of the energy is above 4 kHz, which reads as dull.",
                settings = ProcessingSettings(
                    presence = EqBand(3500.0, 2.0, 0.9),
                    highShelf = EqBand(10000.0, 1.5, 0.7071),
                    limiterEnabled = true,
                    limiterCeilingDb = -1.0
                )
            )
        }

        if (analysis.dcOffset != 0.0 && kotlin.math.abs(analysis.dcOffset) > 0.002) {
            suggestions += Suggestion(
                id = "remove-dc",
                title = "Remove the DC offset",
                rationale = "Mean sample value is ${formatDecimals(analysis.dcOffset * 1000, 1)} milli-full-scale, " +
                    "which wastes headroom and can make the limiter work asymmetrically.",
                settings = ProcessingSettings(dcOffsetRemoval = true, limiterEnabled = true, limiterCeilingDb = -1.0)
            )
        }

        if (analysis.crestFactorDb > 18.0 && analysis.rmsDb < -22.0) {
            suggestions += Suggestion(
                id = "control-dynamics",
                title = "Control the dynamics",
                rationale = "Crest factor is ${formatDecimals(analysis.crestFactorDb, 1)} dB with RMS at " +
                    "${Db.format(analysis.rmsDb)}, so peaks are far above the average level.",
                settings = ProcessingSettings(
                    compressor = CompressorSettings(thresholdDb = -20.0, ratio = 3.0, attackMs = 12.0, releaseMs = 160.0, kneeDb = 6.0),
                    outputGainDb = 1.0,
                    limiterEnabled = true,
                    limiterCeilingDb = -1.0
                )
            )
        }

        if (analysis.stereoCorrelation != null && analysis.stereoCorrelation < 0.0) {
            findings += Finding(
                "phase",
                "Channels are partly out of phase",
                "Stereo correlation is ${formatDecimals(analysis.stereoCorrelation, 2)}; the mix will lose level in mono.",
                Finding.Severity.ATTENTION
            )
        }

        return FinishingPlan(findings, suggestions, profile)
    }

    fun findings(analysis: Analysis): List<Finding> {
        val list = ArrayList<Finding>()
        if (analysis.frames == 0) {
            list += Finding("empty", "No audio", "The selection contains zero frames.", Finding.Severity.PROBLEM)
            return list
        }
        if (analysis.silent) {
            list += Finding("silent", "Silent material", "Peak is below -120 dBFS.", Finding.Severity.PROBLEM)
            return list
        }
        if (analysis.clippingDetected) {
            list += Finding(
                "clipping",
                "Clipping detected",
                "${analysis.clippingSamples} samples at or above -0.01 dBFS " +
                    "(${formatDecimals(analysis.clippingPercent, 3)} %).",
                Finding.Severity.PROBLEM
            )
        } else if (analysis.peakDb > HOT_PEAK_DB) {
            list += Finding(
                "hot",
                "Very little headroom",
                "Sample peak ${Db.format(analysis.peakDb)}; estimated true peak ${formatDecimals(analysis.truePeakDb, 1)} dBTP.",
                Finding.Severity.ATTENTION
            )
        } else if (analysis.peakDb < QUIET_PEAK_DB) {
            list += Finding(
                "quiet",
                "Low recording level",
                "Sample peak ${Db.format(analysis.peakDb)} leaves a lot of unused headroom.",
                Finding.Severity.ATTENTION
            )
        }
        if (analysis.integratedLoudnessLufs < TARGET_LOUDNESS_LUFS - 6.0) {
            list += Finding(
                "loudness",
                "Quiet overall",
                "Integrated loudness estimate ${formatDecimals(analysis.integratedLoudnessLufs, 1)} LUFS.",
                Finding.Severity.ATTENTION
            )
        }
        if (analysis.lowBandPercent > 55.0) {
            list += Finding(
                "low-heavy",
                "Low end dominates",
                "${formatDecimals(analysis.lowBandPercent, 0)} % of spectral energy below 250 Hz.",
                Finding.Severity.ATTENTION
            )
        }
        if (analysis.noiseFloorDb > -45.0) {
            list += Finding(
                "noise",
                "High noise floor",
                "10th-percentile block RMS ${Db.format(analysis.noiseFloorDb)} suggests a noisy capture.",
                Finding.Severity.INFO
            )
        }
        if (analysis.crestFactorDb < 6.0) {
            list += Finding(
                "squashed",
                "Very dense material",
                "Crest factor ${formatDecimals(analysis.crestFactorDb, 1)} dB; the file may already be heavily limited.",
                Finding.Severity.INFO
            )
        }
        return list
    }

    fun profileFor(analysis: Analysis): Profile {
        // Choosing a starting profile is a rule over the spectrum, not a genre guess.
        return when {
            analysis.lowBandPercent > 50.0 -> Profiles.RAP
            analysis.spectralCentroidHz in 1.0..1200.0 -> Profiles.VOCAL
            analysis.crestFactorDb > 16.0 -> Profiles.ACOUSTIC
            else -> Profiles.BALANCED
        }
    }
}
