package com.arkadia.mie.core

import kotlin.math.abs
import kotlin.math.max
import kotlin.math.pow
import kotlin.math.sqrt

/**
 * Measurement of a rendered buffer.
 *
 * Every field is either **measured** directly from samples (peak, RMS, clipping, DC, band
 * energy) or an **estimate** from a documented approximation (integrated loudness, true
 * peak). The distinction is carried in the type: [MeasuredValue.estimated] is true only for
 * values produced by an approximation, and the UI labels those as estimates. Nothing here is
 * inferred from a model or a genre prior.
 */
internal data class MeasuredValue(val value: Double, val unit: String, val estimated: Boolean)

internal data class Analysis(
    val sampleRate: Int,
    val channels: Int,
    val frames: Int,
    val durationMs: Double,
    val peakDb: Double,
    val peakLinear: Double,
    val truePeakDb: Double,
    val rmsDb: Double,
    val crestFactorDb: Double,
    val clippingSamples: Long,
    val clippingPercent: Double,
    val dcOffset: Double,
    val integratedLoudnessLufs: Double,
    val noiseFloorDb: Double,
    val spectralCentroidHz: Double,
    val lowBandPercent: Double,
    val midBandPercent: Double,
    val highBandPercent: Double,
    val stereoCorrelation: Double?,
    val channelPeakDb: List<Double>,
    val silent: Boolean,
    // --- deeper measurements (schema-tolerant: absent fields read as "not measured") ---
    val momentaryLufs: Double = Db.FLOOR,
    val shortTermLufs: Double = Db.FLOOR,
    val loudnessRangeLu: Double = 0.0,
    val subBandPercent: Double = 0.0,
    val lowMidBandPercent: Double = 0.0,
    val highMidBandPercent: Double = 0.0,
    val tempoBpm: Double = 0.0,
    val tempoConfidence: Double = 0.0,
    val musicalKey: String = "unknown",
    val keyConfidence: Double = 0.0,
    val phaseMinCorrelation: Double? = null,
    val phaseMeanCorrelation: Double? = null,
    val monoLossDb: Double = 0.0,
    val phaseWarnings: List<String> = emptyList(),
    val silencePercent: Double = 0.0,
    val longestSilenceMs: Double = 0.0,
    val dynamicRangeDb: Double = 0.0,
    val onsetCount: Int = 0
) {
    val clippingDetected: Boolean get() = clippingSamples > 0

    /** Values the UI must label as estimates rather than measurements. */
    fun estimatedValues(): List<MeasuredValue> = listOf(
        MeasuredValue(integratedLoudnessLufs, "LUFS", estimated = true),
        MeasuredValue(truePeakDb, "dBTP", estimated = true)
    )

    fun measuredValues(): List<MeasuredValue> = listOf(
        MeasuredValue(peakDb, "dBFS", estimated = false),
        MeasuredValue(rmsDb, "dBFS", estimated = false),
        MeasuredValue(crestFactorDb, "dB", estimated = false),
        MeasuredValue(dcOffset, "FS", estimated = false),
        MeasuredValue(noiseFloorDb, "dBFS", estimated = false),
        MeasuredValue(spectralCentroidHz, "Hz", estimated = false)
    )

    fun toJson(): Map<String, Any?> = mapOf(
        "sampleRate" to sampleRate,
        "channels" to channels,
        "frames" to frames,
        "durationMs" to durationMs,
        "peakDb" to peakDb,
        "truePeakDb" to truePeakDb,
        "rmsDb" to rmsDb,
        "crestFactorDb" to crestFactorDb,
        "clippingSamples" to clippingSamples,
        "clippingPercent" to clippingPercent,
        "dcOffset" to dcOffset,
        "integratedLoudnessLufs" to integratedLoudnessLufs,
        "noiseFloorDb" to noiseFloorDb,
        "spectralCentroidHz" to spectralCentroidHz,
        "lowBandPercent" to lowBandPercent,
        "midBandPercent" to midBandPercent,
        "highBandPercent" to highBandPercent,
        "stereoCorrelation" to stereoCorrelation,
        "channelPeakDb" to channelPeakDb,
        "silent" to silent,
        "momentaryLufs" to momentaryLufs,
        "shortTermLufs" to shortTermLufs,
        "loudnessRangeLu" to loudnessRangeLu,
        "subBandPercent" to subBandPercent,
        "lowMidBandPercent" to lowMidBandPercent,
        "highMidBandPercent" to highMidBandPercent,
        "tempoBpm" to tempoBpm,
        "tempoConfidence" to tempoConfidence,
        "musicalKey" to musicalKey,
        "keyConfidence" to keyConfidence,
        "phaseMinCorrelation" to phaseMinCorrelation,
        "phaseMeanCorrelation" to phaseMeanCorrelation,
        "monoLossDb" to monoLossDb,
        "phaseWarnings" to phaseWarnings,
        "silencePercent" to silencePercent,
        "longestSilenceMs" to longestSilenceMs,
        "dynamicRangeDb" to dynamicRangeDb,
        "onsetCount" to onsetCount
    )

    companion object {
        /** Placeholder used only when a record predates a field; never presented as a measurement. */
        fun empty(): Analysis = Analysis(
            sampleRate = 0, channels = 0, frames = 0, durationMs = 0.0,
            peakDb = Db.FLOOR, peakLinear = 0.0, truePeakDb = Db.FLOOR, rmsDb = Db.FLOOR,
            crestFactorDb = 0.0, clippingSamples = 0, clippingPercent = 0.0, dcOffset = 0.0,
            integratedLoudnessLufs = Db.FLOOR, noiseFloorDb = Db.FLOOR, spectralCentroidHz = 0.0,
            lowBandPercent = 0.0, midBandPercent = 0.0, highBandPercent = 0.0,
            stereoCorrelation = null, channelPeakDb = emptyList(), silent = true
        )

        fun fromJson(map: Map<String, Any?>): Analysis = Analysis(
            sampleRate = Json.int(map, "sampleRate", 44100),
            channels = Json.int(map, "channels", 1),
            frames = Json.int(map, "frames", 0),
            durationMs = Json.double(map, "durationMs", 0.0),
            peakDb = Json.double(map, "peakDb", Db.FLOOR),
            peakLinear = Db.toLinear(Json.double(map, "peakDb", Db.FLOOR)),
            truePeakDb = Json.double(map, "truePeakDb", Db.FLOOR),
            rmsDb = Json.double(map, "rmsDb", Db.FLOOR),
            crestFactorDb = Json.double(map, "crestFactorDb", 0.0),
            clippingSamples = Json.long(map, "clippingSamples", 0),
            clippingPercent = Json.double(map, "clippingPercent", 0.0),
            dcOffset = Json.double(map, "dcOffset", 0.0),
            integratedLoudnessLufs = Json.double(map, "integratedLoudnessLufs", Db.FLOOR),
            noiseFloorDb = Json.double(map, "noiseFloorDb", Db.FLOOR),
            spectralCentroidHz = Json.double(map, "spectralCentroidHz", 0.0),
            lowBandPercent = Json.double(map, "lowBandPercent", 0.0),
            midBandPercent = Json.double(map, "midBandPercent", 0.0),
            highBandPercent = Json.double(map, "highBandPercent", 0.0),
            stereoCorrelation = Json.doubleOrNull(map, "stereoCorrelation"),
            channelPeakDb = Json.asArray(map["channelPeakDb"] ?: emptyList<Any?>())
                .map { (it as? Number)?.toDouble() ?: Db.FLOOR },
            silent = Json.boolean(map, "silent", false),
            momentaryLufs = Json.double(map, "momentaryLufs", Db.FLOOR),
            shortTermLufs = Json.double(map, "shortTermLufs", Db.FLOOR),
            loudnessRangeLu = Json.double(map, "loudnessRangeLu", 0.0),
            subBandPercent = Json.double(map, "subBandPercent", 0.0),
            lowMidBandPercent = Json.double(map, "lowMidBandPercent", 0.0),
            highMidBandPercent = Json.double(map, "highMidBandPercent", 0.0),
            tempoBpm = Json.double(map, "tempoBpm", 0.0),
            tempoConfidence = Json.double(map, "tempoConfidence", 0.0),
            musicalKey = Json.string(map, "musicalKey", "unknown"),
            keyConfidence = Json.double(map, "keyConfidence", 0.0),
            phaseMinCorrelation = Json.doubleOrNull(map, "phaseMinCorrelation"),
            phaseMeanCorrelation = Json.doubleOrNull(map, "phaseMeanCorrelation"),
            monoLossDb = Json.double(map, "monoLossDb", 0.0),
            phaseWarnings = Json.asArray(map["phaseWarnings"] ?: emptyList<Any?>()).map { it.toString() },
            silencePercent = Json.double(map, "silencePercent", 0.0),
            longestSilenceMs = Json.double(map, "longestSilenceMs", 0.0),
            dynamicRangeDb = Json.double(map, "dynamicRangeDb", 0.0),
            onsetCount = Json.int(map, "onsetCount", 0)
        )
    }
}

