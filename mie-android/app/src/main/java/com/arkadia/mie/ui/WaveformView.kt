package com.arkadia.mie.ui

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.RectF
import android.util.AttributeSet
import android.view.MotionEvent
import android.view.View
import com.arkadia.mie.core.Timing
import com.arkadia.mie.core.WaveformEnvelope

/**
 * Multitrack timeline.
 *
 * Draws a **window** of the project (`viewStartMs` … `viewStartMs + viewDurationMs`) so zoom and
 * horizontal panning are real: at a wide zoom the whole song fits, and at a close zoom a drag pans
 * across it. Each track is one lane; each lane draws its clips as separate blocks, so a split is
 * visible as two blocks, not as an unchanged waveform.
 *
 * Interaction: tap a lane selects the track and the clip under the finger, tap in the ruler seeks,
 * drag in the plot pans, and the playhead follows playback.
 */
internal class WaveformView(context: Context, attrs: AttributeSet? = null) : View(context, attrs) {

    class ClipShape(
        val id: String,
        val startMs: Double,
        val durationMs: Double,
        val sourceStartMs: Double,
        val fadeInMs: Double,
        val fadeOutMs: Double,
        val selected: Boolean
    )

    class Lane(
        val id: String,
        val name: String,
        val envelope: WaveformEnvelope,
        val clips: List<ClipShape>,
        /** Duration of the whole source asset, which is what [envelope] covers. */
        val assetDurationMs: Double,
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

    var viewStartMs: Double = 0.0
        set(value) {
            field = value.coerceIn(0.0, maxOf(0.0, totalDurationMs - viewDurationMs))
            invalidate()
        }

    var viewDurationMs: Double = 60_000.0
        set(value) {
            field = value.coerceIn(2_000.0, maxOf(2_000.0, totalDurationMs))
            invalidate()
        }

    var positionMs: Double = 0.0
        set(value) {
            field = value.coerceAtLeast(0.0)
            invalidate()
        }

    var loopStartMs: Double? = null
        set(value) {
            field = value
            invalidate()
        }

    var loopEndMs: Double? = null
        set(value) {
            field = value
            invalidate()
        }

    var bpm: Double = 120.0
        set(value) {
            field = value
            invalidate()
        }

    var beatsPerBar: Int = 4

    var markers: List<Pair<String, Double>> = emptyList()
        set(value) {
            field = value
            invalidate()
        }

    var onSeek: ((Double) -> Unit)? = null
    var onSelectLane: ((Int, String?) -> Unit)? = null

    private val backgroundPaint = Paint().apply { color = 0xFF0F1622.toInt() }
    private val lanePaint = Paint().apply { color = 0xFF161F2E.toInt() }
    private val laneSelectedPaint = Paint().apply { color = 0xFF1C3340.toInt() }
    private val clipPaint = Paint().apply { color = 0xFF0F2A33.toInt() }
    private val clipSelectedPaint = Paint().apply { color = 0xFF17424E.toInt() }
    private val waveformPaint = Paint().apply { color = 0xFF48D7C5.toInt(); strokeWidth = 1.6f }
    private val waveformMutedPaint = Paint().apply { color = 0xFF4A5568.toInt(); strokeWidth = 1.6f }
    private val centreLinePaint = Paint().apply { color = 0xFF243040.toInt(); strokeWidth = 1f }
    private val playheadPaint = Paint().apply { color = 0xFFFF7A59.toInt(); strokeWidth = 2f }
    private val rulerPaint = Paint().apply { color = 0xFF0A1119.toInt() }
    private val loopPaint = Paint().apply { color = 0x2234D399 }
    private val fadePaint = Paint().apply { color = 0x66FFD166.toInt(); strokeWidth = 2f }
    private val markerPaint = Paint().apply { color = 0xFFB9A2FF.toInt(); strokeWidth = 2f }
    private val textPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = 0xFF9AA6BC.toInt()
        textSize = dp(10f)
    }
    private val labelPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.WHITE
        textSize = dp(11f)
    }

    private val laneRect = RectF()
    private val laneHeight = dp(52f)
    private val laneGap = dp(6f)
    private val rulerHeight = dp(20f)
    private val labelWidth = dp(78f)

    private var dragStartX = 0f
    private var dragStartViewMs = 0.0
    private var dragging = false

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
        drawLoop(canvas)
        drawRuler(canvas)

        if (lanes.isEmpty()) {
            canvas.drawText("No tracks yet — add audio or record a take", labelWidth, rulerHeight + dp(24f), textPaint)
            return
        }
        var top = rulerHeight + laneGap
        lanes.forEach { lane ->
            laneRect.set(0f, top, width.toFloat(), top + laneHeight)
            canvas.drawRect(laneRect, if (lane.selected) laneSelectedPaint else lanePaint)
            drawLane(canvas, lane, top)
            val label = buildString {
                append(lane.name.take(11))
                if (lane.muted) append(" ·M")
                if (lane.soloed) append(" ·S")
            }
            canvas.drawText(label, dp(8f), top + dp(16f), labelPaint)
            canvas.drawText(
                "${lane.clips.size} clip" + if (lane.clips.size == 1) "" else "s",
                dp(8f), top + dp(30f), textPaint
            )
            top += laneHeight + laneGap
        }
        drawMarkers(canvas)
        val x = xOf(positionMs)
        if (x >= plotLeft() - 1f && x <= width) {
            canvas.drawLine(x, rulerHeight, x, height.toFloat(), playheadPaint)
        }
    }

    private fun drawLoop(canvas: Canvas) {
        val start = loopStartMs ?: return
        val end = loopEndMs ?: return
        val left = xOf(start).coerceAtLeast(plotLeft())
        val right = xOf(end)
        if (right <= plotLeft()) return
        canvas.drawRect(left, rulerHeight, right, height.toFloat(), loopPaint)
    }

    private fun drawRuler(canvas: Canvas) {
        val steps = 4
        for (step in 0..steps) {
            val fraction = step.toFloat() / steps
            val x = plotLeft() + plotWidth() * fraction
            canvas.drawLine(x, rulerHeight - dp(5f), x, rulerHeight, centreLinePaint)
            val timeMs = viewStartMs + viewDurationMs * fraction
            val label = "${formatTime(timeMs)} · ${Timing.positionLabel(timeMs, bpm, beatsPerBar)}"
            val textWidth = textPaint.measureText(label)
            canvas.drawText(label, (x - textWidth / 2).coerceAtLeast(plotLeft() - dp(34f)), rulerHeight - dp(6f), textPaint)
        }
    }

    private fun drawLane(canvas: Canvas, lane: Lane, top: Float) {
        val mid = top + laneHeight / 2f
        canvas.drawLine(plotLeft(), mid, plotLeft() + plotWidth(), mid, centreLinePaint)
        val envelope = lane.envelope
        if (envelope.buckets == 0 || lane.assetDurationMs <= 0.0) return
        val paint = if (lane.muted) waveformMutedPaint else waveformPaint
        val amplitude = laneHeight / 2f - dp(4f)
        for (clip in lane.clips) {
            val left = xOf(clip.startMs)
            val right = xOf(clip.startMs + clip.durationMs)
            if (right < plotLeft() || left > width) continue
            val visibleLeft = left.coerceAtLeast(plotLeft())
            val visibleRight = right.coerceAtMost(width.toFloat())
            if (visibleRight <= visibleLeft) continue
            canvas.drawRect(
                visibleLeft, top + dp(2f), visibleRight, top + laneHeight - dp(2f),
                if (clip.selected) clipSelectedPaint else clipPaint
            )
            // The envelope covers the whole source asset; each clip reads the slice it owns.
            val firstBucket = (envelope.buckets * (clip.sourceStartMs / lane.assetDurationMs)).toInt()
                .coerceIn(0, envelope.buckets - 1)
            val buckets = (envelope.buckets * (clip.durationMs / lane.assetDurationMs)).toInt().coerceAtLeast(1)
            for (b in 0 until buckets) {
                val bucket = firstBucket + b
                if (bucket < 0 || bucket >= envelope.buckets) break
                val x = visibleLeft + (visibleRight - visibleLeft) * b / buckets
                val min = envelope.min[bucket].coerceIn(-1f, 1f) * amplitude
                val max = envelope.max[bucket].coerceIn(-1f, 1f) * amplitude
                canvas.drawLine(x, mid - max, x, mid - min + 0.6f, paint)
            }
            if (clip.fadeInMs > 0.0) {
                val fadeX = xOf(clip.startMs + clip.fadeInMs)
                canvas.drawLine(visibleLeft, mid - amplitude, fadeX, mid, fadePaint)
            }
            if (clip.fadeOutMs > 0.0) {
                val fadeX = xOf(clip.startMs + clip.durationMs - clip.fadeOutMs)
                canvas.drawLine(fadeX, mid, visibleRight, mid - amplitude, fadePaint)
            }
        }
    }

    private fun drawMarkers(canvas: Canvas) {
        for ((name, atMs) in markers) {
            val x = xOf(atMs)
            if (x < plotLeft() || x > width) continue
            canvas.drawLine(x, rulerHeight, x, height.toFloat(), markerPaint)
            canvas.drawText(name.take(10), x + dp(2f), rulerHeight + dp(10f), textPaint)
        }
    }

    override fun onTouchEvent(event: MotionEvent): Boolean {
        when (event.actionMasked) {
            MotionEvent.ACTION_DOWN -> {
                dragStartX = event.x
                dragStartViewMs = viewStartMs
                dragging = false
                return true
            }
            MotionEvent.ACTION_MOVE -> {
                val dx = event.x - dragStartX
                if (kotlin.math.abs(dx) > dp(6f)) dragging = true
                if (dragging) {
                    val msPerPx = viewDurationMs / plotWidth()
                    viewStartMs = dragStartViewMs - dx * msPerPx
                }
                return true
            }
            MotionEvent.ACTION_UP -> {
                if (!dragging) {
                    performClick()
                    handleTap(event.x, event.y)
                }
                return true
            }
        }
        return true
    }

    private fun handleTap(x: Float, y: Float) {
        var top = rulerHeight + laneGap
        lanes.forEachIndexed { index, lane ->
            if (y >= top && y <= top + laneHeight) {
                val timeMs = timeOf(x)
                val clip = lane.clips.firstOrNull { timeMs >= it.startMs && timeMs <= it.startMs + it.durationMs }
                onSelectLane?.invoke(index, clip?.id)
                return
            }
            top += laneHeight + laneGap
        }
        if (y <= rulerHeight || x > plotLeft()) onSeek?.invoke(timeOf(x).coerceAtLeast(0.0))
    }

    override fun performClick(): Boolean {
        super.performClick()
        return true
    }

    private fun plotLeft(): Float = labelWidth
    private fun plotWidth(): Float = (width - plotLeft() - dp(6f)).coerceAtLeast(1f)
    private fun xOf(timeMs: Double): Float =
        plotLeft() + ((timeMs - viewStartMs) / viewDurationMs * plotWidth()).toFloat()

    private fun timeOf(x: Float): Double =
        viewStartMs + ((x - plotLeft()) / plotWidth()).coerceIn(0f, 1f) * viewDurationMs

    private fun formatTime(ms: Double): String {
        val totalSeconds = (ms / 1000.0).toInt()
        return "%d:%02d".format(totalSeconds / 60, totalSeconds % 60)
    }

    private fun dp(value: Float): Float = value * resources.displayMetrics.density
}
