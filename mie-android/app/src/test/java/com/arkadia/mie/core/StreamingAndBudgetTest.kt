package com.arkadia.mie.core

import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import java.io.File

/**
 * The two pieces that keep long takes inside a phone's memory: chunked reading/writing of WAV
 * audio, and the budget arithmetic the store refuses work against.
 */
class StreamingAndBudgetTest {

    private lateinit var dir: File

    @Before
    fun setUp() {
        dir = TestSignals.tempDir("mie-stream")
    }

    @After
    fun tearDown() {
        dir.deleteRecursively()
    }

    @Test
    fun streamingReadMatchesAWholeFileRead() {
        val source = TestSignals.sine(440.0, 0.5, 44_100, 20_000, 2)
        val file = File(dir, "take.wav")
        WavCodec.writePcm16(file, source)
        val whole = WavCodec.read(file)

        val stream = WavCodec.openStream(file)
        try {
            assertEquals(whole.sampleRate, stream.sampleRate)
            assertEquals(whole.channels, stream.channels)
            assertEquals(whole.frames, stream.frames)
            val chunk = Array(stream.channels) { FloatArray(1024) }
            var frame = 0
            while (true) {
                val read = stream.read(chunk, 1024)
                if (read <= 0) break
                for (c in 0 until stream.channels) {
                    for (i in 0 until read) {
                        assertEquals(
                            "sample mismatch at frame ${frame + i} channel $c",
                            whole.channelData[c][frame + i],
                            chunk[c][i],
                            1e-7f
                        )
                    }
                }
                frame += read
            }
            assertEquals(whole.frames, frame)
        } finally {
            stream.close()
        }
    }

    @Test
    fun streamingSeekReadsFromTheRequestedFrame() {
        val source = TestSignals.sine(220.0, 0.5, 44_100, 8000, 1)
        val file = File(dir, "seek.wav")
        WavCodec.writePcm16(file, source)
        val whole = WavCodec.read(file)
        WavCodec.openStream(file).use { stream ->
            stream.seekToFrame(4000)
            val chunk = Array(1) { FloatArray(64) }
            val read = stream.read(chunk, 64)
            assertEquals(64, read)
            assertEquals(whole.channelData[0][4000], chunk[0][0], 1e-7f)
            assertEquals(whole.channelData[0][4063], chunk[0][63], 1e-7f)
        }
    }

    @Test
    fun aSeekPastTheEndIsClampedAndReadsNothing() {
        val file = File(dir, "short.wav")
        WavCodec.writePcm16(file, TestSignals.sine(440.0, 0.5, 44_100, 1000, 1))
        WavCodec.openStream(file).use { stream ->
            stream.seekToFrame(999_999)
            assertEquals(0, stream.read(Array(1) { FloatArray(16) }, 16))
            stream.seekToFrame(-5)
            assertEquals(16, stream.read(Array(1) { FloatArray(16) }, 16))
        }
    }

    @Test
    fun theStreamingWriterProducesTheSameFileAsTheInMemoryWriter() {
        val source = TestSignals.sine(330.0, 0.4, 48_000, 5000, 2)
        val expected = File(dir, "expected.wav")
        WavCodec.writePcm16(expected, source)

        val streamed = File(dir, "streamed.wav")
        WavCodec.Pcm16Writer(streamed, source.sampleRate, source.channels).use { writer ->
            val interleaved = FloatArray(512 * source.channels)
            var frame = 0
            while (frame < source.frames) {
                val count = minOf(512, source.frames - frame)
                var index = 0
                for (i in 0 until count) {
                    for (c in 0 until source.channels) interleaved[index++] = source.channelData[c][frame + i]
                }
                writer.write(interleaved, count)
                frame += count
            }
            assertEquals(source.frames.toLong(), writer.framesWritten())
        }
        assertEquals("streamed WAV must be byte-identical", expected.readBytes().toList(), streamed.readBytes().toList())
        val reread = WavCodec.read(streamed)
        assertEquals(source.frames, reread.frames)
        assertEquals(source.sampleRate, reread.sampleRate)
    }

    @Test
    fun theStreamingWriterClampsOutOfRangeSamplesAndReportsThem() {
        val file = File(dir, "hot.wav")
        var clamped = 0
        WavCodec.Pcm16Writer(file, 44_100, 1).use { writer ->
            clamped += writer.write(floatArrayOf(2f, -2f, 0.5f, Float.NaN), 4)
        }
        assertEquals("three samples needed clamping", 3, clamped)
        val read = WavCodec.read(file)
        // PCM16 full scale is 32767/32768, hence the tolerance rather than exact equality.
        assertEquals(1f, read.channelData[0][0], 1e-4f)
        assertEquals(-1f, read.channelData[0][1], 1e-4f)
        assertEquals(0f, read.channelData[0][3], 1e-6f)
    }

    @Test
    fun budgetArithmeticCountsEveryLiveCopy() {
        val frames = 44_100 * 60 // one minute
        val channels = 2
        val oneCopy = frames.toLong() * channels * 4
        assertEquals(oneCopy, AudioBudget.audioBytes(frames, channels))
        assertEquals("render holds the source and the chain output", oneCopy * 2, AudioBudget.renderPeakBytes(frames, channels))
        assertEquals("analysis holds the buffer and a K-weighted copy", oneCopy * 2, AudioBudget.analyzePeakBytes(frames, channels))

        val budget = AudioBudget.budgetFor(512L * 1024 * 1024)
        assertEquals((512L * 1024 * 1024 * AudioBudget.HEAP_FRACTION).toLong(), budget)
        assertTrue("a tiny heap still gets a usable floor", AudioBudget.budgetFor(1L) >= 32L * 1024 * 1024)
    }

    @Test
    fun budgetFitsAndLimitsAgreeWithEachOther() {
        val channels = 2
        val sampleRate = 44_100
        val budget = 100L * 1024 * 1024
        val maxFrames = AudioBudget.maxFrames(budget, channels)
        assertTrue("the limit itself must fit", AudioBudget.fits(AudioBudget.renderPeakBytes(maxFrames, channels), budget))
        assertFalse(
            "one frame beyond the limit must not fit",
            AudioBudget.fits(AudioBudget.renderPeakBytes(maxFrames + 1, channels), budget)
        )
        assertEquals(maxFrames / sampleRate, AudioBudget.maxSeconds(budget, channels, sampleRate))
    }

    @Test
    fun theRefusalNamesTheTakeTheDeviceAndTheRemedy() {
        val budget = 100L * 1024 * 1024
        val frames = 44_100 * 600 // ten minutes, stereo
        val message = AudioBudget.refusal(
            durationMs = 600_000.0,
            channels = 2,
            sampleRate = 44_100,
            requiredBytes = AudioBudget.renderPeakBytes(frames, 2),
            budgetBytes = budget
        )
        assertTrue(message, message.contains("10.0 min"))
        assertTrue(message, message.contains("this device can safely render about"))
        assertTrue(message, message.contains("Trim the take"))
        assertTrue(message, message.contains("2-channel"))
    }

    @Test
    fun describeUsesReadableUnits() {
        assertEquals("512 MB", AudioBudget.describe(512L * 1024 * 1024))
        assertEquals("20.0 MB", AudioBudget.describe(20L * 1024 * 1024))
    }
}
