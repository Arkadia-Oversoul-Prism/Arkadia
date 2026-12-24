package com.arkadia.mie.core

import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import java.io.File

/**
 * Render lifecycle: the stage machine, cancellation, budget refusal, retry after failure, and
 * the persistence rules that keep a render from corrupting or duplicating project state.
 *
 * The device symptom this covers was "the render drops me back to the project list". The
 * underlying failure was an OutOfMemoryError (an `Error`, invisible to `catch (Exception)`)
 * raised because the render path held the source, the chain copy and a re-read of the file it
 * had just written. These tests pin the behaviour that replaced it.
 */
class RenderLifecycleTest {

    private lateinit var dir: File
    private lateinit var store: ProjectStore
    private lateinit var project: Project
    private lateinit var track: Track

    @Before
    fun setUp() {
        dir = TestSignals.tempDir("mie-render")
        store = ProjectStore(File(dir, "projects"))
        project = store.createProject("Render test")
        val wav = File(dir, "take.wav")
        WavCodec.writePcm16(wav, TestSignals.sine(440.0, 0.35, 44_100, 44_100, 2))
        val (_, created) = store.importAsset(
            projectId = project.id,
            displayName = "take.wav",
            extension = "wav",
            input = wav.inputStream(),
            sampleRate = 44_100,
            channels = 2,
            durationMs = 1000.0
        )
        track = created
    }

    @After
    fun tearDown() {
        dir.deleteRecursively()
    }

    private fun render(
        settings: ProcessingSettings = ProcessingSettings(highPassHz = 80.0, limiterCeilingDb = -1.0),
        budget: Long = Long.MAX_VALUE,
        cancellation: Cancellation? = null,
        onProgress: ((OperationProgress) -> Unit)? = null
    ): Version = store.createCandidate(
        projectId = project.id,
        trackId = track.id,
        settings = settings,
        budgetBytes = budget,
        cancellation = cancellation,
        onProgress = onProgress
    )

    @Test
    fun renderReportsEveryStageInOrderAndEndsComplete() {
        val stages = ArrayList<String>()
        val fractions = ArrayList<Double?>()
        val version = render(onProgress = { progress ->
            stages += progress.stage
            fractions += progress.fraction
        })
        // Stages may repeat (the chain reports once per stage it runs); what matters is that
        // the sequence only moves forward and finishes on COMPLETE.
        val order = listOf("QUEUED", "PREPARING", "PROCESSING", "VERIFYING", "SAVING", "COMPLETE")
        val indices = stages.map { order.indexOf(it) }
        assertTrue("every report must be a known stage: $stages", indices.none { it < 0 })
        assertEquals("the sequence must be monotonic: $stages", indices.sorted(), indices)
        assertEquals("QUEUED", stages.first())
        assertEquals("COMPLETE", stages.last())
        assertTrue("the chain must report its stages: $stages", stages.count { it == "PROCESSING" } >= 2)
        assertTrue("the chain must report measurable progress", fractions.any { it != null && it > 0.0 })
        assertEquals(1.0, fractions.last()!!, 1e-9)
        assertNotNull(version)
    }

    @Test
    fun aSuccessfulRenderProducesACompleteTraceableVersion() {
        val version = render()
        assertEquals(VersionState.PENDING, version.state)
        assertEquals(track.id, version.trackId)
        assertEquals(track.assetId, version.sourceAssetId)
        assertTrue(version.stages.isNotEmpty())
        assertTrue("the chain must record what it applied", version.stages.any { it.name == "High-pass filter" })
        val candidate = store.candidateFile(project.id, version.id)
        assertTrue("the candidate audio must exist", candidate.isFile)
        // The candidate is a real WAV of the same length as the source.
        val source = store.workFile(project.id, track.assetId)
        assertEquals(WavCodec.readInfo(source).frames, WavCodec.readInfo(candidate).frames)
        // Lineage: the recorded analysis describes what was rendered.
        assertEquals(version.candidateAnalysis.frames, WavCodec.readInfo(candidate).frames)
    }

    @Test
    fun theOriginalIsUnchangedByRendering() {
        val before = ProjectStore.sha256(store.assetFile(project.id, track.assetId))
        render()
        render(settings = ProcessingSettings(inputGainDb = 6.0, limiterEnabled = false))
        assertEquals("processing must never rewrite the original", before, ProjectStore.sha256(store.assetFile(project.id, track.assetId)))
        assertTrue(store.verifyAssets(project.id).isEmpty())
    }