internal object Analyzer {

    /** A sample at or above this magnitude is a clipped sample for PCM16-sourced material. */
    const val CLIP_THRESHOLD = 0.999f

    private const val FFT_SIZE = 4096

    fun analyze(buffer: AudioBuffer): Analysis = analyze(buffer, null)

    /**
     * [cancellation] is checked between channels and before the loudness pass, which is where a
     * multi-minute take spends its time, so cancelling analysis returns promptly.
     */
    fun analyze(buffer: AudioBuffer, cancellation: Cancellation?): Analysis {
        cancellation?.check()
        val sampleRate = buffer.sampleRate
        val channels = buffer.channels
        val frames = buffer.frames
        if (frames == 0) return emptyAnalysis(sampleRate, channels)

        var peak = 0.0
        var sumSquares = 0.0
        var dcSum = 0.0
        var clipping = 0L
        val channelPeaks = DoubleArray(channels)
        for (c in 0 until channels) {
            cancellation?.check()
            val data = buffer.channelData[c]
            for (i in 0 until frames) {
                val v = data[i].toDouble()
                val a = abs(v)
                if (a > channelPeaks[c]) channelPeaks[c] = a
                if (a > peak) peak = a
                sumSquares += v * v
                dcSum += v
                if (a >= CLIP_THRESHOLD) clipping++
            }
        }
        val totalSamples = frames.toLong() * channels
        val rms = sqrt(sumSquares / totalSamples)
        val dcOffset = dcSum / totalSamples
        val mono = AudioBuffer.mono(buffer)
        cancellation?.check()
        val weighted = AnalysisDeep.kWeight(buffer)
        val timeline = AnalysisDeep.loudnessTimeline(weighted, cancellation)
        cancellation?.check()
        val tempo = AnalysisDeep.tempo(buffer, cancellation)
        cancellation?.check()
        val key = AnalysisDeep.key(buffer, cancellation)
        cancellation?.check()
        val bands = AnalysisDeep.bandShares(buffer)
        val phase = AnalysisDeep.phase(buffer)
        val silence = AnalysisDeep.silence(buffer)
        val noiseFloor = noiseFloorDb(buffer)

        return Analysis(
            sampleRate = sampleRate,
            channels = channels,
            frames = frames,
            durationMs = frames * 1000.0 / sampleRate,
            peakDb = Db.toDb(peak),
            peakLinear = peak,
            truePeakDb = truePeakDb(buffer),
            rmsDb = Db.toDb(rms),
            crestFactorDb = Db.toDb(peak) - Db.toDb(rms),
            clippingSamples = clipping,
            clippingPercent = clipping * 100.0 / totalSamples,
            dcOffset = dcOffset,
            integratedLoudnessLufs = integratedLoudness(buffer),
            noiseFloorDb = noiseFloor,
            spectralCentroidHz = spectralCentroid(buffer, mono),
            lowBandPercent = bandPercent(buffer, mono, 20.0, 250.0),
            midBandPercent = bandPercent(buffer, mono, 250.0, 4000.0),
            highBandPercent = bandPercent(buffer, mono, 4000.0, 20_000.0),
            stereoCorrelation = if (channels >= 2) correlation(buffer.channelData[0], buffer.channelData[1]) else null,
            channelPeakDb = channelPeaks.map { Db.toDb(it) },
            silent = peak < 1e-6,
            momentaryLufs = timeline.maxMomentary,
            shortTermLufs = timeline.shortTerm.lastOrNull() ?: Db.FLOOR,
            loudnessRangeLu = timeline.loudnessRangeLu,
            subBandPercent = bands[0] * 100.0 + bands[1] * 100.0,
            lowMidBandPercent = bands[2] * 100.0,
            highMidBandPercent = bands[4] * 100.0,
            tempoBpm = tempo.bpm,
            tempoConfidence = tempo.confidence,
            musicalKey = key.name,
            keyConfidence = key.confidence,
            phaseMinCorrelation = phase?.minCorrelation,
            phaseMeanCorrelation = phase?.meanCorrelation,
            monoLossDb = phase?.monoLossDb ?: 0.0,
            phaseWarnings = phase?.warnings ?: emptyList(),
            silencePercent = silence.percent,
            longestSilenceMs = silence.longestMs,
            dynamicRangeDb = if (noiseFloor <= Db.FLOOR) 0.0 else Db.toDb(peak) - noiseFloor,
            onsetCount = tempo.onsetCount
        )
    }

