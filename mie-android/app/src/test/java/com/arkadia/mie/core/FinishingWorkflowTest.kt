package com.arkadia.mie.core

import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import java.io.ByteArrayInputStream
import java.io.File

/**
 * The acceptance path from the delivery brief, exercised without a device:
 * create project → import audio → analyse → render candidate → approve → export → reopen.
 */
class FinishingWorkflowTest {

    private lateinit var dir: File
    private lateinit var projectsRoot: File

    @Before
    fun setUp() {
        dir = TestSignals.tempDir("mie-workflow")
        projectsRoot = File(dir, "projects")
    }

    @After
    fun tearDown() {
        dir.deleteRecursively()
    }

    @Test
    fun completeFinishingWorkflowSurvivesARestart() {
        val store = ProjectStore(projectsRoot)
        val project = store.createProject("Rap take 3")

        // 1. Import an actual audio file through the same code path the picker uses.
        val recorded = File(dir, "verse.wav")
        WavCodec.writePcm16(recorded, TestSignals.sine(220.0, 0.06, frames = 44_100))
        val originalBytes = recorded.readBytes()
        val (_, track) = store.importAsset(
            project.id,
            "verse.wav",
            "wav",
            ByteArrayInputStream(originalBytes),
            44_100,
            1,
            1_000.0
        )
        val assetFile = store.assetFile(project.id, track.assetId)
        val sourceHash = ProjectStore.sha256(assetFile)

        // 2. Analyse the original.
        val sourceAnalysis = Analyzer.analyze(store.readAsset(project.id, track.assetId))
        assertEquals(-24.4, sourceAnalysis.peakDb, 0.3)

        // 3. Ask the advisor and take its recommendation as the starting point.
        val plan = Advisor.plan(sourceAnalysis)
        assertTrue(plan.findings.isNotEmpty())
        val starting = plan.suggestedProfile.settings.copy(
            inputGainDb = plan.suggestions.firstOrNull { it.id == "raise-level" }?.settings?.inputGainDb ?: 0.0
        )

        // 4. Render a candidate.
        val candidate = store.createCandidate(project.id, track.id, starting, profileId = plan.suggestedProfile.id)
        assertEquals(VersionState.PENDING, candidate.state)

        // 5. Compare: the candidate is measurably louder but never above the ceiling.
        assertTrue(
            "candidate must be louder than the source",
            candidate.candidateAnalysis.integratedLoudnessLufs > candidate.sourceAnalysis.integratedLoudnessLufs
        )
        assertTrue(candidate.candidateAnalysis.peakDb <= starting.limiterCeilingDb + 0.05)

        // 6. Approve, then export.
        store.acceptVersion(project.id, candidate.id)
        val (exported, exportFile) = store.exportVersion(project.id, candidate.id)
        assertTrue(exportFile.isFile)

        // 7. Reopen from a fresh store instance: the work, the version and the export survive.
        val reopened = ProjectStore(projectsRoot)
        val reloaded = reopened.loadProject(project.id)
        assertNotNull(reloaded)
        assertEquals("Rap take 3", reloaded!!.name)
        assertEquals(1, reloaded.tracks.size)
        val version = reloaded.version(candidate.id)
        assertNotNull(version)
        assertEquals(VersionState.ACCEPTED, version!!.state)
        assertEquals(track.assetId, version.sourceAssetId)
        assertEquals(starting, version.settings)
        assertNotNull(version.export)
        assertEquals(exportFile.length(), version.export!!.bytes)
        assertEquals(exported.version(candidate.id)!!.export!!.sha256, version.export.sha256)

        // 8. The original is still byte-for-byte the file that was imported.
        assertEquals(sourceHash, ProjectStore.sha256(reopened.assetFile(project.id, track.assetId)))
        assertTrue(originalBytes.contentEquals(reopened.assetFile(project.id, track.assetId).readBytes()))

        // 9. The export decodes and has the same shape as the candidate.
        val exportBuffer = WavCodec.read(exportFile)
        assertEquals(44_100, exportBuffer.sampleRate)
        assertEquals(44_100, exportBuffer.frames)
        assertTrue(exportBuffer.peak() <= Db.toLinear(starting.limiterCeilingDb).toFloat() + 1e-3f)
    }

