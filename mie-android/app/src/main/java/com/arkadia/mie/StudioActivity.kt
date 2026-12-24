package com.arkadia.mie

import android.Manifest
import android.app.Activity
import android.app.AlertDialog
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.provider.OpenableColumns
import android.widget.Button
import android.widget.LinearLayout
import android.widget.Toast
import com.arkadia.mie.core.AudioBudget
import com.arkadia.mie.core.EditHistory
import com.arkadia.mie.core.Editing
import com.arkadia.mie.core.MixReport
import com.arkadia.mie.core.AudioFormatException
import com.arkadia.mie.core.Cancellation
import com.arkadia.mie.core.Db
import com.arkadia.mie.core.Format
import com.arkadia.mie.core.ImportStage
import com.arkadia.mie.core.Mixdown
import com.arkadia.mie.core.OperationCancelled
import com.arkadia.mie.core.OperationKind
import com.arkadia.mie.core.OperationProgress
import com.arkadia.mie.core.OperationGate
import com.arkadia.mie.core.OperationJournal
import com.arkadia.mie.core.Project
import com.arkadia.mie.core.ProjectStore
import com.arkadia.mie.core.Timing
import com.arkadia.mie.core.Track
import com.arkadia.mie.core.TrackRenderSpec
import com.arkadia.mie.core.WavCodec
import com.arkadia.mie.core.Waveform
import com.arkadia.mie.ui.OperationPanel
import com.arkadia.mie.ui.Palette
import com.arkadia.mie.ui.UiKit
import com.arkadia.mie.ui.WaveformView
import java.io.File
import java.util.concurrent.Executors

/** The workstation: timeline, transport, track editing, import and recording. */
class StudioActivity : Activity() {

    companion object {
        const val EXTRA_PROJECT_ID = "projectId"
        private const val REQUEST_IMPORT = 701
        private const val REQUEST_MIC = 702
        private const val PREVIEW_BUCKETS = 320
    }

    private val ui by lazy { UiKit(this) }
    private val worker = Executors.newSingleThreadExecutor()
    private val main = Handler(Looper.getMainLooper())
    private lateinit var store: ProjectStore
    private lateinit var projectId: String
    private var project: Project? = null

    private lateinit var waveform: WaveformView
    private lateinit var trackList: LinearLayout
    private lateinit var editor: LinearLayout
    private lateinit var transportLabel: android.widget.TextView
    private lateinit var statusLabel: android.widget.TextView
    private lateinit var recordButton: Button
    private lateinit var playButton: Button
    private lateinit var importButton: Button
    private lateinit var importPanel: OperationPanel

    private val playback = PlaybackEngine()
    private val recorder = Recorder()
    private var selectedTrackId: String? = null
    private var mix: com.arkadia.mie.core.AudioBuffer? = null
    private var prepared = false
    private var pendingTrack: Track? = null
    private var selectedClipId: String? = null
    private var mixReport: MixReport? = null

    /** Undo/redo over immutable project snapshots (metadata only, never audio). */
    private val history = EditHistory()
    private var loopEnabled = false
    private var loopStartMs = 0.0
    private var loopEndMs = 0.0
    private var metronomeEnabled = false
    private var countInBars = 1
    private var viewDurationMs = 60_000.0
    private val metronome = MetronomePlayer()
    private lateinit var loopButton: Button
    private lateinit var metronomeButton: Button
    private lateinit var undoButton: Button
    private lateinit var redoButton: Button
    private lateinit var clipLabel: android.widget.TextView

    /** Non-null while an import is in flight. */
    private var importCancellation: Cancellation? = null

