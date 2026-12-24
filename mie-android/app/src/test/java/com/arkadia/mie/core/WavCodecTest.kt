package com.arkadia.mie.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Test
import java.io.ByteArrayInputStream
import java.io.File

class WavCodecTest {

    @Test
    fun writesCanonicalPcm16HeaderAndRoundTripsSamples() {
        val dir = TestSignals.tempDir("wav-rt")
        try {
            val buffer = TestSignals.sine(440.0, 0.5, frames = 4410)
            val file = File(dir, "tone.wav")
            val clamped = WavCodec.writePcm16(file, buffer)
            assertEquals(0, clamped)

            val bytes = file.readBytes()
            assertEquals("RIFF", String(bytes, 0, 4))
            assertEquals("WAVE", String(bytes, 8, 4))
            assertEquals("fmt ", String(bytes, 12, 4))
            assertEquals("data", String(bytes, 36, 4))
            assertEquals(36 + 4410 * 2, le32(bytes, 4))
            assertEquals(1, le16(bytes, 20)) // PCM
            assertEquals(1, le16(bytes, 22)) // mono
            assertEquals(44_100, le32(bytes, 24))
            assertEquals(16, le16(bytes, 34))
            assertEquals(4410 * 2, le32(bytes, 40))

            val read = WavCodec.read(file)
            assertEquals(44_100, read.sampleRate)
            assertEquals(1, read.channels)
            assertEquals(4410, read.frames)
            assertEquals(0.5, read.channelData[0].maxOf { kotlin.math.abs(it) }.toDouble(), 0.001)
        } finally {
            dir.deleteRecursively()
        }
    }

    @Test
    fun readsStereoAndPreservesChannelSeparation() {
        val dir = TestSignals.tempDir("wav-stereo")
        try {
            val frames = 1000
            val left = FloatArray(frames) { 0.5f }
            val right = FloatArray(frames) { -0.25f }
            val file = File(dir, "stereo.wav")
            WavCodec.writePcm16(file, AudioBuffer(48_000, arrayOf(left, right)))
            val read = WavCodec.read(file)
            assertEquals(2, read.channels)
            assertEquals(48_000, read.sampleRate)
            assertEquals(0.5, read.channelData[0][10].toDouble(), 0.001)
            assertEquals(-0.25, read.channelData[1][10].toDouble(), 0.001)
        } finally {
            dir.deleteRecursively()
        }
    }

    @Test
    fun readsPcm24AndFloat32Payloads() {
        val dir = TestSignals.tempDir("wav-formats")
        try {
            val pcm24 = File(dir, "pcm24.wav")
            writeRawWav(pcm24, formatTag = 1, bits = 24, channels = 1, frames = 4, payload = pcm24Payload())
            val read24 = WavCodec.read(pcm24)
            assertEquals(4, read24.frames)
            assertEquals(0.5, read24.channelData[0][1].toDouble(), 0.01)

            val float32 = File(dir, "float32.wav")
            writeRawWav(float32, formatTag = 3, bits = 32, channels = 1, frames = 2, payload = floatPayload())
            val readFloat = WavCodec.read(float32)
            assertEquals(2, readFloat.frames)
            assertEquals(0.5, readFloat.channelData[0][0].toDouble(), 0.0001)
            assertEquals(-0.75, readFloat.channelData[0][1].toDouble(), 0.0001)
        } finally {
            dir.deleteRecursively()
        }
    }

    @Test
    fun rejectsTruncatedDataChunk() {
        val dir = TestSignals.tempDir("wav-truncated")
        try {
            val file = File(dir, "truncated.wav")
            writeRawWav(file, formatTag = 1, bits = 16, channels = 1, frames = 100, payload = ByteArray(50))
            try {
                WavCodec.read(file)
                fail("A truncated WAV must not decode")
            } catch (e: AudioFormatException) {
                assertTrue(e.message!!.contains("truncated"))
            }
        } finally {
            dir.deleteRecursively()
        }
    }

    @Test
    fun rejectsNonRiffAndNonWaveAndEmptyFiles() {
        val dir = TestSignals.tempDir("wav-bad")
        try {
            val notRiff = File(dir, "x.wav").apply { writeBytes(ByteArray(64) { 1 }) }
            assertRejected(notRiff)
            val notWave = File(dir, "y.wav").apply {
                val b = ByteArray(12)
                "RIFF".toByteArray().copyInto(b, 0)
                "AVI ".toByteArray().copyInto(b, 8)
                writeBytes(b)
            }
            assertRejected(notWave)
            val empty = File(dir, "z.wav").apply { writeBytes(ByteArray(0)) }
            assertRejected(empty)
        } finally {
            dir.deleteRecursively()
        }
    }

    @Test
    fun rejectsCompressedEncodingInsteadOfDecodingNoise() {
        val dir = TestSignals.tempDir("wav-compressed")
        try {
            val file = File(dir, "adpcm.wav")
            writeRawWav(file, formatTag = 2, bits = 4, channels = 1, frames = 10, payload = ByteArray(40))
            try {
                WavCodec.read(file)
                fail("Compressed WAV must be rejected explicitly")
            } catch (e: AudioFormatException) {
                assertTrue(e.message!!.contains("Unsupported WAV encoding"))
            }
        } finally {
            dir.deleteRecursively()
        }
    }

