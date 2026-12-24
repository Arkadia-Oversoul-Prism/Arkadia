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
        now: Long = System.currentTimeMillis(),
        totalBytes: Long = 0L,
        cancellation: Cancellation? = null,
        onProgress: ((copied: Long, total: Long) -> Unit)? = null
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
                    cancellation?.check()
                    val read = input.read(buffer)
                    if (read < 0) break
                    digest.update(buffer, 0, read)
                    out.write(buffer, 0, read)
                    bytes += read
                    onProgress?.invoke(bytes, totalBytes)
                }
                out.flush()
                out.fd.sync()
            }
            if (bytes <= 0L) throw StoreException("Imported file is empty")
            if (!partial.renameTo(target)) throw StoreException("Could not move the imported file into place")
        } catch (e: Throwable) {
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
            clips = listOf(wholeAssetClip(asset.displayName, durationMs)),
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
            clips = listOf(wholeAssetClip(asset.displayName, info.durationMs())),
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
     *
     * The render is the operation that used to kill the app: it held the source, the chain's
     * working copy and a re-read of the written file at the same time, and the resulting
     * OutOfMemoryError is an `Error`, so no `catch (Exception)` could report it. It now:
     * - refuses up front when the take cannot fit in [budgetBytes], naming what does fit;
     * - keeps at most source + output live and never re-reads the file it just wrote;
     * - checks [cancellation] between stages and after the write, deleting the partial file;
     * - writes through a `.part` name and only records the version once the audio is verified,
     *   so an interrupted render leaves no version and no half-written candidate.
     */
    fun createCandidate(
        projectId: String,
        trackId: String,
        settings: ProcessingSettings,
        profileId: String? = null,
        now: Long = System.currentTimeMillis(),
        budgetBytes: Long = Long.MAX_VALUE,
        cancellation: Cancellation? = null,
        onProgress: ((OperationProgress) -> Unit)? = null
    ): Version {
        val started = System.currentTimeMillis()
        fun report(stage: RenderStage, message: String, fraction: Double? = null) {
            onProgress?.invoke(OperationProgress.render(stage, message, fraction, System.currentTimeMillis() - started))
        }
        report(RenderStage.QUEUED, "Render queued")
        cancellation?.check()
        val project = requireProject(projectId)
        val track = project.track(trackId) ?: throw StoreException("Unknown track $trackId")
        val asset = project.asset(track.assetId) ?: throw StoreException("Track has no source asset")
        val sourceFile = resolveWork(projectId, asset)
        report(RenderStage.PREPARING, "Reading the source audio")
        val info = try {
            WavCodec.readInfo(sourceFile)
        } catch (e: AudioFormatException) {
            throw StoreException("Source cannot be decoded for processing: ${e.message}", e)
        }
        val required = maxOf(
            AudioBudget.renderPeakBytes(info.frames, info.channels),
            AudioBudget.analyzePeakBytes(info.frames, info.channels)
        )
        if (!AudioBudget.fits(required, budgetBytes)) {
            throw StoreException(
                AudioBudget.refusal(info.durationMs(), info.channels, info.sampleRate, required, budgetBytes)
            )
        }
        val source = try {
            WavCodec.read(sourceFile)
        } catch (e: AudioFormatException) {
            throw StoreException("Source cannot be decoded for processing: ${e.message}", e)
        }
        cancellation?.check()
        report(RenderStage.PREPARING, "Measuring the source", 0.0)
        val sourceAnalysis = Analyzer.analyze(source, cancellation)
        report(RenderStage.PROCESSING, "Applying the chain", 0.0)
        val result = ProcessingChain.apply(source, settings, { done, total, stage ->
            val fraction = if (total <= 0) null else done.toDouble() / total
            report(RenderStage.PROCESSING, "Applying the chain · $stage", fraction)
        }, cancellation)
        // The written file is PCM16, so the analysis must describe the clamped signal, not the
        // unclamped float buffer. Clamping in place keeps the file and the analysis identical
        // without re-reading hundreds of megabytes.
        val clamped = clampToFullScale(result.output)
        report(RenderStage.VERIFYING, "Verifying the rendered audio", 0.0)
        val candidateAnalysis = Analyzer.analyze(result.output, cancellation)
        val versionId = Ids.newId("ver")
        val candidateFile = "$versionId.wav"
        val target = File(candidatesDir(projectId), candidateFile)
        val partial = File(candidatesDir(projectId), "$candidateFile.part")
        try {
            report(RenderStage.VERIFYING, "Writing the candidate file", 0.0)
            WavCodec.writePcm16(partial, result.output)
            val problem = WavCodec.verify(partial, result.output)
            if (problem != null) throw StoreException("Rendered audio failed verification: $problem")
            cancellation?.check()
            report(RenderStage.SAVING, "Saving the candidate version", 0.0)
            if (target.exists() && !target.delete()) throw StoreException("Could not replace the candidate file")
            if (!partial.renameTo(target)) throw StoreException("Could not move the candidate into place")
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
                limiterClampedSamples = maxOf(result.limiterClampedSamples, clamped),
                profileId = profileId
            )
            write(project.copy(versions = project.versions + version, updatedAt = now))
            report(RenderStage.COMPLETE, "Candidate ready", 1.0)
            return version
        } catch (e: Throwable) {
            // Never leave a partial or an unrecorded candidate behind: a retry must start clean.
            partial.delete()
            if (e is OperationCancelled) {
                target.delete()
                report(RenderStage.FAILED, "Render cancelled")
            } else {
                target.delete()
                report(RenderStage.FAILED, "Render failed: ${e.message ?: e::class.java.simpleName}")
            }
            throw e
        }
    }

    /** Clamps in place to [-1, 1] and returns how many samples had to be held at full scale. */
    private fun clampToFullScale(buffer: AudioBuffer): Int {
        var clamped = 0
        for (channel in buffer.channelData) {
            for (i in channel.indices) {
                val v = channel[i]
                when {
                    !v.isFinite() -> { channel[i] = 0f; clamped++ }
                    v > 1f -> { channel[i] = 1f; clamped++ }
                    v < -1f -> { channel[i] = -1f; clamped++ }
                }
            }
        }
        return clamped
    }

    /** Removes candidate audio that no version record claims, and stale `.part` files. */
    fun recoverInterruptedWork(projectId: String): RecoveryReport {
        val project = loadProject(projectId) ?: return RecoveryReport(0, 0, emptyList())
        val known = project.versions.map { it.candidateFile }.toSet()
        val dir = candidatesDir(projectId)
        val orphans = (dir.listFiles() ?: emptyArray()).filter { file ->
            file.isFile && (file.name.endsWith(".part") || (file.name.endsWith(".wav") && file.name !in known))
        }
        var removed = 0
        orphans.forEach { if (it.delete()) removed++ }
        val missing = project.versions.count { version -> !File(dir, version.candidateFile).isFile }
        return RecoveryReport(removed, missing, project.versions.filter { it.state == VersionState.PENDING }.map { it.id })
    }

    // ---- analysis cache ---------------------------------------------------------------

    /**
     * Cached analysis for an asset, reused only while the asset bytes and the analyser version
     * are unchanged. This is what lets the finishing desk show results immediately on reopen
     * instead of re-measuring audio that has not changed.
     */
    fun cachedAnalysis(projectId: String, assetId: String): Analysis? {
        val file = analysisFile(projectId, assetId)
        if (!file.isFile) return null
        return try {
            val map = Json.asObject(Json.parse(file.readText()))
            if (Json.string(map, "analyzerVersion") != ANALYZER_VERSION) return null
            val asset = loadProject(projectId)?.asset(assetId) ?: return null
            if (Json.string(map, "sourceSha256") != asset.workSha256) return null
            val analysis = Json.objectOrNull(map["analysis"])?.let { Analysis.fromJson(it) } ?: return null
            // The recorded sha proves provenance, not that the file on disk is still that audio.
            // A header check is O(1) and catches a replaced or truncated working copy, which is
            // the case where reusing the measurement would describe audio the artist no longer has.
            val work = resolveWork(projectId, asset)
            if (!work.isFile) return null
            val info = runCatching { WavCodec.readInfo(work) }.getOrNull() ?: return null
            if (info.frames != analysis.frames || info.channels != analysis.channels || info.sampleRate != analysis.sampleRate) {
                return null
            }
            analysis
        } catch (_: Exception) {
            null
        }
    }

    fun storeAnalysis(projectId: String, assetId: String, analysis: Analysis) {
        val asset = loadProject(projectId)?.asset(assetId) ?: return
        val dir = analysisDir(projectId).apply { mkdirs() }
        val file = File(dir, "$assetId.json")
        val temp = File(dir, "$assetId.json.tmp")
        val payload = mapOf(
            "analyzerVersion" to ANALYZER_VERSION,
            "sourceSha256" to asset.workSha256,
            "analysis" to analysis.toJson()
        )
        temp.writeText(Json.encode(payload))
        if (file.exists() && !file.delete()) return
        if (!temp.renameTo(file)) temp.delete()
    }

    private fun analysisFile(projectId: String, assetId: String) = File(analysisDir(projectId), "$assetId.json")

    private fun analysisDir(id: String) = File(projectDir(id), "analysis")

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
    /**
     * Writes and verifies a master without publishing it anywhere. The platform layer decides
     * where the bytes land (MediaStore, the Storage Access Framework, or app storage), and calls
     * [recordExport] only once the file is really readable at that destination.
     *
     * [taken] are names already used in the intended destination, so the returned name cannot
     * overwrite another master.
     */
    fun prepareExport(
        projectId: String,
        versionId: String,
        desiredName: String? = null,
        taken: Collection<String> = emptyList()
    ): Pair<Project, PendingExport> {
        val project = requireProject(projectId)
        val version = project.version(versionId) ?: throw StoreException("Unknown version $versionId")
        if (version.state != VersionState.ACCEPTED) {
            throw StoreException("Only an accepted version can be exported (this one is ${version.state})")
        }
        val candidate = File(candidatesDir(projectId), version.candidateFile)
        if (!candidate.isFile) throw StoreException("Candidate audio is missing: ${version.candidateFile}")
        val desired = desiredName ?: ExportNaming.sanitise("${project.slug()}-${version.id}")
        val fileName = ExportNaming.unique(desired, taken)
        val staging = pendingExportDir(projectId).apply { mkdirs() }
        val partial = File(staging, "$fileName.part")
        val final = File(staging, fileName)
        return try {
            val buffer = WavCodec.read(candidate)
            val clamped = WavCodec.writePcm16(partial, buffer)
            val problem = WavCodec.verify(partial, buffer)
            if (problem != null) throw StoreException("Export verification failed: $problem")
            if (final.exists() && !final.delete()) throw StoreException("Could not replace the staged export")
            if (!partial.renameTo(final)) throw StoreException("Could not move the export into place")
            val verification = ExportVerifier.verify(final)
            if (!verification.ok) throw StoreException("Export verification failed: ${verification.reason}")
            val pending = PendingExport(
                file = final,
                fileName = fileName,
                sha256 = sha256(final),
                clampedSamples = clamped,
                verification = verification
            )
            project to pending
        } catch (e: Throwable) {
            partial.delete()
            final.delete()
            throw if (e is StoreException) e else StoreException("Export failed: ${e.message}", e)
        }
    }

    /**
     * Records a publish attempt. A published record requires [uri] and a verification that passed;
     * a failed attempt is stored with its reason so the history can show it as failed instead of
     * silently disappearing (or worse, looking like a finished export).
     */
    fun recordExport(
        projectId: String,
        versionId: String,
        pending: PendingExport,
        destination: ExportDestination,
        uri: String?,
        displayPath: String,
        state: ExportState = ExportState.PUBLISHED,
        detail: String? = null,
        now: Long = System.currentTimeMillis()
    ): Project {
        val project = requireProject(projectId)
        val version = project.version(versionId) ?: throw StoreException("Unknown version $versionId")
        if (state == ExportState.PUBLISHED && uri.isNullOrBlank()) {
            throw StoreException("A published export needs the URI it was published to")
        }
        if (state == ExportState.PUBLISHED && !pending.verification.ok) {
            throw StoreException("A published export needs a file that verified")
        }
        val record = ExportRecord(
            fileName = pending.fileName,
            bytes = pending.file.length(),
            sha256 = pending.sha256,
            exportedAt = now,
            clampedSamples = pending.clampedSamples,
            destination = destination.name,
            uri = uri,
            displayPath = displayPath,
            durationMs = pending.verification.durationMs,
            sampleRate = pending.verification.sampleRate,
            channels = pending.verification.channels,
            verified = pending.verification.ok,
            state = state.name,
            detail = detail
        )
        val updated = project.copy(
            versions = project.versions.map { if (it.id == versionId) it.copy(export = record) else it },
            exportHistory = ExportHistory.append(project.exportHistory, record),
            updatedAt = now
        )
        write(updated)
        return updated
    }

    /** Convenience for the app-private path used before public export existed, and by tests. */
    fun exportVersion(projectId: String, versionId: String, now: Long = System.currentTimeMillis()): Pair<Project, File> {
        val (project, pending) = prepareExport(projectId, versionId)
        val target = File(exportsDir(projectId).apply { mkdirs() }, pending.fileName)
        if (target.exists() && !target.delete()) throw StoreException("Could not replace the previous export")
        if (!pending.file.renameTo(target)) throw StoreException("Could not move the export into place")
        val moved = PendingExport(target, pending.fileName, pending.sha256, pending.clampedSamples, pending.verification)
        val updated = recordExport(
            projectId = projectId,
            versionId = versionId,
            pending = moved,
            destination = ExportDestination.MUSIC,
            uri = target.toURI().toString(),
            displayPath = "app storage: exports/${target.name}",
            state = ExportState.PUBLISHED,
            now = now
        )
        return updated to target
    }

    fun exportFile(projectId: String, versionId: String): File? {
        val version = requireProject(projectId).version(versionId) ?: return null
        val record = version.export ?: return null
        return File(exportsDir(projectId), record.fileName)
    }

    private fun wholeAssetClip(name: String, durationMs: Double): Clip = Clip(
        id = Ids.newId("clip"),
        name = name,
        startMs = 0.0,
        sourceStartMs = 0.0,
        sourceEndMs = durationMs
    )

    /**
     * Copies a project, its assets and its candidates into a new project. The original keeps its
     * own files, so duplicating cannot damage the source project even if the copy is deleted.
     */
    fun duplicateProject(id: String, newName: String, now: Long = System.currentTimeMillis()): Project {
        val source = requireProject(id)
        val created = createProject(newName, now)
        val assetRenames = HashMap<String, String>()
        val assets = source.assets.map { asset ->
            val newId = Ids.newId("ast")
            val newFileName = "$newId.wav"
            copyIfPresent(File(assetsDir(id), asset.fileName), File(assetsDir(created.id), newFileName))
            val newWorkName = if (asset.workFileName == asset.fileName) newFileName else "$newId-work.wav"
            if (asset.workFileName != asset.fileName) {
                copyIfPresent(File(assetsDir(id), asset.workFileName), File(assetsDir(created.id), newWorkName))
            }
            assetRenames[asset.id] = newId
            asset.copy(id = newId, fileName = newFileName, workFileName = newWorkName)
        }
        val tracks = source.tracks.map { track ->
            track.copy(
                id = Ids.newId("trk"),
                assetId = assetRenames[track.assetId] ?: track.assetId,
                clips = track.clips.map { it.copy(id = Ids.newId("clip")) }
            )
        }
        val updated = created.copy(
            assets = assets,
            tracks = tracks,
            sampleRate = source.sampleRate,
            master = source.master,
            tempoBpm = source.tempoBpm,
            timeSignatureNumerator = source.timeSignatureNumerator,
            timeSignatureDenominator = source.timeSignatureDenominator,
            markers = source.markers.map { it.copy(id = Ids.newId("marker")) },
            updatedAt = now
        )
        write(updated)
        return updated
    }

    /** Writes project-level settings (master, tempo, markers, name) in one atomic commit. */
    fun updateProject(project: Project, now: Long = System.currentTimeMillis()): Project {
        requireProject(project.id)
        val updated = project.copy(updatedAt = now)
        write(updated)
        return updated
    }

    private fun copyIfPresent(source: File, target: File) {
        if (!source.isFile) return
        target.parentFile?.mkdirs()
        source.copyTo(target, overwrite = false)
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
    private fun pendingExportDir(id: String) = File(projectDir(id), "pending-export")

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

    /** What an interrupted session left behind, in terms a screen can report honestly. */
    data class RecoveryReport(val removedOrphans: Int, val missingCandidates: Int, val pendingVersions: List<String>)

    companion object {
        const val PROJECT_FILE = "project.json"

        /** Bumped when the measurement code changes, so cached analyses are not silently stale. */
        const val ANALYZER_VERSION = "mie-analyzer-2"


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

/** A verified master waiting for the platform to publish it. */
internal class PendingExport(
    val file: File,
    val fileName: String,
    val sha256: String,
    val clampedSamples: Int,
    val verification: ExportVerification
)
