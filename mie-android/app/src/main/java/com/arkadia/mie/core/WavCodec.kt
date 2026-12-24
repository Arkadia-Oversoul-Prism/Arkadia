package com.arkadia.mie.core

import java.io.BufferedOutputStream
import java.io.EOFException
import java.io.File
import java.io.FileInputStream
import java.io.FileOutputStream
import java.io.IOException

internal class AudioFormatException(message: String, cause: Throwable? = null) : IOException(message, cause)

/**
 * RIFF/WAVE reader and writer.
 *
 * Read supports uncompressed PCM (8/16/24/32-bit) and IEEE float (32/64-bit), including
 * WAVE_FORMAT_EXTENSIBLE. Compressed payloads are rejected explicitly rather than decoded
 * into noise. The reader walks chunks instead of assuming a 44-byte header, because real
 * files carry LIST/fact/JUNK chunks before `data`.
 */
internal object WavCodec {

    private const val FORMAT_PCM = 1
    private const val FORMAT_FLOAT = 3
    private const val FORMAT_EXTENSIBLE = 0xFFFE

    data class Info(
        val sampleRate: Int,
        val channels: Int,
        val bitsPerSample: Int,
        val formatTag: Int,
        val frames: Int
    ) {
        val isFloat: Boolean get() = formatTag == FORMAT_FLOAT
        fun durationMs(): Double = if (sampleRate == 0) 0.0 else frames * 1000.0 / sampleRate
    }

    fun isWav(file: File): Boolean = readHeaderOrNull(file) != null

    /** Reads only the header, so callers can show metadata without decoding audio. */
    fun readInfo(file: File): Info {
        if (!file.isFile) throw AudioFormatException("Missing audio file: ${file.name}")
        FileInputStream(file).use { input -> return parseLayout(input, file.length()).info }
    }

    fun readHeaderOrNull(file: File): Info? = try {
        if (file.isFile) readInfo(file) else null
    } catch (_: Exception) {
        null
    }

    internal class Layout(val info: Info, val dataOffset: Long)

    /** Canonical header size this codec writes: RIFF + fmt + data, no padding. */
    const val HEADER_BYTES = 44

    /** What a written file declares about itself, including its declared data length. */
    data class Shape(
        val sampleRate: Int,
        val channels: Int,
        val frames: Int,
        val dataBytes: Long
    ) {
        fun durationMs(): Double = if (sampleRate == 0) 0.0 else frames * 1000.0 / sampleRate
    }

    /**
     * Header-only inspection of a finished file. Throws [AudioFormatException] when the header is
     * unreadable or when it declares more data than the file actually contains, which is exactly
     * the "truncated export" case a publish step must refuse.
     */
    fun inspectHeader(file: File): Shape {
        if (!file.isFile) throw AudioFormatException("Missing audio file: ${file.name}")
        FileInputStream(file).use { input ->
            val layout = parseLayout(input, file.length())
            val info = layout.info
            return Shape(info.sampleRate, info.channels, info.frames, file.length() - layout.dataOffset)
        }
    }

    fun read(file: File): AudioBuffer {
        if (!file.isFile) throw AudioFormatException("Missing audio file: ${file.name}")
        if (file.length() < 12) throw AudioFormatException("File is too short to be a WAV: ${file.name}")
        FileInputStream(file).use { input ->
            val layout = parseLayout(input, file.length())
            val info = layout.info
            if (info.frames <= 0) throw AudioFormatException("WAV contains no audio frames: ${file.name}")
            input.channel.position(layout.dataOffset)
            val channels = Array(info.channels) { FloatArray(info.frames) }
            val bytesPerSample = info.bitsPerSample / 8
            val blockAlign = bytesPerSample * info.channels
            val chunk = ByteArray(blockAlign * 8192)
            var frame = 0
            while (frame < info.frames) {
                val framesLeft = info.frames - frame
                val framesWanted = minOf(8192, framesLeft)
                val want = framesWanted * blockAlign
                var read = 0
                while (read < want) {
                    val n = input.read(chunk, read, want - read)
                    if (n < 0) throw AudioFormatException("Truncated WAV data: expected ${info.frames} frames, found $frame")
                    read += n
                }
                var offset = 0
                for (f in 0 until framesWanted) {
                    for (c in 0 until info.channels) {
                        channels[c][frame + f] = decodeSample(chunk, offset, info)
                        offset += bytesPerSample
                    }
                }
                frame += framesWanted
            }
            return AudioBuffer(info.sampleRate, channels)
        }
    }