    @Test
    fun aCancelledRenderLeavesNoVersionAndNoPartialFile() {
        val cancellation = Cancellation()
        val candidates = File(dir, "projects/${project.id}/candidates")
        var failure: Throwable? = null
        try {
            render(cancellation = cancellation) { progress ->
                // Cancel as soon as the chain starts, i.e. mid-render.
                if (progress.stage == "PROCESSING") cancellation.cancel()
            }
        } catch (e: Throwable) {
            failure = e
        }
        assertTrue("a cancelled render must throw OperationCancelled", failure is OperationCancelled)
        val reloaded = store.loadProject(project.id)!!
        assertTrue("no version may be recorded for a cancelled render", reloaded.versions.isEmpty())
        val leftovers = (candidates.listFiles() ?: emptyArray()).map { it.name }
        assertTrue("no partial or orphaned candidate may remain: $leftovers", leftovers.isEmpty())
    }

    @Test
    fun aRenderThatCannotFitInMemoryIsRefusedWithAnActionableMessage() {
        val budget = 64L * 1024 // far below one second of stereo float audio
        var failure: Throwable? = null
        try {
            render(budget = budget)
        } catch (e: Throwable) {
            failure = e
        }
        assertNotNull("a render that cannot fit must fail, not attempt and die", failure)
        val message = failure!!.message ?: ""
        assertTrue("the message must say what fits: $message", message.contains("can safely render about"))
        assertTrue("the message must name the required memory: $message", message.contains("needs about"))
        assertTrue("the message must tell the artist what to do: $message", message.contains("Trim the take"))
        assertTrue(store.loadProject(project.id)!!.versions.isEmpty())
    }

    @Test
    fun aFailedRenderCanBeRetriedAndDoesNotDuplicateState() {
        // First attempt fails on the budget.
        runCatching { render(budget = 64L * 1024) }
        assertTrue(store.loadProject(project.id)!!.versions.isEmpty())
        // Retry with a real budget succeeds and records exactly one version.
        val version = render()
        val versions = store.loadProject(project.id)!!.versions
        assertEquals(1, versions.size)
        assertEquals(version.id, versions.single().id)
    }

    @Test
    fun repeatedRendersCreateDistinctVersionsWithDistinctAudio() {
        val first = render(settings = ProcessingSettings(inputGainDb = -3.0))
        val second = render(settings = ProcessingSettings(inputGainDb = 3.0))
        assertTrue("each render must get its own id", first.id != second.id)
        assertTrue("each render must get its own file", first.candidateFile != second.candidateFile)
        val versions = store.loadProject(project.id)!!.versions
        assertEquals(2, versions.size)
        assertEquals(2, versions.map { it.id }.toSet().size)
        assertEquals(2, versions.map { it.candidateFile }.toSet().size)
        // Distinct settings must produce distinct audio; identical settings must not.
        assertTrue(
            ProjectStore.sha256(store.candidateFile(project.id, first.id)) !=
                ProjectStore.sha256(store.candidateFile(project.id, second.id))
        )
        val repeat = render(settings = ProcessingSettings(inputGainDb = -3.0))
        assertEquals(
            "the same settings on the same source must be reproducible",
            ProjectStore.sha256(store.candidateFile(project.id, first.id)),
            ProjectStore.sha256(store.candidateFile(project.id, repeat.id))
        )
    }

    @Test
    fun theProjectReopensWithItsVersionsAfterARender() {
        val version = render()
        // A brand new store instance stands in for a process restart.
        val reopened = ProjectStore(File(dir, "projects"))
        val reloaded = reopened.loadProject(project.id)!!
        val restored = reloaded.version(version.id)
        assertNotNull("the version must survive a reopen", restored)
        assertEquals(version.settings, restored!!.settings)
        assertEquals(version.stages.map { it.name }, restored.stages.map { it.name })
        assertEquals(VersionState.PENDING, restored.state)
        assertTrue(reopened.candidateFile(project.id, version.id).isFile)
    }

    @Test
    fun anInterruptedRenderIsRecoveredHonestly() {
        val version = render()
        val candidates = File(dir, "projects/${project.id}/candidates")
        // Simulate a process that died mid-write: a partial file plus an unrecorded candidate.
        File(candidates, "ver_orphan.wav").writeBytes(ByteArray(128))
        File(candidates, "ver_orphan.wav.part").writeBytes(ByteArray(64))

        val report = store.recoverInterruptedWork(project.id)
        assertEquals(2, report.removedOrphans)
        assertFalse(File(candidates, "ver_orphan.wav").exists())
        assertFalse(File(candidates, "ver_orphan.wav.part").exists())
        // The completed render is untouched and still playable.
        assertTrue(store.candidateFile(project.id, version.id).isFile)
        assertEquals(1, store.loadProject(project.id)!!.versions.size)
        assertTrue("nothing was reported as missing", report.missingCandidates == 0)
    }

