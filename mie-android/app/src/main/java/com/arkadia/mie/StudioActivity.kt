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
import android.view.View
import android.widget.LinearLayout
import android.widget.Toast
import com.arkadia.mie.core.AudioBuffer
import com.arkadia.mie.core.Db
import com.arkadia.mie.core.Format
import com.arkadia.mie.core.Mixdown
import com.arkadia.mie.core.Project
import com.arkadia.mie.core.ProjectStore
import com.arkadia.mie.core.Track
import com.arkadia.mie.core.TrackRenderSpec
import com.arkadia.mie.core.Waveform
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
    private lateinit var recordButton: android.widget.Button
    private lateinit var playButton: android.widget.Button

    private val playback = PlaybackEngine()
    private val recorder = Recorder()
    private val bufferCache = HashMap<String, AudioBuffer>()
    private var selectedTrackId: String? = null
    private var mix: AudioBuffer? = null
    private var prepared = false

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
        buildUi()
        playback.onProgress = { position, total -> main.post { updateTransport(position, total) } }
        playback.onComplete = { main.post { updateTransport(0, playback.totalMs()); statusLabel.text = "Playback complete · source unchanged" } }
        playback.onError = { message -> main.post { statusLabel.text = message } }
        reloadProject()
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
        page.addView(ui.space(12))

        page.addView(ui.label(project?.name ?: "Project", 22, Palette.TEXT, true))
        page.addView(ui.label("Timeline · tap a lane to select, tap the ruler to seek", 11, Palette.MUTED))
        page.addView(ui.space(10))

        waveform = WaveformView(this)
        waveform.onSeek = { positionMs -> seekTo(positionMs) }
        waveform.onSelectTrack = { index -> selectTrackByIndex(index) }
        page.addView(waveform, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, ui.dp(190)))
        page.addView(ui.space(8))

        val transport = ui.card()
        val transportRow = ui.row()
        playButton = ui.primaryButton("▶ Play") { togglePlay() }
        transportRow.addView(playButton, LinearLayout.LayoutParams(0, ui.dp(46), 1f))
        val stop = ui.secondaryButton("■ Stop") { stopPlayback() }
        transportRow.addView(stop, LinearLayout.LayoutParams(0, ui.dp(46), 0.8f).apply { leftMargin = ui.dp(8) })
        transport.addView(transportRow)
        transportLabel = ui.label("0:00.0 / 0:00.0", 12, Palette.MUTED)
        transport.addView(transportLabel)
        page.addView(transport)
        page.addView(ui.space(12))

        val capture = ui.card()
        capture.addView(ui.sectionTitle("Add audio"))
        capture.addView(ui.space(6))
        val captureRow = ui.row()
        captureRow.addView(ui.primaryButton("＋ Import audio") { pickAudio() }, LinearLayout.LayoutParams(0, ui.dp(46), 1f))
        recordButton = ui.secondaryButton("● Record") { toggleRecording() }
        captureRow.addView(recordButton, LinearLayout.LayoutParams(0, ui.dp(46), 1f).apply { leftMargin = ui.dp(8) })
        capture.addView(captureRow)
        capture.addView(ui.space(4))
        capture.addView(ui.body("Imports are copied byte-for-byte into this project. Nothing is uploaded."))
        page.addView(capture)
        page.addView(ui.space(12))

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
                    "gain ${Db.format(track.gainDb)}" +
                    if (track.trimStartMs > 0 || track.trimEndMs != null) " · trimmed" else ""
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

    private fun renderEditor(loaded: Project) {
        editor.removeAllViews()
        val track = loaded.track(selectedTrackId ?: return) ?: return
        val asset = loaded.asset(track.assetId) ?: return
        val card = ui.card()
        card.addView(ui.sectionTitle("Selected track"))
        card.addView(ui.label(track.name, 16, Palette.TEXT, true))
        card.addView(ui.label("Source: ${asset.displayName} · ${asset.bytes / 1024} KB · sha256 ${asset.sha256.take(12)}…", 10, Palette.FAINT))
        card.addView(ui.space(8))
        card.addView(ui.sliderRow("Track gain", -24.0, 12.0, track.gainDb, "dB") { value ->
            pendingTrack = track.copy(gainDb = value)
        })
        card.addView(ui.sliderRow("Position on timeline", 0.0, 60_000.0, track.offsetMs, "ms", 0) { value ->
            pendingTrack = (pendingTrack ?: track).copy(offsetMs = value)
        })
        card.addView(ui.sliderRow("Trim start", 0.0, asset.durationMs, track.trimStartMs, "ms", 0) { value ->
            pendingTrack = (pendingTrack ?: track).copy(trimStartMs = value)
        })
        card.addView(ui.sliderRow("Trim end", 0.0, asset.durationMs, track.trimEndMs ?: asset.durationMs, "ms", 0) { value ->
            pendingTrack = (pendingTrack ?: track).copy(trimEndMs = value)
        })
        card.addView(ui.space(4))
        val row = ui.row()
        row.addView(ui.primaryButton("Apply edits") {
            val updated = pendingTrack
            if (updated == null) {
                statusLabel.text = "Nothing to apply"
            } else {
                val start = updated.trimStartMs
                val end = updated.trimEndMs
                val fixed = if (end != null && end <= start + 50.0) updated.copy(trimEndMs = null) else updated
                pendingTrack = null
                saveTrack(fixed)
            }
        }, LinearLayout.LayoutParams(0, ui.dp(44), 1f))
        row.addView(ui.secondaryButton("Reset trim") {
            pendingTrack = null
            saveTrack(track.copy(trimStartMs = 0.0, trimEndMs = null))
        }, LinearLayout.LayoutParams(0, ui.dp(44), 1f).apply { leftMargin = ui.dp(8) })
        card.addView(row)
        card.addView(ui.space(6))
        card.addView(ui.secondaryButton("Analyse & finish this track ›") { openFinishing() })
        editor.addView(card)
    }

    private var pendingTrack: Track? = null

    private fun selectTrack(trackId: String) {
        selectedTrackId = trackId
        pendingTrack = null
        project?.let {
            renderTracks(it)
            renderEditor(it)
        }
    }

    private fun selectTrackByIndex(index: Int) {
        val loaded = project ?: return
        loaded.tracks.getOrNull(index)?.let { selectTrack(it.id) }
    }

    private fun saveTrack(track: Track) {
        val updated = runCatching { store.updateTrack(projectId, track) }.getOrElse { error ->
            statusLabel.text = "Could not save track: ${error.message}"
            return
        }
        project = updated
        renderTracks(updated)
        renderEditor(updated)
        prepareMix(updated)
        statusLabel.text = "Track updated · saved"
    }

    /**
     * Renders the audible mix for playback. Rendering happens off the UI thread and stale
     * results are dropped, so rapid edits cannot play a mix that no longer matches the project.
     */
    private fun prepareMix(loaded: Project) {
        val requestId = ++mixRequest
        val tracks = loaded.tracks
        if (tracks.isEmpty()) {
            mix = null
            waveform.lanes = emptyList()
            waveform.totalDurationMs = 0.0
            updateTransport(0, 0)
            return
        }
        worker.execute {
            val specs = tracks.mapNotNull { track ->
                val buffer = loadBuffer(loaded, track) ?: return@mapNotNull null
                TrackRenderSpec(
                    id = track.id,
                    name = track.name,
                    buffer = buffer,
                    offsetMs = track.offsetMs,
                    trimStartMs = track.trimStartMs,
                    trimEndMs = track.trimEndMs,
                    gainDb = track.gainDb,
                    muted = track.muted,
                    soloed = track.soloed
                )
            }
            if (specs.isEmpty()) {
                main.post { statusLabel.text = "No track could be decoded" }
                return@execute
            }
            val rendered = Mixdown.render(specs, loaded.sampleRate)
            val selectedId = selectedTrackId
            val lanes = specs.map { spec ->
                WaveformView.Lane(
                    name = spec.name,
                    envelope = Waveform.envelope(spec.buffer, PREVIEW_BUCKETS),
                    offsetMs = spec.offsetMs,
                    durationMs = spec.trimmedDurationMs,
                    muted = spec.muted,
                    soloed = spec.soloed,
                    selected = spec.id == selectedId
                )
            }
            main.post {
                if (requestId != mixRequest) return@post
                mix = rendered
                playback.load(rendered, "Mix")
                waveform.lanes = lanes
                waveform.totalDurationMs = rendered.durationMs()
                updateTransport(0, rendered.durationMs().toInt())
                if (!prepared) {
                    prepared = true
                    statusLabel.text = "Mix ready · ${tracks.size} track(s)"
                }
            }
        }
    }

    private var mixRequest = 0

    private fun loadBuffer(loaded: Project, track: Track): AudioBuffer? {
        bufferCache[track.assetId]?.let { return it }
        return try {
            val file = store.assetFile(loaded.id, track.assetId)
            val buffer = AudioDecoder.decode(file)
            bufferCache[track.assetId] = buffer
            buffer
        } catch (e: Exception) {
            main.post { statusLabel.text = "Could not decode ${track.name}: ${e.message}" }
            null
        }
    }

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
            statusLabel.text = "Playing mix"
        }
    }

    private fun stopPlayback() {
        playback.stop()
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
        transportLabel.text = "${Format.duration(position.toDouble())} / ${Format.duration(total.toDouble())}"
        if (total > 0) waveform.positionMs = position.toDouble()
    }

    private fun pickAudio() {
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
        if (requestCode != REQUEST_IMPORT || resultCode != RESULT_OK) return
        val uri = data?.data ?: return
        importUri(uri)
    }

    private fun importUri(uri: Uri) {
        statusLabel.text = "Importing…"
        val name = displayName(uri)
        worker.execute {
            var temp: File? = null
            try {
                val tempDir = File(filesDir, "mie-studio/tmp").apply { mkdirs() }
                temp = File.createTempFile("import", ".bin", tempDir)
                contentResolver.openInputStream(uri).use { input ->
                    requireNotNull(input) { "The selected file could not be opened" }
                    temp.outputStream().use { output -> input.copyTo(output) }
                }
                val decoded = AudioDecoder.decode(temp)
                val extension = name.substringAfterLast('.', "audio")
                // A WAV import is read by the project codec, so the original is its own working
                // copy. Anything else gets a PCM working copy; the original bytes stay untouched.
                val workWav = if (AudioDecoder.describe(temp) != null) {
                    null
                } else {
                    File.createTempFile("work", ".wav", tempDir).also { com.arkadia.mie.core.WavCodec.writePcm16(it, decoded) }
                }
                val (_, track) = store.importAsset(
                    projectId = projectId,
                    displayName = name,
                    extension = extension,
                    input = temp.inputStream(),
                    sampleRate = decoded.sampleRate,
                    channels = decoded.channels,
                    durationMs = decoded.durationMs(),
                    workWav = workWav
                )
                selectedTrackId = track.id
                main.post {
                    statusLabel.text = "Imported · ${track.name} (${Format.duration(decoded.durationMs())}) · original preserved"
                    reloadProject()
                }
            } catch (e: Exception) {
                main.post { statusLabel.text = "Import failed · ${e.message}" }
            } finally {
                temp?.delete()
            }
        }
    }

    private fun displayName(uri: Uri): String {
        var name = uri.lastPathSegment ?: "Imported audio"
        contentResolver.query(uri, null, null, null, null)?.use { cursor ->
            if (cursor.moveToFirst()) {
                val index = cursor.getColumnIndex(OpenableColumns.DISPLAY_NAME)
                if (index >= 0) cursor.getString(index)?.let { name = it }
            }
        }
        return name
    }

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
            } catch (e: Exception) {
                main.post { statusLabel.text = "Could not save the take: ${e.message}" }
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
        if (::playButton.isInitialized) playButton.text = "▶ Play"
        if (recorder.isRecording) stopRecording()
    }

    override fun onDestroy() {
        super.onDestroy()
        playback.release()
        worker.shutdownNow()
    }
}