    private fun emptyAnalysis(sampleRate: Int, channels: Int) = Analysis(
        sampleRate = sampleRate,
        channels = channels,
        frames = 0,
        durationMs = 0.0,
        peakDb = Db.FLOOR,
        peakLinear = 0.0,
        truePeakDb = Db.FLOOR,
        rmsDb = Db.FLOOR,
        crestFactorDb = 0.0,
        clippingSamples = 0,
        clippingPercent = 0.0,
        dcOffset = 0.0,
        integratedLoudnessLufs = Db.FLOOR,
        noiseFloorDb = Db.FLOOR,
        spectralCentroidHz = 0.0,
        lowBandPercent = 0.0,
        midBandPercent = 0.0,
        highBandPercent = 0.0,
        stereoCorrelation = null,
        channelPeakDb = List(channels) { Db.FLOOR },
        silent = true
    )

    /**
     * Inter-sample peak estimate: 4x linear interpolation between samples. This is an
     * approximation of true peak, not a compliant ITU-R BS.1770-4 meter, and is labelled
     * as an estimate wherever it is shown.
     */
    fun truePeakDb(buffer: AudioBuffer): Double {
        var peak = 0.0
        for (c in 0 until buffer.channels) {
            val data = buffer.channelData[c]
            if (data.isEmpty()) continue
            var previous = data[0].toDouble()
            if (abs(previous) > peak) peak = abs(previous)
            for (i in 1 until data.size) {
                val current = data[i].toDouble()
                if (abs(current) > peak) peak = abs(current)
                for (step in 1..3) {
                    val t = step / 4.0
                    val interpolated = previous + (current - previous) * t
                    if (abs(interpolated) > peak) peak = abs(interpolated)
                }
                previous = current
            }
        }
        return Db.toDb(peak)
    }

