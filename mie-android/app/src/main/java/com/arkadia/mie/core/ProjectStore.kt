package com.arkadia.mie.core

import java.io.File
import java.io.FileInputStream
import java.io.FileOutputStream
import java.io.InputStream
import java.security.MessageDigest

internal class StoreException(message: String, cause: Throwable? = null) : Exception(message, cause)

/**
 * Local-first project storage.
 *
 * Layout (all app-private):
 * ```
 * <root>/<projectId>/project.json          metadata, written atomically
 * <root>/<projectId>/assets/<assetId>.<ext>     immutable originals
 * <root>/<projectId>/candidates/<versionId>.wav rendered candidates
 * <root>/<projectId>/exports/<versionId>.wav    verified exports
 * ```
 * The store owns no Android types, so the whole lifecycle (create, import, candidate,
 * approve, export, reopen) is exercised by JVM unit tests. Originals are written once and
 * only ever read afterwards; [verifyAssets] re-hashes them to prove that.
 */
internal class ProjectStore(private val root: File) {

    fun projectDirs(): List<File> =
        (root.listFiles() ?: emptyArray()).filter { it.isDirectory && File(it, PROJECT_FILE).isFile }

    fun listProjects(): List<ProjectSummary> = projectDirs().mapNotNull { dir ->
        runCatching {
            val project = load(dir)
            ProjectSummary(project.id, project.name, project.tracks.size, project.updatedAt)
        }.getOrNull()
    }.sortedByDescending { it.updatedAt }

    fun createProject(name: String, now: Long = System.currentTimeMillis()): Project {
        val trimmed = name.trim().ifBlank { "Untitled project" }
        val id = Ids.newId("prj")
        val project = Project(id = id, name = trimmed, createdAt = now, updatedAt = now)
        projectDir(id).mkdirs()
        assetsDir(id).mkdirs()
        candidatesDir(id).mkdirs()
        exportsDir(id).mkdirs()
        write(project)
        return project
    }

    fun loadProject(id: String): Project? = runCatching { load(projectDir(id)) }.getOrNull()

    fun renameProject(id: String, name: String, now: Long = System.currentTimeMillis()): Project {
        val project = requireProject(id)
        val updated = project.copy(name = name.trim().ifBlank { project.name }, updatedAt = now)
        write(updated)
        return updated
    }

    fun deleteProject(id: String) {
        val dir = projectDir(id)
        if (!dir.exists()) return
        dir.deleteRecursively()
    }

    /**
     * Copies imported bytes verbatim into the project's asset directory and decodes metadata.
     * The source stream is drained once; the file on disk is the byte-for-byte original.
     */
    fun importAsset(
        projectId: String,
        displayName: String,
        extension: String,
        input: InputStream,
        sampleRate: Int,
        channels: Int,
        durationMs: Double,
        workWav: File? = null,
        now: Long = System.currentTimeMillis()
    ): Pair<Project, Track> {
        val project = requireProject(projectId)
        val assetId = Ids.newId("ast")
        val safeExtension = extension.lowercase().filter { it.isLetterOrDigit() }.ifBlank { "audio" }.take(8)
        val fileName = "$assetId.$safeExtension"
        val target = File(assetsDir(projectId), fileName)
        target.parentFile?.mkdirs()
        val digest = MessageDigest.getInstance("SHA-256")
        var bytes = 0L
        val partial = File(assetsDir(projectId), "$fileName.part")
        try {
            FileOutputStream(partial).use { out ->
                val buffer = ByteArray(1 shl 16)
                while (true) {
                    val read = input.read(buffer)
                    if (read < 0) break
                    digest.update(buffer, 0, read)
                    out.write(buffer, 0, read)
                    bytes += read
                }
                out.flush()
                out.fd.sync()
            }
            if (bytes <= 0L) throw StoreException("Imported file is empty")
            if (!partial.renameTo(target)) throw StoreException("Could not move the imported file into place")
        } catch (e: Exception) {
            partial.delete()
            target.delete()
            throw e
        }
        // MessageDigest.digest() resets the digest, so it is read exactly once.
        val originalSha = digest.digest().toHex()
        var workFileName = fileName
        var workSha = originalSha
        if (workWav != null) {
            val workName = "$assetId.wav"
            val workTarget = File(workDir(projectId).apply { mkdirs() }, workName)
            workWav.copyTo(workTarget, overwrite = true)
            workWav.delete()
            workFileName = "work/$workName"
            workSha = sha256(workTarget)
        }
        val asset = Asset(
            id = assetId,
            fileName = fileName,
            displayName = displayName.ifBlank { "Imported audio" },
            sha256 = originalSha,
            bytes = bytes,
            sampleRate = sampleRate,
            channels = channels,
            durationMs = durationMs,
            createdAt = now,
            workFileName = workFileName,
            workSha256 = workSha
        )
        val track = Track(
            id = Ids.newId("trk"),
            name = asset.displayName,
            assetId = assetId,
            kind = TrackKind.IMPORTED,
            addedAt = now
        )
        val updated = project.copy(
            assets = project.assets + asset,
            tracks = project.tracks + track,
            updatedAt = now
        )
        write(updated)
        return updated to track
    }

