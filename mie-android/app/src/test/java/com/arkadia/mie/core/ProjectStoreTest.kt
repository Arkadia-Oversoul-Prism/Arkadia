package com.arkadia.mie.core

import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Before
import org.junit.Test
import java.io.ByteArrayInputStream
import java.io.File

class ProjectStoreTest {

    private lateinit var dir: File
    private lateinit var store: ProjectStore

    @Before
    fun setUp() {
        dir = TestSignals.tempDir("mie-store")
        store = ProjectStore(File(dir, "projects"))
    }

    @After
    fun tearDown() {
        dir.deleteRecursively()
    }

    private fun newProjectWithTrack(name: String = "Session"): Pair<Project, Track> {
        val project = store.createProject(name)
        val source = File(dir, "source.wav")
        WavCodec.writePcm16(source, TestSignals.sine(440.0, 0.5, frames = 22_050))
        val bytes = source.readBytes()
        val (updated, track) = store.importAsset(
            project.id,
            "take.wav",
            "wav",
            ByteArrayInputStream(bytes),
            44_100,
            1,
            500.0
        )
        return updated to track
    }

    @Test
    fun createsAndReopensProjects() {
        val created = store.createProject("My Session")
        assertEquals("My Session", created.name)
        assertTrue(store.listProjects().any { it.id == created.id })

        val reopened = ProjectStore(File(dir, "projects")).loadProject(created.id)
        assertNotNull(reopened)
        assertEquals("My Session", reopened!!.name)
        assertEquals(created.createdAt, reopened.createdAt)
    }

    @Test
    fun renamesProjectsAndKeepsThemReopenable() {
        val project = store.createProject("Draft")
        store.renameProject(project.id, "Finished take")
        assertEquals("Finished take", ProjectStore(File(dir, "projects")).loadProject(project.id)!!.name)
    }

    @Test
    fun deletingAProjectRemovesItFromTheList() {
        val project = store.createProject("Temp")
        store.deleteProject(project.id)
        assertNull(store.loadProject(project.id))
        assertTrue(store.listProjects().none { it.id == project.id })
    }

    @Test
    fun importedAssetIsByteIdenticalAndReportedAsIntact() {
        val (project, track) = newProjectWithTrack()
        val stored = store.assetFile(project.id, track.assetId)
        val original = File(dir, "source.wav").readBytes()
        assertTrue(original.contentEquals(stored.readBytes()))
        assertTrue(store.verifyAssets(project.id).isEmpty())

        // Metadata survives a restart, including the asset hash and audio shape.
        val reopened = ProjectStore(File(dir, "projects")).loadProject(project.id)!!
        assertEquals(1, reopened.tracks.size)
        assertEquals(ProjectStore.sha256(stored), reopened.assets.first().sha256)
        assertEquals(44_100, reopened.assets.first().sampleRate)
        assertEquals(1, reopened.assets.first().channels)
    }

    @Test
    fun tamperingWithAnAssetIsDetected() {
        val (project, track) = newProjectWithTrack()
        val stored = store.assetFile(project.id, track.assetId)
        stored.appendBytes(byteArrayOf(0, 0))
        val problems = store.verifyAssets(project.id)
        assertTrue("tampering must be reported: $problems", problems.any { it.contains("changed after import") })
    }

    @Test
    fun trackEditsPersistAcrossRestart() {
        val (project, track) = newProjectWithTrack()
        store.updateTrack(
            project.id,
            track.copy(
                clips = track.clips.map { it.copy(sourceStartMs = 100.0) },
                gainDb = -3.0,
                muted = true,
                name = "Verse"
            )
        )
        val reopened = ProjectStore(File(dir, "projects")).loadProject(project.id)!!
        val reloaded = reopened.track(track.id)!!
        assertEquals(100.0, reloaded.trimStartMs, 0.0)
        assertEquals(-3.0, reloaded.gainDb, 0.0)
        assertTrue(reloaded.muted)
        assertEquals("Verse", reloaded.name)
    }