    @Test
    fun aVersionWhoseAudioDisappearedIsReportedNotHidden() {
        val version = render()
        store.candidateFile(project.id, version.id).delete()
        val report = store.recoverInterruptedWork(project.id)
        assertEquals(1, report.missingCandidates)
        assertEquals(listOf(version.id), report.pendingVersions)
    }

    @Test
    fun analysisIsCachedWhileTheSourceIsUnchangedAndInvalidatedWhenItChanges() {
        val asset = store.loadProject(project.id)!!.asset(track.assetId)!!
        val analysis = Analyzer.analyze(WavCodec.read(store.workFile(project.id, asset.id)))
        assertNull("nothing cached yet", store.cachedAnalysis(project.id, asset.id))
        store.storeAnalysis(project.id, asset.id, analysis)
        val cached = store.cachedAnalysis(project.id, asset.id)
        assertNotNull("the analysis must be reusable while the source is unchanged", cached)
        assertEquals(analysis.rmsDb, cached!!.rmsDb, 1e-9)
        assertEquals(analysis.integratedLoudnessLufs, cached.integratedLoudnessLufs, 1e-9)

        // A different analyser version invalidates it: measurements must not silently survive
        // a change in the code that produced them.
        val cacheFile = File(dir, "projects/${project.id}/analysis/${asset.id}.json")
        val stale = cacheFile.readText().replace(ProjectStore.ANALYZER_VERSION, "mie-analyzer-0")
        cacheFile.writeText(stale)
        assertNull("a stale analyser version must not be reused", store.cachedAnalysis(project.id, asset.id))
    }

    @Test
    fun aRecordedAnalysisIsNotReusedForDifferentAudio() {
        val asset = store.loadProject(project.id)!!.asset(track.assetId)!!
        store.storeAnalysis(project.id, asset.id, Analyzer.analyze(WavCodec.read(store.workFile(project.id, asset.id))))
        // Replace the working copy with different audio and keep the asset record as it is.
        val work = store.workFile(project.id, asset.id)
        WavCodec.writePcm16(work, TestSignals.sine(220.0, 0.9, 44_100, 22_050, 2))
        assertNull(
            "an analysis recorded for other bytes must not be reused",
            store.cachedAnalysis(project.id, asset.id)
        )
    }

    @Test
    fun theOperationJournalReportsAnInterruptedRenderExactlyOnce() {
        val journal = OperationJournal(File(dir, "operation.json"))
        assertNull(journal.current())
        journal.begin(OperationKind.RENDER, project.id, track.id, "Render candidate", now = 1000L)
        val current = journal.current()
        assertNotNull(current)
        assertEquals(OperationKind.RENDER, current!!.kind)
        assertEquals(project.id, current.projectId)
        assertEquals(track.id, current.trackId)
        assertEquals(1000L, current.startedAt)
        val interrupted = journal.takeInterrupted()
        assertEquals(current, interrupted)
        assertNull("an interruption must be reported once, not on every open", journal.takeInterrupted())
    }

    @Test
    fun aCorruptJournalIsTreatedAsAbsentRatherThanBreakingTheScreen() {
        val file = File(dir, "operation.json").apply { writeText("{not json") }
        val journal = OperationJournal(file)
        assertNull(journal.current())
        assertNull(journal.takeInterrupted())
    }

    @Test
    fun aRenderStillRefusesToRecordAVersionWhenTheCandidateCannotBeWritten() {
        // Make the candidates directory a file so the write cannot succeed.
        val candidates = File(dir, "projects/${project.id}/candidates")
        candidates.deleteRecursively()
        candidates.writeText("not a directory")
        var failure: Throwable? = null
        try {
            render()
        } catch (e: Throwable) {
            failure = e
        }
        val reported = failure
        assertNotNull("the failure must be reported to the caller", reported)
        assertTrue(
            "the failure must be a message the UI can show: ${reported?.message}",
            !reported?.message.isNullOrBlank()
        )
        assertEquals(0, store.loadProject(project.id)!!.versions.size)
    }
}
