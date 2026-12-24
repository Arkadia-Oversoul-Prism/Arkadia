package com.arkadia.mie.ui

import android.content.Context
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.view.Gravity
import android.view.View
import android.widget.Button
import android.widget.LinearLayout
import android.widget.SeekBar
import android.widget.TextView

/** Shared look and small builders, so the three screens read as one application. */
internal object Palette {
    const val BACKGROUND = 0xFF090D16.toInt()
    const val SURFACE = 0xFF151D2B.toInt()
    const val SURFACE_ALT = 0xFF1B2735.toInt()
    const val ACCENT = 0xFF48D7C5.toInt()
    const val ACCENT_DARK = 0xFF07131B.toInt()
    const val TEXT = Color.WHITE
    const val MUTED = 0xFFAAB4C8.toInt()
    const val FAINT = 0xFF758198.toInt()
    const val WARNING = 0xFFFFB020.toInt()
    const val PROBLEM = 0xFFFF6B5B.toInt()
    const val OK = 0xFF5BD98A.toInt()
}

internal class UiKit(private val context: Context) {

    fun dp(value: Int): Int = (value * context.resources.displayMetrics.density).toInt()

    fun scrollPage(): Pair<android.widget.ScrollView, LinearLayout> {
        val scroll = android.widget.ScrollView(context).apply {
            setBackgroundColor(Palette.BACKGROUND)
            isFillViewport = true
        }
        val page = LinearLayout(context).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(16), dp(16), dp(16), dp(28))
        }
        scroll.addView(page)
        return scroll to page
    }

    fun card(): LinearLayout = LinearLayout(context).apply {
        orientation = LinearLayout.VERTICAL
        setPadding(dp(14), dp(12), dp(14), dp(12))
        background = rounded(Palette.SURFACE, 14f)
    }

    fun rounded(color: Int, radiusDp: Float): GradientDrawable = GradientDrawable().apply {
        setColor(color)
        cornerRadius = dp(radiusDp.toInt()).toFloat()
    }

    fun label(text: String, sizeSp: Int = 13, color: Int = Palette.TEXT, bold: Boolean = false): TextView =
        TextView(context).apply {
            this.text = text
            textSize = sizeSp.toFloat()
            setTextColor(color)
            if (bold) setTypeface(typeface, Typeface.BOLD)
            setLineSpacing(dp(2).toFloat(), 1f)
        }

    fun sectionTitle(text: String): TextView = label(text.uppercase(), 11, Palette.ACCENT, true)

    fun body(text: String): TextView = label(text, 12, Palette.MUTED)

    fun primaryButton(text: String, onClick: () -> Unit): Button = Button(context).apply {
        this.text = text
        isAllCaps = false
        textSize = 14f
        setTextColor(Palette.ACCENT_DARK)
        background = rounded(Palette.ACCENT, 12f)
        setOnClickListener { onClick() }
    }

    fun secondaryButton(text: String, onClick: () -> Unit): Button = Button(context).apply {
        this.text = text
        isAllCaps = false
        textSize = 13f
        setTextColor(Palette.TEXT)
        background = rounded(Palette.SURFACE_ALT, 12f)
        setOnClickListener { onClick() }
    }

    fun toggleButton(text: String, active: Boolean, onClick: () -> Unit): Button = Button(context).apply {
        this.text = text
        isAllCaps = false
        textSize = 12f
        setTextColor(if (active) Palette.ACCENT_DARK else Palette.TEXT)
        background = rounded(if (active) Palette.ACCENT else Palette.SURFACE_ALT, 10f)
        setOnClickListener { onClick() }
    }

    fun space(heightDp: Int): View = View(context).apply {
        layoutParams = LinearLayout.LayoutParams(1, dp(heightDp))
    }

    /**
     * Horizontal progress. Indeterminate when the work is not measurable — the caller must not
     * pass a made-up fraction, and a spinner is the honest rendering of "working, length unknown".
     */
    fun progressBar(indeterminate: Boolean): android.widget.ProgressBar =
        android.widget.ProgressBar(context, null, android.R.attr.progressBarStyleHorizontal).apply {
            max = 1000
            isIndeterminate = indeterminate
            if (!indeterminate) progress = 0
            progressTintList = android.content.res.ColorStateList.valueOf(Palette.ACCENT)
            indeterminateTintList = android.content.res.ColorStateList.valueOf(Palette.ACCENT)
            layoutParams = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(6))
        }

    fun row(): LinearLayout = LinearLayout(context).apply {
        orientation = LinearLayout.HORIZONTAL
        gravity = Gravity.CENTER_VERTICAL
    }

    fun fullWidth(view: View, heightDp: Int = LinearLayout.LayoutParams.WRAP_CONTENT): View {
        view.layoutParams = LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.MATCH_PARENT,
            if (heightDp == LinearLayout.LayoutParams.WRAP_CONTENT) heightDp else dp(heightDp)
        )
        return view
    }

    /**
     * Label + slider + live value. [onChange] fires continuously while dragging so a value is
     * visible before it is applied; callers apply it to a candidate on an explicit action.
     */
    fun sliderRow(
        title: String,
        min: Double,
        max: Double,
        initial: Double,
        unit: String,
        decimals: Int = 1,
        onChange: (Double) -> Unit
    ): LinearLayout {
        val container = LinearLayout(context).apply { orientation = LinearLayout.VERTICAL }
        val header = row()
        val titleView = label(title, 12, Palette.TEXT)
        val valueView = label(formatValue(initial, unit, decimals), 12, Palette.ACCENT, true)
        header.addView(titleView, LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f))
        header.addView(valueView)
        val seek = SeekBar(context).apply {
            this.max = 1000
            progress = (((initial - min) / (max - min)) * 1000).toInt().coerceIn(0, 1000)
            setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
                override fun onProgressChanged(bar: SeekBar?, progress: Int, fromUser: Boolean) {
                    val value = min + (max - min) * progress / 1000.0
                    valueView.text = formatValue(value, unit, decimals)
                    if (fromUser) onChange(value)
                }

                override fun onStartTrackingTouch(bar: SeekBar?) {}
                override fun onStopTrackingTouch(bar: SeekBar?) {}
            })
        }
        container.addView(header)
        container.addView(seek, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(34)))
        return container
    }

    private fun formatValue(value: Double, unit: String, decimals: Int): String {
        val formatted = String.format(java.util.Locale.US, "%.${decimals}f", value)
        return if (unit.isEmpty()) formatted else "$formatted $unit"
    }
}
