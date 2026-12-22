package com.arkadia.mie.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import java.io.ByteArrayInputStream
import java.io.File

/**
 * The workstation acceptance path, exercised at the store level.
 *
 * This is the sequence the mission describes — import, edit, mix, finish, approve, export,
 * reopen — with each step's invariant asserted. It runs on the JVM, so it proves the engine and
 * the persistence, not the Android screens; the screens are verified by build and lint plus the
 * source-level contract in `tests/test_mie_studio_android_contract.py`.
 */
class WorkstationWorkflowTest {

    private lateinit var dir: File
    private lateinit var projectsRoot: File

    @Before
    fun setUp() {
        dir = File(System.getProperty("java.io.tmpdir"), "mie-workstation-${System.nanoTime()}")
        projectsRoot = File(dir, "projects")
        projectsRoot.mkdirs()
    }

    private fun importSine(store: ProjectStore, projectId: String, name: String, hz: Double, seconds: Double): Pair<Project, Track> {
        val file = File(dir, "$name.wav")
        WavCodec.writePcm16(file, TestSignals.sine(hz, 0.5, frames = (seconds * 44_100).toInt()))
        return store.importAsset(
            projectId,
            "$name.wav",
            "wav",
            ByteArrayInputStream(file.readBytes()),
            44_100,
            1,
            seconds * 1_000.0
        )
    }

    @Test
    fun aProjectWithTwoClipsEffectsAndAMasterRendersToAVerifiedExport() {
        val store = ProjectStore(projectsRoot)
        var project = store.createProject("Two takes")

        // 1. Two takes, both originals preserved byte-for-byte.
        val (afterFirst, vocals) = importSine(store, project.id, "vocals", 220.0, 1.0)
        val (afterSecond, beat) = importSine(store, afterFirst.id, "beat", 110.0, 1.0)
        project = afterSecond
        val vocalHash = ProjectStore.sha256(store.assetFile(project.id, vocals.assetId))
        val beatHash = ProjectStore.sha256(store.assetFile(project.id, beat.assetId))

        // 2. Edit: place the beat at 0, move vocals to 500 ms, split the vocals clip, fade it.
        project = store.updateProject(
            project.withTrack(project.track(vocals.id)!!.copy(clips = project.track(vocals.id)!!.clips.map { it.copy(startMs = 500.0) }))
        )
        project = Editing.splitAt(project, vocals.id, 900.0)
        project = store.updateProject(project)
        val vocalClips = project.track(vocals.id)!!.clips
        assertEquals(2, vocalClips.size)

        // 3. Mixer: pan the beat, add an insert to the vocals, set the master.
        project = store.updateProject(
            project
                .withTrack(project.track(beat.id)!!.copy(pan = -0.4, gainDb = -3.0))
                .withTrack(
                    project.track(vocals.id)!!.copy(
                        effects = listOf(
                            EffectSetting.create(EffectType.HIGH_PASS).withParam("freq", 90.0),
                            EffectSetting.create(EffectType.COMPRESSOR).withParam("ratio", 3.0)
                        )
                    )
                )
                .copy(master = MasterSettings(gainDb = -1.0))
        )
        assertEquals(2, project.track(vocals.id)!!.effects.size)

        // 4. Render the mix the transport would play, from the stored clips.
        val specs = project.tracks.map { track ->
            TrackRenderSpec.of(track, store.readAsset(project.id, track.assetId))
        }
        val report = Mixdown.renderWithReport(specs, project.sampleRate, project.master)
        assertTrue("the mix should contain audio", report.rendered.frames > 0)
        assertEquals(2, report.rendered.channels)
        assertEquals(0, report.clippedSamples)
        assertTrue("the vocals insert chain should have run", report.trackReports.first { it.trackId == vocals.id }.effectsApplied == 2)

        // 5. Finish one track, approve it, export it publicly (destination recorded, not written).
        val candidate = store.createCandidate(project.id, vocals.id, Profiles.VOCAL.settings)
        store.acceptVersion(project.id, candidate.id)
        val (_, pending) = store.prepareExport(project.id, candidate.id, desiredName = "Two takes master.wav")
        assertTrue(pending.verification.ok)
        val exported = store.recordExport(
            projectId = project.id,
            versionId = candidate.id,
            pending = pending,
            destination = ExportDestination.MUSIC,
            uri = "content://media/external/audio/media/7",
            displayPath = "Music/MIE Studio/${pending.fileName}"
        )

        // 6. Reopen from a fresh store: clips, effects, master, version and export survive.
        val reopened = ProjectStore(projectsRoot).loadProject(project.id)
        assertNotNull(reopened)
        assertEquals(2, reopened!!.tracks.size)
        assertEquals(2, reopened.track(vocals.id)!!.clips.size)
        assertEquals(2, reopened.track(vocals.id)!!.effects.size)
        assertEquals(-0.4, reopened.track(beat.id)!!.pan, 0.0)
        assertEquals(-1.0, reopened.master.gainDb, 0.0)
        val version = reopened.version(candidate.id)!!
        assertEquals(VersionState.ACCEPTED, version.state)
        assertTrue(version.export!!.isPublished)
        assertEquals("content://media/external/audio/media/7", version.export!!.uri)
        assertEquals(1, reopened.exportHistory.size)
        assertEquals(exported.exportHistory.size, reopened.exportHistory.size)

        // 7. Both originals are still the bytes that were imported.
        assertEquals(vocalHash, ProjectStore.sha256(store.assetFile(project.id, vocals.assetId)))
        assertEquals(beatHash, ProjectStore.sha256(store.assetFile(project.id, beat.assetId)))

        // 8. The staged master decodes at the project's rate and is never above full scale.
        val master = WavCodec.read(pending.file)
        assertEquals(project.sampleRate, master.sampleRate)
        assertTrue(master.peak() <= 1.0f)
    }

