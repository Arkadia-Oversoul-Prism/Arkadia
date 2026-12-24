package com.arkadia.mie.ui

import android.os.Handler
import android.os.Looper
import android.view.View
import android.widget.Button
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.TextView
import com.arkadia.mie.core.OperationProgress

/**
 * The visible state of one long-running operation: what is happening, how far along it is,
 * how long it has been running and whether it can be cancelled.
 *
 * Two rules are enforced here rather than by each screen:
 * - a percentage is shown only when the operation reports one; otherwise the bar is
 *   indeterminate, so the UI never implies measurable progress it does not have;
 * - the elapsed clock is wall-clock time since the operation started, never an estimate of
 *   remaining work.
 */
internal class OperationPanel(private val ui: UiKit, private val onCancel: (() -> Unit)? = null) {

    val card: LinearLayout = ui.card().apply { visibility = View.GONE }

    private val titleLabel: TextView = ui.label("", 14, Palette.TEXT, true)
    private val stageLabel: TextView = ui.label("", 12, Palette.ACCENT, true)
    private val messageLabel: TextView = ui.body("")
    private val bar: ProgressBar = ui.progressBar(true)
    private val elapsedLabel: TextView = ui.label("", 11, Palette.MUTED)
    private val cancelButton: Button = ui.secondaryButton("Cancel") { onCancel?.invoke() }
    private val footer: LinearLayout = ui.row()

    private val handler = Handler(Looper.getMainLooper())
    private var startedAt = 0L
    private var running = false
    private val ticker = object : Runnable {
        override fun run() {
            if (!running) return
            elapsedLabel.text = "${(System.currentTimeMillis() - startedAt) / 1000} s elapsed"
            handler.postDelayed(this, 1000)
        }
    }

    init {
        card.addView(ui.sectionTitle("Operation"))
        card.addView(titleLabel)
        card.addView(ui.space(4))
        card.addView(stageLabel)
        card.addView(messageLabel)
        card.addView(ui.space(6))
        card.addView(bar)
        card.addView(ui.space(4))
        footer.addView(elapsedLabel, LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f))
        footer.addView(cancelButton, LinearLayout.LayoutParams(ui.dp(110), ui.dp(38)))
        card.addView(footer)
    }

    /** [cancellable] must be false when the operation has no cancellation check, so the panel
     * never shows a Cancel button that cannot cancel anything. */
    fun show(title: String, cancellable: Boolean = true) {
        titleLabel.text = title
        stageLabel.text = ""
        messageLabel.text = ""
        bar.isIndeterminate = true
        cancelButton.visibility = if (onCancel != null && cancellable) View.VISIBLE else View.GONE
        card.visibility = View.VISIBLE
        startedAt = System.currentTimeMillis()
        running = true
        elapsedLabel.text = "0 s elapsed"
        handler.removeCallbacks(ticker)
        handler.postDelayed(ticker, 1000)
    }

    fun update(progress: OperationProgress) {
        stageLabel.text = progress.stage.replace('_', ' ').lowercase().replaceFirstChar { it.uppercase() }
        messageLabel.text = progress.message
        val fraction = progress.fraction
        if (fraction == null) {
            bar.isIndeterminate = true
        } else {
            bar.isIndeterminate = false
            bar.progress = (fraction.coerceIn(0.0, 1.0) * bar.max).toInt()
        }
        cancelButton.isEnabled = true
    }

    /** Terminal state: the bar stops, the cancel action disappears, the message is final. */
    fun finish(message: String, ok: Boolean) {
        running = false
        handler.removeCallbacks(ticker)
        bar.isIndeterminate = false
        bar.progress = if (ok) bar.max else bar.progress
        messageLabel.text = message
        messageLabel.setTextColor(if (ok) Palette.OK else Palette.PROBLEM)
        stageLabel.text = if (ok) "Complete" else "Failed"
        cancelButton.visibility = View.GONE
        card.visibility = View.VISIBLE
    }

    fun hide() {
        running = false
        handler.removeCallbacks(ticker)
        card.visibility = View.GONE
        messageLabel.setTextColor(Palette.MUTED)
    }

    fun isVisible(): Boolean = card.visibility == View.VISIBLE
}