    /** Registers a WAV already written by the recorder as an immutable asset. */
    fun addRecordedAsset(
        projectId: String,
        recorded: File,
        displayName: String,
        now: Long = System.currentTimeMillis()
    ): Pair<Project, Track> {
        val project = requireProject(projectId)
        val info = WavCodec.readInfo(recorded)
        val assetId = Ids.newId("ast")
        val fileName = "$assetId.wav"
        val target = File(assetsDir(projectId), fileName)
        target.parentFile?.mkdirs()
        recorded.copyTo(target, overwrite = false)
        recorded.delete()
        val asset = Asset(
            id = assetId,
            fileName = fileName,
            displayName = displayName.ifBlank { "Take" },
            sha256 = sha256(target),
            bytes = target.length(),
            sampleRate = info.sampleRate,
            channels = info.channels,
            durationMs = info.durationMs(),
            createdAt = now
        )
        val track = Track(
            id = Ids.newId("trk"),
            name = asset.displayName,
            assetId = assetId,
            kind = TrackKind.RECORDED,
            addedAt = now
        )
        val updated = project.copy(assets = project.assets + asset, tracks = project.tracks + track, updatedAt = now)
        write(updated)
        return updated to track
    }

    fun updateTrack(projectId: String, track: Track, now: Long = System.currentTimeMillis()): Project {
        val project = requireProject(projectId)
        if (project.track(track.id) == null) throw StoreException("Unknown track ${track.id}")
        val updated = project.copy(
            tracks = project.tracks.map { if (it.id == track.id) track else it },
            updatedAt = now
        )
        write(updated)
        return updated
    }

    fun removeTrack(projectId: String, trackId: String, now: Long = System.currentTimeMillis()): Project {
        val project = requireProject(projectId)
        val updated = project.copy(tracks = project.tracks.filterNot { it.id == trackId }, updatedAt = now)
        write(updated)
        return updated
    }

    /** The original, exactly as imported. Never written after creation. */
    fun assetFile(projectId: String, assetId: String): File {
        val asset = requireProject(projectId).asset(assetId) ?: throw StoreException("Unknown asset $assetId")
        return File(assetsDir(projectId), asset.fileName)
    }

    /** The PCM copy the engine reads. Equals the original for WAV imports. */
    fun workFile(projectId: String, assetId: String): File {
        val asset = requireProject(projectId).asset(assetId) ?: throw StoreException("Unknown asset $assetId")
        return resolveWork(projectId, asset)
    }

    fun readAsset(projectId: String, assetId: String): AudioBuffer = WavCodec.read(workFile(projectId, assetId))

    private fun resolveWork(projectId: String, asset: Asset): File =
        if (asset.workFileName.startsWith("work/")) {
            File(workDir(projectId), asset.workFileName.removePrefix("work/"))
        } else {
            File(assetsDir(projectId), asset.workFileName)
        }

