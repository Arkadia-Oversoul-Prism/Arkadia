package com.arkadia.mie.ui

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.RectF
import android.util.AttributeSet
import android.view.MotionEvent
import android.view.View
import com.arkadia.mie.core.WaveformEnvelope

/**
 * Timeline view: one lane per track, drawn from real min/max waveform envelopes.
 *
 * Tapping a lane selects that track; tapping elsewhere seeks the playhead to that time, which
 * is the interaction a phone-sized editor can support without a scrub bar per track.
 */
internal class WaveformView(context: Context, attrs: AttributeSet? = null) : View(context, attrs) {

    class Lane(
        val name: String,
        val envelope: WaveformEnvelope,
        val offsetMs: Double,
        val durationMs: Double,
        val muted: Boolean,
        val soloed: Boolean,
        val selected: Boolean
    )

    var lanes: List<Lane> = emptyList()
        set(value) {
            field = value
            requestLayout()
            invalidate()
        }

    var totalDurationMs: Double = 0.0
        set(value) {
            field = maxOf(0.0, value)
            invalidate()
        }

    var positionMs: Double = 0.0
        set(value) {
            field = value.coerceIn(0.0, maxOf(totalDurationMs, 0.0))
            invalidate()
        }

    var onSeek: ((Double) -> Unit)? = null
    var onSelectTrack: ((Int) -> Unit)? = null