    private fun parseLayout(input: FileInputStream, fileLength: Long): Layout {
        val riff = ByteArray(12)
        readFully(input, riff, 0, 12)
        if (ascii(riff, 0) != "RIFF") throw AudioFormatException("Not a RIFF file")
        if (ascii(riff, 8) != "WAVE") throw AudioFormatException("RIFF file is not WAVE")

        var formatTag = 0
        var channels = 0
        var sampleRate = 0
        var bitsPerSample = 0
        var dataBytes = -1L
        var dataOffset = -1L

        while (true) {
            val chunkHeader = ByteArray(8)
            val n = readUpTo(input, chunkHeader, 0, 8)
            if (n < 8) break
            val id = ascii(chunkHeader, 0)
            val size = le32(chunkHeader, 4).toLong() and 0xFFFFFFFFL
            when (id) {
                "fmt " -> {
                    if (size < 16) throw AudioFormatException("fmt chunk is too small ($size bytes)")
                    val fmt = ByteArray(size.toInt())
                    readFully(input, fmt, 0, fmt.size)
                    formatTag = le16(fmt, 0)
                    channels = le16(fmt, 2)
                    sampleRate = le32(fmt, 4)
                    bitsPerSample = le16(fmt, 14)
                    if (formatTag == FORMAT_EXTENSIBLE) {
                        if (size < 40) throw AudioFormatException("WAVE_FORMAT_EXTENSIBLE fmt chunk is too small")
                        formatTag = le16(fmt, 24) // first two bytes of the SubFormat GUID
                    }
                }
                "data" -> {
                    dataOffset = input.channel.position()
                    // A streamed WAV may declare 0 or 0xFFFFFFFF; fall back to the bytes present.
                    val available = fileLength - dataOffset
                    dataBytes = when {
                        size == 0L || size == 0xFFFFFFFFL -> available
                        size > available -> throw AudioFormatException(
                            "data chunk declares $size bytes but only $available are present (truncated file)"
                        )
                        else -> size
                    }
                    if (formatTag == 0) throw AudioFormatException("data chunk appears before fmt chunk")
                    break
                }
                else -> skipFully(input, size)
            }
            if (size % 2 == 1L) skipFully(input, 1) // RIFF chunks are word-aligned
        }

        if (formatTag == 0) throw AudioFormatException("WAV has no fmt chunk")
        if (dataOffset < 0) throw AudioFormatException("WAV has no data chunk")
        if (channels <= 0) throw AudioFormatException("WAV declares $channels channels")
        if (sampleRate <= 0) throw AudioFormatException("WAV declares sample rate $sampleRate")
        if (formatTag != FORMAT_PCM && formatTag != FORMAT_FLOAT) {
            throw AudioFormatException("Unsupported WAV encoding (format tag $formatTag); only PCM and IEEE float are decoded")
        }
        if (formatTag == FORMAT_PCM && bitsPerSample !in intArrayOf(8, 16, 24, 32)) {
            throw AudioFormatException("Unsupported PCM bit depth: $bitsPerSample")
        }
        if (formatTag == FORMAT_FLOAT && bitsPerSample !in intArrayOf(32, 64)) {
            throw AudioFormatException("Unsupported float bit depth: $bitsPerSample")
        }
        val blockAlign = (bitsPerSample / 8) * channels
        if (blockAlign <= 0) throw AudioFormatException("Invalid block alignment")
        val frames = (dataBytes / blockAlign).toInt()
        return Layout(Info(sampleRate, channels, bitsPerSample, formatTag, frames), dataOffset)
    }

    private fun decodeSample(bytes: ByteArray, offset: Int, info: Info): Float = when {
        info.formatTag == FORMAT_FLOAT && info.bitsPerSample == 32 ->
            Float.fromBits(le32(bytes, offset))
        info.formatTag == FORMAT_FLOAT && info.bitsPerSample == 64 ->
            java.lang.Double.longBitsToDouble(
                (le32(bytes, offset).toLong() and 0xFFFFFFFFL) or (le32(bytes, offset + 4).toLong() shl 32)
            ).toFloat()
        info.bitsPerSample == 8 -> ((bytes[offset].toInt() and 0xFF) - 128) / 128f
        info.bitsPerSample == 16 -> le16(bytes, offset).toShort() / 32768f
        info.bitsPerSample == 24 -> {
            val v = (bytes[offset].toInt() and 0xFF) or
                ((bytes[offset + 1].toInt() and 0xFF) shl 8) or
                (bytes[offset + 2].toInt() shl 16) // sign-extends from bit 23
            v / 8388608f
        }
        info.bitsPerSample == 32 -> le32(bytes, offset) / 2147483648f
        else -> 0f
    }

