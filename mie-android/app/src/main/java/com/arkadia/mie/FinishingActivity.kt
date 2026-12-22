package com.arkadia.mie

import android.app.Activity
import android.app.AlertDialog
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.widget.LinearLayout
import android.widget.Toast
import com.arkadia.mie.core.Advisor
import com.arkadia.mie.core.Analysis
import com.arkadia.mie.core.AudioBuffer
import com.arkadia.mie.core.CompressorSettings
import com.arkadia.mie.core.Db
import com.arkadia.mie.core.EqBand
import com.arkadia.mie.core.Finding
import com.arkadia.mie.core.FinishingPlan
import com.arkadia.mie.core.Format
import com.arkadia.mie.core.ProcessingSettings
import com.arkadia.mie.core.Profile
import com.arkadia.mie.core.Profiles
import com.arkadia.mie.core.Project
import com.arkadia.mie.core.ProjectStore
import com.arkadia.mie.core.Version
import com.arkadia.mie.core.VersionState
import com.arkadia.mie.ui.Palette
import com.arkadia.mie.ui.UiKit
import java.io.File
import java.util.concurrent.Executors

/**
 * The finishing desk: analyse the selected take, adjust real processing, render a candidate,
 * audition it against the original, then approve or reject it and export an accepted version.
 */
class FinishingActivity : Activity() {

    companion object {
        const val EXTRA_PROJECT_ID = "projectId"
        const val EXTRA_TRACK_ID = "trackId"
    }

    private val ui by lazy { UiKit(this) }
    private val worker = Executors.newSingleThreadExecutor()
    private val main = Handler(Looper.getMainLooper())
    private lateinit var store: ProjectStore
    private lateinit var projectId: String
    private lateinit var trackId: String

    private var project: Project? = null
    private var sourceBuffer: AudioBuffer? = null
    private var candidateBuffer: AudioBuffer? = null
    private var sourceAnalysis: Analysis? = null
    private var plan: FinishingPlan? = null
    private var candidate: Version? = null
    private var settings = ProcessingSettings()
    private var busy = false

    private val playback = PlaybackEngine()
    private lateinit var analysisCard: LinearLayout
    private lateinit var suggestionCard: LinearLayout
    private lateinit var controlsCard: LinearLayout
    private lateinit var candidateCard: LinearLayout
    private lateinit var versionsCard: LinearLayout
    private lateinit var statusLabel: android.widget.TextView
    private lateinit var compareLabel: android.widget.TextView

