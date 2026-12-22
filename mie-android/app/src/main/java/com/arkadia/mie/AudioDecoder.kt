package com.arkadia.mie

import android.media.MediaCodec
import android.media.MediaExtractor
import android.media.MediaFormat
import com.arkadia.mie.core.AudioBuffer
import com.arkadia.mie.core.AudioFormatException
import com.arkadia.mie.core.WavCodec
import java.io.File
import java.nio.ByteBuffer
import java.nio.ByteOrder

/**
 * Decodes an imported file into the engine's float buffer.
 *
 * WAV is read by the project's own codec (so what the engine analyses is exactly what the
 * file contains). Other containers are decoded by the platform codec into PCM and converted
 * here; if the device cannot decode a format, the failure is reported instead of being
 * replaced by silence. The original file is never modified — only read.
 */
internal object AudioDecoder {

    private const val MAX_SECONDS = 20 * 60

    fun decode(file: File): AudioBuffer {
        if (!file.isFile) throw AudioFormatException("Missing audio file: ${file.name}")
        val header = WavCodec.readHeaderOrNull(file)
        if (header != null) {
            val buffer = WavCodec.read(file)
            if (buffer.durationMs() > MAX_SECONDS * 1000) throw AudioFormatException("File is longer than the 20 minute limit")
            return buffer
        }
        return decodeWithPlatformCodec(file)
    }

    /** Reads only what the UI needs for a track row, without decoding the whole file. */
    fun describe(file: File): WavCodec.Info? = WavCodec.readHeaderOrNull(file)

    private fun decodeWithPlatformCodec(file: File): AudioBuffer {
        val extractor = MediaExtractor()
        var codec: MediaCodec? = null
        try {
            extractor.setDataSource(file.absolutePath)
            var trackIndex = -1
            var format: MediaFormat? = null
            for (i in 0 until extractor.trackCount) {
                val candidate = extractor.getTrackFormat(i)
                val mime = candidate.getString(MediaFormat.KEY_MIME) ?: continue
                if (mime.startsWith("audio/")) {
                    trackIndex = i
                    format = candidate
                    break
                }
            }
            if (trackIndex < 0 || format == null) throw AudioFormatException("No audio track found in ${file.name}")
            extractor.selectTrack(trackIndex)
            val mime = format.getString(MediaFormat.KEY_MIME)!!
            val sampleRate = format.getInteger(MediaFormat.KEY_SAMPLE_RATE)
            val channelCount = format.getInteger(MediaFormat.KEY_CHANNEL_COUNT)
            if (sampleRate <= 0 || channelCount <= 0) throw AudioFormatException("File reports no usable audio format")
            val maxFrames = MAX_SECONDS * sampleRate

            codec = MediaCodec.createDecoderByType(mime)
            codec.configure(format, null, null, 0)
            codec.start()

            val chunks = Array(channelCount) { ArrayList<FloatArray>() }
            var totalFrames = 0
            var encoding = -1
            val info = MediaCodec.BufferInfo()
            var inputDone = false
            var outputDone = false
            while (!outputDone) {
                if (!inputDone) {
                    val inputIndex = codec.dequeueInputBuffer(10_000)
                    if (inputIndex >= 0) {
                        val inputBuffer = codec.getInputBuffer(inputIndex)!!
                        val size = extractor.readSampleData(inputBuffer, 0)
                        if (size < 0) {
                            codec.queueInputBuffer(inputIndex, 0, 0, 0, MediaCodec.BUFFER_FLAG_END_OF_STREAM)
                            inputDone = true
                        } else {
                            codec.queueInputBuffer(inputIndex, 0, size, extractor.sampleTime, 0)
                            extractor.advance()
                        }
                    }
                }
                val outputIndex = codec.dequeueOutputBuffer(info, 10_000)
                when {
                    outputIndex >= 0 -> {
                        val outputBuffer = codec.getOutputBuffer(outputIndex)
                        if (outputBuffer != null && info.size > 0) {
                            if (encoding < 0) encoding = outputEncoding(codec)
                            val frames = appendPcm(outputBuffer, info, encoding, channelCount, chunks)
                            totalFrames += frames
                            if (totalFrames > maxFrames) {
                                throw AudioFormatException("File is longer than the 20 minute limit")
                            }
                        }
                        codec.releaseOutputBuffer(outputIndex, false)
                        if (info.flags and MediaCodec.BUFFER_FLAG_END_OF_STREAM != 0) outputDone = true
                    }
                    outputIndex == MediaCodec.INFO_OUTPUT_FORMAT_CHANGED -> encoding = outputEncoding(codec)
                }
            }
            if (totalFrames == 0) throw AudioFormatException("Decoder produced no audio for ${file.name}")
            val channels = Array(channelCount) { c ->
                val parts = chunks[c]
                val out = FloatArray(totalFrames)
                var offset = 0
                for (part in parts) {
                    part.copyInto(out, offset)
                    offset += part.size
                }
                out
            }
            return AudioBuffer(sampleRate, channels)
        } catch (e: AudioFormatException) {
            throw e
        } catch (e: Exception) {
            throw AudioFormatException("This device could not decode ${file.name}: ${e.message}", e)
        } finally {
            runCatching { codec?.stop() }
            runCatching { codec?.release() }
            runCatching { extractor.release() }
        }
    }

    private fun outputEncoding(codec: MediaCodec): Int = runCatching {
        codec.outputFormat.getInteger(MediaFormat.KEY_PCM_ENCODING)
    }.getOrDefault(android.media.AudioFormat.ENCODING_PCM_16BIT)

    private fun appendPcm(
        buffer: ByteBuffer,
        info: MediaCodec.BufferInfo,
        encoding: Int,
        channelCount: Int,
        chunks: Array<ArrayList<FloatArray>>
    ): Int {
        buffer.position(info.offset)
        buffer.limit(info.offset + info.size)
        val order = buffer.order(ByteOrder.LITTLE_ENDIAN)
        val bytesPerSample = when (encoding) {
            android.media.AudioFormat.ENCODING_PCM_FLOAT -> 4
            android.media.AudioFormat.ENCODING_PCM_8BIT -> 1
            else -> 2
        }
        val frames = info.size / (bytesPerSample * channelCount)
        if (frames <= 0) return 0
        val perChannel = Array(channelCount) { FloatArray(frames) }
        for (frame in 0 until frames) {
            for (channel in 0 until channelCount) {
                val value = when (encoding) {
                    android.media.AudioFormat.ENCODING_PCM_FLOAT -> order.float
                    android.media.AudioFormat.ENCODING_PCM_8BIT -> ((order.get().toInt() and 0xFF) - 128) / 128f
                    else -> order.short / 32768f
                }
                perChannel[channel][frame] = value
            }
        }
        for (channel in 0 until channelCount) chunks[channel].add(perChannel[channel])
        return frames
    }
}
