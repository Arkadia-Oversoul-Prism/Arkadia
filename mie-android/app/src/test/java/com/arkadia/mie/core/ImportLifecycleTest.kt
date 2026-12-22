package com.arkadia.mie.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

/**
 * Import lifecycle: stage ordering, measurable vs indeterminate progress, the single-flight
 * guard that stops a duplicate import, and the failure paths that must leave the project
 * untouched.
 */
class ImportLifecycleTest {

    private fun tempDir(): File = TestSignals.tempDir("mie-import")

    private fun wavBytes(seconds: Double = 1.0, sampleRate: Int = 44100, channels: Int = 2): ByteArray {
        val dir = tempDir()
        val file = File(dir, "src.wav")
        val frames = (seconds * sampleRate).toInt()
        WavCodec.writePcm16(file, TestSignals.sine(440.0, 0.5, sampleRate, frames, channels))
        return file.readBytes()
    }

    @Test
    fun importStagesAreOrderedAndCompleteLast() {
        val order = listOf(
            ImportStage.PICKING,
            ImportStage.READING,
            ImportStage.DECODING,
            ImportStage.COPYING,
            ImportStage.SAVING,
            ImportStage.WAVEFORM_PREPARATION,
            ImportStage.COMPLETE
        )
        assertEquals(7, order.size)
        order.forEachIndexed { index, stage ->
            assertEquals(index, ImportStage.valueOf(stage.name).ordinal)
        }
        assertEquals("Import complete", ImportStage.COMPLETE.label)
    }

    @Test
    fun readingProgressIsMeasurableAndClamped() {
        val progress = OperationProgress.import(ImportStage.READING, "Reading take.wav", 0.42)
        assertEquals(OperationKind.IMPORT, progress.kind)
        assertEquals("READING", progress.stage)
        assertEquals(0.42, progress.fraction!!, 1e-9)
        // A caller cannot make the bar exceed full width.
        assertEquals(1.0, OperationProgress.import(ImportStage.READING, "x", 4.2).fraction!!, 1e-9)
        // Decoding a container with no declared duration is honestly indeterminate.
        assertNull(OperationProgress.import(ImportStage.DECODING, "Decoding").fraction)
    }

    @Test
    fun copyProgressReportsBytesCopiedAgainstTheFileSize() {
        val dir = tempDir()
        val store = ProjectStore(dir)
        val project = store.createProject("Import test")
        val bytes = wavBytes(seconds = 0.5)
        val seen = ArrayList<Pair<Long, Long>>()
        store.importAsset(
            projectId = project.id,
            displayName = "take.wav",
            extension = "wav",
            input = bytes.inputStream(),
            sampleRate = 44100,
            channels = 2,
            durationMs = 500.0,
            totalBytes = bytes.size.toLong(),
            onProgress = { copied, total -> seen += copied to total }
        )
        assertTrue("progress must be reported while copying", seen.isNotEmpty())
        assertTrue("the final report must reach the full size", seen.last().first == bytes.size.toLong())
        assertTrue("the total must be the caller's file size", seen.all { it.second == bytes.size.toLong() })
        // Monotonic: a progress bar that goes backwards is a defect.
        assertEquals(seen.map { it.first }.sorted(), seen.map { it.first })
    }

    @Test
    fun anEmptyFileIsRejectedAndLeavesNoAsset() {
        val dir = tempDir()
        val store = ProjectStore(dir)
        val project = store.createProject("Empty import")
        var failure: Throwable? = null
        try {
            store.importAsset(
                projectId = project.id,
                displayName = "empty.wav",
                extension = "wav",
                input = ByteArray(0).inputStream(),
                sampleRate = 44100,
                channels = 1,
                durationMs = 0.0
            )
        } catch (e: Throwable) {
            failure = e
        }
        assertNotNull("an empty file must fail", failure)
        val reloaded = store.loadProject(project.id)!!
        assertTrue("no track may be created for a failed import", reloaded.tracks.isEmpty())
        assertTrue("no asset may be created for a failed import", reloaded.assets.isEmpty())
        val assetDir = File(dir, "${project.id}/assets")
        assertTrue(
            "the partial file must be removed",
            (assetDir.listFiles() ?: emptyArray()).none { it.name.endsWith(".part") }
        )
    }

    @Test
    fun aCancelledImportLeavesNoAssetAndCanBeRetried() {
        val dir = tempDir()
        val store = ProjectStore(dir)
        val project = store.createProject("Cancel import")
        val bytes = wavBytes(seconds = 1.0)
        val cancellation = Cancellation()
        cancellation.cancel()
        var failure: Throwable? = null
        try {
            store.importAsset(
                projectId = project.id,
                displayName = "take.wav",
                extension = "wav",
                input = bytes.inputStream(),
                sampleRate = 44100,
                channels = 2,
                durationMs = 1000.0,
                totalBytes = bytes.size.toLong(),
                cancellation = cancellation
            )
        } catch (e: Throwable) {
            failure = e
        }
        assertTrue("cancellation must abort the copy", failure is OperationCancelled)
        assertTrue(store.loadProject(project.id)!!.tracks.isEmpty())

        // The same file imports cleanly once the cancellation is not set: a cancel is not sticky.
        val (reloaded, track) = store.importAsset(
            projectId = project.id,
            displayName = "take.wav",
            extension = "wav",
            input = bytes.inputStream(),
            sampleRate = 44100,
            channels = 2,
            durationMs = 1000.0
        )
        assertEquals(1, reloaded.tracks.size)
        assertEquals("take.wav", track.name)
    }

    @Test
    fun duplicateImportIsPreventedByTheSingleFlightGate() {
        val gate = OperationGate("import")
        assertFalse(gate.isRunning)
        assertTrue("the first import starts", gate.tryStart())
        assertTrue(gate.isRunning)
        assertFalse("a second import must not start while one runs", gate.tryStart())
        assertTrue(gate.busyMessage.contains("already running"))
        gate.finish()
        assertFalse(gate.isRunning)
        assertTrue("after the first finishes a new import is allowed", gate.tryStart())
    }

    @Test
    fun anUnsupportedFileIsRejectedByTheHeaderReaderNotDecodedIntoNoise() {
        val dir = tempDir()
        val notAudio = File(dir, "notes.txt").apply { writeText("this is not audio at all") }
        assertNull("a non-WAV file must not claim to be a WAV", WavCodec.readHeaderOrNull(notAudio))
        var failure: Throwable? = null
        try {
            WavCodec.readInfo(notAudio)
        } catch (e: Throwable) {
            failure = e
        }
        assertTrue("reading the header of a non-WAV file must fail loudly", failure is AudioFormatException)
    }

    @Test
    fun aTruncatedWavIsRejected() {
        val dir = tempDir()
        val complete = File(dir, "full.wav")
        WavCodec.writePcm16(complete, TestSignals.sine(440.0, 0.5, 44100, 44100, 1))
        val bytes = complete.readBytes()
        val truncated = File(dir, "cut.wav").apply { writeBytes(bytes.copyOf(bytes.size / 2)) }
        var failure: Throwable? = null
        try {
            WavCodec.read(truncated)
        } catch (e: Throwable) {
            failure = e
        }
        assertTrue("a truncated file must fail rather than return partial audio", failure is AudioFormatException)
    }
}
