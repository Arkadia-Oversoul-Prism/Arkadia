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

internal data class Track(
    val id: String,
    val name: String,
    val assetId: String,
    val kind: TrackKind,
    val offsetMs: Double = 0.0,
    val trimStartMs: Double = 0.0,
    val trimEndMs: Double? = null,
    val gainDb: Double = 0.0,
    val muted: Boolean = false,
    val soloed: Boolean = false,
    val addedAt: Long = 0L
) {
    fun toJson(): Map<String, Any?> = mapOf(
        "id" to id,
        "name" to name,
        "assetId" to assetId,
        "kind" to kind.name,
        "offsetMs" to offsetMs,
        "trimStartMs" to trimStartMs,
        "trimEndMs" to trimEndMs,
        "gainDb" to gainDb,
        "muted" to muted,
        "soloed" to soloed,
        "addedAt" to addedAt
    )

    companion object {
        fun fromJson(map: Map<String, Any?>): Track = Track(
            id = Json.string(map, "id"),
            name = Json.string(map, "name"),
            assetId = Json.string(map, "assetId"),
            kind = runCatching { TrackKind.valueOf(Json.string(map, "kind", "IMPORTED")) }.getOrDefault(TrackKind.IMPORTED),
            offsetMs = Json.double(map, "offsetMs", 0.0),
            trimStartMs = Json.double(map, "trimStartMs", 0.0),
            trimEndMs = Json.doubleOrNull(map, "trimEndMs"),
            gainDb = Json.double(map, "gainDb", 0.0),
            muted = Json.boolean(map, "muted", false),
            soloed = Json.boolean(map, "soloed", false),
            addedAt = Json.long(map, "addedAt", 0L)
        )
    }
}

internal enum class VersionState { PENDING, ACCEPTED, REJECTED }

internal data class ExportRecord(
    val fileName: String,
    val bytes: Long,
    val sha256: String,
    val exportedAt: Long,
    val clampedSamples: Int
) {
    fun toJson(): Map<String, Any?> = mapOf(
        "fileName" to fileName,
        "bytes" to bytes,
        "sha256" to sha256,
        "exportedAt" to exportedAt,
        "clampedSamples" to clampedSamples
    )

    companion object {
        fun fromJson(value: Any?): ExportRecord? {
            val map = Json.objectOrNull(value) ?: return null
            return ExportRecord(
                fileName = Json.string(map, "fileName"),
                bytes = Json.long(map, "bytes", 0),
                sha256 = Json.string(map, "sha256"),
                exportedAt = Json.long(map, "exportedAt", 0),
                clampedSamples = Json.int(map, "clampedSamples", 0)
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
    val sampleRate: Int = 44100
) {
    fun asset(id: String): Asset? = assets.firstOrNull { it.id == id }
    fun track(id: String): Track? = tracks.firstOrNull { it.id == id }
    fun version(id: String): Version? = versions.firstOrNull { it.id == id }
    fun acceptedVersions(): List<Version> = versions.filter { it.state == VersionState.ACCEPTED }

    fun toJson(): Map<String, Any?> = mapOf(
        "schema" to SCHEMA,
        "id" to id,
        "name" to name,
        "createdAt" to createdAt,
        "updatedAt" to updatedAt,
        "sampleRate" to sampleRate,
        "assets" to assets.map { it.toJson() },
        "tracks" to tracks.map { it.toJson() },
        "versions" to versions.map { it.toJson() }
    )

    companion object {
        const val SCHEMA = "arkadia.mie.project/1"

        fun fromJson(map: Map<String, Any?>): Project = Project(
            id = Json.string(map, "id"),
            name = Json.string(map, "name"),
            createdAt = Json.long(map, "createdAt", 0),
            updatedAt = Json.long(map, "updatedAt", 0),
            sampleRate = Json.int(map, "sampleRate", 44100),
            assets = Json.asArray(map["assets"] ?: emptyList<Any?>()).map { Asset.fromJson(Json.asObject(it)) },
            tracks = Json.asArray(map["tracks"] ?: emptyList<Any?>()).map { Track.fromJson(Json.asObject(it)) },
            versions = Json.asArray(map["versions"] ?: emptyList<Any?>()).map { Version.fromJson(Json.asObject(it)) }
        )
    }
}

internal data class ProjectSummary(val id: String, val name: String, val trackCount: Int, val updatedAt: Long)