    /**
     * Writes canonical 44-byte-header PCM16 WAV. Samples are hard-clamped to [-1, 1] and
     * the count of clamped samples is returned so callers can report it instead of
     * silently claiming a clean render.
     */
    fun writePcm16(file: File, buffer: AudioBuffer): Int {
        require(buffer.channels in 1..2) { "PCM16 export supports 1 or 2 channels, found ${buffer.channels}" }
        file.parentFile?.mkdirs()
        var clamped = 0
        val channels = buffer.channels
        val blockAlign = channels * 2
        val dataBytes = buffer.frames * blockAlign
        BufferedOutputStream(FileOutputStream(file), 1 shl 16).use { out ->
            writeHeader(out, buffer.sampleRate, channels, dataBytes)
            val block = ByteArray(blockAlign * 4096)
            var frame = 0
            while (frame < buffer.frames) {
                val count = minOf(4096, buffer.frames - frame)
                var offset = 0
                for (i in 0 until count) {
                    for (c in 0 until channels) {
                        val raw = buffer.channelData[c][frame + i]
                        val value = when {
                            !raw.isFinite() -> { clamped++; 0f }
                            raw > 1f -> { clamped++; 1f }
                            raw < -1f -> { clamped++; -1f }
                            else -> raw
                        }
                        val s = Math.round(value * 32767f).toInt().coerceIn(-32768, 32767)
                        block[offset++] = (s and 0xFF).toByte()
                        block[offset++] = ((s shr 8) and 0xFF).toByte()
                    }
                }
                out.write(block, 0, count * blockAlign)
                frame += count
            }
            out.flush()
        }
        return clamped
    }

    /** Re-reads a written file and confirms it decodes to the expected shape. */
    fun verify(file: File, expected: AudioBuffer): String? {
        if (!file.isFile) return "file was not created"
        return try {
            val info = readInfo(file)
            if (info.sampleRate != expected.sampleRate) return "sample rate ${info.sampleRate} != ${expected.sampleRate}"
            if (info.channels != expected.channels) return "channels ${info.channels} != ${expected.channels}"
            if (info.frames != expected.frames) return "frames ${info.frames} != ${expected.frames}"
            if (file.length() != 44L + expected.frames.toLong() * expected.channels * 2) {
                return "file length ${file.length()} does not match the declared frame count"
            }
            null
        } catch (e: Exception) {
            "verification failed: ${e.message}"
        }
    }

    fun writeHeader(out: java.io.OutputStream, sampleRate: Int, channels: Int, dataBytes: Int) {
        fun ascii(s: String) = out.write(s.toByteArray(Charsets.US_ASCII))
        fun u16(v: Int) { out.write(v and 0xFF); out.write((v shr 8) and 0xFF) }
        fun u32(v: Int) { u16(v and 0xFFFF); u16((v ushr 16) and 0xFFFF) }
        ascii("RIFF"); u32(36 + dataBytes); ascii("WAVE")
        ascii("fmt "); u32(16); u16(FORMAT_PCM); u16(channels)
        u32(sampleRate); u32(sampleRate * channels * 2); u16(channels * 2); u16(16)
        ascii("data"); u32(dataBytes)
    }

    private fun readFully(input: java.io.InputStream, target: ByteArray, offset: Int, length: Int) {
        val n = readUpTo(input, target, offset, length)
        if (n < length) throw AudioFormatException("Unexpected end of file")
    }

    private fun readUpTo(input: java.io.InputStream, target: ByteArray, offset: Int, length: Int): Int {
        var read = 0
        while (read < length) {
            val n = input.read(target, offset + read, length - read)
            if (n < 0) break
            read += n
        }
        return read
    }

    private fun skipFully(input: FileInputStream, count: Long) {
        var remaining = count
        while (remaining > 0) {
            val skipped = input.skip(remaining)
            if (skipped <= 0) {
                if (input.read() < 0) throw EOFException("Unexpected end of file while skipping")
                remaining -= 1
            } else {
                remaining -= skipped
            }
        }
    }

    private fun ascii(bytes: ByteArray, offset: Int) = String(bytes, offset, 4, Charsets.US_ASCII)

    private fun le16(b: ByteArray, i: Int) = (b[i].toInt() and 0xFF) or ((b[i + 1].toInt() and 0xFF) shl 8)

    private fun le32(b: ByteArray, i: Int) =
        le16(b, i) or (le16(b, i + 2) shl 16)

