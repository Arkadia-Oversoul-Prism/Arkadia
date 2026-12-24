package com.arkadia.mie.core

import java.util.UUID

internal object Ids {
    fun newId(prefix: String): String = "$prefix-${UUID.randomUUID().toString().replace("-", "").substring(0, 16)}"
}

internal enum class TrackKind { IMPORTED, RECORDED }

/**
 * A source asset. [sha256] is recorded when the asset is created and re-checked by
 * [ProjectStore.verifyAssets]; the engine never opens an asset for writing.
 */
internal data class Asset(
    val id: String,
    val fileName: String,
    val displayName: String,
    val sha256: String,
    val bytes: Long,
    val sampleRate: Int,
    val channels: Int,
    val durationMs: Double,
    val createdAt: Long,
    /**
     * PCM copy the engine reads. For a WAV import this is the original itself (the codec
     * handles every PCM depth); for a compressed import it is a decoded working copy, because
     * the original bytes must stay exactly as imported.
     */
    val workFileName: String = fileName,
    val workSha256: String = sha256
) {
    fun toJson(): Map<String, Any?> = mapOf(
        "id" to id,
        "fileName" to fileName,
        "displayName" to displayName,
        "sha256" to sha256,
        "bytes" to bytes,
        "sampleRate" to sampleRate,
        "channels" to channels,
        "durationMs" to durationMs,
        "createdAt" to createdAt,
        "workFileName" to workFileName,
        "workSha256" to workSha256
    )

    companion object {
        fun fromJson(map: Map<String, Any?>): Asset = Asset(
            id = Json.string(map, "id"),
            fileName = Json.string(map, "fileName"),
            displayName = Json.string(map, "displayName"),
            sha256 = Json.string(map, "sha256"),
            bytes = Json.long(map, "bytes", 0),
            sampleRate = Json.int(map, "sampleRate", 0),
            channels = Json.int(map, "channels", 0),
            durationMs = Json.double(map, "durationMs", 0.0),
            createdAt = Json.long(map, "createdAt", 0),
            workFileName = Json.string(map, "workFileName", Json.string(map, "fileName")),
            workSha256 = Json.string(map, "workSha256", Json.string(map, "sha256"))
        )
    }
}

/**
 * A window of a source asset placed on the timeline. Clips are the editing unit: moving,
 * trimming, splitting, duplicating and fading all produce new [Clip] values inside a new
 * [Project], and the asset itself is never touched.
 */
internal data class Clip(
    val id: String,
    val name: String,
    val startMs: Double = 0.0,
    val sourceStartMs: Double = 0.0,
    val sourceEndMs: Double,
    val gainDb: Double = 0.0,
    val fadeInMs: Double = 0.0,
    val fadeOutMs: Double = 0.0
) {
    val durationMs: Double get() = (sourceEndMs - sourceStartMs).coerceAtLeast(0.0)
    val endMs: Double get() = startMs + durationMs

    fun toJson(): Map<String, Any?> = mapOf(
        "id" to id,
        "name" to name,
        "startMs" to startMs,
        "sourceStartMs" to sourceStartMs,
        "sourceEndMs" to sourceEndMs,
        "gainDb" to gainDb,
        "fadeInMs" to fadeInMs,
        "fadeOutMs" to fadeOutMs
    )

    companion object {
        fun fromJson(map: Map<String, Any?>): Clip = Clip(
            id = Json.string(map, "id", Ids.newId("clip")),
            name = Json.string(map, "name", "Clip"),
            startMs = Json.double(map, "startMs", 0.0),
            sourceStartMs = Json.double(map, "sourceStartMs", 0.0),
            sourceEndMs = Json.double(map, "sourceEndMs", Json.double(map, "trimEndMs", 0.0)),
            gainDb = Json.double(map, "gainDb", 0.0),
            fadeInMs = Json.double(map, "fadeInMs", 0.0),
            fadeOutMs = Json.double(map, "fadeOutMs", 0.0)
        )

        /** The single clip a version-1 track is migrated into. */
        fun legacy(
            name: String,
            offsetMs: Double,
            trimStartMs: Double,
            trimEndMs: Double?,
            assetDurationMs: Double
        ): Clip = Clip(
            id = Ids.newId("clip"),
            name = name,
            startMs = offsetMs,
            sourceStartMs = trimStartMs.coerceAtLeast(0.0),
            sourceEndMs = (trimEndMs ?: assetDurationMs).coerceAtLeast(trimStartMs)
        )
    }
}