    /** Single-flight guard: a second picker result must not start a second import. */
    private val importGate = OperationGate("import")

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        store = ProjectStore(File(filesDir, "mie-studio/projects"))
        projectId = intent.getStringExtra(EXTRA_PROJECT_ID) ?: run {
            Toast.makeText(this, "Missing project", Toast.LENGTH_SHORT).show()
            finish()
            return
        }
        project = store.loadProject(projectId)
        if (project == null) {
            Toast.makeText(this, "Project could not be loaded", Toast.LENGTH_SHORT).show()
            finish()
            return
        }
        // A candidate file that no version claims is left over from an interrupted render.
        val recovery = runCatching { store.recoverInterruptedWork(projectId) }.getOrNull()
        buildUi()
        playback.onProgress = { position, total -> main.post { updateTransport(position, total) } }
        playback.onComplete = { main.post { updateTransport(0, playback.totalMs()); statusLabel.text = "Playback complete · source unchanged" } }
        playback.onError = { message -> main.post { statusLabel.text = message } }
        reloadProject()
        if (recovery != null && recovery.removedOrphans > 0) {
            statusLabel.text = "Recovered ${recovery.removedOrphans} unfinished file(s) from an interrupted operation"
        }
        reportInterruptedOperation()
    }

    /**
     * If a previous session was killed mid-render, say so. The version was never recorded, so
     * nothing is presented as a successful render — the artist is told to render again.
     */
    private fun reportInterruptedOperation() {
        val journal = OperationJournal(File(filesDir, "mie-studio/operation.json"))
        val record = journal.current() ?: return
        if (record.projectId != projectId) return
        if (record.kind != OperationKind.RENDER) return
        journal.takeInterrupted()
        AlertDialog.Builder(this)
            .setTitle("A render was interrupted")
            .setMessage(
                "MIE Studio closed while a render was running. No version was saved, so the " +
                    "original and your existing versions are unchanged. Render again from the finishing desk."
            )
            .setPositiveButton("OK", null)
            .show()
    }

    private fun buildUi() {
        val (scroll, page) = ui.scrollPage()
        setContentView(scroll)

        val header = ui.row()
        val back = ui.secondaryButton("‹ Projects") { finish() }
        header.addView(back)
        header.addView(ui.space(0), LinearLayout.LayoutParams(0, 1, 0.02f))
        val finishButton = ui.primaryButton("Finishing desk ›") { openFinishing() }
        header.addView(finishButton, LinearLayout.LayoutParams(0, ui.dp(44), 1f))
        page.addView(header)

        val secondHeader = ui.row()
        undoButton = ui.secondaryButton("Undo") { undo() }
        redoButton = ui.secondaryButton("Redo") { redo() }
        secondHeader.addView(undoButton, LinearLayout.LayoutParams(0, ui.dp(40), 1f))
        secondHeader.addView(redoButton, LinearLayout.LayoutParams(0, ui.dp(40), 1f).apply { leftMargin = ui.dp(6) })
        secondHeader.addView(
            ui.secondaryButton("Mixer") { openMixer() },
            LinearLayout.LayoutParams(0, ui.dp(40), 1f).apply { leftMargin = ui.dp(6) }
        )
        page.addView(secondHeader)
        page.addView(ui.space(12))

        page.addView(ui.label(project?.name ?: "Project", 22, Palette.TEXT, true))
        page.addView(ui.label("Timeline · tap a lane to select, tap the ruler to seek", 11, Palette.MUTED))
        page.addView(ui.space(10))

        waveform = WaveformView(this)
        waveform.onSeek = { positionMs -> seekTo(positionMs) }
        waveform.onSelectLane = { index, clipId -> selectLane(index, clipId) }
        page.addView(waveform, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, ui.dp(210)))
        clipLabel = ui.label("No clip selected", 11, Palette.MUTED)
        page.addView(clipLabel)
        val zoomRow = ui.row()
        zoomRow.addView(ui.secondaryButton("− Zoom") { zoom(2.0) }, LinearLayout.LayoutParams(0, ui.dp(38), 1f))
        zoomRow.addView(ui.secondaryButton("Fit") { fitTimeline() }, LinearLayout.LayoutParams(0, ui.dp(38), 1f).apply { leftMargin = ui.dp(6) })
        zoomRow.addView(ui.secondaryButton("＋ Zoom") { zoom(0.5) }, LinearLayout.LayoutParams(0, ui.dp(38), 1f).apply { leftMargin = ui.dp(6) })
        page.addView(zoomRow)
        page.addView(ui.space(8))

        val transport = ui.card()
        val transportRow = ui.row()
        playButton = ui.primaryButton("▶ Play") { togglePlay() }
        transportRow.addView(playButton, LinearLayout.LayoutParams(0, ui.dp(46), 1f))
        val stop = ui.secondaryButton("■ Stop") { stopPlayback() }
        transportRow.addView(stop, LinearLayout.LayoutParams(0, ui.dp(46), 0.8f).apply { leftMargin = ui.dp(8) })
        transport.addView(transportRow)
        val transportRow2 = ui.row()
        loopButton = ui.toggleButton("Loop", false) { toggleLoop() }
        transportRow2.addView(loopButton, LinearLayout.LayoutParams(0, ui.dp(40), 1f))
        metronomeButton = ui.toggleButton("Click", false) { toggleMetronome() }
        transportRow2.addView(metronomeButton, LinearLayout.LayoutParams(0, ui.dp(40), 1f).apply { leftMargin = ui.dp(6) })
        transportRow2.addView(
            ui.secondaryButton("Start") { seekTo(0.0) },
            LinearLayout.LayoutParams(0, ui.dp(40), 1f).apply { leftMargin = ui.dp(6) }
        )
        transport.addView(transportRow2)
        transportLabel = ui.label("0:00.0 / 0:00.0", 12, Palette.MUTED)
        transport.addView(transportLabel)
        page.addView(transport)
        page.addView(ui.space(12))

        val capture = ui.card()
        capture.addView(ui.sectionTitle("Add audio"))
        capture.addView(ui.space(6))
        val captureRow = ui.row()
        importButton = ui.primaryButton("＋ Import audio") { pickAudio() }
        captureRow.addView(importButton, LinearLayout.LayoutParams(0, ui.dp(46), 1f))
        recordButton = ui.secondaryButton("● Record") { toggleRecording() }
        captureRow.addView(recordButton, LinearLayout.LayoutParams(0, ui.dp(46), 1f).apply { leftMargin = ui.dp(8) })
        capture.addView(captureRow)
        val countInRow = ui.row()
        val countInButton = ui.secondaryButton("Count-in: ${countInBars} bar(s)") {}
        countInButton.setOnClickListener {
            countInBars = (countInBars + 1) % 3
            countInButton.text = "Count-in: $countInBars bar(s)"
            statusLabel.text = if (countInBars == 0) {
                "No count-in · recording starts immediately"
            } else {
                "Count-in $countInBars bar(s) before recording"
            }
        }
        countInRow.addView(countInButton, LinearLayout.LayoutParams(0, ui.dp(38), 1f))
        countInRow.addView(
            ui.secondaryButton("Metronome ${if (metronomeEnabled) "on" else "off"}") { toggleMetronome() },
            LinearLayout.LayoutParams(0, ui.dp(38), 1f).apply { leftMargin = ui.dp(6) }
        )
        capture.addView(countInRow)
        capture.addView(ui.space(4))
        capture.addView(ui.body("Imports are copied byte-for-byte into this project. Nothing is uploaded."))
        page.addView(capture)
        page.addView(ui.space(10))

        importPanel = OperationPanel(ui) { importCancellation?.cancel() }
        page.addView(importPanel.card)
        page.addView(ui.space(12))

        val sections = ui.card()
        sections.addView(ui.sectionTitle("Song sections"))
        val markerRow = ui.row()
        markerRow.addView(
            ui.secondaryButton("+ Mark at playhead") { addMarkerAtPlayhead() },
            LinearLayout.LayoutParams(0, ui.dp(40), 1f)
        )
        markerRow.addView(
            ui.secondaryButton("Clear") { clearMarkers() },
            LinearLayout.LayoutParams(0, ui.dp(40), 1f).apply { leftMargin = ui.dp(6) }
        )
        sections.addView(markerRow)
        sections.addView(ui.body("Markers are drawn on the timeline and saved with the project."))
        page.addView(sections)
        page.addView(ui.space(10))

        page.addView(ui.sectionTitle("Tracks"))
        page.addView(ui.space(6))
        trackList = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        page.addView(trackList)
        page.addView(ui.space(12))

        editor = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        page.addView(editor)
        page.addView(ui.space(12))

        statusLabel = ui.label("Ready · offline", 12, Palette.ACCENT)
        page.addView(statusLabel)
        page.addView(ui.space(6))
        page.addView(ui.label("Originals are immutable. Every render becomes a separate candidate version.", 11, Palette.FAINT))
    }

    private fun reloadProject() {
        val loaded = store.loadProject(projectId)
        if (loaded == null) {
            statusLabel.text = "Project metadata could not be read"
            return
        }
        project = loaded
        if (selectedTrackId == null || loaded.track(selectedTrackId!!) == null) {
            selectedTrackId = loaded.tracks.firstOrNull()?.id
        }
        renderTracks(loaded)
        renderEditor(loaded)
        prepareMix(loaded)
    }

    private fun renderTracks(loaded: Project) {
        trackList.removeAllViews()
        if (loaded.tracks.isEmpty()) {
            trackList.addView(ui.body("No tracks yet. Import a song or record a take."))
            return
        }
        loaded.tracks.forEach { track ->
            val asset = loaded.asset(track.assetId)
            val card = ui.card()
            val top = ui.row()
            val title = ui.label(track.name, 15, Palette.TEXT, true)
            top.addView(title, LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f))
            val kind = ui.label(
                if (track.kind.name == "RECORDED") "recorded" else "imported",
                10,
                Palette.FAINT
            )
            top.addView(kind)
            card.addView(top)
            val meta = asset?.let {
                "${Format.duration(it.durationMs)} · ${it.sampleRate / 1000.0} kHz · ${it.channels} ch · " +
                    "gain ${Db.format(track.gainDb)} · pan ${formatPan(track.pan)} · " +
                    "${track.clips.size} clip(s)" +
                    if (track.effects.isNotEmpty()) " · ${track.effects.count { e -> e.enabled }} fx" else ""
            } ?: "source asset missing"
            card.addView(ui.label(meta, 11, Palette.MUTED))
            card.addView(ui.space(6))
            val actions = ui.row()
            actions.addView(
                ui.toggleButton(if (track.muted) "Mute ✓" else "Mute", track.muted) {
                    saveTrack(track.copy(muted = !track.muted))
                },
                LinearLayout.LayoutParams(0, ui.dp(40), 1f)
            )
            actions.addView(
                ui.toggleButton(if (track.soloed) "Solo ✓" else "Solo", track.soloed) {
                    saveTrack(track.copy(soloed = !track.soloed))
                },
                LinearLayout.LayoutParams(0, ui.dp(40), 1f).apply { leftMargin = ui.dp(6) }
            )
            actions.addView(
                ui.toggleButton("Edit", track.id == selectedTrackId) { selectTrack(track.id) },
                LinearLayout.LayoutParams(0, ui.dp(40), 1f).apply { leftMargin = ui.dp(6) }
            )
            card.addView(actions)
            if (track.id == selectedTrackId) {
                card.background = ui.rounded(Palette.SURFACE_ALT, 14f)
            }
            card.setOnClickListener { selectTrack(track.id) }
            trackList.addView(card, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT).apply { bottomMargin = ui.dp(8) })
        }
    }

    /**
     * The clip editor. Everything here edits a *clip* (a window of the asset placed on the
     * timeline), so the asset is never written and every change is undoable.
     */
    private fun renderEditor(loaded: Project) {
        editor.removeAllViews()
        val track = loaded.track(selectedTrackId ?: return) ?: return
        val asset = loaded.asset(track.assetId) ?: return
        if (selectedClipId == null || track.clip(selectedClipId!!) == null) {
            selectedClipId = track.clips.minByOrNull { it.startMs }?.id
        }
        val clip = selectedClipId?.let { track.clip(it) }

        val card = ui.card()
        card.addView(ui.sectionTitle("Selected track"))
        card.addView(ui.label(track.name, 16, Palette.TEXT, true))
        card.addView(
            ui.label(
                "Source: ${asset.displayName} · ${asset.bytes / 1024} KB · sha256 ${asset.sha256.take(12)}…",
                10,
                Palette.FAINT
            )
        )
        card.addView(ui.space(8))

        if (clip == null) {
            card.addView(ui.body("This track has no clips. Add audio or record a take."))
            editor.addView(card)
            return
        }
        card.addView(ui.label("Clip: ${clip.name}", 13, Palette.TEXT, true))
        card.addView(
            ui.label(
                "timeline ${Format.duration(clip.startMs)} → ${Format.duration(clip.endMs)} · " +
                    "source ${Format.duration(clip.sourceStartMs)} → ${Format.duration(clip.sourceEndMs)}",
                11,
                Palette.MUTED
            )
        )
        card.addView(ui.space(6))

        val actions = ui.row()
        actions.addView(
            ui.toggleButton(if (track.muted) "Mute ✓" else "Mute", track.muted) {
                applyEdit { Editing.track(it, track.id).copy(muted = !track.muted).let { t -> it.withTrack(t) } }
            },
            LinearLayout.LayoutParams(0, ui.dp(40), 1f)
        )
        actions.addView(
            ui.toggleButton(if (track.soloed) "Solo ✓" else "Solo", track.soloed) {
                applyEdit { Editing.track(it, track.id).copy(soloed = !track.soloed).let { t -> it.withTrack(t) } }
            },
            LinearLayout.LayoutParams(0, ui.dp(40), 1f).apply { leftMargin = ui.dp(6) }
        )
        actions.addView(
            ui.secondaryButton("Colour") { applyEdit { Editing.setTrackColour(it, track.id, track.color + 1) } },
            LinearLayout.LayoutParams(0, ui.dp(40), 1f).apply { leftMargin = ui.dp(6) }
        )
        card.addView(actions)
        card.addView(ui.space(6))

        card.addView(ui.sliderRow("Track gain", -24.0, 12.0, track.gainDb, "dB") { value ->
            applyEdit { Editing.track(it, track.id).copy(gainDb = value).let { t -> it.withTrack(t) } }
        })
        card.addView(ui.sliderRow("Pan", -1.0, 1.0, track.pan, "") { value ->
            applyEdit { Editing.track(it, track.id).copy(pan = value).let { t -> it.withTrack(t) } }
        })
        card.addView(ui.sliderRow("Clip gain", -24.0, 24.0, clip.gainDb, "dB") { value ->
            applyEdit { Editing.setClipGain(it, track.id, clip.id, value) }
        })
        card.addView(
            ui.sliderRow("Clip position", 0.0, maxOf(60_000.0, loaded.durationMs() + 30_000.0), clip.startMs, "ms", 0) { value ->
                applyEdit { Editing.moveClip(it, track.id, clip.id, value) }
            }
        )
        card.addView(ui.sliderRow("Trim start", 0.0, asset.durationMs, clip.sourceStartMs, "ms", 0) { value ->
            val delta = value - clip.sourceStartMs
            applyEdit { Editing.trimStart(it, track.id, clip.id, clip.startMs + delta) }
        })
        card.addView(ui.sliderRow("Trim end", 0.0, asset.durationMs, clip.sourceEndMs, "ms", 0) { value ->
            applyEdit { Editing.trimEnd(it, track.id, clip.id, clip.startMs + (value - clip.sourceStartMs)) }
        })
        card.addView(ui.sliderRow("Fade in", 0.0, clip.durationMs / 2.0, clip.fadeInMs, "ms", 0) { value ->
            applyEdit { Editing.setFades(it, track.id, clip.id, value, clip.fadeOutMs) }
        })
        card.addView(ui.sliderRow("Fade out", 0.0, clip.durationMs / 2.0, clip.fadeOutMs, "ms", 0) { value ->
            applyEdit { Editing.setFades(it, track.id, clip.id, clip.fadeInMs, value) }
        })

        val editRow = ui.row()
        editRow.addView(
            ui.primaryButton("Split at playhead") { applyEdit { Editing.splitAt(it, track.id, waveform.positionMs) } },
            LinearLayout.LayoutParams(0, ui.dp(44), 1f)
        )
        editRow.addView(
            ui.secondaryButton("Duplicate") { applyEdit { Editing.duplicateClip(it, track.id, clip.id, gapMs = clip.durationMs) } },
            LinearLayout.LayoutParams(0, ui.dp(44), 1f).apply { leftMargin = ui.dp(6) }
        )
        card.addView(editRow)

        val editRow2 = ui.row()
        editRow2.addView(
            ui.secondaryButton("Join clips") { applyEdit { Editing.joinAdjacent(it, track.id) } },
            LinearLayout.LayoutParams(0, ui.dp(44), 1f)
        )
        editRow2.addView(
            ui.secondaryButton("Delete clip") { confirmDeleteClip(track.id, clip.id) },
            LinearLayout.LayoutParams(0, ui.dp(44), 1f).apply { leftMargin = ui.dp(6) }
        )
        card.addView(editRow2)
        card.addView(ui.space(6))
        card.addView(ui.secondaryButton("Analyse & finish this track") { openFinishing() })
        card.addView(ui.secondaryButton("Mixer and effects for this track") { openMixer() })
        editor.addView(card)
    }

    private fun formatPan(pan: Double): String = when {
        kotlin.math.abs(pan) < 0.02 -> "C"
        pan < 0 -> "L${(kotlin.math.abs(pan) * 100).toInt()}"
        else -> "R${(pan * 100).toInt()}"
    }

    private fun confirmDeleteClip(trackId: String, clipId: String) {
        AlertDialog.Builder(this)
            .setTitle("Delete this clip?")
            .setMessage(
                "The source recording is not touched. Only the clip on the timeline is removed, " +
                    "and you can undo."
            )
            .setPositiveButton("Delete") { _, _ -> applyEdit { Editing.deleteClip(it, trackId, clipId) } }
            .setNegativeButton("Keep", null)
            .show()
    }

    /** Applies an edit through the undo stack, then saves and re-mixes. */
    private fun applyEdit(transform: (Project) -> Project) {
        val current = project ?: return
        val next = try {
            transform(current)
        } catch (e: Throwable) {
            statusLabel.text = "Edit refused: ${e.message ?: e::class.java.simpleName}"
            return
        }
        if (next == current) {
            statusLabel.text = "Nothing changed"
            return
        }
        history.record(current)
        persist(next)
        statusLabel.text = "Edited · saved · undo available"
    }

    private fun persist(next: Project) {
        val saved = runCatching { store.updateProject(next) }.getOrElse { error ->
            statusLabel.text = "Could not save: ${error.message}"
            return
        }
        project = saved
        refresh(saved)
    }

    private fun undo() {
        val current = project ?: return
        val previous = history.undo(current) ?: run {
            statusLabel.text = "Nothing to undo"
            return
        }
        persist(previous)
        statusLabel.text = "Undone"
    }

    private fun redo() {
        val current = project ?: return
        val next = history.redo(current) ?: run {
            statusLabel.text = "Nothing to redo"
            return
        }
        persist(next)
        statusLabel.text = "Redone"
    }

    private fun refresh(loaded: Project) {
        renderTracks(loaded)
        renderEditor(loaded)
        prepareMix(loaded)
        if (::undoButton.isInitialized) {
            undoButton.isEnabled = history.canUndo
            redoButton.isEnabled = history.canRedo
        }
        waveform.markers = loaded.markers.map { it.name to it.atMs }
        waveform.bpm = loaded.tempoBpm
        waveform.beatsPerBar = loaded.timeSignatureNumerator
    }

    private fun selectLane(index: Int, clipId: String?) {
        val loaded = project ?: return
        val track = loaded.tracks.getOrNull(index) ?: return
        selectedTrackId = track.id
        selectedClipId = clipId ?: track.clips.minByOrNull { it.startMs }?.id
        renderTracks(loaded)
        renderEditor(loaded)
        clipLabel.text = selectedClipId
            ?.let { id -> track.clip(id)?.let { "Clip ${it.name} · ${Format.duration(it.durationMs)}" } }
            ?: "No clip selected"
    }

    private fun zoom(factor: Double) {
        viewDurationMs = (viewDurationMs * factor).coerceIn(2_000.0, maxOf(2_000.0, waveform.totalDurationMs))
        waveform.viewDurationMs = viewDurationMs
    }

    private fun fitTimeline() {
        val total = maxOf(waveform.totalDurationMs, 2_000.0)
        viewDurationMs = total
        waveform.viewDurationMs = total
        waveform.viewStartMs = 0.0
    }

    private fun toggleLoop() {
        loopEnabled = !loopEnabled
        if (loopEnabled) {
            loopStartMs = waveform.positionMs
            loopEndMs = if (loopEndMs > loopStartMs + 500.0) {
                loopEndMs
            } else {
                (loopStartMs + 30_000.0).coerceAtMost(maxOf(loopStartMs + 4_000.0, waveform.totalDurationMs))
            }
        }
        loopButton.text = if (loopEnabled) "Loop ✓" else "Loop"
        waveform.loopStartMs = if (loopEnabled) loopStartMs else null
        waveform.loopEndMs = if (loopEnabled) loopEndMs else null
        statusLabel.text = if (loopEnabled) {
            "Loop ${Format.duration(loopStartMs)} → ${Format.duration(loopEndMs)}"
        } else {
            "Loop off"
        }
    }

    private fun toggleMetronome() {
        metronomeEnabled = !metronomeEnabled
        metronomeButton.text = if (metronomeEnabled) "Click ✓" else "Click"
        if (metronomeEnabled) {
            val loaded = project ?: return
            metronome.prepare(loaded.sampleRate, loaded.tempoBpm, loaded.timeSignatureNumerator)
            metronome.start(loaded.sampleRate, waveform.positionMs)
            statusLabel.text = "Click on · ${loaded.tempoBpm.toInt()} BPM"
        } else {
            metronome.stop()
            statusLabel.text = "Click off"
        }
    }

    private fun addMarkerAtPlayhead() {
        applyEdit { Editing.addMarker(it, "Section ${it.markers.size + 1}", waveform.positionMs) }
    }

    private fun clearMarkers() {
        applyEdit { it.copy(markers = emptyList()) }
    }

    private fun openMixer() {
        val trackId = selectedTrackId
        if (trackId == null) {
            statusLabel.text = "Add a track first"
            return
        }
        stopPlayback()
        startActivity(
            Intent(this, MixerActivity::class.java)
                .putExtra(MixerActivity.EXTRA_PROJECT_ID, projectId)
                .putExtra(MixerActivity.EXTRA_TRACK_ID, trackId)
        )
    }

    private fun selectTrack(trackId: String) {
        selectedTrackId = trackId
        pendingTrack = null
        project?.let {
            renderTracks(it)
            renderEditor(it)
        }
    }

    private fun saveTrack(track: Track) {
        applyEdit { it.withTrack(track) }
    }

    /**
     * Renders the audible mix for playback. Rendering happens off the UI thread and stale
     * results are dropped, so rapid edits cannot play a mix that no longer matches the project.
     *
     * The mix is built from the PCM working copy of each track, applying every clip's trim, fades
     * and gain, then the track's insert chain, fader and pan, then the master fader. The buffers
     * are released as soon as the mix exists, and a project that cannot fit in memory is reported
     * instead of attempted.
     */
    private fun prepareMix(loaded: Project) {
        val requestId = ++mixRequest
        val tracks = loaded.tracks
        waveform.markers = loaded.markers.map { it.name to it.atMs }
        waveform.bpm = loaded.tempoBpm
        waveform.beatsPerBar = loaded.timeSignatureNumerator
        if (tracks.isEmpty()) {
            mix = null
            mixReport = null
            waveform.lanes = emptyList()
            waveform.totalDurationMs = 0.0
            updateTransport(0, 0)
            return
        }
        worker.execute {
            val budget = AudioBudget.budgetFor(Runtime.getRuntime().maxMemory())
            val workFiles = tracks.mapNotNull { track ->
                runCatching { store.workFile(loaded.id, track.assetId) to track }.getOrNull()
            }
            val infos = workFiles.mapNotNull { (file, track) ->
                runCatching { WavCodec.readInfo(file) }.getOrNull()?.let { track to it }
            }
            val trackBytes = infos.sumOf { (_, info) -> AudioBudget.audioBytes(info.frames, info.channels) }
            val timelineMs = loaded.durationMs()
            val mixFrames = (timelineMs * loaded.sampleRate / 1000.0).toInt()
            val mixChannels = if (infos.any { (_, info) -> info.channels > 1 }) 2 else 1
            val mixBytes = AudioBudget.audioBytes(mixFrames, mixChannels)
            if (!AudioBudget.fits(trackBytes + mixBytes, budget)) {
                main.post {
                    mix = null
                    waveform.lanes = emptyList()
                    statusLabel.text = "This project is too long to mix in memory here " +
                        "(needs about ${AudioBudget.describe(trackBytes + mixBytes)}, safe limit " +
                        "${AudioBudget.describe(budget)}). Trim clips or split the project."
                }
                return@execute
            }
            val specs = ArrayList<TrackRenderSpec>()
            val assets = HashMap<String, com.arkadia.mie.core.Asset>()
            var failed: String? = null
            for ((file, track) in workFiles) {
                val buffer = try {
                    WavCodec.read(file)
                } catch (e: Throwable) {
                    failed = "${track.name}: ${e.message ?: e::class.java.simpleName}"
                    null
                }
                if (buffer == null) continue
                loaded.asset(track.assetId)?.let { assets[track.id] = it }
                specs += TrackRenderSpec.of(track, buffer)
            }
            if (specs.isEmpty()) {
                main.post {
                    statusLabel.text = failed?.let { "No track could be decoded · $it" } ?: "No track could be decoded"
                }
                return@execute
            }
            val report = try {
                Mixdown.renderWithReport(specs, loaded.sampleRate, loaded.master)
            } catch (e: Throwable) {
                main.post { statusLabel.text = "Could not mix: ${e.message ?: e::class.java.simpleName}" }
                return@execute
            }
            val selectedTrack = selectedTrackId
            val selectedClip = selectedClipId
            val lanes = specs.map { spec ->
                val track = tracks.first { it.id == spec.id }
                val asset = assets[spec.id]
                WaveformView.Lane(
                    id = spec.id,
                    name = spec.name,
                    envelope = Waveform.envelope(spec.buffer, PREVIEW_BUCKETS),
                    clips = track.clips.map { clip ->
                        WaveformView.ClipShape(
                            id = clip.id,
                            startMs = clip.startMs,
                            durationMs = clip.durationMs,
                            sourceStartMs = clip.sourceStartMs,
                            fadeInMs = clip.fadeInMs,
                            fadeOutMs = clip.fadeOutMs,
                            selected = clip.id == selectedClip
                        )
                    },
                    assetDurationMs = asset?.durationMs ?: spec.buffer.durationMs(),
                    muted = track.muted,
                    soloed = track.soloed,
                    selected = track.id == selectedTrack
                )
            }
            val rendered = report.rendered
            main.post {
                if (requestId != mixRequest) return@post
                mix = rendered
                mixReport = report
                playback.load(rendered, "Mix")
                waveform.lanes = lanes
                waveform.totalDurationMs = rendered.durationMs()
                updateTransport(playback.positionMs(), rendered.durationMs().toInt())
                val clipSummary = if (report.clippedSamples > 0) {
                    " · ${report.clippedSamples} sample(s) clipped in the mix"
                } else {
                    ""
                }
                if (!prepared) {
                    prepared = true
                    statusLabel.text = "Mix ready · ${tracks.size} track(s)$clipSummary"
                }
                failed?.let { statusLabel.text = "Mix ready · one track could not be decoded ($it)" }
            }
        }
    }

    private var mixRequest = 0

    private fun togglePlay() {
        if (playback.isPlaying) {
            playback.pause()
            playButton.text = "▶ Play"
            statusLabel.text = "Paused · ${Format.duration(playback.positionMs().toDouble())}"
        } else {
            if (mix == null) {
                statusLabel.text = "Nothing to play yet"
                return
            }
            playback.play()
            playButton.text = "❙❙ Pause"
            if (metronomeEnabled) {
                val loaded = project
                val sampleRate = loaded?.sampleRate ?: 44_100
                metronome.prepare(sampleRate, loaded?.tempoBpm ?: 120.0, loaded?.timeSignatureNumerator ?: 4)
                metronome.start(sampleRate, playback.positionMs().toDouble())
            }
            statusLabel.text = "Playing mix"
        }
    }

    private fun stopPlayback() {
        playback.stop()
        metronome.stop()
        playButton.text = "▶ Play"
        updateTransport(0, playback.totalMs())
    }

    private fun seekTo(positionMs: Double) {
        if (mix == null) return
        playback.seekTo(positionMs.toInt())
        waveform.positionMs = positionMs
        updateTransport(positionMs.toInt(), playback.totalMs())
    }

    private fun updateTransport(position: Int, total: Int) {
        val loaded = project
        val barBeat = if (loaded != null) " · bar ${Timing.positionLabel(position.toDouble(), loaded.tempoBpm, loaded.timeSignatureNumerator)}" else ""
        transportLabel.text = "${Format.duration(position.toDouble())} / ${Format.duration(total.toDouble())}$barBeat"
        if (total > 0) {
            waveform.positionMs = position.toDouble()
            // Keep the playhead visible while the mix scrolls past the window.
            if (position > waveform.viewStartMs + waveform.viewDurationMs || position < waveform.viewStartMs) {
                waveform.viewStartMs = (position - waveform.viewDurationMs / 4.0).coerceAtLeast(0.0)
            }
        }
        if (loopEnabled && playback.isPlaying && position >= loopEndMs) {
            playback.seekTo(loopStartMs.toInt())
            if (metronomeEnabled) {
                val sampleRate = loaded?.sampleRate ?: 44_100
                metronome.prepare(sampleRate, loaded?.tempoBpm ?: 120.0, loaded?.timeSignatureNumerator ?: 4)
                metronome.start(sampleRate, loopStartMs)
            }
        }
    }

    // ---------------------------------------------------------------------------------
    // Import lifecycle: PICKING → READING → DECODING → COPYING → SAVING →
    // WAVEFORM_PREPARATION → COMPLETE (or FAILED)
    // ---------------------------------------------------------------------------------

    private fun pickAudio() {
        if (importGate.isRunning) {
            statusLabel.text = importGate.busyMessage
            return
        }
        importPanel.show("Waiting for a file")
        importPanel.update(OperationProgress.import(ImportStage.PICKING, "Choose an audio file from the picker"))
        importButton.isEnabled = false
        val intent = Intent(Intent.ACTION_OPEN_DOCUMENT).apply {
            addCategory(Intent.CATEGORY_OPENABLE)
            type = "audio/*"
        }
        @Suppress("DEPRECATION")
        startActivityForResult(intent, REQUEST_IMPORT)
    }

    @Deprecated("Deprecated in API 30; retained so the app runs on API 29")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode != REQUEST_IMPORT) return
        val uri = data?.data
        if (resultCode != RESULT_OK || uri == null) {
            importButton.isEnabled = true
            importPanel.hide()
            statusLabel.text = "Import cancelled · no file was chosen"
            return
        }
        importUri(uri)
    }

    private fun importUri(uri: Uri) {
        if (!importGate.tryStart()) {
            statusLabel.text = importGate.busyMessage
            return
        }
        val name = displayName(uri)
        val totalBytes = sizeOf(uri)
        val cancellation = Cancellation()
        importCancellation = cancellation
        importButton.isEnabled = false
        importPanel.show(name)
        val started = System.currentTimeMillis()

        fun report(stage: ImportStage, message: String, fraction: Double? = null) {
            val progress = OperationProgress.import(stage, message, fraction, System.currentTimeMillis() - started)
            main.post { if (importCancellation === cancellation) importPanel.update(progress) }
        }

        worker.execute {
            var temp: File? = null
            var workFile: File? = null
            try {
                val tempDir = File(filesDir, "mie-studio/tmp").apply { mkdirs() }
                temp = File.createTempFile("import", ".bin", tempDir)
                report(ImportStage.READING, "Reading $name", 0.0)
                var copied = 0L
                var lastPercent = -1
                contentResolver.openInputStream(uri).use { input ->
                    if (input == null) throw AudioFormatException("The selected file could not be opened")
                    temp.outputStream().use { output ->
                        val buffer = ByteArray(1 shl 16)
                        while (true) {
                            cancellation.check()
                            val read = input.read(buffer)
                            if (read < 0) break
                            output.write(buffer, 0, read)
                            copied += read
                            val percent = if (totalBytes > 0) ((copied * 100) / totalBytes).toInt() else -1
                            if (percent != lastPercent) {
                                lastPercent = percent
                                report(
                                    ImportStage.READING,
                                    "Reading $name",
                                    if (totalBytes > 0) copied.toDouble() / totalBytes else null
                                )
                            }
                        }
                    }
                }
                if (copied <= 0L) throw AudioFormatException("$name is empty")
                cancellation.check()

                report(ImportStage.DECODING, "Decoding $name")
                val header = AudioDecoder.describe(temp)
                val info = if (header != null) {
                    if (header.frames <= 0) throw AudioFormatException("$name contains no audio frames")
                    if (header.durationMs() > AudioDecoder.MAX_SECONDS * 1000.0) {
                        throw AudioFormatException("$name is longer than the 20 minute limit")
                    }
                    header
                } else {
                    val decoded = File(tempDir, "${temp.nameWithoutExtension}-work.wav")
                    workFile = decoded
                    AudioDecoder.decodeToWav(temp, decoded, { fraction ->
                        report(ImportStage.DECODING, "Decoding $name", fraction)
                    }, cancellation)
                }
                cancellation.check()

                val extension = name.substringAfterLast('.', "audio")
                // A WAV import is read by the project codec, so the original is its own working
                // copy. Anything else carries a decoded PCM working copy; the original bytes are
                // copied verbatim either way and are never rewritten.
                report(ImportStage.COPYING, "Copying the original into the project", 0.0)
                val (_, track) = store.importAsset(
                    projectId = projectId,
                    displayName = name,
                    extension = extension,
                    input = temp.inputStream(),
                    sampleRate = info.sampleRate,
                    channels = info.channels,
                    durationMs = info.durationMs(),
                    workWav = workFile,
                    totalBytes = temp.length(),
                    cancellation = cancellation,
                    onProgress = { done, total ->
                        if (total > 0) report(ImportStage.COPYING, "Copying the original into the project", done.toDouble() / total)
                    }
                )
                selectedTrackId = track.id
                cancellation.check()
                report(ImportStage.SAVING, "Saving track metadata", 1.0)
                report(ImportStage.WAVEFORM_PREPARATION, "Preparing the waveform")
                main.post {
                    if (importCancellation === cancellation) {
                        importPanel.update(OperationProgress.import(ImportStage.WAVEFORM_PREPARATION, "Preparing the waveform"))
                        reloadProject()
                        importPanel.finish("Imported ${track.name} · ${Format.duration(info.durationMs())} · original preserved", true)
                        statusLabel.text = "Imported · ${track.name} (${Format.duration(info.durationMs())}) · original preserved"
                        importCancellation = null
                        importGate.finish()
                        importButton.isEnabled = true
                    }
                }
            } catch (e: Throwable) {
                val message = when (e) {
                    is OperationCancelled -> "Import cancelled · nothing was added"
                    is AudioFormatException -> "This file could not be decoded · ${e.message}"
                    is SecurityException -> "The file could not be read · the app no longer has access to it"
                    is java.io.FileNotFoundException -> "The file is no longer available · it may have been moved or deleted"
                    is OutOfMemoryError -> "Not enough memory to import this file · try a shorter take"
                    else -> "Import failed · ${e.message ?: e::class.java.simpleName}"
                }
                main.post {
                    if (importCancellation === cancellation) {
                        importPanel.finish(message, false)
                        statusLabel.text = message
                        importCancellation = null
                        importGate.finish()
                        importButton.isEnabled = true
                    }
                }
            } finally {
                temp?.delete()
                workFile?.delete()
            }
        }
    }

    private fun displayName(uri: Uri): String {
        var name = uri.lastPathSegment ?: "Imported audio"
        runCatching {
            contentResolver.query(uri, null, null, null, null)?.use { cursor ->
                if (cursor.moveToFirst()) {
                    val index = cursor.getColumnIndex(OpenableColumns.DISPLAY_NAME)
                    if (index >= 0) cursor.getString(index)?.let { name = it }
                }
            }
        }
        return name
    }

    private fun sizeOf(uri: Uri): Long = runCatching {
        var size = 0L
        contentResolver.query(uri, null, null, null, null)?.use { cursor ->
            if (cursor.moveToFirst()) {
                val index = cursor.getColumnIndex(OpenableColumns.SIZE)
                if (index >= 0 && !cursor.isNull(index)) size = cursor.getLong(index)
            }
        }
        size
    }.getOrDefault(0L)

    private fun toggleRecording() {
        if (recorder.isRecording) {
            stopRecording()
            return
        }
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(arrayOf(Manifest.permission.RECORD_AUDIO), REQUEST_MIC)
            return
        }
        startRecording()
    }

    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<out String>, grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode != REQUEST_MIC) return
        if (grantResults.firstOrNull() == PackageManager.PERMISSION_GRANTED) {
            startRecording()
        } else {
            statusLabel.text = "Microphone permission denied · import a file instead"
        }
    }

    private fun startRecording() {
        val tempDir = File(filesDir, "mie-studio/tmp")
        val loaded = project
        if (metronomeEnabled && loaded != null) {
            // Count-in first, then capture: the click is monitoring only and never recorded.
            val countInMs = com.arkadia.mie.core.Metronome.countInDurationMs(
                loaded.tempoBpm,
                countInBars,
                loaded.timeSignatureNumerator
            )
            metronome.prepare(loaded.sampleRate, loaded.tempoBpm, loaded.timeSignatureNumerator)
            metronome.start(loaded.sampleRate, 0.0)
            statusLabel.text = "Count-in · ${countInBars} bar(s) at ${loaded.tempoBpm.toInt()} BPM"
            main.postDelayed({ beginCapture(tempDir) }, countInMs.toLong())
            return
        }
        beginCapture(tempDir)
    }

    private fun beginCapture(tempDir: File) {
        val error = recorder.start(tempDir)
        if (error != null) {
            statusLabel.text = error
            return
        }
        stopPlayback()
        recordButton.text = "■ Stop recording"
        recordButton.background = ui.rounded(Palette.PROBLEM, 12f)
        statusLabel.text = "Recording · microphone · tap stop to keep the take"
    }

    private fun stopRecording() {
        val take = recorder.stop()
        recordButton.text = "● Record"
        recordButton.background = ui.rounded(Palette.SURFACE_ALT, 12f)
        if (take == null) {
            statusLabel.text = recorder.error() ?: "No audio captured · nothing saved"
            return
        }
        worker.execute {
            try {
                val (_, track) = store.addRecordedAsset(projectId, take.file, "Take ${project?.tracks?.size?.plus(1) ?: 1}")
                selectedTrackId = track.id
                main.post {
                    statusLabel.text = "Take saved · ${Format.duration(take.durationMs)} · original preserved"
                    reloadProject()
                }
            } catch (e: Throwable) {
                main.post { statusLabel.text = "Could not save the take: ${e.message ?: e::class.java.simpleName}" }
            }
        }
    }

    private fun openFinishing() {
        val trackId = selectedTrackId
        if (trackId == null) {
            AlertDialog.Builder(this)
                .setTitle("No track selected")
                .setMessage("Import or record a take first, then open the finishing desk.")
                .setPositiveButton("OK", null)
                .show()
            return
        }
        if (importGate.isRunning) {
            statusLabel.text = "Finish the import first · the track is not saved yet"
            return
        }
        stopPlayback()
        startActivity(
            Intent(this, FinishingActivity::class.java)
                .putExtra(FinishingActivity.EXTRA_PROJECT_ID, projectId)
                .putExtra(FinishingActivity.EXTRA_TRACK_ID, trackId)
        )
    }

    override fun onPause() {
        super.onPause()
        playback.stop()
        metronome.stop()
        if (::playButton.isInitialized) playButton.text = "▶ Play"
        if (recorder.isRecording) stopRecording()
    }

    override fun onDestroy() {
        super.onDestroy()
        importCancellation?.cancel()
        // Stops the panel's one-second elapsed ticker; a live Handler callback would keep the
        // destroyed activity reachable.
        if (::importPanel.isInitialized) importPanel.hide()
        metronome.stop()
        playback.release()
        worker.shutdownNow()
    }
}
