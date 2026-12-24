package com.arkadia.mie.core

/**
 * Timeline editing.
 *
 * Every operation is a pure function from [Project] to [Project]: clips are replaced, never
 * mutated, and the source asset is never touched. That is what makes undo/redo a matter of keeping
 * the previous immutable value, and what guarantees an edit cannot damage a recording.
 */
internal object Editing {

    const val MIN_CLIP_MS = 30.0

    fun track(project: Project, trackId: String): Track =
        project.track(trackId) ?: throw StoreException("Unknown track $trackId")

    fun clip(project: Project, trackId: String, clipId: String): Clip =
        track(project, trackId).clip(clipId) ?: throw StoreException("Unknown clip $clipId")

    /**
     * Splits every clip on the track that crosses [atMs] into two clips that share the source
     * window exactly, so the audio is unchanged by the split — only the editing granularity is.
     */
    fun splitAt(project: Project, trackId: String, atMs: Double): Project {
        val target = track(project, trackId)
        val result = mutableListOf<Clip>()
        var changed = false
        for (clip in target.clips) {
            val inside = atMs > clip.startMs + MIN_CLIP_MS && atMs < clip.endMs - MIN_CLIP_MS
            if (!inside) {
                result += clip
                continue
            }
            val offsetIntoSource = atMs - clip.startMs
            val splitPoint = (clip.sourceStartMs + offsetIntoSource).coerceIn(clip.sourceStartMs, clip.sourceEndMs)
            result += clip.copy(
                id = Ids.newId("clip"),
                name = clip.name,
                sourceEndMs = splitPoint,
                fadeOutMs = 0.0
            )
            result += clip.copy(
                id = Ids.newId("clip"),
                name = clip.name,
                startMs = atMs,
                sourceStartMs = splitPoint,
                fadeInMs = 0.0
            )
            changed = true
        }
        if (!changed) return project
        return project.withTrack(target.copy(clips = result.sortedBy { it.startMs }))
    }

    /** Copies a clip in place (or [gapMs] later) with a new identity. */
    fun duplicateClip(project: Project, trackId: String, clipId: String, gapMs: Double = 0.0): Project {
        val target = track(project, trackId)
        val source = clip(project, trackId, clipId)
        val copy = source.copy(
            id = Ids.newId("clip"),
            name = if (source.name.endsWith(" copy")) source.name else "${source.name} copy",
            startMs = source.startMs + gapMs
        )
        return project.withTrack(target.copy(clips = (target.clips + copy).sortedBy { it.startMs }))
    }

    fun moveClip(project: Project, trackId: String, clipId: String, startMs: Double): Project {
        val target = track(project, trackId)
        val updated = clip(project, trackId, clipId).copy(startMs = startMs.coerceAtLeast(0.0))
        return project.withTrack(target.withClip(updated))
    }

    /**
     * Trims the head of a clip: the timeline position and the source window move together, so the
     * audio under the clip stays where the artist hears it.
     */
    fun trimStart(project: Project, trackId: String, clipId: String, newStartMs: Double): Project {
        val target = track(project, trackId)
        val current = clip(project, trackId, clipId)
        val delta = (newStartMs - current.startMs).coerceIn(
            -current.sourceStartMs,
            current.durationMs - MIN_CLIP_MS
        )
        val updated = current.copy(
            startMs = current.startMs + delta,
            sourceStartMs = current.sourceStartMs + delta
        )
        return project.withTrack(target.withClip(updated))
    }

    fun trimEnd(project: Project, trackId: String, clipId: String, newEndMs: Double): Project {
        val target = track(project, trackId)
        val current = clip(project, trackId, clipId)
        val sourceDelta = newEndMs - current.endMs
        val floor = current.sourceStartMs + MIN_CLIP_MS
        val ceiling = maxOf(current.sourceEndMs, floor)
        val updated = current.copy(sourceEndMs = (current.sourceEndMs + sourceDelta).coerceIn(floor, ceiling))
        return project.withTrack(target.withClip(updated))
    }

    fun setFades(project: Project, trackId: String, clipId: String, fadeInMs: Double, fadeOutMs: Double): Project {
        val target = track(project, trackId)
        val current = clip(project, trackId, clipId)
        val updated = current.copy(
            fadeInMs = fadeInMs.coerceIn(0.0, current.durationMs / 2.0),
            fadeOutMs = fadeOutMs.coerceIn(0.0, current.durationMs / 2.0)
        )
        return project.withTrack(target.withClip(updated))
    }

    fun setClipGain(project: Project, trackId: String, clipId: String, gainDb: Double): Project {
        val target = track(project, trackId)
        val updated = clip(project, trackId, clipId).copy(gainDb = gainDb.coerceIn(-24.0, 24.0))
        return project.withTrack(target.withClip(updated))
    }

    fun renameClip(project: Project, trackId: String, clipId: String, name: String): Project {
        val target = track(project, trackId)
        return project.withTrack(target.withClip(clip(project, trackId, clipId).copy(name = name.ifBlank { "Clip" })))
    }

    fun deleteClip(project: Project, trackId: String, clipId: String): Project {
        val target = track(project, trackId)
        return project.withTrack(target.copy(clips = target.clips.filterNot { it.id == clipId }))
    }