    @Test
    fun mixdownAppliesTrackEffectsPanAndMasterGain() {
        val source = TestSignals.sine(220.0, 0.5, frames = 4_410)
        val plain = Mixdown.render(listOf(TrackRenderSpec.single("a", "A", source)), 44_100)
        val processed = Mixdown.render(
            listOf(
                TrackRenderSpec.single(
                    "a",
                    "A",
                    source,
                    pan = -0.6,
                    effects = listOf(EffectSetting.create(EffectType.PEAK_EQ).withParam("freq", 220.0).withParam("gainDb", -12.0))
                )
            ),
            44_100,
            MasterSettings(gainDb = -6.0)
        )
        assertTrue("the EQ cut and master fader must reduce the peak", processed.peak() < plain.peak() * 0.6)
        assertEquals(2, processed.channels)
        val left = processed.channelData[0].sumOf { kotlin.math.abs(it.toDouble()) }
        val right = processed.channelData[1].sumOf { kotlin.math.abs(it.toDouble()) }
        assertTrue("panning left must favour channel 0", left > right)
    }

    @Test
    fun duplicatingAProjectCopiesItsAudioAndLeavesTheOriginalAlone() {
        val store = ProjectStore(projectsRoot)
        var project = store.createProject("Original")
        val (withTrack, track) = importSine(store, project.id, "take", 330.0, 0.5)
        project = store.updateProject(withTrack)
        val originalHash = ProjectStore.sha256(store.assetFile(project.id, track.assetId))

        val copy = store.duplicateProject(project.id, "Copy")
        assertNotEquals(project.id, copy.id)
        assertEquals("Copy", copy.name)
        assertEquals(1, copy.tracks.size)
        assertEquals(1, copy.assets.size)
        val copiedAsset = copy.assets.first()
        assertNotEquals(track.assetId, copiedAsset.id)
        val copiedHash = ProjectStore.sha256(store.assetFile(copy.id, copiedAsset.id))
        assertEquals("the copy must hold identical audio", originalHash, copiedHash)
        assertEquals(originalHash, ProjectStore.sha256(store.assetFile(project.id, track.assetId)))

        // Editing the copy must not touch the original.
        store.updateProject(copy.withTrack(copy.tracks.first().copy(gainDb = -9.0)))
        val reloadedOriginal = store.loadProject(project.id)!!
        assertEquals(0.0, reloadedOriginal.tracks.first().gainDb, 0.0)
    }

    @Test
    fun aRenamedProjectKeepsItsAudioAndEdits() {
        val store = ProjectStore(projectsRoot)
        val project = store.createProject("Working title")
        val (withTrack, track) = importSine(store, project.id, "take", 440.0, 0.4)
        store.updateProject(withTrack.withTrack(withTrack.tracks.first().copy(name = "Lead")))
        val renamed = store.renameProject(project.id, "Final title")
        assertEquals("Final title", renamed.name)
        assertEquals("Lead", renamed.track(track.id)!!.name)
        assertEquals(1, renamed.assets.size)
    }
}
