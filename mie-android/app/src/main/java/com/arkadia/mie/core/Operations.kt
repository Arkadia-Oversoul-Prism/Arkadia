package com.arkadia.mie.core

import java.io.File

/**
 * Long-running work in MIE Studio (import, analysis, render) is reported through an explicit
 * stage machine so the UI can say what is actually happening, show a percentage only when one
 * is measurable, and offer cancellation where it is safe.
 *
 * These types are pure Kotlin so the transitions, the journal and the memory budget are all
 * exercised by JVM unit tests rather than by tapping a device.
 */

internal enum class OperationKind { IMPORT, ANALYSIS, RENDER }

internal enum class ImportStage(val label: String) {
    PICKING("Waiting for you to choose a file"),
    READING("Reading the selected file"),
    DECODING("Decoding audio"),
    COPYING("Copying the original into the project"),
    SAVING("Saving track metadata"),
    WAVEFORM_PREPARATION("Preparing the waveform"),
    COMPLETE("Import complete"),
    FAILED("Import failed")
}

internal enum class AnalysisStage(val label: String) {
    QUEUED("Analysis queued"),
    ANALYZING("Measuring the take"),
    COMPLETE("Analysis complete"),
    FAILED("Analysis failed")
}

internal enum class RenderStage(val label: String) {
    QUEUED("Render queued"),
    PREPARING("Preparing the source"),
    PROCESSING("Applying the chain"),
    VERIFYING("Verifying the rendered file"),
    SAVING("Saving the candidate version"),
    COMPLETE("Candidate ready"),
    FAILED("Render failed")
}

/**
 * One progress report. [fraction] is null when the work is not measurable, which the UI must
 * render as indeterminate progress rather than inventing a percentage.
 */
internal data class OperationProgress(
    val kind: OperationKind,
    val stage: String,
    val message: String,
    val fraction: Double?,
    val elapsedMs: Long = 0L
) {
    companion object {
        fun import(stage: ImportStage, message: String, fraction: Double? = null, elapsedMs: Long = 0L) =
            OperationProgress(OperationKind.IMPORT, stage.name, message, fraction?.coerceIn(0.0, 1.0), elapsedMs)

        fun analysis(stage: AnalysisStage, message: String, fraction: Double? = null, elapsedMs: Long = 0L) =
            OperationProgress(OperationKind.ANALYSIS, stage.name, message, fraction?.coerceIn(0.0, 1.0), elapsedMs)

        fun render(stage: RenderStage, message: String, fraction: Double? = null, elapsedMs: Long = 0L) =
            OperationProgress(OperationKind.RENDER, stage.name, message, fraction?.coerceIn(0.0, 1.0), elapsedMs)
    }
}

/**
 * Single-flight guard for work that must not run twice at once (import is the case that
 * matters: two picker results would copy the same file into the project twice).
 *
 * It is a plain object rather than a flag inside an Activity so the rule is exercised by a
 * unit test instead of only by tapping quickly on a device.
 */
internal class OperationGate(private val label: String) {

    private var running = false

    @Synchronized
    fun tryStart(): Boolean {
        if (running) return false
        running = true
        return true
    }

    @Synchronized
    fun finish() {
        running = false
    }

    val isRunning: Boolean
        @Synchronized get() = running

    val busyMessage: String get() = "An $label is already running · wait for it to finish or cancel it"
}

/** Thrown when the user cancels an operation. Callers report it as cancelled, never as failed. */
internal class OperationCancelled(message: String = "Cancelled by the user") : Exception(message)

/** Cooperative cancellation shared between a UI action and the worker running the operation. */
internal class Cancellation {
    @Volatile
    private var cancelled = false

    val isCancelled: Boolean get() = cancelled

    fun cancel() {
        cancelled = true
    }

    fun check() {
        if (cancelled) throw OperationCancelled()
    }
}

/**
 * A record of work that was started and has not been reported as finished.
 *
 * Written before the work begins and cleared when it completes, so a process death or an
 * activity teardown leaves an honest trace. A record that is still present when the project is
 * next opened means the operation was interrupted — it is reported as interrupted, never as a
 * success.
 */
internal data class OperationRecord(
    val kind: OperationKind,
    val projectId: String,
    val trackId: String?,
    val detail: String,
    val startedAt: Long
) {
    fun toJson(): Map<String, Any?> = mapOf(
        "kind" to kind.name,
        "projectId" to projectId,
        "trackId" to trackId,
        "detail" to detail,
        "startedAt" to startedAt
    )

    companion object {
        fun fromJson(value: Any?): OperationRecord? {
            val map = Json.objectOrNull(value) ?: return null
            val kind = runCatching { OperationKind.valueOf(Json.string(map, "kind")) }.getOrNull() ?: return null
            return OperationRecord(
                kind = kind,
                projectId = Json.string(map, "projectId"),
                trackId = Json.stringOrNull(map, "trackId"),
                detail = Json.string(map, "detail", ""),
                startedAt = Json.long(map, "startedAt", 0L)
            )
        }
    }
}