    @Test
    fun recordingRegistrationStoresTheTakeAsAnAsset() {
        val project = store.createProject("Recording")
        val recorded = File(dir, "recording.wav")
        WavCodec.writePcm16(recorded, TestSignals.sine(220.0, 0.4, frames = 8_820))
        val (updated, track) = store.addRecordedAsset(project.id, recorded, "Take 1")
        assertEquals(TrackKind.RECORDED, track.kind)
        assertFalse("the temporary recording must be moved, not copied", recorded.exists())
        val stored = store.assetFile(updated.id, track.assetId)
        assertTrue(stored.isFile)
        assertEquals(8_820, WavCodec.readInfo(stored).frames)
    }

    @Test
    fun candidateIsRenderedWithoutTouchingTheSource() {
        val (project, track) = newProjectWithTrack()
        val asset = store.assetFile(project.id, track.assetId)
        val hashBefore = ProjectStore.sha256(asset)

        val version = store.createCandidate(
            project.id,
            track.id,
            ProcessingSettings(inputGainDb = -3.0, highPassHz = 80.0, limiterEnabled = true),
            profileId = Profiles.VOCAL.id
        )

        assertEquals(VersionState.PENDING, version.state)
        assertEquals(track.assetId, version.sourceAssetId)
        assertEquals(track.id, version.trackId)
        assertEquals(Profiles.VOCAL.id, version.profileId)
        assertTrue(version.stages.isNotEmpty())
        assertEquals(hashBefore, ProjectStore.sha256(asset))
        assertTrue("source bytes must be unchanged", store.verifyAssets(project.id).isEmpty())

        val candidate = store.candidateFile(project.id, version.id)
        assertTrue(candidate.isFile)
        val candidateBuffer = WavCodec.read(candidate)
        assertEquals(22_050, candidateBuffer.frames)
        assertTrue(version.candidateAnalysis.peakDb <= -0.9)
    }

    @Test
    fun candidatesAreImmutableSeparateAssets() {
        val (project, track) = newProjectWithTrack()
        val first = store.createCandidate(project.id, track.id, ProcessingSettings(inputGainDb = -6.0))
        val second = store.createCandidate(project.id, track.id, ProcessingSettings(inputGainDb = -12.0))
        assertTrue(first.id != second.id)
        assertTrue(first.candidateFile != second.candidateFile)
        assertTrue(store.candidateFile(project.id, first.id).isFile)
        assertTrue(store.candidateFile(project.id, second.id).isFile)
    }

    @Test
    fun acceptanceAndRejectionAreRecordedWithLineage() {
        val (project, track) = newProjectWithTrack()
        val accepted = store.createCandidate(project.id, track.id, ProcessingSettings(inputGainDb = -3.0))
        val rejected = store.createCandidate(project.id, track.id, ProcessingSettings(inputGainDb = -9.0))

        store.acceptVersion(project.id, accepted.id)
        store.rejectVersion(project.id, rejected.id)

        val reopened = ProjectStore(File(dir, "projects")).loadProject(project.id)!!
        assertEquals(VersionState.ACCEPTED, reopened.version(accepted.id)!!.state)
        assertEquals(VersionState.REJECTED, reopened.version(rejected.id)!!.state)
        assertNotNull(reopened.version(accepted.id)!!.decidedAt)
        assertEquals(1, reopened.acceptedVersions().size)
        // Rejection must not delete the rejected render or its record.
        assertTrue(store.candidateFile(project.id, rejected.id).isFile)
        assertEquals(2, reopened.versions.size)
    }

    @Test
    fun rejectedCandidateCannotBeAcceptedOrExported() {
        val (project, track) = newProjectWithTrack()
        val version = store.createCandidate(project.id, track.id, ProcessingSettings(inputGainDb = -3.0))
        store.rejectVersion(project.id, version.id)
        try {
            store.acceptVersion(project.id, version.id)
            fail("A rejected candidate must not become accepted")
        } catch (_: StoreException) {
        }
        try {
            store.exportVersion(project.id, version.id)
            fail("A rejected candidate must not be exportable")
        } catch (_: StoreException) {
        }
    }

