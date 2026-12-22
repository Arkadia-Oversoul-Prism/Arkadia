package com.arkadia.mie

import android.media.MediaCodec
import android.media.MediaExtractor
import android.media.MediaFormat
import com.arkadia.mie.core.AudioFormatException
import com.arkadia.mie.core.Cancellation
import com.arkadia.mie.core.WavCodec
import java.io.File
import java.nio.ByteBuffer
import java.nio.ByteOrder

/**
 * Decodes an imported file into a PCM16 WAV working copy on disk.
 *
 * WAV is not decoded at all: the file already is the working copy, so the importer only reads
 * its header. Other containers are decoded by the platform codec and streamed straight to a
 * [WavCodec.Pcm16Writer], chunk by chunk. That is deliberate — the previous implementation
 * accumulated every decoded chunk in memory and then copied them into a second full-size array,
 * which is two to three times the size of the audio and runs a phone out of memory on a
 * multi-minute take. Streaming keeps the peak allocation at one codec buffer.
 *
 * The original file is never modified; only read.
 */
internal object AudioDecoder {

    const val MAX_SECONDS = 20 * 60

    /** Header information for the UI, without decoding anything. */
    fun describe(file: File): WavCodec.Info? = WavCodec.readHeaderOrNull(file)

    /**
     * Decodes [input] into [output] as PCM16 WAV.
     *
     * @param onProgress fraction of the expected duration decoded, or null when the container
     *   does not declare a duration (in which case the UI shows indeterminate progress).
     */
    fun decodeToWav(
        input: File,
        output: File,
        onProgress: ((Double?) -> Unit)? = null,
        cancellation: Cancellation? = null
    ): WavCodec.Info {
        if (!input.isFile) throw AudioFormatException("The selected file is no longer available")
        val header = WavCodec.readHeaderOrNull(input)
        if (header != null) {
            if (header.frames <= 0) throw AudioFormatException("${input.name} contains no audio frames")
            if (header.durationMs() > MAX_SECONDS * 1000) {
                throw AudioFormatException("File is longer than the 20 minute limit")
            }
            onProgress?.invoke(1.0)
            return header
        }
        return decodeWithPlatformCodec(input, output, onProgress, cancellation)
    }

    private fun decodeWithPlatformCodec(
        input: File,
        output: File,
        onProgress: ((Double?) -> Unit)?,
        cancellation: Cancellation?
    ): WavCodec.Info {
        val extractor = MediaExtractor()
        var codec: MediaCodec? = null
        var writer: WavCodec.Pcm16Writer? = null
        try {
            extractor.setDataSource(input.absolutePath)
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
            if (trackIndex < 0 || format == null) throw AudioFormatException("No audio track found in ${input.name}")
            extractor.selectTrack(trackIndex)
            val mime = format.getString(MediaFormat.KEY_MIME)!!
            val sampleRate = format.getInteger(MediaFormat.KEY_SAMPLE_RATE)
            var channelCount = format.getInteger(MediaFormat.KEY_CHANNEL_COUNT)
            if (sampleRate <= 0 || channelCount <= 0) throw AudioFormatException("File reports no usable audio format")
            if (channelCount > 2) {
                // Downmix is not attempted; reporting is better than silently dropping channels.
                throw AudioFormatException("${input.name} has $channelCount channels; MIE Studio imports mono or stereo")
            }
            val maxFrames = MAX_SECONDS.toLong() * sampleRate
            val declaredDurationUs = runCatching { format.getLong(MediaFormat.KEY_DURATION) }.getOrDefault(0L)
            val expectedFrames = if (declaredDurationUs > 0) declaredDurationUs * sampleRate / 1_000_000 else 0L

            codec = MediaCodec.createDecoderByType(mime)
            codec.configure(format, null, null, 0)
            codec.start()

            var totalFrames = 0L
            var encoding = -1
            var started = false
            val info = MediaCodec.BufferInfo()
            var inputDone = false
            var outputDone = false
            val scratch = FloatArray(4096 * 2)
            while (!outputDone) {
                cancellation?.check()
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
                            if (encoding < 0) {
                                encoding = outputEncoding(codec)
                                channelCount = runCatching {
                                    codec.outputFormat.getInteger(MediaFormat.KEY_CHANNEL_COUNT)
                                }.getOrDefault(channelCount).coerceIn(1, 2)
                            }
                            if (!started) {
                                writer = WavCodec.Pcm16Writer(output, sampleRate, channelCount)
                                started = true
                            }
                            val frames = appendPcm(outputBuffer, info, encoding, channelCount, writer!!, scratch)
                            totalFrames += frames
                            if (totalFrames > maxFrames) {
                                throw AudioFormatException("File is longer than the 20 minute limit")
                            }
                            if (expectedFrames > 0) {
                                onProgress?.invoke((totalFrames.toDouble() / expectedFrames).coerceIn(0.0, 1.0))
                            } else {
                                onProgress?.invoke(null)
                            }
                        }
                        codec.releaseOutputBuffer(outputIndex, false)
                        if (info.flags and MediaCodec.BUFFER_FLAG_END_OF_STREAM != 0) outputDone = true
                    }
                    outputIndex == MediaCodec.INFO_OUTPUT_FORMAT_CHANGED -> encoding = outputEncoding(codec)
                }
            }
            cancellation?.check()
            if (totalFrames == 0L || !started) throw AudioFormatException("Decoder produced no audio for ${input.name}")
            writer?.close()
            writer = null
            onProgress?.invoke(1.0)
            return WavCodec.Info(
                sampleRate = sampleRate,
                channels = channelCount,
                bitsPerSample = 16,
                formatTag = 1,
                frames = totalFrames.toInt()
            )
        } catch (e: AudioFormatException) {
            throw e
        } catch (e: com.arkadia.mie.core.OperationCancelled) {
            throw e
        } catch (e: Exception) {
            throw AudioFormatException("This device could not decode ${input.name}: ${e.message}", e)
        } finally {
            runCatching { writer?.close() }
            runCatching { codec?.stop() }
            runCatching { codec?.release() }
            runCatching { extractor.release() }
        }
    }

    private fun outputEncoding(codec: MediaCodec): Int = runCatching {
        codec.outputFormat.getInteger(MediaFormat.KEY_PCM_ENCODING)
    }.getOrDefault(android.media.AudioFormat.ENCODING_PCM_16BIT)

    /** Converts one codec buffer to interleaved floats and appends it to the WAV writer. */
    private fun appendPcm(
        buffer: ByteBuffer,
        info: MediaCodec.BufferInfo,
        encoding: Int,
        channelCount: Int,
        writer: WavCodec.Pcm16Writer,
        scratch: FloatArray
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
        val needed = frames * channelCount
        val target = if (needed <= scratch.size) scratch else FloatArray(needed)
        for (i in 0 until needed) {
            target[i] = when (encoding) {
                android.media.AudioFormat.ENCODING_PCM_FLOAT -> order.float
                android.media.AudioFormat.ENCODING_PCM_8BIT -> ((order.get().toInt() and 0xFF) - 128) / 128f
                else -> order.short / 32768f
            }
        }
        writer.write(target, frames)
        return frames
    }
}