    /**
     * Renders [settings] over the track's source and stores the result as a PENDING candidate.
     * The source asset is only ever read, so a candidate can never overwrite it.
     */
    fun createCandidate(
        projectId: String,
        trackId: String,
        settings: ProcessingSettings,
        profileId: String? = null,
        now: Long = System.currentTimeMillis()
    ): Version {
        val project = requireProject(projectId)
        val track = project.track(trackId) ?: throw StoreException("Unknown track $trackId")
        val asset = project.asset(track.assetId) ?: throw StoreException("Track has no source asset")
        val sourceFile = resolveWork(projectId, asset)
        val source = try {
            WavCodec.read(sourceFile)
        } catch (e: AudioFormatException) {
            throw StoreException("Source cannot be decoded for processing: ${e.message}", e)
        }
        val sourceAnalysis = Analyzer.analyze(source)
        val result = ProcessingChain.apply(source, settings)
        val versionId = Ids.newId("ver")
        val candidateFile = "$versionId.wav"
        val target = File(candidatesDir(projectId), candidateFile)
        WavCodec.writePcm16(target, result.output)
        val candidateAnalysis = Analyzer.analyze(WavCodec.read(target))
        val version = Version(
            id = versionId,
            trackId = trackId,
            trackName = track.name,
            sourceAssetId = asset.id,
            candidateFile = candidateFile,
            settings = settings.sanitised(),
            stages = result.stages,
            createdAt = now,
            state = VersionState.PENDING,
            sourceAnalysis = sourceAnalysis,
            candidateAnalysis = candidateAnalysis,
            compressorReductionDb = result.maxCompressorReductionDb,
            limiterReductionDb = result.maxLimiterReductionDb,
            limiterClampedSamples = result.limiterClampedSamples,
            profileId = profileId
        )
        write(project.copy(versions = project.versions + version, updatedAt = now))
        return version
    }

    fun candidateFile(projectId: String, versionId: String): File {
        val version = requireProject(projectId).version(versionId) ?: throw StoreException("Unknown version $versionId")
        return File(candidatesDir(projectId), version.candidateFile)
    }

    fun acceptVersion(projectId: String, versionId: String, now: Long = System.currentTimeMillis()): Project {
        val project = requireProject(projectId)
        val version = project.version(versionId) ?: throw StoreException("Unknown version $versionId")
        if (version.state == VersionState.REJECTED) {
            throw StoreException("A rejected candidate cannot be accepted without a new render")
        }
        val updated = project.copy(
            versions = project.versions.map {
                if (it.id == versionId) it.copy(state = VersionState.ACCEPTED, decidedAt = now) else it
            },
            updatedAt = now
        )
        write(updated)
        return updated
    }

    fun rejectVersion(projectId: String, versionId: String, now: Long = System.currentTimeMillis()): Project {
        val project = requireProject(projectId)
        if (project.version(versionId) == null) throw StoreException("Unknown version $versionId")
        val updated = project.copy(
            versions = project.versions.map {
                if (it.id == versionId) it.copy(state = VersionState.REJECTED, decidedAt = now) else it
            },
            updatedAt = now
        )
        write(updated)
        return updated
    }

    /**
     * Exports an accepted version to a verified PCM16 WAV.
     *
     * The file is written to a `.part` name, re-read and shape-verified, and only then
     * renamed into place, so an interrupted or failed export never leaves a file that looks
     * like a finished master. Exporting an unaccepted version is refused.
     */
    fun exportVersion(projectId: String, versionId: String, now: Long = System.currentTimeMillis()): Pair<Project, File> {
        val project = requireProject(projectId)
        val version = project.version(versionId) ?: throw StoreException("Unknown version $versionId")
        if (version.state != VersionState.ACCEPTED) {
            throw StoreException("Only an accepted version can be exported (this one is ${version.state})")
        }
        val candidate = File(candidatesDir(projectId), version.candidateFile)
        if (!candidate.isFile) throw StoreException("Candidate audio is missing: ${version.candidateFile}")
        val buffer = WavCodec.read(candidate)
        val exportName = "${project.slug()}-${version.id}.wav"
        val exports = exportsDir(projectId).apply { mkdirs() }
        val partial = File(exports, "$exportName.part")
        val final = File(exports, exportName)
        try {
            val clamped = WavCodec.writePcm16(partial, buffer)
            val problem = WavCodec.verify(partial, buffer)
            if (problem != null) throw StoreException("Export verification failed: $problem")
            if (final.exists() && !final.delete()) throw StoreException("Could not replace the previous export")
            if (!partial.renameTo(final)) throw StoreException("Could not move the export into place")
            val record = ExportRecord(
                fileName = exportName,
                bytes = final.length(),
                sha256 = sha256(final),
                exportedAt = now,
                clampedSamples = clamped
            )
            val updated = project.copy(
                versions = project.versions.map { if (it.id == versionId) it.copy(export = record) else it },
                updatedAt = now
            )
            write(updated)
            return updated to final
        } catch (e: Exception) {
            partial.delete()
            throw if (e is StoreException) e else StoreException("Export failed: ${e.message}", e)
        }
    }