    /**
     * Integrated loudness estimate following the BS.1770 method: K-weighting (high shelf +
     * high-pass), 400 ms blocks at 75 % overlap, absolute gate at -70 LUFS and a relative
     * gate 10 LU below the ungated mean. Filter coefficients are designed for the buffer's
     * sample rate rather than being the published 48 kHz constants, so the value is an
     * estimate and is labelled as one in the UI.
     */
    fun integratedLoudness(buffer: AudioBuffer): Double {
        if (buffer.frames == 0) return Db.FLOOR
        val shelf = Biquad.highShelf(buffer.sampleRate, 1681.0, 0.7071, 4.0)
        val highPass = Biquad.highPass(buffer.sampleRate, 38.0, 0.5)
        val weighted = buffer.copy()
        for (c in 0 until weighted.channels) {
            val data = weighted.channelData[c]
            val shelfState = Biquad.State()
            val hpState = Biquad.State()
            for (i in data.indices) {
                val v = shelf.process(data[i].toDouble(), shelfState)
                data[i] = highPass.process(v, hpState).toFloat()
            }
        }
        val blockFrames = (0.4 * buffer.sampleRate).toInt().coerceAtLeast(1)
        val hop = (blockFrames / 4).coerceAtLeast(1)
        if (buffer.frames < blockFrames) {
            // Short material: one block covering everything that exists.
            return loudnessOf(weighted, 0, buffer.frames)
        }
        val blockLoudness = ArrayList<Double>()
        var start = 0
        while (start + blockFrames <= buffer.frames) {
            val value = loudnessOf(weighted, start, blockFrames)
            if (value > -70.0) blockLoudness += value
            start += hop
        }
        if (blockLoudness.isEmpty()) return Db.FLOOR
        val ungatedMean = meanLoudness(blockLoudness)
        val relativeGate = ungatedMean - 10.0
        val gated = blockLoudness.filter { it > relativeGate }
        if (gated.isEmpty()) return ungatedMean
        return meanLoudness(gated)
    }

