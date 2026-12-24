package com.arkadia.mie.core

import kotlin.math.ceil
import kotlin.math.roundToInt

/**
 * One track's contribution to a mix, expressed in timeline terms rather than storage terms.
 * `trimStartMs`/`trimEndMs` select a window of the source; `offsetMs` places that window on
 * the project timeline. Nothing here writes to the source buffer.
 */
/**
 * One clip's contribution to a mix, expressed in timeline terms rather than storage terms.
 * `sourceStartMs`/`sourceEndMs` select a window of the source; `startMs` places that window on the
 * project timeline. Nothing here writes to the source buffer.
 */
internal data class ClipRenderSpec(
    val id: String,
    val name: String,
    val startMs: Double = 0.0,
    val sourceStartMs: Double = 0.0,
    val sourceEndMs: Double? = null,
    val gainDb: Double = 0.0,
    val fadeInMs: Double = 0.0,
    val fadeOutMs: Double = 0.0
) {
    fun windowEnd(buffer: AudioBuffer): Double = sourceEndMs ?: buffer.durationMs()
    fun trimmedDurationMs(buffer: AudioBuffer): Double =
        (windowEnd(buffer) - sourceStartMs).coerceAtLeast(0.0)
}

/**
 * One track's contribution: its clips, its fader, its pan and its insert chain.
 *
 * The signal path is clip → trim → fades → clip gain → insert effects → track fader → pan → sum,
 * which is the order the mixer UI describes. [effects] is applied to the track's material as a
 * whole (all of its clips are concatenated on the timeline first), so a chain behaves the same
 * whether a take is one clip or several.
 */
internal data class TrackRenderSpec(
    val id: String,
    val name: String,
    val buffer: AudioBuffer,
    val clips: List<ClipRenderSpec> = emptyList(),
    val gainDb: Double = 0.0,
    val pan: Double = 0.0,
    val muted: Boolean = false,
    val soloed: Boolean = false,
    val effects: List<EffectSetting> = emptyList()
) {
    val trimmedDurationMs: Double
        get() = if (clips.isEmpty()) buffer.durationMs() else clips.sumOf { it.trimmedDurationMs(buffer) }

    /** Compatibility view for a single-clip track. */
    val offsetMs: Double get() = clips.minByOrNull { it.startMs }?.startMs ?: 0.0
    val trimStartMs: Double get() = clips.minByOrNull { it.startMs }?.sourceStartMs ?: 0.0
    val trimEndMs: Double? get() = clips.minByOrNull { it.startMs }?.sourceEndMs

    companion object {
        /** Builds a spec from a stored track, resolving each clip against the decoded asset. */
        fun of(track: Track, buffer: AudioBuffer): TrackRenderSpec = TrackRenderSpec(
            id = track.id,
            name = track.name,
            buffer = buffer,
            clips = track.clips.map {
                ClipRenderSpec(
                    id = it.id,
                    name = it.name,
                    startMs = it.startMs,
                    sourceStartMs = it.sourceStartMs,
                    sourceEndMs = it.sourceEndMs,
                    gainDb = it.gainDb,
                    fadeInMs = it.fadeInMs,
                    fadeOutMs = it.fadeOutMs
                )
            },
            gainDb = track.gainDb,
            pan = track.pan,
            muted = track.muted,
            soloed = track.soloed,
            effects = track.effects
        )

        /** Legacy single-window constructor, kept for callers that have no clip model. */
        fun single(
            id: String,
            name: String,
            buffer: AudioBuffer,
            offsetMs: Double = 0.0,
            trimStartMs: Double = 0.0,
            trimEndMs: Double? = null,
            gainDb: Double = 0.0,
            muted: Boolean = false,
            soloed: Boolean = false,
            pan: Double = 0.0,
            effects: List<EffectSetting> = emptyList()
        ): TrackRenderSpec = TrackRenderSpec(
            id = id,
            name = name,
            buffer = buffer,
            clips = listOf(ClipRenderSpec(id = "$id-clip", name = name, startMs = offsetMs, sourceStartMs = trimStartMs, sourceEndMs = trimEndMs)),
            gainDb = gainDb,
            pan = pan,
            muted = muted,
            soloed = soloed,
            effects = effects
        )
    }
}

internal class MixReport(
    val rendered: AudioBuffer,
    val trackReports: List<TrackMixReport>,
    val masterGainDb: Double,
    val peakBeforeMaster: Double,
    val clippedSamples: Int
)

internal class TrackMixReport(
    val trackId: String,
    val name: String,
    val applied: Boolean,
    val effectsApplied: Int,
    val gainDb: Double,
    val pan: Double,
    val peak: Double
)

internal object Mixdown {