    @Test
    fun skipsUnknownChunksBeforeData() {
        val dir = TestSignals.tempDir("wav-chunks")
        try {
            val file = File(dir, "list.wav")
            val pcm = pcm16Payload(floatArrayOf(0.25f, -0.25f))
            val out = java.io.ByteArrayOutputStream()
            out.write("RIFF".toByteArray())
            out.write(le32Bytes(4 + 24 + 8 + 16 + 8 + pcm.size))
            out.write("WAVE".toByteArray())
            out.write("LIST".toByteArray()); out.write(le32Bytes(8)); out.write(ByteArray(8))
            out.write("fmt ".toByteArray()); out.write(le32Bytes(16))
            out.write(le16Bytes(1)); out.write(le16Bytes(1))
            out.write(le32Bytes(44_100)); out.write(le32Bytes(88_200))
            out.write(le16Bytes(2)); out.write(le16Bytes(16))
            out.write("data".toByteArray()); out.write(le32Bytes(pcm.size)); out.write(pcm)
            file.writeBytes(out.toByteArray())
            val read = WavCodec.read(file)
            assertEquals(2, read.frames)
            assertEquals(0.25, read.channelData[0][0].toDouble(), 0.001)
        } finally {
            dir.deleteRecursively()
        }
    }

    @Test
    fun verifyDetectsShapeMismatch() {
        val dir = TestSignals.tempDir("wav-verify")
        try {
            val buffer = TestSignals.sine(440.0, 0.4, frames = 200)
            val file = File(dir, "ok.wav")
            WavCodec.writePcm16(file, buffer)
            assertNull(WavCodec.verify(file, buffer))
            val other = TestSignals.sine(440.0, 0.4, frames = 400)
            assertNotNull(WavCodec.verify(file, other))
            val missing = File(dir, "missing.wav")
            assertNotNull(WavCodec.verify(missing, buffer))
        } finally {
            dir.deleteRecursively()
        }
    }

    @Test
    fun writeReportsClampedSamplesInsteadOfHidingThem() {
        val dir = TestSignals.tempDir("wav-clamp")
        try {
            val hot = AudioBuffer(44_100, arrayOf(floatArrayOf(1.5f, -2f, 0.2f)))
            val file = File(dir, "hot.wav")
            val clamped = WavCodec.writePcm16(file, hot)
            assertEquals(2, clamped)
            val read = WavCodec.read(file)
            assertTrue(read.channelData[0].maxOf { kotlin.math.abs(it) } <= 1.0f)
        } finally {
            dir.deleteRecursively()
        }
    }

    @Test
    fun importFromStreamKeepsBytesIdentical() {
        val dir = TestSignals.tempDir("wav-stream")
        try {
            val buffer = TestSignals.sine(220.0, 0.3, frames = 500)
            val source = File(dir, "source.wav")
            WavCodec.writePcm16(source, buffer)
            val original = source.readBytes()
            val store = ProjectStore(File(dir, "projects"))
            val project = store.createProject("Import test")
            val (_, track) = store.importAsset(
                project.id,
                "source.wav",
                "wav",
                ByteArrayInputStream(original),
                44_100,
                1,
                500.0 / 44.1
            )
            val stored = store.assetFile(project.id, track.assetId)
            assertTrue(original.contentEquals(stored.readBytes()))
            assertEquals(ProjectStore.sha256(original), ProjectStore.sha256(stored))
        } finally {
            dir.deleteRecursively()
        }
    }

    private fun assertRejected(file: File) {
        try {
            WavCodec.read(file)
            fail("Expected ${file.name} to be rejected")
        } catch (_: AudioFormatException) {
        }
    }

    private fun pcm24Payload(): ByteArray {
        val out = java.io.ByteArrayOutputStream()
        // 0.0, 0.5, -0.5, 0.25 in 24-bit two's complement
        listOf(0, 4194304, -4194304, 2097152).forEach { value ->
            out.write(value and 0xFF)
            out.write((value shr 8) and 0xFF)
            out.write((value shr 16) and 0xFF)
        }
        return out.toByteArray()
    }

    private fun floatPayload(): ByteArray {
        val out = java.io.ByteArrayOutputStream()
        listOf(0.5f, -0.75f).forEach { value ->
            val bits = java.lang.Float.floatToIntBits(value)
            out.write(le32Bytes(bits))
        }
        return out.toByteArray()
    }

    private fun pcm16Payload(samples: FloatArray): ByteArray {
        val out = java.io.ByteArrayOutputStream()
        samples.forEach { s ->
            val v = Math.round(s * 32767f).toInt()
            out.write(v and 0xFF)
            out.write((v shr 8) and 0xFF)
        }
        return out.toByteArray()
    }

    private fun writeRawWav(file: File, formatTag: Int, bits: Int, channels: Int, frames: Int, payload: ByteArray) {
        val out = java.io.ByteArrayOutputStream()
        out.write("RIFF".toByteArray())
        out.write(le32Bytes(36 + payload.size))
        out.write("WAVE".toByteArray())
        out.write("fmt ".toByteArray()); out.write(le32Bytes(16))
        out.write(le16Bytes(formatTag)); out.write(le16Bytes(channels))
        out.write(le32Bytes(44_100)); out.write(le32Bytes(44_100 * channels * bits / 8))
        out.write(le16Bytes(channels * bits / 8)); out.write(le16Bytes(bits))
        out.write("data".toByteArray()); out.write(le32Bytes(frames * channels * bits / 8))
        out.write(payload)
        file.writeBytes(out.toByteArray())
    }

    private fun le16(b: ByteArray, i: Int) = (b[i].toInt() and 0xFF) or ((b[i + 1].toInt() and 0xFF) shl 8)
    private fun le32(b: ByteArray, i: Int) = le16(b, i) or (le16(b, i + 2) shl 16)
    private fun le16Bytes(v: Int) = byteArrayOf((v and 0xFF).toByte(), ((v shr 8) and 0xFF).toByte())
    private fun le32Bytes(v: Int) = le16Bytes(v and 0xFFFF) + le16Bytes((v ushr 16) and 0xFFFF)
}
