package com.arkadia.mie

import android.app.Activity
import android.app.AlertDialog
import android.content.Intent
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.ScrollView
import android.widget.Toast
import com.arkadia.mie.core.EffectChain
import com.arkadia.mie.core.EffectSetting
import com.arkadia.mie.core.EffectType
import com.arkadia.mie.core.Mixdown
import com.arkadia.mie.core.Project
import com.arkadia.mie.core.ProjectStore
import com.arkadia.mie.core.Track
import com.arkadia.mie.core.TrackRenderSpec
import com.arkadia.mie.core.WavCodec
import com.arkadia.mie.core.EffectChainResult
import com.arkadia.mie.ui.Palette
import com.arkadia.mie.ui.UiKit
import java.io.File
import java.util.concurrent.Executors

/**
 * The mixer.
 *
 * Every control here is wired to the signal path the mix actually uses: the fader, pan, mute and
 * solo values are the same [Track] fields [Mixdown] reads, and the insert chain is the same
 * [EffectChain] the mixdown runs. The meters are measured by rendering the project, not animated.
 */
class MixerActivity : Activity() {

    companion object {
        const val EXTRA_PROJECT_ID = "projectId"
        const val EXTRA_TRACK_ID = "trackId"
    }

    private val ui by lazy { UiKit(this) }
    private val worker = Executors.newSingleThreadExecutor()
    private val main = Handler(Looper.getMainLooper())
    private lateinit var store: ProjectStore
    private lateinit var projectId: String
    private var project: Project? = null
    private lateinit var strips: LinearLayout
    private lateinit var masterCard: LinearLayout
    private lateinit var statusLabel: android.widget.TextView
    private var meterRequest = 0

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        store = ProjectStore(File(filesDir, "mie-studio/projects"))
        projectId = intent.getStringExtra(EXTRA_PROJECT_ID) ?: run { finish(); return }
        project = store.loadProject(projectId)
        if (project == null) {
            Toast.makeText(this, "Project could not be loaded", Toast.LENGTH_SHORT).show()
            finish()
            return
        }
        buildUi()
        renderAll()
        refreshMeters()
    }

    private fun buildUi() {
        val (scroll, page) = ui.scrollPage()
        setContentView(scroll)
        val header = ui.row()
        header.addView(ui.secondaryButton("‹ Studio") { finish() })
        header.addView(ui.space(0), LinearLayout.LayoutParams(0, 1, 0.02f))
        header.addView(
            ui.primaryButton("Finishing desk ›") { openFinishing() },
            LinearLayout.LayoutParams(0, ui.dp(44), 1f)
        )
        page.addView(header)
        page.addView(ui.space(10))
        page.addView(ui.label("Mixer", 22, Palette.TEXT, true))
        page.addView(ui.label("Fader, pan, mute/solo and inserts feed the rendered mix", 11, Palette.MUTED))
        page.addView(ui.space(10))
        strips = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        page.addView(strips)
        page.addView(ui.space(10))
        masterCard = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        page.addView(masterCard)
        page.addView(ui.space(10))
        statusLabel = ui.label("Ready", 12, Palette.ACCENT)
        page.addView(statusLabel)
    }

    private fun openFinishing() {
        val trackId = intent.getStringExtra(EXTRA_TRACK_ID)
            ?: project?.tracks?.firstOrNull()?.id
            ?: run { statusLabel.text = "Add a track first"; return }
        startActivity(
            Intent(this, FinishingActivity::class.java)
                .putExtra(FinishingActivity.EXTRA_PROJECT_ID, projectId)
                .putExtra(FinishingActivity.EXTRA_TRACK_ID, trackId)
        )
    }

    private fun renderAll() {
        val loaded = project ?: return
        strips.removeAllViews()
        if (loaded.tracks.isEmpty()) {
            strips.addView(ui.body("No tracks yet. Add audio in the studio first."))
        }
        loaded.tracks.forEach { track -> strips.addView(trackStrip(loaded, track)) }
        masterCard.removeAllViews()
        val master = ui.card()
        master.addView(ui.sectionTitle("Master"))
        master.addView(
            ui.sliderRow("Master gain", -24.0, 12.0, loaded.master.gainDb, "dB") { value ->
                save(loaded.copy(master = loaded.master.copy(gainDb = value)))
            }
        )
        master.addView(
            ui.label(
                "Ceiling ${loaded.master.limiterCeilingDb} dBFS · clipping is reported, never hidden",
                11,
                Palette.MUTED
            )
        )
        masterCard.addView(master)
    }

    private fun trackStrip(loaded: Project, track: Track): LinearLayout {
        val card = ui.card()
        val top = ui.row()
        top.addView(ui.label(track.name, 15, Palette.TEXT, true), LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f))
        top.addView(ui.label("${track.clips.size} clip(s)", 10, Palette.FAINT))
        card.addView(top)

        val meter = ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal).apply {
            max = 100
            progress = 0
            tag = track.id
        }
        card.addView(meter, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, ui.dp(10)))

        card.addView(ui.sliderRow("Volume", -24.0, 12.0, track.gainDb, "dB") { value ->
            save(loaded.withTrack(track.copy(gainDb = value)))
        })
        card.addView(ui.sliderRow("Pan", -1.0, 1.0, track.pan, "") { value ->
            save(loaded.withTrack(track.copy(pan = value)))
        })

        val buttons = ui.row()
        buttons.addView(
            ui.toggleButton(if (track.muted) "Mute ✓" else "Mute", track.muted) {
                save(loaded.withTrack(track.copy(muted = !track.muted)))
            },
            LinearLayout.LayoutParams(0, ui.dp(40), 1f)
        )
        buttons.addView(
            ui.toggleButton(if (track.soloed) "Solo ✓" else "Solo", track.soloed) {
                save(loaded.withTrack(track.copy(soloed = !track.soloed)))
            },
            LinearLayout.LayoutParams(0, ui.dp(40), 1f).apply { leftMargin = ui.dp(6) }
        )
        card.addView(buttons)

        card.addView(ui.space(6))
        card.addView(ui.sectionTitle("Inserts · ${track.effects.size}"))
        track.effects.forEachIndexed { index, effect ->
            card.addView(effectRow(loaded, track, effect, index))
        }
        card.addView(ui.secondaryButton("+ Add effect") { addEffect(loaded, track) })
        card.addView(ui.space(4))
        card.addView(
            ui.body(
                "Signal path: clips → fades → clip gain → inserts (in this order) → fader → pan → master."
            )
        )
        return card
    }

    private fun effectRow(loaded: Project, track: Track, effect: EffectSetting, index: Int): LinearLayout {
        val row = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            setPadding(0, ui.dp(4), 0, ui.dp(4))
        }
        val title = ui.label(
            "${index + 1}. ${effect.type.label} · ${effect.describe()}",
            11,
            if (effect.enabled) Palette.TEXT else Palette.FAINT
        )
        row.addView(title, LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f))
        row.addView(ui.toggleButton(if (effect.enabled) "On" else "Off", effect.enabled) {
            replaceEffect(loaded, track, effect.copy(enabled = !effect.enabled))
        }, LinearLayout.LayoutParams(ui.dp(58), ui.dp(36)))
        row.addView(ui.secondaryButton("Edit") { editEffect(loaded, track, effect) }, LinearLayout.LayoutParams(ui.dp(64), ui.dp(36)))
        row.addView(ui.secondaryButton("✕") { replaceEffect(loaded, track, null, effect.id) }, LinearLayout.LayoutParams(ui.dp(44), ui.dp(36)))
        return row
    }

    private fun addEffect(loaded: Project, track: Track) {
        val types = EffectType.entries.map { it.label }.toTypedArray()
        AlertDialog.Builder(this)
            .setTitle("Add insert")
            .setItems(types) { _, which ->
                val type = EffectType.entries[which]
                replaceEffect(loaded, track, EffectSetting.create(type))
            }
            .show()
    }

    private fun editEffect(loaded: Project, track: Track, effect: EffectSetting) {
        val container = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(ui.dp(16), ui.dp(8), ui.dp(16), ui.dp(8))
        }
        var current = effect
        for (spec in effect.type.params) {
            container.addView(
                ui.sliderRow(
                    spec.label,
                    spec.min,
                    spec.max,
                    current.value(spec.key),
                    spec.unit
                ) { value ->
                    current = current.withParam(spec.key, value)
                    replaceEffect(loaded, track, current, quiet = true)
                }
            )
        }
        container.addView(ui.body("Changes are applied as you move the slider and saved immediately."))
        val scroll = ScrollView(this).apply { addView(container) }
        AlertDialog.Builder(this)
            .setTitle(effect.type.label)
            .setView(scroll)
            .setPositiveButton("Done") { _, _ -> refreshMeters() }
            .show()
    }

    private fun replaceEffect(
        loaded: Project,
        track: Track,
        effect: EffectSetting?,
        removeId: String? = null,
        quiet: Boolean = false
    ) {
        val effects = track.effects.toMutableList()
        if (removeId != null) {
            effects.removeAll { it.id == removeId }
        } else if (effect != null) {
            val index = effects.indexOfFirst { it.id == effect.id }
            if (index >= 0) effects[index] = effect else effects += effect
        }
        save(loaded.withTrack(track.copy(effects = effects)), quiet)
    }

    private fun save(updated: Project, quiet: Boolean = false) {
        val saved = runCatching { store.updateProject(updated) }.getOrElse { error ->
            statusLabel.text = "Could not save: ${error.message}"
            return
        }
        project = saved
        renderAll()
        if (!quiet) statusLabel.text = "Mixer saved"
        refreshMeters()
    }

    /**
     * Meters come from rendering the project: each strip shows the peak that track actually
     * contributes to the mix, and the status line reports master clipping.
     */
    private fun refreshMeters() {
        val loaded = project ?: return
        val requestId = ++meterRequest
        worker.execute {
            val specs = loaded.tracks.mapNotNull { track ->
                val file = runCatching { store.workFile(loaded.id, track.assetId) }.getOrNull() ?: return@mapNotNull null
                val buffer = runCatching { WavCodec.read(file) }.getOrNull() ?: return@mapNotNull null
                TrackRenderSpec.of(track, buffer)
            }
            if (specs.isEmpty()) return@execute
            val report = runCatching { Mixdown.renderWithReport(specs, loaded.sampleRate, loaded.master) }.getOrNull() ?: return@execute
            main.post {
                if (requestId != meterRequest) return@post
                for (index in 0 until strips.childCount) {
                    val card = strips.getChildAt(index) as? LinearLayout ?: continue
                    val meter = (0 until card.childCount)
                        .map { card.getChildAt(it) }
                        .filterIsInstance<ProgressBar>()
                        .firstOrNull() ?: continue
                    val trackId = meter.tag as? String ?: continue
                    val trackReport = report.trackReports.firstOrNull { it.trackId == trackId }
                    val db = if (trackReport == null || trackReport.peak <= 0.0) -60.0
                    else 20.0 * kotlin.math.log10(trackReport.peak)
                    meter.progress = ((db + 60.0) / 60.0 * 100.0).toInt().coerceIn(0, 100)
                }
                statusLabel.text = if (report.clippedSamples > 0) {
                    "Master clips ${report.clippedSamples} sample(s) — lower the master or a fader"
                } else {
                    "Mixer saved · master peak ${"%.1f".format(20.0 * kotlin.math.log10(report.peakBeforeMaster.coerceAtLeast(1e-9)))} dBFS before master gain"
                }
            }
        }
    }

    override fun onDestroy() {
        super.onDestroy()
        worker.shutdownNow()
    }
}
