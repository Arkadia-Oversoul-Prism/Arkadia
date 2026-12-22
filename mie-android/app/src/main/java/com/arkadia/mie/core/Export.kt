package com.arkadia.mie.core

/**
 * Public export: where a finished master goes, what it is called, and how we know it is really
 * there.
 *
 * The engine cannot touch Android's storage APIs, so it owns the parts that decide *what* is
 * published — destination naming, collision-safe file names, the publish state machine, the
 * verification rules and the history — and the app layer owns the platform calls. That split is
 * what makes the acceptance-critical behaviour testable without a device.
 */

/** Where the artist wants the master to land. */
internal enum class ExportDestination(val relativePath: String, val label: String) {
    MUSIC("Music/MIE Studio", "Music/MIE Studio"),
    DOWNLOADS("Download/MIE Studio", "Downloads/MIE Studio"),
    /** The artist picks the folder with the system file picker (Storage Access Framework). */
    CHOOSE("", "Choose a folder…");

    val isPublic: Boolean get() = this != CHOOSE
}

internal enum class ExportFormat(val label: String, val extension: String, val mimeType: String) {
    WAV_PCM16("WAV · 16-bit PCM", "wav", "audio/wav")
}

/**
 * Publish state. An export is only [PUBLISHED] after the bytes have been written, read back and
 * verified *and* the platform row has been made visible. Anything else is a failure, and a
 * failure never leaves a history entry that looks like a finished export.
 */
internal enum class ExportState { PLANNED, WRITING, VERIFYING, PUBLISHING, PUBLISHED, FAILED }

internal object ExportNaming {
    private val ILLEGAL = Regex("""[\\/:*?"<>|\u0000-\u001f]""")

    /** Trims a name to something every filesystem and media scanner accepts. */
    fun sanitise(raw: String, extension: String = "wav", maxLength: Int = 96): String {
        val base = raw.trim()
            .replace(ILLEGAL, "-")
            .replace(Regex("""\s+"""), " ")
            .trim('.', ' ')
            .ifBlank { "MIE Studio master" }
        val room = (maxLength - extension.length - 1).coerceAtLeast(8)
        val trimmed = if (base.length > room) base.substring(0, room).trimEnd('.', ' ') else base
        return "$trimmed.$extension"
    }

    /**
     * A name no other export in the destination uses. [taken] is compared case-insensitively
     * because the media store and most file systems treat "Take.wav" and "take.wav" as the same
     * file, and a silent overwrite of someone else's master is not acceptable.
     */
    fun unique(desired: String, taken: Collection<String>): String {
        val used = taken.map { it.lowercase() }.toHashSet()
        if (desired.lowercase() !in used) return desired
        val dot = desired.lastIndexOf('.')
        val stem = if (dot > 0) desired.substring(0, dot) else desired
        val extension = if (dot > 0) desired.substring(dot) else ""
        var index = 2
        while (true) {
            val candidate = "$stem ($index)$extension"
            if (candidate.lowercase() !in used) return candidate
            index++
        }
    }

    /** `Artist - Title` style stem built from what the project actually knows. */
    fun stemFor(projectName: String, versionId: String): String =
        if (projectName.isBlank()) "MIE Studio $versionId" else "$projectName $versionId"
}

/** Result of reading a written file back before it is published. */
internal data class ExportVerification(
    val ok: Boolean,
    val bytes: Long,
    val frames: Int,
    val sampleRate: Int,
    val channels: Int,
    val durationMs: Double,
    val reason: String? = null
)

internal object ExportVerifier {
    /**
     * Verifies a finished file the way a listener would experience it: the header parses, the
     * declared data length matches the bytes actually present, and there is audio in it. A
     * truncated or header-only file is rejected, so a failed write cannot masquerade as a master.
     */
    fun verify(file: java.io.File): ExportVerification {
        if (!file.isFile) return ExportVerification(false, 0, 0, 0, 0, 0.0, "the file does not exist")
        val bytes = file.length()
        if (bytes <= WavCodec.HEADER_BYTES) {
            return ExportVerification(false, bytes, 0, 0, 0, 0.0, "the file holds no audio")
        }
        val shape = try {
            WavCodec.inspectHeader(file)
        } catch (e: AudioFormatException) {
            return ExportVerification(false, bytes, 0, 0, 0, 0.0, e.message ?: "the WAV header could not be read")
        } catch (e: java.io.IOException) {
            return ExportVerification(false, bytes, 0, 0, 0, 0.0, "the file could not be read back: ${e.message}")
        }
        val expected = WavCodec.HEADER_BYTES.toLong() + shape.dataBytes
        if (bytes < expected) {
            return ExportVerification(
                false, bytes, shape.frames, shape.sampleRate, shape.channels, shape.durationMs(),
                "the file is ${expected - bytes} bytes shorter than its header declares"
            )
        }
        if (shape.frames <= 0) {
            return ExportVerification(false, bytes, 0, shape.sampleRate, shape.channels, 0.0, "the file declares zero frames")
        }
        return ExportVerification(true, bytes, shape.frames, shape.sampleRate, shape.channels, shape.durationMs())
    }
}

/**
 * The export history the studio shows and the record the project keeps. It is append-only in
 * normal use: a published export is never rewritten, and a failed attempt is recorded as failed
 * rather than dropped, so the artist can see that it happened and why.
 */
internal object ExportHistory {
    const val CAP = 50

    fun append(existing: List<ExportRecord>, record: ExportRecord): List<ExportRecord> {
        val next = existing + record
        return if (next.size <= CAP) next else next.takeLast(CAP)
    }

    fun published(records: List<ExportRecord>): List<ExportRecord> = records.filter { it.isPublished }

    fun mostRecent(records: List<ExportRecord>): ExportRecord? = records.lastOrNull { it.isPublished }

    /** Names already used in a destination, so a new export cannot overwrite them. */
    fun namesIn(records: List<ExportRecord>, destination: ExportDestination): List<String> =
        records.filter { it.destination == destination.name && it.fileName.isNotBlank() }.map { it.fileName }
}