    /**
     * Sums every audible track into one buffer at [sampleRate], applying each track's insert
     * chain, fader and pan, then the master fader.
     *
     * Solo wins over mute across the whole project (a soloed track silences every track that is
     * not soloed), matching how a mixer behaves. Sources whose rate differs from the project rate
     * are resampled with linear interpolation, which is adequate for monitoring and is documented
     * as a playback-quality limitation — the finishing chain always runs at the source's own rate,
     * so exports are never resampled.
     */
    fun render(specs: List<TrackRenderSpec>, sampleRate: Int, master: MasterSettings = MasterSettings()): AudioBuffer =
        renderWithReport(specs, sampleRate, master).rendered

    fun renderWithReport(
        specs: List<TrackRenderSpec>,
        sampleRate: Int,
        master: MasterSettings = MasterSettings()
    ): MixReport {
        val anySolo = specs.any { it.soloed }
        val audible = specs.filter { spec ->
            when {
                anySolo -> spec.soloed && !spec.muted
                else -> !spec.muted
            }
        }.filter { it.trimmedDurationMs > 0.0 }
        val reports = specs.map { spec ->
            TrackMixReport(
                trackId = spec.id,
                name = spec.name,
                applied = audible.any { it.id == spec.id },
                effectsApplied = spec.effects.count { it.enabled },
                gainDb = spec.gainDb,
                pan = spec.pan,
                peak = 0.0
            )
        }
        if (audible.isEmpty()) {
            return MixReport(AudioBuffer.silence(sampleRate, 1, 0), reports, master.gainDb, 0.0, 0)
        }

        val stereo = audible.any { spec -> spec.pan != 0.0 || spec.buffer.channels > 1 }
        val channels = if (stereo) 2 else 1
        var totalFrames = 0
        val prepared = audible.map { spec ->
            val placed = renderTrack(spec, sampleRate)
            totalFrames = maxOf(totalFrames, placed.frames)
            placed
        }
        if (totalFrames <= 0) {
            return MixReport(AudioBuffer.silence(sampleRate, channels, 0), reports, master.gainDb, 0.0, 0)
        }

        val output = AudioBuffer.silence(sampleRate, channels, totalFrames)
        for (placed in prepared) {
            for (c in 0 until minOf(placed.channels, channels)) {
                val target = output.channelData[c]
                val source = placed.channelData[c]
                for (i in source.indices) target[i] += source[i]
            }
            // A mono source panned off-centre must not lose its other side.
            if (placed.channels == 1 && channels == 2) {
                val right = output.channelData[1]
                val left = output.channelData[0]
                for (i in placed.channelData[0].indices) {
                    val mono = placed.channelData[0][i]
                    left[i] += 0f
                    right[i] += mono
                }
            }
        }

        var peakBefore = 0.0
        for (c in 0 until output.channels) {
            for (sample in output.channelData[c]) peakBefore = maxOf(peakBefore, kotlin.math.abs(sample.toDouble()))
        }
        Dsp.applyGain(output, master.gainDb)
        var clipped = 0
        for (c in 0 until output.channels) {
            val data = output.channelData[c]
            for (i in data.indices) {
                if (data[i] > 1f || data[i] < -1f) {
                    clipped++
                    data[i] = data[i].coerceIn(-1f, 1f)
                }
            }
        }
        val withPeaks = reports.map { report ->
            val spec = prepared.firstOrNull { it.id == report.trackId }
            if (spec == null) report else TrackMixReport(
                report.trackId, report.name, report.applied, report.effectsApplied,
                report.gainDb, report.pan, spec.peak()
            )
        }
        return MixReport(output, withPeaks, master.gainDb, peakBefore, clipped)
    }

    /**
     * Renders one track's clips onto its own timeline: trim, fades and clip gain are applied per
     * clip, then the insert chain runs over the whole track, then the fader and pan.
     */
    private fun renderTrack(spec: TrackRenderSpec, sampleRate: Int): Placed {
        val clips = spec.clips.ifEmpty {
            listOf(ClipRenderSpec(id = spec.id, name = spec.name, startMs = 0.0, sourceStartMs = 0.0))
        }
        val rendered = clips.map { clip ->
            val windowed = window(spec.buffer, clip)
            val resampled = if (windowed.sampleRate == sampleRate) windowed else Resampler.linear(windowed, sampleRate)
            Dsp.applyFadeIn(resampled, clip.fadeInMs)
            Dsp.applyFadeOut(resampled, clip.fadeOutMs)
            Dsp.applyGain(resampled, clip.gainDb)
            val offsetFrames = (clip.startMs * sampleRate / 1000.0).roundToInt().coerceAtLeast(0)
            offsetFrames to resampled
        }
        val total = rendered.maxOfOrNull { (offset, buffer) -> offset + buffer.frames } ?: 0
        val channels = maxOf(rendered.maxOfOrNull { it.second.channels } ?: 1, if (spec.pan != 0.0) 2 else 1)
        val track = AudioBuffer.silence(sampleRate, channels, total)
        for ((offset, buffer) in rendered) {
            for (c in 0 until buffer.channels) {
                val target = track.channelData[minOf(c, channels - 1)]
                val source = buffer.channelData[c]
                for (i in source.indices) target[offset + i] += source[i]
            }
        }
        EffectChain.apply(track, spec.effects)
        Dsp.applyGain(track, spec.gainDb)
        val panned = Pan.apply(track, spec.pan)
        return Placed(spec.id, panned)
    }