    @Test
    fun pendingCandidateCannotBeExported() {
        val (project, track) = newProjectWithTrack()
        val version = store.createCandidate(project.id, track.id, ProcessingSettings(inputGainDb = -3.0))
        try {
            store.exportVersion(project.id, version.id)
            fail("Export requires explicit approval")
        } catch (e: StoreException) {
            assertTrue(e.message!!.contains("accepted"))
        }
    }

    @Test
    fun acceptedVersionExportsAVerifiedWav() {
        val (project, track) = newProjectWithTrack()
        val version = store.createCandidate(project.id, track.id, ProcessingSettings(inputGainDb = -3.0, limiterEnabled = true))
        store.acceptVersion(project.id, version.id)
        val (updated, file) = store.exportVersion(project.id, version.id)

        assertTrue(file.isFile)
        val info = WavCodec.readInfo(file)
        assertEquals(44_100, info.sampleRate)
        assertEquals(22_050, info.frames)
        val record = updated.version(version.id)!!.export!!
        assertEquals(file.length(), record.bytes)
        assertEquals(ProjectStore.sha256(file), record.sha256)
        assertEquals(0, record.clampedSamples)
        assertEquals(file, store.exportFile(project.id, version.id))

        // The export is a real file another tool can read back.
        val reread = WavCodec.read(file)
        assertEquals(22_050, reread.frames)
    }

    @Test
    fun failedExportLeavesNoFileThatLooksFinished() {
        val (project, track) = newProjectWithTrack()
        val version = store.createCandidate(project.id, track.id, ProcessingSettings(inputGainDb = -3.0))
        store.acceptVersion(project.id, version.id)
        // Simulate a lost candidate render.
        store.candidateFile(project.id, version.id).delete()
        try {
            store.exportVersion(project.id, version.id)
            fail("Export without a candidate must fail")
        } catch (_: StoreException) {
        }
        val exportsDir = File(File(File(dir, "projects"), project.id), "exports")
        val leftovers = exportsDir.listFiles()?.map { it.name } ?: emptyList()
        assertTrue("no partial or final export may remain: $leftovers", leftovers.isEmpty())
        assertNull(store.loadProject(project.id)!!.version(version.id)!!.export)
    }

    @Test
    fun projectMetadataIsWrittenAtomically() {
        val (project, track) = newProjectWithTrack()
        store.updateTrack(project.id, track.copy(gainDb = -2.0))
        val projectDir = File(File(dir, "projects"), project.id)
        val temp = File(projectDir, ProjectStore.PROJECT_FILE + ".tmp")
        assertFalse("the temporary metadata file must not be left behind", temp.exists())
        val metadata = File(projectDir, ProjectStore.PROJECT_FILE)
        assertTrue(metadata.isFile)
        // A truncated metadata file is reported as unreadable rather than silently becoming an
        // empty project: the project disappears from the listing instead of losing its tracks.
        metadata.writeText("{\"schema\":")
        val reopened = ProjectStore(File(dir, "projects"))
        assertNull("corrupt metadata must not load", reopened.loadProject(project.id))
        assertTrue("a corrupt project must not be listed", reopened.listProjects().none { it.id == project.id })
    }

    @Test
    fun unknownIdsAreRejectedInsteadOfCreatingGhostState() {
        try {
            store.createCandidate("prj-missing", "trk-missing", ProcessingSettings())
            fail("Unknown project must be rejected")
        } catch (_: StoreException) {
        }
        val (project, _) = newProjectWithTrack()
        try {
            store.createCandidate(project.id, "trk-missing", ProcessingSettings())
            fail("Unknown track must be rejected")
        } catch (_: StoreException) {
        }
    }

    @Test
    fun emptyImportIsRejectedAndLeavesNoAsset() {
        val project = store.createProject("Empty")
        try {
            store.importAsset(project.id, "empty.wav", "wav", ByteArrayInputStream(ByteArray(0)), 44_100, 1, 0.0)
            fail("An empty import must be rejected")
        } catch (_: StoreException) {
        }
        val assetsDir = File(File(File(dir, "projects"), project.id), "assets")
        assertEquals(0, assetsDir.listFiles()?.size ?: 0)
        assertEquals(0, store.loadProject(project.id)!!.tracks.size)
    }
}