    private val backgroundPaint = Paint().apply { color = 0xFF0F1622.toInt() }
    private val lanePaint = Paint().apply { color = 0xFF161F2E.toInt() }
    private val laneSelectedPaint = Paint().apply { color = 0xFF1C3340.toInt() }
    private val waveformPaint = Paint().apply { color = 0xFF48D7C5.toInt(); strokeWidth = 1.6f }
    private val waveformMutedPaint = Paint().apply { color = 0xFF4A5568.toInt(); strokeWidth = 1.6f }
    private val centreLinePaint = Paint().apply { color = 0xFF243040.toInt(); strokeWidth = 1f }
    private val playheadPaint = Paint().apply { color = 0xFFFF7A59.toInt(); strokeWidth = 2f }
    private val rulerPaint = Paint().apply { color = 0xFF0A1119.toInt() }
    private val textPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = 0xFF9AA6BC.toInt()
        textSize = dp(10f)
    }
    private val labelPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.WHITE
        textSize = dp(11f)
    }

    private val laneRect = RectF()
    private val laneHeight = dp(46f)
    private val laneGap = dp(6f)
    private val rulerHeight = dp(18f)
    private val labelWidth = dp(78f)

    init {
        setBackgroundColor(0xFF0F1622.toInt())
    }

    override fun onMeasure(widthMeasureSpec: Int, heightMeasureSpec: Int) {
        val width = MeasureSpec.getSize(widthMeasureSpec)
        val laneCount = lanes.size.coerceAtLeast(1)
        val desired = (rulerHeight + laneCount * (laneHeight + laneGap) + laneGap).toInt()
        setMeasuredDimension(width, resolveSize(desired, heightMeasureSpec))
    }

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)
        canvas.drawRect(0f, 0f, width.toFloat(), height.toFloat(), backgroundPaint)
        canvas.drawRect(0f, 0f, width.toFloat(), rulerHeight, rulerPaint)
        drawRuler(canvas)

        if (lanes.isEmpty()) {
            canvas.drawText("No tracks yet — import a file or record a take", labelWidth, rulerHeight + dp(24f), textPaint)
            return
        }
        val duration = if (totalDurationMs > 0) totalDurationMs else 1.0
        val plotLeft = labelWidth
        val plotWidth = (width - plotLeft - dp(6f)).coerceAtLeast(1f)
        var top = rulerHeight + laneGap
        lanes.forEach { lane ->
            laneRect.set(0f, top, width.toFloat(), top + laneHeight)
            canvas.drawRect(laneRect, if (lane.selected) laneSelectedPaint else lanePaint)
            drawLane(canvas, lane, plotLeft, plotWidth, top, duration)
            val label = buildString {
                append(lane.name.take(12))
                if (lane.muted) append(" ·M")
                if (lane.soloed) append(" ·S")
            }
            canvas.drawText(label, dp(8f), top + dp(16f), labelPaint)
            canvas.drawText(formatTime(lane.durationMs), dp(8f), top + dp(30f), textPaint)
            top += laneHeight + laneGap
        }
        val playheadX = plotLeft + (positionMs / duration * plotWidth).toFloat()
        canvas.drawLine(playheadX, rulerHeight, playheadX, height.toFloat(), playheadPaint)
    }

    private fun drawRuler(canvas: Canvas) {
        val duration = if (totalDurationMs > 0) totalDurationMs else 0.0
        val plotLeft = labelWidth
        val plotWidth = (width - plotLeft - dp(6f)).coerceAtLeast(1f)
        val steps = 4
        for (step in 0..steps) {
            val fraction = step.toFloat() / steps
            val x = plotLeft + plotWidth * fraction
            canvas.drawLine(x, rulerHeight - dp(5f), x, rulerHeight, centreLinePaint)
            val label = formatTime(duration * fraction)
            val textWidth = textPaint.measureText(label)
            canvas.drawText(label, (x - textWidth / 2).coerceAtLeast(plotLeft - dp(24f)), rulerHeight - dp(6f), textPaint)
        }
    }

    private fun drawLane(
        canvas: Canvas,
        lane: Lane,
        plotLeft: Float,
        plotWidth: Float,
        top: Float,
        totalDuration: Double
    ) {
        val mid = top + laneHeight / 2f
        canvas.drawLine(plotLeft, mid, plotLeft + plotWidth, mid, centreLinePaint)
        val envelope = lane.envelope
        if (envelope.buckets == 0 || totalDuration <= 0.0) return
        val startFraction = (lane.offsetMs / totalDuration).coerceIn(0.0, 1.0)
        val endFraction = ((lane.offsetMs + lane.durationMs) / totalDuration).coerceIn(0.0, 1.0)
        val laneLeft = plotLeft + (plotWidth * startFraction).toFloat()
        val laneRight = plotLeft + (plotWidth * endFraction).toFloat()
        if (laneRight <= laneLeft) return
        val paint = if (lane.muted) waveformMutedPaint else waveformPaint
        val amplitude = laneHeight / 2f - dp(4f)
        for (bucket in 0 until envelope.buckets) {
            val x = laneLeft + (laneRight - laneLeft) * bucket / envelope.buckets
            val min = envelope.min[bucket].coerceIn(-1f, 1f) * amplitude
            val max = envelope.max[bucket].coerceIn(-1f, 1f) * amplitude
            canvas.drawLine(x, mid - max, x, mid - min + 0.6f, paint)
        }
    }

    override fun onTouchEvent(event: MotionEvent): Boolean {
        if (event.action == MotionEvent.ACTION_DOWN) {
            var top = rulerHeight + laneGap
            lanes.forEachIndexed { index, _ ->
                if (event.y >= top && event.y <= top + laneHeight) {
                    performClick()
                    onSelectTrack?.invoke(index)
                    return true
                }
                top += laneHeight + laneGap
            }
            val plotLeft = labelWidth
            val plotWidth = (width - plotLeft - dp(6f)).coerceAtLeast(1f)
            if (totalDurationMs > 0 && event.x > plotLeft) {
                performClick()
                val fraction = ((event.x - plotLeft) / plotWidth).coerceIn(0f, 1f)
                onSeek?.invoke(totalDurationMs * fraction)
            }
            return true
        }
        return true
    }

    override fun performClick(): Boolean {
        super.performClick()
        return true
    }

    private fun formatTime(ms: Double): String {
        val totalSeconds = (ms / 1000.0).toInt()
        val minutes = totalSeconds / 60
        val seconds = totalSeconds % 60
        val tenths = ((ms % 1000) / 100).toInt()
        return "%d:%02d.%d".format(minutes, seconds, tenths)
    }

    private fun dp(value: Float): Float = value * resources.displayMetrics.density
}