    private class Placed(val id: String, val buffer: AudioBuffer) {
        val frames: Int get() = buffer.frames
        val channels: Int get() = buffer.channels
        val channelData: Array<FloatArray> get() = buffer.channelData
        fun peak(): Double {
            var peak = 0.0
            for (c in 0 until buffer.channels) {
                for (sample in buffer.channelData[c]) peak = maxOf(peak, kotlin.math.abs(sample.toDouble()))
            }
            return peak
        }
    }

    private fun window(source: AudioBuffer, clip: ClipRenderSpec): AudioBuffer {
        val startFrame = (clip.sourceStartMs * source.sampleRate / 1000.0).roundToInt()
            .coerceIn(0, source.frames)
        val endFrame = (clip.windowEnd(source) * source.sampleRate / 1000.0).roundToInt()
            .coerceIn(startFrame, source.frames)
        if (startFrame == 0 && endFrame == source.frames) return copyOf(source)
        val length = endFrame - startFrame
        return AudioBuffer(source.sampleRate, Array(source.channels) { c ->
            source.channelData[c].copyOfRange(startFrame, startFrame + length)
        })
    }

    /** The mix must not mutate the decoded asset, so a whole-file window is copied, not shared. */
    private fun copyOf(source: AudioBuffer): AudioBuffer =
        AudioBuffer(source.sampleRate, Array(source.channels) { source.channelData[it].copyOf() })
}

internal object Resampler {

    /** Linear-interpolation resampling. Documented limitation: no anti-alias filtering. */
    fun linear(buffer: AudioBuffer, targetRate: Int): AudioBuffer {
        require(targetRate > 0) { "invalid target rate" }
        if (buffer.sampleRate == targetRate || buffer.frames == 0) return buffer
        val ratio = targetRate.toDouble() / buffer.sampleRate
        val targetFrames = ceil(buffer.frames * ratio).toInt().coerceAtLeast(1)
        val channels = Array(buffer.channels) { FloatArray(targetFrames) }
        for (c in 0 until buffer.channels) {
            val source = buffer.channelData[c]
            for (i in 0 until targetFrames) {
                val position = i / ratio
                val index = position.toInt()
                val frac = position - index
                val a = source[minOf(index, source.size - 1)].toDouble()
                val b = source[minOf(index + 1, source.size - 1)].toDouble()
                channels[c][i] = (a + (b - a) * frac).toFloat()
            }
        }
        return AudioBuffer(targetRate, channels)
    }
}

internal class WaveformEnvelope(val min: FloatArray, val max: FloatArray) {
    val buckets: Int get() = min.size
}

internal object Waveform {

    /** Min/max envelope over [buckets] columns, the shape a waveform view draws. */
    fun envelope(buffer: AudioBuffer, buckets: Int): WaveformEnvelope {
        if (buckets <= 0 || buffer.frames == 0) return WaveformEnvelope(FloatArray(0), FloatArray(0))
        val mono = AudioBuffer.mono(buffer)
        return envelope(mono, buckets)
    }

    fun envelope(mono: FloatArray, buckets: Int): WaveformEnvelope {
        if (buckets <= 0 || mono.isEmpty()) return WaveformEnvelope(FloatArray(0), FloatArray(0))
        val mins = FloatArray(buckets)
        val maxs = FloatArray(buckets)
        val framesPerBucket = mono.size.toDouble() / buckets
        for (bucket in 0 until buckets) {
            val start = (bucket * framesPerBucket).toInt()
            val end = (((bucket + 1) * framesPerBucket).toInt()).coerceAtMost(mono.size)
            var min = 0f
            var max = 0f
            if (end > start) {
                min = mono[start]
                max = mono[start]
                for (i in start until end) {
                    val v = mono[i]
                    if (v < min) min = v
                    if (v > max) max = v
                }
            }
            mins[bucket] = min
            maxs[bucket] = max
        }
        return WaveformEnvelope(mins, maxs)
    }
}