    @Test
    fun rejectedCandidateLeavesTheOriginalAndHistoryIntact() {
        val store = ProjectStore(projectsRoot)
        val project = store.createProject("Alt take")
        val source = File(dir, "source.wav")
        WavCodec.writePcm16(source, TestSignals.noise(0.4, frames = 22_050))
        val (_, track) = store.importAsset(
            project.id, "source.wav", "wav", ByteArrayInputStream(source.readBytes()), 44_100, 1, 500.0
        )
        val hash = ProjectStore.sha256(store.assetFile(project.id, track.assetId))

        val first = store.createCandidate(project.id, track.id, Profiles.RAP.settings)
        val second = store.createCandidate(project.id, track.id, Profiles.VOCAL.settings)
        store.rejectVersion(project.id, first.id)
        store.acceptVersion(project.id, second.id)

        val reloaded = store.loadProject(project.id)!!
        assertEquals(VersionState.REJECTED, reloaded.version(first.id)!!.state)
        assertEquals(VersionState.ACCEPTED, reloaded.version(second.id)!!.state)
        assertEquals(hash, ProjectStore.sha256(store.assetFile(project.id, track.assetId)))
        assertNull(reloaded.version(first.id)!!.export)
        assertTrue(store.candidateFile(project.id, first.id).isFile)
    }

    @Test
    fun processingIsReproducibleAcrossSessions() {
        val store = ProjectStore(projectsRoot)
        val project = store.createProject("Determinism")
        val source = File(dir, "source.wav")
        WavCodec.writePcm16(source, TestSignals.sine(330.0, 0.5, frames = 11_025, channels = 2))
        val (_, track) = store.importAsset(
            project.id, "source.wav", "wav", ByteArrayInputStream(source.readBytes()), 44_100, 2, 250.0
        )
        val settings = Profiles.ACOUSTIC.settings
        val a = store.createCandidate(project.id, track.id, settings)
        val b = ProjectStore(projectsRoot).createCandidate(project.id, track.id, settings)
        assertEquals(
            ProjectStore.sha256(store.candidateFile(project.id, a.id)),
            ProjectStore.sha256(store.candidateFile(project.id, b.id))
        )
    }

    @Test
    fun multiTrackProjectRendersAndPersistsMixState() {
        val store = ProjectStore(projectsRoot)
        var project = store.createProject("Duet")
        val backing = File(dir, "backing.wav")
        WavCodec.writePcm16(backing, TestSignals.sine(110.0, 0.4, frames = 22_050))
        val (_, backingTrack) = store.importAsset(
            project.id, "backing.wav", "wav", ByteArrayInputStream(backing.readBytes()), 44_100, 1, 500.0
        )
        val vocal = File(dir, "vocal.wav")
        WavCodec.writePcm16(vocal, TestSignals.sine(440.0, 0.4, frames = 11_025))
        val (withVocal, vocalTrack) = store.importAsset(
            project.id, "vocal.wav", "wav", ByteArrayInputStream(vocal.readBytes()), 44_100, 1, 250.0
        )
        assertEquals(2, withVocal.tracks.size)

        project = store.updateTrack(withVocal.id, backingTrack.copy(gainDb = -4.0, muted = false))
        project = store.updateTrack(project.id, vocalTrack.copy(offsetMs = 250.0, soloed = true))

        val reloaded = ProjectStore(projectsRoot).loadProject(project.id)!!
        val mixed = Mixdown.render(
            reloaded.tracks.map { track ->
                TrackRenderSpec(
                    id = track.id,
                    name = track.name,
                    buffer = store.readAsset(project.id, track.assetId),
                    offsetMs = track.offsetMs,
                    trimStartMs = track.trimStartMs,
                    trimEndMs = track.trimEndMs,
                    gainDb = track.gainDb,
                    muted = track.muted,
                    soloed = track.soloed
                )
            },
            reloaded.sampleRate
        )
        // Only the soloed vocal is audible, starting at its offset.
        assertEquals(11_025 + (250.0 * 44.1).toInt(), mixed.frames)
        assertEquals(0.0, TestSignals.rms(mixed, toFrame = 5_000), 0.0001)
        assertTrue(TestSignals.rms(mixed, fromFrame = 11_026) > 0.1)
    }
}