    private var playingSide: String? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        store = ProjectStore(File(filesDir, "mie-studio/projects"))
        projectId = intent.getStringExtra(EXTRA_PROJECT_ID) ?: run { finish(); return }
        trackId = intent.getStringExtra(EXTRA_TRACK_ID) ?: run { finish(); return }
        project = store.loadProject(projectId)
        if (project?.track(trackId) == null) {
            Toast.makeText(this, "Track not found", Toast.LENGTH_SHORT).show()
            finish()
            return
        }
        buildUi()
        playback.onComplete = { main.post { playingSide = null; updateCompareLabel() } }
        playback.onError = { message -> main.post { statusLabel.text = message } }
        loadSource()
    }

    private fun buildUi() {
        val (scroll, page) = ui.scrollPage()
        setContentView(scroll)

        val header = ui.row()
        header.addView(ui.secondaryButton("‹ Studio") { finish() })
        page.addView(header)
        page.addView(ui.space(10))
        val trackName = project?.track(trackId)?.name ?: "Track"
        page.addView(ui.label("Finishing desk", 24, Palette.TEXT, true))
        page.addView(ui.label("$trackName · ${project?.name ?: ""}", 12, Palette.MUTED))
        page.addView(ui.space(12))

        analysisCard = ui.card()
        page.addView(analysisCard)
        page.addView(ui.space(12))

        suggestionCard = ui.card()
        page.addView(suggestionCard)
        page.addView(ui.space(12))

        controlsCard = ui.card()
        page.addView(controlsCard)
        page.addView(ui.space(12))

        candidateCard = ui.card()
        page.addView(candidateCard)
        page.addView(ui.space(12))

        versionsCard = ui.card()
        page.addView(versionsCard)
        page.addView(ui.space(12))

        compareLabel = ui.label("", 12, Palette.ACCENT)
        page.addView(compareLabel)
        page.addView(ui.space(6))
        statusLabel = ui.label("Ready", 12, Palette.ACCENT)
        page.addView(statusLabel)
        page.addView(ui.space(8))
        page.addView(ui.label("Analysis is measured locally. Loudness and true peak are labelled estimates; nothing is uploaded.", 11, Palette.FAINT))
    }

    private fun loadSource() {
        statusLabel.text = "Decoding source…"
        val current = project ?: return
        val track = current.track(trackId) ?: return
        worker.execute {
            try {
                val buffer = AudioDecoder.decode(store.workFile(projectId, track.assetId))
                val analysis = com.arkadia.mie.core.Analyzer.analyze(buffer)
                val advice = Advisor.plan(analysis)
                main.post {
                    sourceBuffer = buffer
                    sourceAnalysis = analysis
                    plan = advice
                    settings = advice.suggestedProfile.settings
                    playback.load(buffer, "Original")
                    statusLabel.text = "Source analysed · ${Format.duration(analysis.durationMs)}"
                    renderAnalysis()
                    renderSuggestions()
                    renderControls()
                    renderCandidate()
                    renderVersions()
                    updateCompareLabel()
                }
            } catch (e: Exception) {
                main.post {
                    statusLabel.text = "Could not decode the source: ${e.message}"
                    renderAnalysis()
                }
            }
        }
    }

    private fun renderAnalysis() {
        analysisCard.removeAllViews()
        analysisCard.addView(ui.sectionTitle("Analysis of the original"))
        val analysis = sourceAnalysis
        if (analysis == null) {
            analysisCard.addView(ui.body("Analysis unavailable."))
            return
        }
        analysisCard.addView(ui.space(6))
        analysisCard.addView(ui.label("MEASURED", 10, Palette.MUTED, true))
        analysisCard.addView(ui.label(
            "Duration ${Format.duration(analysis.durationMs)} · ${analysis.sampleRate} Hz · ${analysis.channels} ch",
            12,
            Palette.TEXT
        ))
        analysisCard.addView(ui.label(
            "Peak ${Db.format(analysis.peakDb)} · RMS ${Db.format(analysis.rmsDb)} · crest ${Format.dB(analysis.crestFactorDb)}",
            12,
            Palette.TEXT
        ))
        analysisCard.addView(ui.label(
            "Clipped samples ${analysis.clippingSamples} (${Format.percent(analysis.clippingPercent)}) · DC ${Format.milli(analysis.dcOffset)}",
            12,
            Palette.TEXT
        ))
        analysisCard.addView(ui.label(
            "Spectral centroid ${Format.hz(analysis.spectralCentroidHz)} · low ${Format.percent(analysis.lowBandPercent)} / " +
                "mid ${Format.percent(analysis.midBandPercent)} / high ${Format.percent(analysis.highBandPercent)}",
            12,
            Palette.TEXT
        ))
        analysisCard.addView(ui.label(
            "Noise floor ${Db.format(analysis.noiseFloorDb)}" +
                (analysis.stereoCorrelation?.let { " · stereo correlation ${Format.decimals(it, 2)}" } ?: ""),
            12,
            Palette.TEXT
        ))
        analysisCard.addView(ui.space(6))
        analysisCard.addView(ui.label("ESTIMATED", 10, Palette.MUTED, true))
        analysisCard.addView(ui.label(
            "Integrated loudness ${Format.decimals(analysis.integratedLoudnessLufs, 1)} LUFS · " +
                "true peak ${Format.decimals(analysis.truePeakDb, 1)} dBTP",
            12,
            Palette.WARNING
        ))
        analysisCard.addView(ui.space(8))
        val findings = plan?.findings ?: Advisor.findings(analysis)
        if (findings.isEmpty()) {
            analysisCard.addView(ui.label("No problems detected by the measured rules.", 12, Palette.OK))
        } else {
            findings.forEach { finding ->
                val color = when (finding.severity) {
                    Finding.Severity.PROBLEM -> Palette.PROBLEM
                    Finding.Severity.ATTENTION -> Palette.WARNING
                    Finding.Severity.INFO -> Palette.MUTED
                }
                analysisCard.addView(ui.label("• ${finding.headline}", 12, color, true))
                analysisCard.addView(ui.label("   ${finding.evidence}", 11, Palette.MUTED))
            }
        }
    }

    private fun renderSuggestions() {
        suggestionCard.removeAllViews()
        suggestionCard.addView(ui.sectionTitle("Suggestions"))
        val advice = plan
        if (advice == null || advice.suggestions.isEmpty()) {
            suggestionCard.addView(ui.body("Nothing to suggest for this material."))
            return
        }
        advice.suggestions.forEach { suggestion ->
            suggestionCard.addView(ui.space(6))
            suggestionCard.addView(ui.label(suggestion.title, 14, Palette.TEXT, true))
            suggestionCard.addView(ui.label(suggestion.rationale, 11, Palette.MUTED))
            val apply = ui.secondaryButton("Apply this suggestion") {
                settings = merge(settings, suggestion.settings)
                statusLabel.text = "Applied: ${suggestion.title} · adjust below, then render"
                renderControls()
            }
            suggestionCard.addView(apply, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, ui.dp(40)))
        }
    }

    /**
     * A suggestion sets only the parameters it names; the rest of the current settings are
     * preserved so applying two suggestions in sequence composes rather than overwrites.
     */
    private fun merge(base: ProcessingSettings, update: ProcessingSettings): ProcessingSettings {
        val default = ProcessingSettings()
        return base.copy(
            inputGainDb = if (update.inputGainDb != default.inputGainDb) update.inputGainDb else base.inputGainDb,
            highPassHz = if (update.highPassHz != default.highPassHz) update.highPassHz else base.highPassHz,
            lowShelf = update.lowShelf ?: base.lowShelf,
            presence = update.presence ?: base.presence,
            highShelf = update.highShelf ?: base.highShelf,
            compressor = update.compressor ?: base.compressor,
            outputGainDb = if (update.outputGainDb != default.outputGainDb) update.outputGainDb else base.outputGainDb,
            dcOffsetRemoval = update.dcOffsetRemoval || base.dcOffsetRemoval,
            limiterCeilingDb = update.limiterCeilingDb
        ).sanitised()
    }

    private fun renderControls() {
        controlsCard.removeAllViews()
        controlsCard.addView(ui.sectionTitle("Processing chain"))
        controlsCard.addView(ui.body("Order is fixed: DC removal → input gain → high-pass → shelves → compressor → output gain → fades → limiter."))
        controlsCard.addView(ui.space(8))

        val profilesRow = ui.row()
        Profiles.all.forEach { profile ->
            profilesRow.addView(
                ui.toggleButton(profile.name, settings == profile.settings.sanitised()) { applyProfile(profile) },
                LinearLayout.LayoutParams(0, ui.dp(40), 1f).apply { leftMargin = ui.dp(3) }
            )
        }
        controlsCard.addView(profilesRow)
        controlsCard.addView(ui.space(8))

        controlsCard.addView(ui.sliderRow("Input gain", -12.0, 12.0, settings.inputGainDb, "dB") { settings = settings.copy(inputGainDb = it) })
        controlsCard.addView(ui.sliderRow("High-pass", 0.0, 300.0, settings.highPassHz, "Hz", 0) { settings = settings.copy(highPassHz = it) })
        controlsCard.addView(ui.sliderRow("Low shelf gain", -12.0, 12.0, settings.lowShelf?.gainDb ?: 0.0, "dB") {
            settings = settings.copy(lowShelf = settings.lowShelf?.copy(gainDb = it) ?: EqBand(200.0, it, 0.9))
        })
        controlsCard.addView(ui.sliderRow("Presence gain", -12.0, 12.0, settings.presence?.gainDb ?: 0.0, "dB") {
            settings = settings.copy(presence = settings.presence?.copy(gainDb = it) ?: EqBand(3000.0, it, 1.0))
        })
        controlsCard.addView(ui.sliderRow("High shelf gain", -12.0, 12.0, settings.highShelf?.gainDb ?: 0.0, "dB") {
            settings = settings.copy(highShelf = settings.highShelf?.copy(gainDb = it) ?: EqBand(9000.0, it, 0.7071))
        })

        val compressor = settings.compressor ?: CompressorSettings()
        controlsCard.addView(ui.sliderRow("Compressor threshold", -40.0, 0.0, compressor.thresholdDb, "dB") {
            settings = settings.copy(compressor = (settings.compressor ?: compressor).copy(thresholdDb = it))
        })
        controlsCard.addView(ui.sliderRow("Compressor ratio", 1.0, 8.0, compressor.ratio, ":1") {
            settings = settings.copy(compressor = (settings.compressor ?: compressor).copy(ratio = it))
        })
        val compressorRow = ui.row()
        compressorRow.addView(
            ui.toggleButton(if (settings.compressor == null) "Compressor off" else "Compressor on", settings.compressor != null) {
                settings = if (settings.compressor == null) settings.copy(compressor = compressor) else settings.copy(compressor = null)
                renderControls()
            },
            LinearLayout.LayoutParams(0, ui.dp(40), 1f)
        )
        compressorRow.addView(
            ui.toggleButton(if (settings.dcOffsetRemoval) "DC removal on" else "DC removal off", settings.dcOffsetRemoval) {
                settings = settings.copy(dcOffsetRemoval = !settings.dcOffsetRemoval)
                renderControls()
            },
            LinearLayout.LayoutParams(0, ui.dp(40), 1f).apply { leftMargin = ui.dp(6) }
        )
        controlsCard.addView(compressorRow)

        controlsCard.addView(ui.sliderRow("Output gain", -12.0, 12.0, settings.outputGainDb, "dB") { settings = settings.copy(outputGainDb = it) })
        controlsCard.addView(ui.sliderRow("Fade in", 0.0, 3000.0, settings.fadeInMs, "ms", 0) { settings = settings.copy(fadeInMs = it) })
        controlsCard.addView(ui.sliderRow("Fade out", 0.0, 3000.0, settings.fadeOutMs, "ms", 0) { settings = settings.copy(fadeOutMs = it) })
        controlsCard.addView(ui.sliderRow("Limiter ceiling", -6.0, 0.0, settings.limiterCeilingDb, "dBFS", 1) { settings = settings.copy(limiterCeilingDb = it) })
        val limiterRow = ui.row()
        limiterRow.addView(
            ui.toggleButton(if (settings.limiterEnabled) "Limiter on" else "Limiter off", settings.limiterEnabled) {
                settings = settings.copy(limiterEnabled = !settings.limiterEnabled)
                renderControls()
            },
            LinearLayout.LayoutParams(0, ui.dp(40), 1f)
        )
        limiterRow.addView(ui.toggleButton("Reset chain", false) {
            settings = ProcessingSettings()
            renderControls()
        }, LinearLayout.LayoutParams(0, ui.dp(40), 1f).apply { leftMargin = ui.dp(6) })
        controlsCard.addView(limiterRow)
        controlsCard.addView(ui.space(8))
        controlsCard.addView(ui.primaryButton("Render candidate") { renderCandidateNow() }, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, ui.dp(48)))
    }

    private fun applyProfile(profile: Profile) {
        settings = profile.settings
        statusLabel.text = "${profile.name} starting point · ${profile.summary}"
        renderControls()
    }

    private fun renderCandidateNow() {
        if (busy) {
            statusLabel.text = "A render is already running"
            return
        }
        busy = true
        statusLabel.text = "Rendering candidate…"
        val snapshot = settings
        val profileId = plan?.suggestedProfile?.id
        worker.execute {
            try {
                val version = store.createCandidate(projectId, trackId, snapshot, profileId)
                val buffer = com.arkadia.mie.core.WavCodec.read(store.candidateFile(projectId, version.id))
                main.post {
                    busy = false
                    candidate = version
                    candidateBuffer = buffer
                    statusLabel.text = "Candidate rendered · audition it before approving"
                    renderCandidate()
                    renderVersions()
                }
            } catch (e: Exception) {
                main.post {
                    busy = false
                    statusLabel.text = "Render failed: ${e.message}"
                }
            }
        }
    }

    private fun renderCandidate() {
        candidateCard.removeAllViews()
        candidateCard.addView(ui.sectionTitle("Candidate"))
        val version = candidate
        if (version == null) {
            candidateCard.addView(ui.body("No candidate yet. Render one from the chain above."))
            return
        }
        val stateColor = when (version.state) {
            VersionState.ACCEPTED -> Palette.OK
            VersionState.REJECTED -> Palette.PROBLEM
            VersionState.PENDING -> Palette.WARNING
        }
        candidateCard.addView(ui.label("${version.id} · ${version.state}", 12, stateColor, true))
        candidateCard.addView(ui.label(
            "Peak ${Db.format(version.candidateAnalysis.peakDb)} · loudness ${Format.decimals(version.candidateAnalysis.integratedLoudnessLufs, 1)} LUFS · " +
                "was ${Format.decimals(version.sourceAnalysis.integratedLoudnessLufs, 1)} LUFS",
            12,
            Palette.TEXT
        ))
        candidateCard.addView(ui.label(
            "Limiter reduced up to ${Format.dB(version.limiterReductionDb)} · clamped samples ${version.limiterClampedSamples}",
            11,
            Palette.MUTED
        ))
        candidateCard.addView(ui.space(6))
        candidateCard.addView(ui.label("What changed", 12, Palette.TEXT, true))
        version.stages.forEach { stage ->
            candidateCard.addView(ui.label("• ${stage.name}: ${stage.detail}", 11, Palette.MUTED))
        }
        candidateCard.addView(ui.space(8))
        val abRow = ui.row()
        abRow.addView(ui.toggleButton(if (playingSide == "original") "◼ Original" else "▶ Original", playingSide == "original") {
            playSide("original")
        }, LinearLayout.LayoutParams(0, ui.dp(44), 1f))
        abRow.addView(ui.toggleButton(if (playingSide == "candidate") "◼ Candidate" else "▶ Candidate", playingSide == "candidate") {
            playSide("candidate")
        }, LinearLayout.LayoutParams(0, ui.dp(44), 1f).apply { leftMargin = ui.dp(8) })
        candidateCard.addView(abRow)
        candidateCard.addView(ui.space(8))
        val decisionRow = ui.row()
        decisionRow.addView(ui.primaryButton("Approve version") { approve(version) }, LinearLayout.LayoutParams(0, ui.dp(46), 1f))
        decisionRow.addView(ui.secondaryButton("Reject") { reject(version) }, LinearLayout.LayoutParams(0, ui.dp(46), 1f).apply { leftMargin = ui.dp(8) })
        candidateCard.addView(decisionRow)
        if (version.state == VersionState.ACCEPTED) {
            candidateCard.addView(ui.space(8))
            candidateCard.addView(ui.secondaryButton("Export approved WAV") { export(version) }, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, ui.dp(46)))
        }
        if (version.limiterClampedSamples > 0) {
            candidateCard.addView(ui.space(6))
            candidateCard.addView(ui.label(
                "${version.limiterClampedSamples} samples were held at the ceiling by the safety clamp — lower the input gain.",
                11,
                Palette.WARNING
            ))
        }
    }

    private fun playSide(side: String) {
        val buffer = if (side == "original") sourceBuffer else candidateBuffer
        if (buffer == null) {
            statusLabel.text = "Nothing to play for $side"
            return
        }
        playback.stop()
        playback.load(buffer, if (side == "original") "Original" else "Candidate")
        playback.play()
        playingSide = side
        statusLabel.text = "Playing $side"
        updateCompareLabel()
    }

    private fun updateCompareLabel() {
        val side = playingSide ?: return
        compareLabel.text = if (playback.isPlaying) "A/B: playing $side" else "A/B: $side finished"
        renderCandidate()
    }

    private fun approve(version: Version) {
        try {
            project = store.acceptVersion(projectId, version.id)
            candidate = project?.version(version.id)
            statusLabel.text = "Approved · saved as a version. Export when you are ready."
            renderCandidate()
            renderVersions()
        } catch (e: Exception) {
            statusLabel.text = "Could not approve: ${e.message}"
        }
    }

    private fun reject(version: Version) {
        try {
            project = store.rejectVersion(projectId, version.id)
            candidate = project?.version(version.id)
            statusLabel.text = "Rejected · the original and earlier versions are untouched"
            renderCandidate()
            renderVersions()
        } catch (e: Exception) {
            statusLabel.text = "Could not reject: ${e.message}"
        }
    }

    private fun export(version: Version) {
        statusLabel.text = "Exporting…"
        worker.execute {
            try {
                val (updated, file) = store.exportVersion(projectId, version.id)
                main.post {
                    project = updated
                    candidate = updated.version(version.id)
                    statusLabel.text = "Exported · ${file.absolutePath}"
                    renderCandidate()
                    renderVersions()
                }
            } catch (e: Exception) {
                main.post { statusLabel.text = "Export failed: ${e.message}" }
            }
        }
    }

    private fun renderVersions() {
        versionsCard.removeAllViews()
        versionsCard.addView(ui.sectionTitle("Version history"))
        val versions = project?.versions.orEmpty().sortedByDescending { it.createdAt }
        if (versions.isEmpty()) {
            versionsCard.addView(ui.body("No versions yet."))
            return
        }
        versions.forEach { version ->
            versionsCard.addView(ui.space(4))
            val color = when (version.state) {
                VersionState.ACCEPTED -> Palette.OK
                VersionState.REJECTED -> Palette.PROBLEM
                VersionState.PENDING -> Palette.WARNING
            }
            versionsCard.addView(ui.label("${version.id} · ${version.state}", 12, color, true))
            versionsCard.addView(ui.label(
                "from ${version.sourceAssetId} · peak ${Db.format(version.candidateAnalysis.peakDb)} · " +
                    "${Format.decimals(version.candidateAnalysis.integratedLoudnessLufs, 1)} LUFS",
                10,
                Palette.MUTED
            ))
            version.export?.let { record ->
                versionsCard.addView(ui.label(
                    "exported ${record.fileName} · ${record.bytes / 1024} KB · sha256 ${record.sha256.take(12)}…",
                    10,
                    Palette.ACCENT
                ))
            }
            if (version.state == VersionState.PENDING) {
                versionsCard.addView(ui.secondaryButton("Audition this candidate") {
                    worker.execute {
                        val buffer = runCatching { com.arkadia.mie.core.WavCodec.read(store.candidateFile(projectId, version.id)) }.getOrNull()
                        main.post {
                            if (buffer == null) {
                                statusLabel.text = "Candidate audio is missing"
                            } else {
                                candidate = version
                                candidateBuffer = buffer
                                renderCandidate()
                                playSide("candidate")
                            }
                        }
                    }
                }, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, ui.dp(40)))
            }
        }
    }

    override fun onPause() {
        super.onPause()
        playback.stop()
        playingSide = null
    }

    override fun onDestroy() {
        super.onDestroy()
        playback.release()
        worker.shutdownNow()
    }
}