    /**
     * Joins adjacent clips that are contiguous in the source material. Anything that would drop or
     * duplicate audio (a gap on the timeline, a jump in the source, a clip-level gain change) is
     * refused, so "join" can never silently alter what is heard.
     */
    fun joinAdjacent(project: Project, trackId: String): Project {
        val target = track(project, trackId)
        val ordered = target.clips.sortedBy { it.startMs }
        if (ordered.size < 2) return project
        val merged = mutableListOf<Clip>()
        for (clip in ordered) {
            val previous = merged.lastOrNull()
            val joinable = previous != null &&
                kotlin.math.abs(previous.endMs - clip.startMs) < 0.5 &&
                kotlin.math.abs(previous.sourceEndMs - clip.sourceStartMs) < 0.5 &&
                previous.gainDb == clip.gainDb &&
                previous.fadeOutMs == 0.0 && clip.fadeInMs == 0.0
            if (joinable && previous != null) {
                merged[merged.size - 1] = previous.copy(sourceEndMs = clip.sourceEndMs)
            } else {
                merged += clip
            }
        }
        if (merged.size == ordered.size) return project
        return project.withTrack(target.copy(clips = merged))
    }

    fun addTrack(project: Project, name: String, assetId: String, kind: TrackKind, durationMs: Double, atMs: Double = 0.0): Project {
        val track = Track(
            id = Ids.newId("trk"),
            name = name.ifBlank { "Track ${project.tracks.size + 1}" },
            assetId = assetId,
            kind = kind,
            clips = listOf(Clip(Ids.newId("clip"), name.ifBlank { "Clip" }, startMs = atMs, sourceEndMs = durationMs)),
            color = project.tracks.size % TRACK_COLORS,
            addedAt = System.currentTimeMillis()
        )
        return project.copy(tracks = project.tracks + track)
    }

    fun reorderTrack(project: Project, trackId: String, direction: Int): Project {
        val index = project.tracks.indexOfFirst { it.id == trackId }
        if (index < 0) return project
        val target = (index + direction).coerceIn(0, project.tracks.size - 1)
        if (target == index) return project
        val tracks = project.tracks.toMutableList()
        val moved = tracks.removeAt(index)
        tracks.add(target, moved)
        return project.copy(tracks = tracks)
    }

    fun setTrackColour(project: Project, trackId: String, colour: Int): Project =
        project.withTrack(track(project, trackId).copy(color = ((colour % TRACK_COLORS) + TRACK_COLORS) % TRACK_COLORS))

    fun addMarker(project: Project, name: String, atMs: Double): Project {
        val marker = Marker(Ids.newId("marker"), name.ifBlank { "Section" }, atMs.coerceAtLeast(0.0))
        return project.copy(markers = (project.markers + marker).sortedBy { it.atMs })
    }

    fun removeMarker(project: Project, markerId: String): Project =
        project.copy(markers = project.markers.filterNot { it.id == markerId })

    fun setTempo(project: Project, bpm: Double): Project =
        project.copy(tempoBpm = bpm.coerceIn(40.0, 240.0))

    fun setTimeSignature(project: Project, numerator: Int, denominator: Int): Project =
        project.copy(
            timeSignatureNumerator = numerator.coerceIn(2, 12),
            timeSignatureDenominator = if (denominator in listOf(2, 4, 8, 16)) denominator else 4
        )

    fun setMasterGain(project: Project, gainDb: Double): Project =
        project.copy(master = project.master.copy(gainDb = gainDb.coerceIn(-24.0, 12.0)))

    const val TRACK_COLORS = 6
}

/**
 * Musical timing. The ruler and the metronome use this, so a bar line and a click always agree
 * with the tempo the project declares.
 */
internal object Timing {
    fun msPerBeat(bpm: Double): Double = 60_000.0 / bpm.coerceIn(20.0, 300.0)

    fun msPerBar(bpm: Double, numerator: Int): Double = msPerBeat(bpm) * numerator.coerceAtLeast(1)

    fun beatAt(ms: Double, bpm: Double): Double = ms / msPerBeat(bpm)

    /** `bar.beat` for the transport display, counting bars and beats from 1. */
    fun positionLabel(ms: Double, bpm: Double, numerator: Int): String {
        val beats = beatAt(ms, bpm)
        val bar = kotlin.math.floor(beats / numerator).toInt() + 1
        val beat = kotlin.math.floor(beats % numerator).toInt() + 1
        return "$bar.$beat"
    }

    /** Snaps a time to the nearest grid division, when snapping is on. */
    fun snap(ms: Double, bpm: Double, division: Int, enabled: Boolean): Double {
        if (!enabled) return ms
        val grid = msPerBeat(bpm) / division.coerceAtLeast(1)
        if (grid <= 0.0) return ms
        return kotlin.math.round(ms / grid) * grid
    }
}

/**
 * Undo/redo over immutable project snapshots.
 *
 * The stack holds whole projects, which is affordable because a project is metadata (clips,
 * settings, version records) and never audio. The cap bounds memory on a long session; the oldest
 * states are dropped, and the studio reports when it can no longer undo further.
 */
internal class EditHistory(private val cap: Int = 60) {
    private val past = ArrayDeque<Project>()
    private val future = ArrayDeque<Project>()

    val canUndo: Boolean get() = past.isNotEmpty()
    val canRedo: Boolean get() = future.isNotEmpty()
    val depth: Int get() = past.size

    /** Records the state *before* a change. A new edit invalidates the redo branch. */
    fun record(before: Project) {
        past.addLast(before)
        while (past.size > cap) past.removeFirst()
        future.clear()
    }

    fun undo(current: Project): Project? {
        val previous = past.removeLastOrNull() ?: return null
        future.addLast(current)
        return previous
    }

    fun redo(current: Project): Project? {
        val next = future.removeLastOrNull() ?: return null
        past.addLast(current)
        return next
    }

    fun clear() {
        past.clear()
        future.clear()
    }
}