internal data class Track(
    val id: String,
    val name: String,
    val assetId: String,
    val kind: TrackKind,
    val clips: List<Clip> = emptyList(),
    val gainDb: Double = 0.0,
    val pan: Double = 0.0,
    val muted: Boolean = false,
    val soloed: Boolean = false,
    val color: Int = 0,
    val effects: List<EffectSetting> = emptyList(),
    val addedAt: Long = 0L
) {
    val primaryClip: Clip? get() = clips.minByOrNull { it.startMs }

    /** Timeline position of the earliest clip. Kept for callers that treat a track as one clip. */
    val offsetMs: Double get() = primaryClip?.startMs ?: 0.0
    val trimStartMs: Double get() = primaryClip?.sourceStartMs ?: 0.0
    val trimEndMs: Double? get() = primaryClip?.sourceEndMs
    val endMs: Double get() = clips.maxOfOrNull { it.endMs } ?: 0.0
    val durationMs: Double get() = clips.sumOf { it.durationMs }

    fun clip(id: String): Clip? = clips.firstOrNull { it.id == id }

    fun withClip(updated: Clip): Track = copy(clips = clips.map { if (it.id == updated.id) updated else it })

    fun toJson(): Map<String, Any?> = mapOf(
        "id" to id,
        "name" to name,
        "assetId" to assetId,
        "kind" to kind.name,
        "clips" to clips.map { it.toJson() },
        "gainDb" to gainDb,
        "pan" to pan,
        "muted" to muted,
        "soloed" to soloed,
        "color" to color,
        "effects" to effects.map { it.toJson() },
        "addedAt" to addedAt
    )

    companion object {
        fun fromJson(map: Map<String, Any?>, assetDurationMs: Double): Track {
            val name = Json.string(map, "name", "Track")
            val clips = Json.asArray(map["clips"] ?: emptyList<Any?>())
                .mapNotNull { Json.objectOrNull(it) }
                .map { Clip.fromJson(it) }
                .ifEmpty {
                    // Version-1 project: one clip built from the track's offset/trim window.
                    listOf(
                        Clip.legacy(
                            name = name,
                            offsetMs = Json.double(map, "offsetMs", 0.0),
                            trimStartMs = Json.double(map, "trimStartMs", 0.0),
                            trimEndMs = Json.doubleOrNull(map, "trimEndMs"),
                            assetDurationMs = assetDurationMs
                        )
                    )
                }
            return Track(
                id = Json.string(map, "id"),
                name = name,
                assetId = Json.string(map, "assetId"),
                kind = runCatching { TrackKind.valueOf(Json.string(map, "kind", "IMPORTED")) }.getOrDefault(TrackKind.IMPORTED),
                clips = clips,
                gainDb = Json.double(map, "gainDb", 0.0),
                pan = Json.double(map, "pan", 0.0),
                muted = Json.boolean(map, "muted", false),
                soloed = Json.boolean(map, "soloed", false),
                color = Json.int(map, "color", 0),
                effects = Json.asArray(map["effects"] ?: emptyList<Any?>()).mapNotNull { EffectSetting.fromJson(it) },
                addedAt = Json.long(map, "addedAt", 0L)
            )
        }
    }
}