/** Single-record journal for the operation currently in flight for one project. */
internal class OperationJournal(private val file: File) {

    fun begin(kind: OperationKind, projectId: String, trackId: String?, detail: String, now: Long = System.currentTimeMillis()): OperationRecord {
        val record = OperationRecord(kind, projectId, trackId, detail, now)
        write(record)
        return record
    }

    fun current(): OperationRecord? = try {
        if (!file.isFile) null else OperationRecord.fromJson(Json.parse(file.readText()))
    } catch (_: Exception) {
        // A corrupt journal must not break the screen it protects; treat it as absent.
        null
    }

    /** Reads the record and removes it, so the same interruption is reported once. */
    fun takeInterrupted(): OperationRecord? {
        val record = current()
        clear()
        return record
    }

    fun clear() {
        runCatching { if (file.exists()) file.delete() }
    }

    private fun write(record: OperationRecord) {
        file.parentFile?.mkdirs()
        val temp = File(file.parentFile, "${file.name}.tmp")
        temp.writeText(Json.encode(record.toJson()))
        if (file.exists() && !file.delete()) throw java.io.IOException("Could not replace the operation journal")
        if (!temp.renameTo(file)) throw java.io.IOException("Could not commit the operation journal")
    }
}

/**
 * How much audio a device can hold in memory at once.
 *
 * Every value here is bytes of planar float audio (`frames * channels * 4`). The render path
 * needs the source and the processed output live at the same time; the analyser additionally
 * builds a K-weighted copy. Those are the multipliers [renderPeakBytes] and [analyzePeakBytes]
 * model, and they are the numbers the store refuses to exceed instead of letting the process
 * die with an OutOfMemoryError that no `catch (Exception)` can report.
 */
internal object AudioBudget {

    const val BYTES_PER_SAMPLE = 4

    /** Fraction of the heap an operation may plan to use; the rest is headroom for the UI and GC. */
    const val HEAP_FRACTION = 0.6

    fun audioBytes(frames: Int, channels: Int): Long = frames.toLong() * channels * BYTES_PER_SAMPLE

    /** Source plus the chain's working copy, both live until the candidate is written. */
    fun renderPeakBytes(frames: Int, channels: Int): Long = audioBytes(frames, channels) * 2

    /** The analyser keeps the buffer and a K-weighted copy (the mono mix is folded into slack). */
    fun analyzePeakBytes(frames: Int, channels: Int): Long = audioBytes(frames, channels) * 2

    fun budgetFor(maxHeapBytes: Long): Long = (maxHeapBytes * HEAP_FRACTION).toLong().coerceAtLeast(32L * 1024 * 1024)

    fun fits(requiredBytes: Long, budgetBytes: Long): Boolean = requiredBytes <= budgetBytes

    /** Longest take (in whole frames) whose render peak fits the budget, per channel count. */
    fun maxFrames(budgetBytes: Long, channels: Int): Int {
        val perFrame = channels.toLong() * BYTES_PER_SAMPLE * 2
        if (perFrame <= 0) return 0
        return (budgetBytes / perFrame).coerceAtMost(Int.MAX_VALUE.toLong()).toInt()
    }

    fun maxSeconds(budgetBytes: Long, channels: Int, sampleRate: Int): Int {
        if (sampleRate <= 0) return 0
        return (maxFrames(budgetBytes, channels) / sampleRate)
    }

    fun describe(bytes: Long): String {
        val mb = bytes / (1024.0 * 1024.0)
        // Locale-independent on purpose: this text is also asserted by tests and shown next to
        // numbers the artist compares with other tools.
        return if (mb >= 100) "${kotlin.math.round(mb).toLong()} MB" else String.format(java.util.Locale.US, "%.1f MB", mb)
    }

    /** Plain-language refusal, naming what fits on this device rather than just what failed. */
    fun refusal(durationMs: Double, channels: Int, sampleRate: Int, requiredBytes: Long, budgetBytes: Long): String {
        val minutes = (durationMs / 60000.0)
        val limit = maxSeconds(budgetBytes, channels, sampleRate)
        val limitText = if (limit >= 60) "${limit / 60} min ${limit % 60} s" else "$limit s"
        return "This take is ${String.format(java.util.Locale.US, "%.1f", minutes)} min and needs about ${describe(requiredBytes)} of " +
            "memory to render; this device can safely render about $limitText of " +
            "${channels}-channel audio at ${sampleRate} Hz. Trim the take or split it into shorter parts."
    }
}