    /**
     * Streaming PCM16 writer whose size is only known at the end.
     *
     * A decoder produces frames it cannot count in advance, and holding them until the total is
     * known is exactly what runs a phone out of memory. This writes a placeholder header, appends
     * frames as they arrive, then rewrites the two size fields. The result is a canonical
     * 44-byte-header PCM16 WAV, identical to [writePcm16] for the same samples.
     */
    class Pcm16Writer(file: File, private val sampleRate: Int, private val channels: Int) : java.io.Closeable {
        private val raf = java.io.RandomAccessFile(file.apply { parentFile?.mkdirs() }, "rw")
        private var frames = 0L
        private var closed = false

        init {
            require(channels in 1..2) { "PCM16 supports 1 or 2 channels, found $channels" }
            raf.setLength(0)
            raf.write(ByteArray(HEADER_BYTES))
        }

        fun write(interleaved: FloatArray, frameCount: Int): Int {
            require(frameCount >= 0)
            val block = ByteArray(frameCount * channels * 2)
            var offset = 0
            var clamped = 0
            for (i in 0 until frameCount * channels) {
                val raw = interleaved[i]
                val value = when {
                    !raw.isFinite() -> { clamped++; 0f }
                    raw > 1f -> { clamped++; 1f }
                    raw < -1f -> { clamped++; -1f }
                    else -> raw
                }
                val s = Math.round(value * 32767f).toInt().coerceIn(-32768, 32767)
                block[offset++] = (s and 0xFF).toByte()
                block[offset++] = ((s shr 8) and 0xFF).toByte()
            }
            raf.write(block, 0, block.size)
            frames += frameCount
            return clamped
        }

        fun framesWritten(): Long = frames

        override fun close() {
            if (closed) return
            closed = true
            try {
                val dataBytes = frames * channels * 2
                require(dataBytes <= Int.MAX_VALUE - 44) { "audio is too long for a WAV container" }
                raf.seek(0)
                val header = java.io.ByteArrayOutputStream(HEADER_BYTES)
                writeHeader(header, sampleRate, channels, dataBytes.toInt())
                raf.write(header.toByteArray())
                raf.setLength(HEADER_BYTES.toLong() + dataBytes)
            } finally {
                runCatching { raf.close() }
            }
        }

        companion object {
            const val HEADER_BYTES = WavCodec.HEADER_BYTES
        }
    }

    /** Opens a seekable streaming reader, so playback never has to hold a whole take in memory. */
    fun openStream(file: File): WavStream = WavStream.open(file, ::parseLayout, ::decodeSample)

    /**
     * Reads PCM frames from disk on demand. A player pulls one small chunk at a time, so a
     * 40-minute take costs a few kilobytes of heap instead of hundreds of megabytes.
     */
    class WavStream private constructor(
        private val input: FileInputStream,
        private val info: Info,
        private val dataOffset: Long,
        private val decode: (ByteArray, Int, Info) -> Float
    ) : java.io.Closeable {

        val sampleRate: Int get() = info.sampleRate
        val channels: Int get() = info.channels
        val frames: Int get() = info.frames
        val durationMs: Double get() = info.durationMs()

        private val bytesPerSample = info.bitsPerSample / 8
        private val blockAlign = bytesPerSample * info.channels

        fun seekToFrame(frame: Int) {
            val clamped = frame.coerceIn(0, info.frames)
            input.channel.position(dataOffset + clamped.toLong() * blockAlign)
        }

        /** Fills [into] with up to `framesWanted` frames; returns the number of frames read. */
        fun read(into: Array<FloatArray>, framesWanted: Int): Int {
            if (framesWanted <= 0) return 0
            val want = framesWanted * blockAlign
            val chunk = ByteArray(want)
            var read = 0
            while (read < want) {
                val n = input.read(chunk, read, want - read)
                if (n < 0) break
                read += n
            }
            val framesRead = read / blockAlign
            if (framesRead <= 0) return 0
            var offset = 0
            for (f in 0 until framesRead) {
                for (c in 0 until info.channels) {
                    if (c < into.size && f < into[c].size) into[c][f] = decode(chunk, offset, info)
                    offset += bytesPerSample
                }
            }
            return framesRead
        }

        override fun close() {
            runCatching { input.close() }
        }

        companion object {
            fun open(
                file: File,
                parse: (FileInputStream, Long) -> Layout,
                decode: (ByteArray, Int, Info) -> Float
            ): WavStream {
                if (!file.isFile) throw AudioFormatException("Missing audio file: ${file.name}")
                val input = FileInputStream(file)
                try {
                    val layout = parse(input, file.length())
                    input.channel.position(layout.dataOffset)
                    return WavStream(input, layout.info, layout.dataOffset, decode)
                } catch (e: Throwable) {
                    runCatching { input.close() }
                    throw e
                }
            }
        }
    }
}