/** Master bus state. Kept separate from per-track mixing so it can be rendered alone. */
internal data class MasterSettings(
    val gainDb: Double = 0.0,
    val limiterCeilingDb: Double = -1.0
) {
    fun toJson(): Map<String, Any?> = mapOf("gainDb" to gainDb, "limiterCeilingDb" to limiterCeilingDb)

    companion object {
        fun fromJson(value: Any?): MasterSettings {
            val map = Json.objectOrNull(value) ?: return MasterSettings()
            return MasterSettings(
                gainDb = Json.double(map, "gainDb", 0.0),
                limiterCeilingDb = Json.double(map, "limiterCeilingDb", -1.0)
            )
        }
    }
}

/** A named position in the song: intro, verse, chorus, bridge, outro, or anything else. */
internal data class Marker(val id: String, val name: String, val atMs: Double) {
    fun toJson(): Map<String, Any?> = mapOf("id" to id, "name" to name, "atMs" to atMs)

    companion object {
        fun fromJson(value: Any?): Marker? {
            val map = Json.objectOrNull(value) ?: return null
            return Marker(
                id = Json.string(map, "id", Ids.newId("marker")),
                name = Json.string(map, "name", "Section"),
                atMs = Json.double(map, "atMs", 0.0)
            )
        }
    }
}

internal enum class VersionState { PENDING, ACCEPTED, REJECTED }

/**
 * One export attempt. [state] is the publish state, not an intention: only a record that reached
 * [ExportState.PUBLISHED] counts as a finished export, and a failed attempt is kept so the artist
 * can see that it happened and why.
 */
internal data class ExportRecord(
    val fileName: String,
    val bytes: Long,
    val sha256: String,
    val exportedAt: Long,
    val clampedSamples: Int,
    val destination: String = "MUSIC",
    val uri: String? = null,
    val displayPath: String = "",
    val format: String = ExportFormat.WAV_PCM16.label,
    val durationMs: Double = 0.0,
    val sampleRate: Int = 0,
    val channels: Int = 0,
    val verified: Boolean = true,
    val state: String = ExportState.PUBLISHED.name,
    val detail: String? = null
) {
    val isPublished: Boolean get() = state == ExportState.PUBLISHED.name

    val destinationLabel: String
        get() = runCatching { ExportDestination.valueOf(destination) }.getOrNull()?.label
            ?: displayPath.ifBlank { "App storage" }

    fun toJson(): Map<String, Any?> = mapOf(
        "fileName" to fileName,
        "bytes" to bytes,
        "sha256" to sha256,
        "exportedAt" to exportedAt,
        "clampedSamples" to clampedSamples,
        "destination" to destination,
        "uri" to uri,
        "displayPath" to displayPath,
        "format" to format,
        "durationMs" to durationMs,
        "sampleRate" to sampleRate,
        "channels" to channels,
        "verified" to verified,
        "state" to state,
        "detail" to detail
    )

    companion object {
        fun fromJson(value: Any?): ExportRecord? {
            val map = Json.objectOrNull(value) ?: return null
            return ExportRecord(
                fileName = Json.string(map, "fileName"),
                bytes = Json.long(map, "bytes", 0),
                sha256 = Json.string(map, "sha256"),
                exportedAt = Json.long(map, "exportedAt", 0),
                clampedSamples = Json.int(map, "clampedSamples", 0),
                destination = Json.string(map, "destination", "MUSIC"),
                uri = Json.stringOrNull(map, "uri"),
                displayPath = Json.string(map, "displayPath", ""),
                format = Json.string(map, "format", ExportFormat.WAV_PCM16.label),
                durationMs = Json.double(map, "durationMs", 0.0),
                sampleRate = Json.int(map, "sampleRate", 0),
                channels = Json.int(map, "channels", 0),
                verified = Json.boolean(map, "verified", true),
                state = Json.string(map, "state", ExportState.PUBLISHED.name),
                detail = Json.stringOrNull(map, "detail")
            )
        }
    }
}