    private fun loudnessOf(buffer: AudioBuffer, start: Int, count: Int): Double {
        var sum = 0.0
        for (c in 0 until buffer.channels) {
            val data = buffer.channelData[c]
            var channelSum = 0.0
            val end = minOf(buffer.frames, start + count)
            for (i in start until end) {
                val v = data[i].toDouble()
                channelSum += v * v
            }
            val mean = channelSum / count
            // Channel weighting G is 1.0 for L/R (BS.1770 Table 1).
            sum += mean
        }
        if (sum <= 0.0) return Db.FLOOR
        return -0.691 + 10.0 * kotlin.math.log10(sum)
    }

    private fun meanLoudness(values: List<Double>): Double {
        val meanPower = values.sumOf { 10.0.pow(it / 10.0) } / values.size
        return 10.0 * kotlin.math.log10(meanPower)
    }

    /** 10th-percentile 50 ms block RMS, a simple and stated noise-floor estimate. */
    fun noiseFloorDb(buffer: AudioBuffer): Double {
        if (buffer.frames == 0) return Db.FLOOR
        val block = (0.05 * buffer.sampleRate).toInt().coerceAtLeast(1)
        val mono = AudioBuffer.mono(buffer)
        val values = ArrayList<Double>()
        var start = 0
        while (start + block <= mono.size) {
            var sum = 0.0
            for (i in start until start + block) sum += mono[i].toDouble() * mono[i].toDouble()
            values += Db.toDb(sqrt(sum / block))
            start += block
        }
        if (values.isEmpty()) return Db.FLOOR
        values.sort()
        return values[(values.size * 0.1).toInt().coerceIn(0, values.size - 1)]
    }

    private fun spectralCentroid(buffer: AudioBuffer, mono: FloatArray): Double {
        val size = minOf(FFT_SIZE, highestPowerOfTwo(mono.size))
        if (size < 64) return 0.0
        val offset = loudestOffset(mono, size)
        val slice = FloatArray(size) { mono[offset + it] }
        val magnitudes = Fft.magnitudeSpectrum(slice, size)
        var weighted = 0.0
        var total = 0.0
        for (bin in 1 until magnitudes.size) {
            val frequency = Fft.binFrequency(bin, size, buffer.sampleRate)
            if (frequency > 20_000) break
            weighted += frequency * magnitudes[bin]
            total += magnitudes[bin]
        }
        return if (total <= 0.0) 0.0 else weighted / total
    }

    private fun bandPercent(buffer: AudioBuffer, mono: FloatArray, lowHz: Double, highHz: Double): Double {
        val size = minOf(FFT_SIZE, highestPowerOfTwo(mono.size))
        if (size < 64) return 0.0
        val offset = loudestOffset(mono, size)
        val slice = FloatArray(size) { mono[offset + it] }
        val magnitudes = Fft.magnitudeSpectrum(slice, size)
        var inBand = 0.0
        var total = 0.0
        for (bin in 1 until magnitudes.size) {
            val frequency = Fft.binFrequency(bin, size, buffer.sampleRate)
            if (frequency > 20_000) break
            val energy = magnitudes[bin] * magnitudes[bin]
            total += energy
            if (frequency in lowHz..highHz) inBand += energy
        }
        return if (total <= 0.0) 0.0 else inBand * 100.0 / total
    }

    /** Analyse the loudest 4096-frame window rather than the first one (often silence). */
    private fun loudestOffset(mono: FloatArray, size: Int): Int {
        if (mono.size <= size) return 0
        val hop = max(1, size / 2)
        var bestOffset = 0
        var bestEnergy = -1.0
        var offset = 0
        while (offset + size <= mono.size) {
            var energy = 0.0
            for (i in offset until offset + size) energy += mono[i].toDouble() * mono[i].toDouble()
            if (energy > bestEnergy) {
                bestEnergy = energy
                bestOffset = offset
            }
            offset += hop
        }
        return bestOffset
    }

    private fun highestPowerOfTwo(value: Int): Int {
        var size = 1
        while (size * 2 <= value) size *= 2
        return size
    }

    private fun correlation(a: FloatArray, b: FloatArray): Double {
        var sumAB = 0.0
        var sumAA = 0.0
        var sumBB = 0.0
        for (i in a.indices) {
            val x = a[i].toDouble()
            val y = b[i].toDouble()
            sumAB += x * y
            sumAA += x * x
            sumBB += y * y
        }
        if (sumAA <= 0.0 || sumBB <= 0.0) return 0.0
        return sumAB / sqrt(sumAA * sumBB)
    }
}
