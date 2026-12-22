package com.arkadia.mie

import android.app.Activity
import android.app.AlertDialog
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import com.arkadia.mie.core.Advisor
import com.arkadia.mie.core.Analysis
import com.arkadia.mie.core.AnalysisStage
import com.arkadia.mie.core.AudioBudget
import com.arkadia.mie.core.Cancellation
import com.arkadia.mie.core.CompressorSettings
import com.arkadia.mie.core.AnalysisDeep
import com.arkadia.mie.core.Db
import com.arkadia.mie.core.ExportDestination
import com.arkadia.mie.core.ExportHistory
import com.arkadia.mie.core.ExportNaming
import com.arkadia.mie.core.ExportState
import com.arkadia.mie.core.PendingExport
import com.arkadia.mie.core.EqBand
import com.arkadia.mie.core.Finding
import com.arkadia.mie.core.FinishingPlan
import com.arkadia.mie.core.Format
import com.arkadia.mie.core.OperationCancelled
import com.arkadia.mie.core.OperationJournal
import com.arkadia.mie.core.OperationKind
import com.arkadia.mie.core.OperationProgress
import com.arkadia.mie.core.ProcessingSettings
import com.arkadia.mie.core.Profile
import com.arkadia.mie.core.Profiles
import com.arkadia.mie.core.Project
import com.arkadia.mie.core.ProjectStore
import com.arkadia.mie.core.RenderStage
import com.arkadia.mie.core.Version
import com.arkadia.mie.core.VersionState
import com.arkadia.mie.core.WavCodec
import com.arkadia.mie.ui.OperationPanel
import com.arkadia.mie.ui.Palette
import com.arkadia.mie.ui.UiKit
import java.io.File
import java.util.concurrent.Executors

/**
 * The finishing desk: analyse the selected take, adjust real processing, render a candidate,
 * audition it against the original, then approve or reject it and export an accepted version.
 *
 * Nothing on this screen navigates away on its own. A failed render used to be invisible: the
 * process died of an OutOfMemoryError (an `Error`, so `catch (Exception)` never saw it) and the
 * artist was dropped back to the project list with no message. Every operation here now reports
 * a stage, refuses work the device cannot hold, can be cancelled, and turns any failure —
 * including an `Error` — into a message while the project stays open.
 */
class FinishingActivity : Activity() {

    companion object {
        const val EXTRA_PROJECT_ID = "projectId"
        const val EXTRA_TRACK_ID = "trackId"
        private const val REQUEST_EXPORT_DOCUMENT = 811
    }

    private val ui by lazy { UiKit(this) }
    private val worker = Executors.newSingleThreadExecutor()
    private val main = Handler(Looper.getMainLooper())
    private lateinit var store: ProjectStore
    private lateinit var projectId: String
    private lateinit var trackId: String

    private var project: Project? = null
    private var sourceAnalysis: Analysis? = null
    private var plan: FinishingPlan? = null
    private var candidate: Version? = null
    private var settings = ProcessingSettings()
    private var analysisState: AnalysisStage = AnalysisStage.QUEUED

    private var renderCancellation: Cancellation? = null
    private var analysisCancellation: Cancellation? = null
    private var renderBusy = false

    private val playback = PlaybackEngine()
    private lateinit var analysisCard: LinearLayout
    private lateinit var suggestionCard: LinearLayout
    private lateinit var controlsCard: LinearLayout
    private lateinit var candidateCard: LinearLayout
    private lateinit var versionsCard: LinearLayout
    private lateinit var statusLabel: TextView
    private lateinit var compareLabel: TextView
    private lateinit var analysisPanel: OperationPanel
    private lateinit var renderPanel: OperationPanel

    private var playingSide: String? = null