/**
 * One processed candidate and, once approved, an accepted version.
 *
 * The record is the lineage: it names the source asset it was derived from, the exact
 * settings, the executed stage list, the measurements of the result, the approval state and
 * any export. A rejected record is kept, never deleted, so a rejection cannot erase history.
 */
internal data class Version(
    val id: String,
    val trackId: String,
    val trackName: String,
    val sourceAssetId: String,
    val candidateFile: String,
    val settings: ProcessingSettings,
    val stages: List<AppliedStage>,
    val createdAt: Long,
    val state: VersionState,
    val sourceAnalysis: Analysis,
    val candidateAnalysis: Analysis,
    val compressorReductionDb: Double,
    val limiterReductionDb: Double,
    val limiterClampedSamples: Int,
    val decidedAt: Long? = null,
    val export: ExportRecord? = null,
    val profileId: String? = null
) {
    fun toJson(): Map<String, Any?> = mapOf(
        "id" to id,
        "trackId" to trackId,
        "trackName" to trackName,
        "sourceAssetId" to sourceAssetId,
        "candidateFile" to candidateFile,
        "settings" to settings.toJson(),
        "stages" to stages.map { it.toJson() },
        "createdAt" to createdAt,
        "state" to state.name,
        "sourceAnalysis" to sourceAnalysis.toJson(),
        "candidateAnalysis" to candidateAnalysis.toJson(),
        "compressorReductionDb" to compressorReductionDb,
        "limiterReductionDb" to limiterReductionDb,
        "limiterClampedSamples" to limiterClampedSamples,
        "decidedAt" to decidedAt,
        "export" to export?.toJson(),
        "profileId" to profileId
    )

    companion object {
        fun fromJson(map: Map<String, Any?>): Version = Version(
            id = Json.string(map, "id"),
            trackId = Json.string(map, "trackId"),
            trackName = Json.string(map, "trackName", "Track"),
            sourceAssetId = Json.string(map, "sourceAssetId"),
            candidateFile = Json.string(map, "candidateFile"),
            settings = map["settings"]?.let { ProcessingSettings.fromJson(Json.asObject(it)) } ?: ProcessingSettings(),
            stages = Json.asArray(map["stages"] ?: emptyList<Any?>()).mapNotNull { AppliedStage.fromJson(it) },
            createdAt = Json.long(map, "createdAt", 0),
            state = runCatching { VersionState.valueOf(Json.string(map, "state", "PENDING")) }.getOrDefault(VersionState.PENDING),
            sourceAnalysis = map["sourceAnalysis"]?.let { Analysis.fromJson(Json.asObject(it)) } ?: Analysis.empty(),
            candidateAnalysis = map["candidateAnalysis"]?.let { Analysis.fromJson(Json.asObject(it)) } ?: Analysis.empty(),
            compressorReductionDb = Json.double(map, "compressorReductionDb", 0.0),
            limiterReductionDb = Json.double(map, "limiterReductionDb", 0.0),
            limiterClampedSamples = Json.int(map, "limiterClampedSamples", 0),
            decidedAt = map["decidedAt"]?.let { (it as? Number)?.toLong() },
            export = ExportRecord.fromJson(map["export"]),
            profileId = Json.stringOrNull(map, "profileId")
        )
    }
}