    fun exportFile(projectId: String, versionId: String): File? {
        val version = requireProject(projectId).version(versionId) ?: return null
        val record = version.export ?: return null
        return File(exportsDir(projectId), record.fileName)
    }

    /** Re-hashes every asset and reports anything that no longer matches its record. */
    fun verifyAssets(projectId: String): List<String> {
        val project = requireProject(projectId)
        val problems = ArrayList<String>()
        for (asset in project.assets) {
            val file = File(assetsDir(projectId), asset.fileName)
            when {
                !file.isFile -> problems += "${asset.displayName}: asset file is missing"
                sha256(file) != asset.sha256 -> problems += "${asset.displayName}: asset bytes changed after import"
            }
            val work = resolveWork(projectId, asset)
            if (work.absolutePath != file.absolutePath) {
                when {
                    !work.isFile -> problems += "${asset.displayName}: working copy is missing"
                    sha256(work) != asset.workSha256 -> problems += "${asset.displayName}: working copy changed"
                }
            }
        }
        return problems
    }

    private fun requireProject(id: String): Project =
        loadProject(id) ?: throw StoreException("Unknown project $id")

    private fun projectDir(id: String) = File(root, id)
    private fun assetsDir(id: String) = File(projectDir(id), "assets")
    private fun candidatesDir(id: String) = File(projectDir(id), "candidates")
    private fun workDir(id: String) = File(projectDir(id), "work")
    private fun exportsDir(id: String) = File(projectDir(id), "exports")

    private fun load(dir: File): Project {
        val file = File(dir, PROJECT_FILE)
        if (!file.isFile) throw StoreException("Missing project metadata in ${dir.name}")
        val text = file.readText()
        return Project.fromJson(Json.asObject(Json.parse(text)))
    }

    /**
     * Atomic metadata write: serialise to a sibling temp file, fsync, then rename. A crash
     * mid-write leaves the previous `project.json` intact rather than a truncated file.
     */
    private fun write(project: Project) {
        val dir = projectDir(project.id).apply { mkdirs() }
        val target = File(dir, PROJECT_FILE)
        val temp = File(dir, "$PROJECT_FILE.tmp")
        FileOutputStream(temp).use { out ->
            out.write(Json.encode(project.toJson()).toByteArray(Charsets.UTF_8))
            out.flush()
            out.fd.sync()
        }
        if (target.exists() && !target.delete()) throw StoreException("Could not replace project metadata")
        if (!temp.renameTo(target)) throw StoreException("Could not commit project metadata")
    }

    companion object {
        const val PROJECT_FILE = "project.json"

        fun sha256(file: File): String {
            val digest = MessageDigest.getInstance("SHA-256")
            FileInputStream(file).use { input ->
                val buffer = ByteArray(1 shl 16)
                while (true) {
                    val read = input.read(buffer)
                    if (read < 0) break
                    digest.update(buffer, 0, read)
                }
            }
            return digest.digest().toHex()
        }

        fun sha256(bytes: ByteArray): String =
            MessageDigest.getInstance("SHA-256").digest(bytes).toHex()

        private fun ByteArray.toHex(): String = joinToString("") { "%02x".format(it) }
    }
}

/** Filesystem-safe project name used in export file names. */
internal fun Project.slug(): String =
    name.lowercase().replace(Regex("[^a-z0-9]+"), "-").trim('-').ifBlank { "project" }.take(40)