    private var exportDestination = ExportDestination.MUSIC
    private var pendingExport: PendingExport? = null
    private var pendingVersionId: String? = null
    private var lastPublished: PublicExport.Published? = null
    private lateinit var destinationCard: LinearLayout
    private lateinit var exportResultCard: LinearLayout
    private lateinit var exportHistoryCard: LinearLayout

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        store = ProjectStore(File(filesDir, "mie-studio/projects"))
        projectId = intent.getStringExtra(EXTRA_PROJECT_ID) ?: run {
            Toast.makeText(this, "Missing project", Toast.LENGTH_SHORT).show()
            finish()
            return
        }
        trackId = intent.getStringExtra(EXTRA_TRACK_ID) ?: run {
            Toast.makeText(this, "Missing track", Toast.LENGTH_SHORT).show()
            finish()
            return
        }
        project = store.loadProject(projectId)
        buildUi()
        playback.onComplete = { main.post { playingSide = null; updateCompareLabel() } }
        playback.onError = { message -> main.post { statusLabel.text = message } }
        val track = project?.track(trackId)
        if (track == null) {
            // The project stays reachable: explain the problem instead of closing the screen.
            showUnavailable("This track is no longer in the project. Go back to the studio and pick another one.")
            return
        }
        recoverInterruptedWork()
        renderVersions()
        renderCandidate()
        renderDestinationChooser()
        renderExportHistory()
        loadAnalysis()
    }

    /** Reports a render that a previous session never finished, and clears orphaned audio. */
    private fun recoverInterruptedWork() {
        val report = runCatching { store.recoverInterruptedWork(projectId) }.getOrNull()
        val journal = OperationJournal(File(filesDir, "mie-studio/operation.json"))
        val record = journal.current()
        val interrupted = record != null && record.projectId == projectId && record.kind == OperationKind.RENDER
        if (interrupted) journal.takeInterrupted()
        when {
            interrupted -> {
                statusLabel.text = "A previous render was interrupted · no version was saved"
                AlertDialog.Builder(this)
                    .setTitle("A render was interrupted")
                    .setMessage(
                        "MIE Studio closed while a render was running. Nothing was saved as a version, " +
                            "so the original and your earlier versions are unchanged. Render again when ready."
                    )
                    .setPositiveButton("OK", null)
                    .show()
            }
            report != null && report.removedOrphans > 0 ->
                statusLabel.text = "Removed ${report.removedOrphans} unfinished file(s) from an interrupted render"
        }
        if (report != null && report.missingCandidates > 0) {
            statusLabel.text = "${report.missingCandidates} earlier candidate file(s) are missing · those versions cannot be auditioned"
        }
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

        analysisPanel = OperationPanel(ui) {
            analysisCancellation?.cancel()
            statusLabel.text = "Cancelling analysis…"
        }
        page.addView(analysisPanel.card)
        page.addView(ui.space(10))

        analysisCard = ui.card()
        page.addView(analysisCard)
        page.addView(ui.space(12))

        suggestionCard = ui.card()
        page.addView(suggestionCard)
        page.addView(ui.space(12))

        controlsCard = ui.card()
        page.addView(controlsCard)
        page.addView(ui.space(12))

        renderPanel = OperationPanel(ui) {
            renderCancellation?.cancel()
            statusLabel.text = "Cancelling render…"
        }
        page.addView(renderPanel.card)
        page.addView(ui.space(10))

        candidateCard = ui.card()
        page.addView(candidateCard)
        page.addView(ui.space(12))

        versionsCard = ui.card()
        page.addView(versionsCard)
        page.addView(ui.space(12))

        destinationCard = ui.card()
        page.addView(destinationCard)
        page.addView(ui.space(10))

        exportResultCard = ui.card()
        page.addView(exportResultCard)
        page.addView(ui.space(10))

        exportHistoryCard = ui.card()
        page.addView(exportHistoryCard)
        page.addView(ui.space(12))

        compareLabel = ui.label("", 12, Palette.ACCENT)
        page.addView(compareLabel)
        page.addView(ui.space(6))
        statusLabel = ui.label("Ready", 12, Palette.ACCENT)
        page.addView(statusLabel)
        page.addView(ui.space(8))
        page.addView(ui.label("Analysis is measured locally. Loudness and true peak are labelled estimates; nothing is uploaded.", 11, Palette.FAINT))
    }

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode != REQUEST_EXPORT_DOCUMENT) return
        val pending = pendingExport
        val versionId = pendingVersionId
        val uri = data?.data
        if (resultCode != RESULT_OK || uri == null || pending == null || versionId == null) {
            statusLabel.text = "Export cancelled · nothing was written"
            renderPanel.hide()
            pendingExport = null
            pendingVersionId = null
            return
        }
        val version = project?.version(versionId)
        if (version == null) {
            statusLabel.text = "The version disappeared before it could be exported"
            pendingExport = null
            pendingVersionId = null
            return
        }
        renderBusy = false
        runExport(version, ExportDestination.CHOOSE, uri)
    }

    private fun showUnavailable(message: String) {
        analysisCard.removeAllViews()
        analysisCard.addView(ui.sectionTitle("Unavailable"))
        analysisCard.addView(ui.body(message))
        analysisCard.addView(ui.space(8))
        analysisCard.addView(ui.secondaryButton("Back to studio") { finish() })
        statusLabel.text = message
        analysisState = AnalysisStage.FAILED
    }

    // ---------------------------------------------------------------------------------
    // Analysis: QUEUED → ANALYZING → COMPLETE / FAILED, cached while the source is unchanged
    // ---------------------------------------------------------------------------------

    private fun loadAnalysis() {
        val loaded = project ?: return
        val track = loaded.track(trackId) ?: return
        val cached = runCatching { store.cachedAnalysis(projectId, track.assetId) }.getOrNull()
        if (cached != null) {
            // The source bytes and the analyser version are unchanged, so the previous
            // measurement still describes this take; re-measuring it would be wasted work.
            applyAnalysis(cached, reused = true)
            return
        }
        analysisState = AnalysisStage.QUEUED
        analysisPanel.show("Analysis")
        analysisPanel.update(OperationProgress.analysis(AnalysisStage.QUEUED, "Waiting to measure the take"))
        renderAnalysis()
        val cancellation = Cancellation()
        analysisCancellation = cancellation
        val started = System.currentTimeMillis()
        worker.execute {
            try {
                val file = store.workFile(projectId, track.assetId)
                val info = WavCodec.readInfo(file)
                val budget = AudioBudget.budgetFor(Runtime.getRuntime().maxMemory())
                val required = AudioBudget.analyzePeakBytes(info.frames, info.channels)
                if (!AudioBudget.fits(required, budget)) {
                    throw IllegalStateException(
                        AudioBudget.refusal(info.durationMs(), info.channels, info.sampleRate, required, budget)
                    )
                }
                main.post {
                    if (analysisCancellation === cancellation) {
                        analysisState = AnalysisStage.ANALYZING
                        analysisPanel.update(
                            OperationProgress.analysis(
                                AnalysisStage.ANALYZING,
                                "Measuring ${info.sampleRate / 1000.0} kHz · ${info.channels} ch",
                                null,
                                System.currentTimeMillis() - started
                            )
                        )
                    }
                }
                val buffer = WavCodec.read(file)
                val analysis = com.arkadia.mie.core.Analyzer.analyze(buffer, cancellation)
                runCatching { store.storeAnalysis(projectId, track.assetId, analysis) }
                main.post {
                    if (analysisCancellation === cancellation) {
                        analysisCancellation = null
                        analysisPanel.hide()
                        applyAnalysis(analysis, reused = false)
                    }
                }
            } catch (e: Throwable) {
                val message = when (e) {
                    is OperationCancelled -> "Analysis cancelled · nothing was changed"
                    is OutOfMemoryError -> "Not enough memory to measure this take on this device"
                    else -> "Analysis failed · ${e.message ?: e::class.java.simpleName}"
                }
                main.post {
                    if (analysisCancellation === cancellation) {
                        analysisCancellation = null
                        analysisState = AnalysisStage.FAILED
                        analysisPanel.finish(message, false)
                        statusLabel.text = message
                        renderAnalysis()
                    }
                }
            }
        }
    }

    private fun applyAnalysis(analysis: Analysis, reused: Boolean) {
        sourceAnalysis = analysis
        analysisState = AnalysisStage.COMPLETE
        val advice = Advisor.plan(analysis)
        plan = advice
        settings = advice.suggestedProfile.settings
        statusLabel.text = if (reused) {
            "Source analysis reused · ${Format.duration(analysis.durationMs)} (source unchanged)"
        } else {
            "Source analysed · ${Format.duration(analysis.durationMs)}"
        }
        renderAnalysis()
        renderSuggestions()
        renderControls()
        renderCandidate()
    }

    private fun renderAnalysis() {
        analysisCard.removeAllViews()
        analysisCard.addView(ui.sectionTitle("Analysis of the original"))
        val analysis = sourceAnalysis
        if (analysis == null) {
            analysisCard.addView(ui.body(
                when (analysisState) {
                    AnalysisStage.QUEUED -> "Queued — the take has not been measured yet."
                    AnalysisStage.ANALYZING -> "Measuring…"
                    AnalysisStage.FAILED -> "Analysis did not complete. Use “Retry analysis” above."
                    AnalysisStage.COMPLETE -> "Analysis unavailable."
                }
            ))
            if (analysisState == AnalysisStage.FAILED) {
                analysisCard.addView(ui.secondaryButton("Retry analysis") { loadAnalysis() })
            }
            return
        }
        analysisCard.addView(ui.label("${analysisState.name.lowercase().replaceFirstChar { it.uppercase() }} · ${Format.duration(analysis.durationMs)}", 11, Palette.OK))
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
            "Integrated loudness ${Format.decimals(analysis.integratedLoudnessLufs, 1)} LUFS (BS.1770 K-weighted estimate)",
            12,
            Palette.WARNING
        ))
        analysisCard.addView(ui.label(
            "True peak ${Db.format(analysis.truePeakDb)} (4× oversampled estimate, not a certified meter)",
            12,
            Palette.WARNING
        ))
        analysisCard.addView(ui.label(
            "Loudness range ${Format.decimals(analysis.loudnessRangeLu, 1)} LU · momentary max " +
                "${Format.decimals(analysis.momentaryLufs, 1)} LUFS · dynamic range " +
                "${Format.decimals(analysis.dynamicRangeDb, 1)} dB",
            12,
            Palette.WARNING
        ))
        analysisCard.addView(ui.label(
            "Tempo ≈ ${Format.decimals(analysis.tempoBpm, 1)} BPM " +
                "(${Format.decimals(analysis.tempoConfidence * 100.0, 0)} % confidence) · key ≈ ${analysis.musicalKey} " +
                "(${Format.decimals(analysis.keyConfidence * 100.0, 0)} %)",
            12,
            Palette.WARNING
        ))
        analysisCard.addView(ui.space(6))
        analysisCard.addView(ui.label("BALANCE AND PHASE", 10, Palette.MUTED, true))
        analysisCard.addView(ui.label(
            "sub/low ${Format.percent(analysis.subBandPercent)} · low-mid ${Format.percent(analysis.lowMidBandPercent)} · " +
                "high-mid ${Format.percent(analysis.highMidBandPercent)}",
            12,
            Palette.TEXT
        ))
        analysisCard.addView(ui.label(
            "Silence ${Format.percent(analysis.silencePercent)} (longest ${Format.decimals(analysis.longestSilenceMs / 1000.0, 1)} s) · " +
                "onsets ${analysis.onsetCount}" +
                (analysis.phaseMeanCorrelation?.let { " · phase ${Format.decimals(it, 2)}" } ?: ""),
            12,
            Palette.TEXT
        ))
        for (warning in analysis.phaseWarnings) {
            analysisCard.addView(ui.label("! $warning", 11, Palette.PROBLEM))
        }
        analysisCard.addView(ui.space(6))
        analysisCard.addView(ui.label("WHAT THIS MEANS", 10, Palette.MUTED, true))
        for (line in AnalysisDeep.narrative(analysis)) {
            analysisCard.addView(ui.label("· $line", 11, Palette.TEXT))
        }
        if (analysis.silent) {
            analysisCard.addView(ui.label("This take is silent — processing cannot make it audible.", 11, Palette.PROBLEM))
        }
    }

    private fun renderSuggestions() {
        suggestionCard.removeAllViews()
        suggestionCard.addView(ui.sectionTitle("Finishing advice"))
        val advice = plan
        if (advice == null) {
            suggestionCard.addView(ui.body("Advice appears once the take has been measured."))
            return
        }
        suggestionCard.addView(ui.body(
            "${advice.findings.size} finding(s), ${advice.suggestions.size} suggested adjustment(s) · " +
                "starting profile ${advice.suggestedProfile.name}"
        ))
        if (advice.findings.isEmpty()) {
            suggestionCard.addView(ui.label("No problems found in the measurements.", 12, Palette.OK))
        }
        advice.findings.forEach { finding ->
            val color = when (finding.severity) {
                Finding.Severity.PROBLEM -> Palette.PROBLEM
                Finding.Severity.ATTENTION -> Palette.WARNING
                Finding.Severity.INFO -> Palette.MUTED
            }
            suggestionCard.addView(ui.space(4))
            suggestionCard.addView(ui.label(finding.headline, 12, color, true))
            suggestionCard.addView(ui.label(finding.evidence, 11, Palette.MUTED))
        }
        if (advice.suggestions.isNotEmpty()) {
            suggestionCard.addView(ui.space(8))
            suggestionCard.addView(ui.label("Suggested adjustments", 12, Palette.TEXT, true))
            advice.suggestions.forEach { suggestion ->
                suggestionCard.addView(ui.space(4))
                suggestionCard.addView(ui.label("• ${suggestion.title}", 12, Palette.ACCENT))
                suggestionCard.addView(ui.label(suggestion.rationale, 11, Palette.MUTED))
                suggestionCard.addView(ui.secondaryButton("Apply · ${suggestion.title}") {
                    settings = merge(settings, suggestion.settings)
                    statusLabel.text = "Applied: ${suggestion.title}"
                    renderControls()
                }, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, ui.dp(40)))
            }
        }
    }

    private fun merge(base: ProcessingSettings, update: ProcessingSettings): ProcessingSettings {
        val default = ProcessingSettings()
        return base.copy(
            inputGainDb = if (update.inputGainDb != default.inputGainDb) update.inputGainDb else base.inputGainDb,
            highPassHz = if (update.highPassHz != default.highPassHz) update.highPassHz else base.highPassHz,
            lowShelf = update.lowShelf ?: base.lowShelf,
            presence = update.presence ?: base.presence,
            highShelf = update.highShelf ?: base.highShelf,
            fadeInMs = if (update.fadeInMs != default.fadeInMs) update.fadeInMs else base.fadeInMs,
            fadeOutMs = if (update.fadeOutMs != default.fadeOutMs) update.fadeOutMs else base.fadeOutMs,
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
        val renderRow = ui.row()
        renderRow.addView(
            ui.primaryButton(if (renderBusy) "Rendering…" else "Render candidate") { renderCandidateNow() },
            LinearLayout.LayoutParams(0, ui.dp(48), 1f)
        )
        if (renderBusy) {
            renderRow.addView(ui.secondaryButton("Cancel") {
                renderCancellation?.cancel()
                statusLabel.text = "Cancelling render…"
            }, LinearLayout.LayoutParams(0, ui.dp(48), 0.6f).apply { leftMargin = ui.dp(8) })
        }
        controlsCard.addView(renderRow)
        if (sourceAnalysis == null) {
            controlsCard.addView(ui.space(4))
            controlsCard.addView(ui.label("Render is available once the take has been measured.", 11, Palette.FAINT))
        }
    }

    private fun applyProfile(profile: Profile) {
        settings = profile.settings
        statusLabel.text = "${profile.name} starting point · ${profile.summary}"
        renderControls()
    }

    // ---------------------------------------------------------------------------------
    // Render: QUEUED → PREPARING → PROCESSING → VERIFYING → SAVING → COMPLETE / FAILED
    // ---------------------------------------------------------------------------------

    private fun renderCandidateNow() {
        if (renderBusy) {
            statusLabel.text = "A render is already running · cancel it first"
            return
        }
        if (sourceAnalysis == null) {
            statusLabel.text = "Render needs the analysis first · measure the take"
            return
        }
        renderBusy = true
        renderControls()
        val snapshot = settings
        val profileId = plan?.suggestedProfile?.id
        val cancellation = Cancellation()
        renderCancellation = cancellation
        val budget = AudioBudget.budgetFor(Runtime.getRuntime().maxMemory())
        val journal = OperationJournal(File(filesDir, "mie-studio/operation.json"))
        runCatching { journal.begin(OperationKind.RENDER, projectId, trackId, "Render candidate") }
        renderPanel.show("Render candidate")

        worker.execute {
            try {
                val version = store.createCandidate(
                    projectId = projectId,
                    trackId = trackId,
                    settings = snapshot,
                    profileId = profileId,
                    budgetBytes = budget,
                    cancellation = cancellation,
                    onProgress = { progress ->
                        main.post { if (renderCancellation === cancellation) renderPanel.update(progress) }
                    }
                )
                journal.clear()
                main.post {
                    if (renderCancellation === cancellation) {
                        renderCancellation = null
                        renderBusy = false
                        candidate = version
                        project = store.loadProject(projectId)
                        renderPanel.finish(
                            "Candidate ${version.id} rendered · ${Format.duration(version.candidateAnalysis.durationMs)} · audition it before approving",
                            true
                        )
                        statusLabel.text = "Candidate rendered · audition it before approving"
                        renderControls()
                        renderCandidate()
                        renderVersions()
                    }
                }
            } catch (e: Throwable) {
                journal.clear()
                val message = when (e) {
                    is OperationCancelled -> "Render cancelled · no version was created"
                    is OutOfMemoryError ->
                        "Not enough memory to render this take · nothing was saved. " +
                            "Trim the take or split it into shorter parts."
                    else -> "Render failed · ${e.message ?: e::class.java.simpleName}"
                }
                main.post {
                    if (renderCancellation === cancellation) {
                        renderCancellation = null
                        renderBusy = false
                        renderPanel.finish(message, false)
                        statusLabel.text = message
                        // The project is reloaded so the screen reflects what is actually on disk.
                        project = runCatching { store.loadProject(projectId) }.getOrNull() ?: project
                        renderControls()
                        renderCandidate()
                        renderVersions()
                    }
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
                "${version.limiterClampedSamples} samples were held at full scale — lower the input gain.",
                11,
                Palette.WARNING
            ))
        }
    }

    /** Auditions a take straight from disk, so no audio buffer is held while the screen is open. */
    private fun playSide(side: String) {
        val file: File
        val label: String
        try {
            if (side == "original") {
                val loaded = project ?: return
                val track = loaded.track(trackId) ?: return
                file = store.workFile(projectId, track.assetId)
                label = "Original"
            } else {
                val version = candidate ?: run {
                    statusLabel.text = "Render a candidate first"
                    return
                }
                file = store.candidateFile(projectId, version.id)
                label = "Candidate"
            }
            if (!file.isFile) {
                statusLabel.text = "The ${side} audio file is missing · render again"
                return
            }
            playback.stop()
            playback.loadFile(file, label)
            playback.play()
            playingSide = side
            statusLabel.text = "Playing $side · ${Format.duration(playback.totalMs().toDouble())}"
            updateCompareLabel()
        } catch (e: Throwable) {
            statusLabel.text = "Could not play the ${side} audio · ${e.message ?: e::class.java.simpleName}"
        }
    }

    private fun updateCompareLabel() {
        val side = playingSide
        if (side == null) {
            compareLabel.text = ""
        } else {
            compareLabel.text = if (playback.isPlaying) "A/B: playing $side" else "A/B: $side finished"
        }
        renderCandidate()
    }

    private fun approve(version: Version) {
        try {
            project = store.acceptVersion(projectId, version.id)
            candidate = project?.version(version.id)
            statusLabel.text = "Approved · saved as a version. Export when you are ready."
            renderCandidate()
            renderVersions()
        } catch (e: Throwable) {
            statusLabel.text = "Could not approve: ${e.message ?: e::class.java.simpleName}"
        }
    }

    private fun reject(version: Version) {
        try {
            project = store.rejectVersion(projectId, version.id)
            candidate = project?.version(version.id)
            statusLabel.text = "Rejected · the original and earlier versions are untouched"
            renderCandidate()
            renderVersions()
        } catch (e: Throwable) {
            statusLabel.text = "Could not reject: ${e.message ?: e::class.java.simpleName}"
        }
    }

    /**
     * Export, in three steps the artist can follow:
     * 1. stage the master from the accepted version and verify it on disk;
     * 2. publish it to the chosen destination (MediaStore, or a document they picked), verifying
     *    the bytes that actually landed there;
     * 3. record the result — a published record with its URI, or a failed record with its reason.
     *
     * A failure never leaves a half-written file visible and never overwrites a previous master.
     */
    private fun export(version: Version) {
        if (renderBusy) {
            statusLabel.text = "A render is running · export when it finishes"
            return
        }
        if (exportDestination == ExportDestination.CHOOSE) {
            prepareForDocumentPicker(version)
            return
        }
        runExport(version, exportDestination, null)
    }

    private fun prepareForDocumentPicker(version: Version) {
        renderBusy = true
        renderPanel.show("Export ${version.id}", cancellable = false)
        renderPanel.update(
            OperationProgress(OperationKind.RENDER, RenderStage.VERIFYING.name, "Preparing the master", null)
        )
        worker.execute {
            try {
                val (_, pending) = store.prepareExport(projectId, version.id, desiredName = exportFileName())
                main.post {
                    renderBusy = false
                    pendingExport = pending
                    pendingVersionId = version.id
                    val intent = Intent(Intent.ACTION_CREATE_DOCUMENT).apply {
                        addCategory(Intent.CATEGORY_OPENABLE)
                        type = "audio/wav"
                        putExtra(Intent.EXTRA_TITLE, pending.fileName)
                    }
                    startActivityForResult(intent, REQUEST_EXPORT_DOCUMENT)
                }
            } catch (e: Throwable) {
                val message = "Export failed · ${e.message ?: e::class.java.simpleName}"
                main.post {
                    renderBusy = false
                    renderPanel.finish(message, false)
                    statusLabel.text = message
                    recordFailedExport(version.id, message)
                }
            }
        }
    }

    private fun runExport(version: Version, destination: ExportDestination, documentUri: Uri?) {
        renderBusy = true
        renderPanel.show("Export ${version.id}", cancellable = false)
        renderPanel.update(
            OperationProgress(OperationKind.RENDER, RenderStage.VERIFYING.name, "Writing and verifying the master", null)
        )
        worker.execute {
            try {
                val taken = project?.let { ExportHistory.namesIn(it.exportHistory, destination) } ?: emptyList()
                val (_, pending) = store.prepareExport(
                    projectId = projectId,
                    versionId = version.id,
                    desiredName = exportFileName(),
                    taken = taken
                )
                main.post {
                    renderPanel.update(
                        OperationProgress(
                            OperationKind.RENDER,
                            RenderStage.VERIFYING.name,
                            "Publishing to ${destination.label}",
                            null
                        )
                    )
                }
                val published = when {
                    documentUri != null -> PublicExport.publishToDocument(this, pending.file, documentUri)
                    else -> PublicExport.publishToMediaStore(this, pending.file, pending.fileName, destination)
                }
                val updated = store.recordExport(
                    projectId = projectId,
                    versionId = version.id,
                    pending = pending,
                    destination = destination,
                    uri = published.uri.toString(),
                    displayPath = published.displayPath,
                    state = ExportState.PUBLISHED
                )
                main.post {
                    renderBusy = false
                    pendingExport = null
                    pendingVersionId = null
                    project = updated
                    candidate = updated.version(version.id)
                    lastPublished = published
                    renderPanel.finish(
                        "Exported to ${published.displayPath} · ${pending.file.length() / 1024} KB · verified",
                        true
                    )
                    statusLabel.text = "Exported to ${published.displayPath} · sha256 ${pending.sha256.take(12)}…"
                    renderControls()
                    renderCandidate()
                    renderVersions()
                    renderExportResult()
                }
            } catch (e: Throwable) {
                val message = "Export failed · ${e.message ?: e::class.java.simpleName}"
                main.post {
                    renderBusy = false
                    renderPanel.finish(message, false)
                    statusLabel.text = message
                    recordFailedExport(version.id, message)
                }
            }
        }
    }

    /**
     * A failed attempt is recorded, not swallowed: the history then shows that an export was
     * attempted and why it did not finish, which is the difference between "no export" and "a
     * broken one that looks fine".
     */
    private fun recordFailedExport(versionId: String, message: String) {
        worker.execute {
            runCatching {
                val (_, pending) = store.prepareExport(projectId, versionId)
                store.recordExport(
                    projectId = projectId,
                    versionId = versionId,
                    pending = pending,
                    destination = exportDestination,
                    uri = null,
                    displayPath = exportDestination.label,
                    state = ExportState.FAILED,
                    detail = message
                )
            }.onSuccess { updated ->
                main.post {
                    project = updated
                    renderVersions()
                }
            }
        }
    }

    private fun exportFileName(): String {
        val loaded = project
        val version = candidate ?: loaded?.versions?.lastOrNull()
        val stem = ExportNaming.stemFor(loaded?.name ?: "MIE Studio", version?.id ?: "master")
        return ExportNaming.sanitise(stem)
    }

    private fun renderExportResult() {
        exportResultCard.removeAllViews()
        val published = lastPublished ?: return
        exportResultCard.addView(ui.sectionTitle("Last export"))
        exportResultCard.addView(ui.label(published.displayPath, 12, Palette.OK, true))
        exportResultCard.addView(ui.label(
            "${published.verification.frames} frames · ${published.verification.sampleRate} Hz · " +
                "${published.verification.channels} ch · verified after writing",
            10,
            Palette.MUTED
        ))
        val row = ui.row()
        row.addView(ui.primaryButton("Open") {
            runCatching { startActivity(PublicExport.openIntent(published.uri)) }
                .onFailure { statusLabel.text = "No app can open this file · ${it.message}" }
        }, LinearLayout.LayoutParams(0, ui.dp(44), 1f))
        row.addView(ui.secondaryButton("Share") {
            runCatching { startActivity(Intent.createChooser(PublicExport.shareIntent(published.uri, "MIE Studio master"), "Share master")) }
                .onFailure { statusLabel.text = "Sharing failed · ${it.message}" }
        }, LinearLayout.LayoutParams(0, ui.dp(44), 1f).apply { leftMargin = ui.dp(6) })
        exportResultCard.addView(row)
    }

    private fun renderExportHistory() {
        exportHistoryCard.removeAllViews()
        exportHistoryCard.addView(ui.sectionTitle("Export history"))
        val history = project?.exportHistory.orEmpty().sortedByDescending { it.exportedAt }
        if (history.isEmpty()) {
            exportHistoryCard.addView(ui.body("No exports yet. Approve a version, then export it."))
            return
        }
        history.take(12).forEach { record ->
            val colour = if (record.isPublished) Palette.OK else Palette.PROBLEM
            exportHistoryCard.addView(ui.label(
                "${if (record.isPublished) "✓" else "✕"} ${record.fileName} · ${record.destinationLabel}",
                11,
                colour,
                true
            ))
            exportHistoryCard.addView(ui.label(
                "${record.bytes / 1024} KB · ${record.format} · sha256 ${record.sha256.take(12)}…" +
                    (record.detail?.let { " · $it" } ?: ""),
                10,
                Palette.MUTED
            ))
            if (record.isPublished && record.uri != null) {
                exportHistoryCard.addView(ui.secondaryButton("Open ${record.fileName}") {
                    runCatching { startActivity(PublicExport.openIntent(Uri.parse(record.uri))) }
                        .onFailure { statusLabel.text = "No app can open this file · ${it.message}" }
                }, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, ui.dp(38)))
            }
        }
    }

    private fun renderDestinationChooser() {
        destinationCard.removeAllViews()
        destinationCard.addView(ui.sectionTitle("Export destination"))
        for (destination in ExportDestination.entries) {
            destinationCard.addView(
                ui.toggleButton(
                    if (exportDestination == destination) "${destination.label} ✓" else destination.label,
                    exportDestination == destination
                ) {
                    exportDestination = destination
                    renderDestinationChooser()
                },
                LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, ui.dp(40))
            )
        }
        destinationCard.addView(ui.body(
            "Exports are written as 16-bit PCM WAV and verified by reading them back. " +
                "The app needs no storage permission for Music or Downloads."
        ))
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
                    "${if (record.isPublished) "exported" else "export failed"} · ${record.fileName} · " +
                        "${record.destinationLabel} · ${record.bytes / 1024} KB · sha256 ${record.sha256.take(12)}…",
                    10,
                    if (record.isPublished) Palette.ACCENT else Palette.PROBLEM
                ))
            }
            if (version.state != VersionState.REJECTED) {
                versionsCard.addView(ui.secondaryButton("Audition this version") {
                    candidate = version
                    renderCandidate()
                    playSide("candidate")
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
        // A render in flight is cancelled rather than silently abandoned: the journal record is
        // cleared by the worker's own error path, and no version is recorded for a partial render.
        renderCancellation?.cancel()
        analysisCancellation?.cancel()
        // Stops both panels' elapsed tickers; a live Handler callback would keep the destroyed
        // activity reachable.
        if (::renderPanel.isInitialized) renderPanel.hide()
        if (::analysisPanel.isInitialized) analysisPanel.hide()
        playback.release()
        worker.shutdownNow()
    }
}