internal data class Project(
    val id: String,
    val name: String,
    val createdAt: Long,
    val updatedAt: Long,
    val assets: List<Asset> = emptyList(),
    val tracks: List<Track> = emptyList(),
    val versions: List<Version> = emptyList(),
    val sampleRate: Int = 44100,
    val master: MasterSettings = MasterSettings(),
    val tempoBpm: Double = 120.0,
    val timeSignatureNumerator: Int = 4,
    val timeSignatureDenominator: Int = 4,
    val markers: List<Marker> = emptyList(),
    val exportHistory: List<ExportRecord> = emptyList(),
    val schemaVersion: Int = SCHEMA_VERSION
) {
    fun asset(id: String): Asset? = assets.firstOrNull { it.id == id }
    fun track(id: String): Track? = tracks.firstOrNull { it.id == id }
    fun version(id: String): Version? = versions.firstOrNull { it.id == id }
    fun acceptedVersions(): List<Version> = versions.filter { it.state == VersionState.ACCEPTED }

    /** Timeline length: the end of the last clip on any track. */
    fun durationMs(): Double = tracks.maxOfOrNull { it.endMs } ?: 0.0

    fun clipCount(): Int = tracks.sumOf { it.clips.size }

    fun publishedExports(): List<ExportRecord> = exportHistory.filter { it.isPublished }

    fun withTrack(updated: Track): Project =
        copy(tracks = tracks.map { if (it.id == updated.id) updated else it })

    fun toJson(): Map<String, Any?> = mapOf(
        "schema" to SCHEMA,
        "schemaVersion" to SCHEMA_VERSION,
        "id" to id,
        "name" to name,
        "createdAt" to createdAt,
        "updatedAt" to updatedAt,
        "sampleRate" to sampleRate,
        "master" to master.toJson(),
        "tempoBpm" to tempoBpm,
        "timeSignatureNumerator" to timeSignatureNumerator,
        "timeSignatureDenominator" to timeSignatureDenominator,
        "markers" to markers.map { it.toJson() },
        "exportHistory" to exportHistory.map { it.toJson() },
        "assets" to assets.map { it.toJson() },
        "tracks" to tracks.map { it.toJson() },
        "versions" to versions.map { it.toJson() }
    )

    companion object {
        /** Current on-disk schema. */
        const val SCHEMA = "arkadia.mie.project/2"
        const val SCHEMA_VERSION = 2
        const val SCHEMA_V1 = "arkadia.mie.project/1"

        /**
         * Reads either schema. A version-1 project is migrated on read: each track's single
         * offset/trim window becomes one clip, so old projects open with their edits intact and
         * are written back in the current schema.
         */
        fun fromJson(map: Map<String, Any?>): Project {
            val schema = Json.string(map, "schema", SCHEMA_V1)
            require(schema == SCHEMA || schema == SCHEMA_V1) { "Unsupported project schema: $schema" }
            val assets = Json.asArray(map["assets"] ?: emptyList<Any?>()).map { Asset.fromJson(Json.asObject(it)) }
            val tracks = Json.asArray(map["tracks"] ?: emptyList<Any?>()).map { raw ->
                val trackMap = Json.asObject(raw)
                val assetId = Json.string(trackMap, "assetId", "")
                val duration = assets.firstOrNull { it.id == assetId }?.durationMs ?: 0.0
                Track.fromJson(trackMap, duration)
            }
            return Project(
                id = Json.string(map, "id"),
                name = Json.string(map, "name"),
                createdAt = Json.long(map, "createdAt", 0),
                updatedAt = Json.long(map, "updatedAt", 0),
                sampleRate = Json.int(map, "sampleRate", 44100),
                master = MasterSettings.fromJson(map["master"]),
                tempoBpm = Json.double(map, "tempoBpm", 120.0),
                timeSignatureNumerator = Json.int(map, "timeSignatureNumerator", 4),
                timeSignatureDenominator = Json.int(map, "timeSignatureDenominator", 4),
                markers = Json.asArray(map["markers"] ?: emptyList<Any?>()).mapNotNull { Marker.fromJson(it) },
                exportHistory = Json.asArray(map["exportHistory"] ?: emptyList<Any?>()).mapNotNull { ExportRecord.fromJson(it) },
                assets = assets,
                tracks = tracks,
                versions = Json.asArray(map["versions"] ?: emptyList<Any?>()).map { Version.fromJson(Json.asObject(it)) },
                schemaVersion = if (schema == SCHEMA) SCHEMA_VERSION else 1
            )
        }
    }
}

internal data class ProjectSummary(val id: String, val name: String, val trackCount: Int, val updatedAt: Long)
