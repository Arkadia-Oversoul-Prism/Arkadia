package com.arkadia.mie.core

import kotlin.math.abs
import kotlin.math.floor
import kotlin.math.log10
import kotlin.math.log2
import kotlin.math.max
import kotlin.math.pow
import kotlin.math.roundToInt
import kotlin.math.sqrt

/**
 * Deeper measurements: loudness over time, tempo, key, spectral balance, phase and silence.
 *
 * Everything here is a **measurement or a documented estimate**, never a model output. The
 * distinction is carried in the returned types and surfaced in the UI:
 * - loudness values are estimates of BS.1770 (labelled as such);
 * - tempo and key are *estimates* from signal periodicity and chroma correlation, and carry a
 *   confidence that is reported rather than hidden;
 * - spectral balance, phase, silence and clipping are direct measurements.
 */
internal class LoudnessTimeline(
    val momentary: DoubleArray,
    val shortTerm: DoubleArray,
    val blockMs: Double,
    val loudnessRangeLu: Double,
    val maxMomentary: Double,
    val minMomentary: Double
)

internal class TempoEstimate(val bpm: Double, val confidence: Double, val onsetCount: Int)
internal class KeyEstimate(val name: String, val confidence: Double, val chroma: DoubleArray)
internal class PhaseReport(
    val minCorrelation: Double,
    val meanCorrelation: Double,
    val monoLossDb: Double,
    val warnings: List<String>
)
internal class SilenceReport(val percent: Double, val longestMs: Double, val runs: Int)

internal object AnalysisDeep {

    private const val FRAME = 2048
    private const val HOP = 512
    private const val FFT_SIZE = 2048

    /** K-weighted signal used by every loudness figure, so integrated and short-term agree. */
    fun kWeight(buffer: AudioBuffer): AudioBuffer {
        val weighted = buffer.copy()
        val shelf = Biquad.highShelf(buffer.sampleRate, 1681.0, 0.7071, 4.0)
        val highPass = Biquad.highPass(buffer.sampleRate, 38.0, 0.5)
        for (c in 0 until weighted.channels) {
            val data = weighted.channelData[c]
            val shelfState = Biquad.State()
            val hpState = Biquad.State()
            for (i in data.indices) {
                val v = shelf.process(data[i].toDouble(), shelfState)
                data[i] = highPass.process(v, hpState).toFloat()
            }
        }
        return weighted
    }

    /**
     * Momentary (400 ms) and short-term (3 s) loudness series over the K-weighted signal, plus a
     * loudness range from the 10th-95th percentile spread of the short-term values. That is the
     * EBU 3341 idea in its simple form; it is reported as an estimate.
     */
    fun loudnessTimeline(weighted: AudioBuffer, cancellation: Cancellation? = null): LoudnessTimeline {
        if (weighted.frames == 0) return LoudnessTimeline(DoubleArray(0), DoubleArray(0), 400.0, 0.0, Db.FLOOR, Db.FLOOR)
        val momentaryBlocks = (0.4 * weighted.sampleRate).toInt().coerceAtLeast(1)
        val shortBlocks = (3.0 * weighted.sampleRate).toInt().coerceAtLeast(1)
        val hop = (0.1 * weighted.sampleRate).toInt().coerceAtLeast(1)
        val momentary = ArrayList<Double>()
        val shortTerm = ArrayList<Double>()
        var start = 0
        while (start + momentaryBlocks <= weighted.frames) {
            cancellation?.check()
            momentary += loudness(weighted, start, momentaryBlocks)
            if (start + shortBlocks <= weighted.frames) shortTerm += loudness(weighted, start, shortBlocks)
            start += hop
        }
        if (momentary.isEmpty()) momentary += loudness(weighted, 0, weighted.frames)
        val gated = momentary.filter { it > -70.0 }
        val shortGated = shortTerm.filter { it > -70.0 }
        val range = if (shortGated.size < 4) 0.0 else percentile(shortGated, 0.95) - percentile(shortGated, 0.10)
        return LoudnessTimeline(
            momentary = momentary.toDoubleArray(),
            shortTerm = shortTerm.toDoubleArray(),
            blockMs = 100.0,
            loudnessRangeLu = range.coerceAtLeast(0.0),
            maxMomentary = gated.maxOrNull() ?: Db.FLOOR,
            minMomentary = gated.minOrNull() ?: Db.FLOOR
        )
    }

    private fun loudness(buffer: AudioBuffer, start: Int, count: Int): Double {
        var sum = 0.0
        for (c in 0 until buffer.channels) {
            val data = buffer.channelData[c]
            var channelSum = 0.0
            val end = minOf(buffer.frames, start + count)
            for (i in start until end) {
                val v = data[i].toDouble()
                channelSum += v * v
            }
            sum += channelSum / count
        }
        if (sum <= 0.0) return Db.FLOOR
        return -0.691 + 10.0 * log10(sum)
    }

    private fun percentile(values: List<Double>, fraction: Double): Double {
        val sorted = values.sorted()
        if (sorted.isEmpty()) return 0.0
        val index = ((sorted.size - 1) * fraction).roundToInt().coerceIn(0, sorted.size - 1)
        return sorted[index]
    }

    /**
     * Tempo from the onset envelope: spectral flux per frame, then autocorrelation of that
     * envelope. The harmonic check (`score(lag) + 0.5·score(2·lag)`) stops a strong half-tempo
     * peak from winning, which is the classic failure of a bare autocorrelation.
     */
    fun tempo(buffer: AudioBuffer, cancellation: Cancellation? = null): TempoEstimate {
        if (buffer.frames < buffer.sampleRate) return TempoEstimate(0.0, 0.0, 0)
        val mono = AudioBuffer.mono(buffer)
        val flux = ArrayList<Double>()
        var previous = DoubleArray(FFT_SIZE / 2 + 1)
        var start = 0
        while (start + FFT_SIZE <= mono.size) {
            cancellation?.check()
            val frame = FloatArray(FFT_SIZE)
            for (i in 0 until FFT_SIZE) frame[i] = mono[start + i]
            val magnitude = Fft.magnitudeSpectrum(frame, FFT_SIZE)
            var value = 0.0
            for (b in 1 until magnitude.size) {
                val diff = magnitude[b] - previous[b]
                if (diff > 0) value += diff
            }
            flux += value
            previous = magnitude
            start += HOP
        }
        if (flux.size < 8) return TempoEstimate(0.0, 0.0, 0)
        val mean = flux.average()
        val centred = flux.map { it - mean }
        val hopSeconds = HOP.toDouble() / buffer.sampleRate
        var bestBpm = 0.0
        var bestScore = 0.0
        var secondScore = 0.0
        val minLag = (60.0 / 220.0 / hopSeconds).roundToInt().coerceAtLeast(1)
        val maxLag = (60.0 / 40.0 / hopSeconds).roundToInt().coerceAtMost(centred.size - 2)
        if (maxLag <= minLag) return TempoEstimate(0.0, 0.0, 0)
        for (lag in minLag..maxLag) {
            var sum = 0.0
            var count = 0
            for (i in 0 until centred.size - lag) {
                sum += centred[i] * centred[i + lag]
                count++
            }
            if (count == 0) continue
            val normalised = sum / count
            val harmonic = if (lag * 2 <= maxLag) {
                var hSum = 0.0
                var hCount = 0
                for (i in 0 until centred.size - lag * 2) {
                    hSum += centred[i] * centred[i + lag * 2]
                    hCount++
                }
                if (hCount == 0) 0.0 else 0.5 * hSum / hCount
            } else 0.0
            val score = normalised + harmonic
            if (score > bestScore) {
                secondScore = bestScore
                bestScore = score
                bestBpm = 60.0 / (lag * hopSeconds)
            } else if (score > secondScore) {
                secondScore = score
            }
        }
        if (bestBpm < 30.0 || bestBpm > 240.0 || bestScore <= 0.0) return TempoEstimate(0.0, 0.0, flux.size)
        // Octave fold into the musical 60-180 BPM window, keeping the confidence from the raw peak.
        var folded = bestBpm
        while (folded < 60.0) folded *= 2
        while (folded > 180.0) folded /= 2
        val confidence = if (secondScore <= 0.0) 1.0 else (1.0 - secondScore / bestScore).coerceIn(0.0, 1.0)
        val onsets = flux.count { it > mean * 2.0 }
        return TempoEstimate(folded, confidence, onsets)
    }

    private val MAJOR = doubleArrayOf(6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88)
    private val MINOR = doubleArrayOf(6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17)
    private val NAMES = arrayOf("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")

    /**
     * Key estimate from a chroma vector correlated with the Krumhansl-Kessler profiles. It is an
     * estimate: it reports the margin between the best and second-best key as its confidence and
     * the UI says so.
     */
    fun key(buffer: AudioBuffer, cancellation: Cancellation? = null): KeyEstimate {
        val chroma = DoubleArray(12)
        if (buffer.frames < FFT_SIZE) return KeyEstimate("unknown", 0.0, chroma)
        val mono = AudioBuffer.mono(buffer)
        var start = 0
        while (start + FFT_SIZE <= mono.size) {
            cancellation?.check()
            val frame = FloatArray(FFT_SIZE)
            for (i in 0 until FFT_SIZE) frame[i] = mono[start + i]
            val magnitude = Fft.magnitudeSpectrum(frame, FFT_SIZE)
            for (b in 1 until magnitude.size) {
                val frequency = b.toDouble() * buffer.sampleRate / FFT_SIZE
                if (frequency < 55.0 || frequency > 5_000.0) continue
                val pitch = 69.0 + 12.0 * log2(frequency / 440.0)
                val pitchClass = ((pitch.roundToInt() % 12) + 12) % 12
                chroma[pitchClass] += magnitude[b]
            }
            start += HOP
        }
        val total = chroma.sum()
        if (total <= 0.0) return KeyEstimate("unknown", 0.0, chroma)
        for (i in chroma.indices) chroma[i] /= total
        var bestName = "unknown"
        var bestScore = -2.0
        var secondScore = -2.0
        for (tonic in 0 until 12) {
            for ((profile, quality) in listOf(MAJOR to "major", MINOR to "minor")) {
                val rotated = DoubleArray(12) { profile[((it - tonic) % 12 + 12) % 12] }
                val score = correlation(chroma, rotated)
                if (score > bestScore) {
                    secondScore = bestScore
                    bestScore = score
                    bestName = "${NAMES[tonic]} $quality"
                } else if (score > secondScore) {
                    secondScore = score
                }
            }
        }
        val confidence = if (bestScore <= 0.0) 0.0 else ((bestScore - secondScore) / bestScore).coerceIn(0.0, 1.0)
        return KeyEstimate(bestName, confidence, chroma)
    }

    private fun correlation(a: DoubleArray, b: DoubleArray): Double {
        val meanA = a.average()
        val meanB = b.average()
        var numerator = 0.0
        var denomA = 0.0
        var denomB = 0.0
        for (i in a.indices) {
            val da = a[i] - meanA
            val db = b[i] - meanB
            numerator += da * db
            denomA += da * da
            denomB += db * db
        }
        if (denomA <= 0.0 || denomB <= 0.0) return 0.0
        return numerator / sqrt(denomA * denomB)
    }

    /** Six-band spectral balance as a share of total energy. Direct measurement. */
    fun bandShares(buffer: AudioBuffer): DoubleArray {
        val edges = doubleArrayOf(20.0, 60.0, 250.0, 500.0, 2_000.0, 6_000.0, 20_000.0)
        val mono = AudioBuffer.mono(buffer)
        if (mono.size < FFT_SIZE) return DoubleArray(6)
        val energy = DoubleArray(6)
        var start = 0
        while (start + FFT_SIZE <= mono.size) {
            val frame = FloatArray(FFT_SIZE)
            for (i in 0 until FFT_SIZE) frame[i] = mono[start + i]
            val magnitude = Fft.magnitudeSpectrum(frame, FFT_SIZE)
            for (b in 1 until magnitude.size) {
                val frequency = b.toDouble() * buffer.sampleRate / FFT_SIZE
                val power = magnitude[b] * magnitude[b]
                for (band in 0 until 6) {
                    if (frequency >= edges[band] && frequency < edges[band + 1]) {
                        energy[band] += power
                        break
                    }
                }
            }
            start += HOP * 4
        }
        val total = energy.sum()
        return if (total <= 0.0) DoubleArray(6) else DoubleArray(6) { energy[it] / total }
    }

    /**
     * Phase behaviour between the channels. A negative correlation means the channels partly
     * cancel when summed to mono, which is a real defect on club and phone playback, so it is
     * reported as a warning rather than a number buried in a table.
     */
    fun phase(buffer: AudioBuffer): PhaseReport? {
        if (buffer.channels < 2) return null
        val left = buffer.channelData[0]
        val right = buffer.channelData[1]
        val window = (0.05 * buffer.sampleRate).toInt().coerceAtLeast(1)
        var minCorrelation = 1.0
        var correlationSum = 0.0
        var windows = 0
        var start = 0
        while (start + window <= left.size) {
            val value = correlationOf(left, right, start, window)
            if (value.isFinite()) {
                minCorrelation = minOf(minCorrelation, value)
                correlationSum += value
                windows++
            }
            start += window
        }
        val meanCorrelation = if (windows == 0) 1.0 else correlationSum / windows
        val sumLeft = energyOf(left)
        val sumRight = energyOf(right)
        val sumMono = energyOfSum(left, right)
        val stereoEnergy = sumLeft + sumRight
        // A complete cancellation is reported as a floor, not as "no loss": the artist needs to
        // know the mono fold-down removes the material entirely.
        val monoLossDb = when {
            stereoEnergy <= 0.0 -> 0.0
            sumMono <= stereoEnergy * 1e-12 -> -120.0
            else -> 10.0 * log10(sumMono / (stereoEnergy / 2.0))
        }
        val warnings = ArrayList<String>()
        if (meanCorrelation < 0.0) warnings += "Channels are mostly out of phase; a mono fold-down will lose level."
        if (minCorrelation < -0.4) warnings += "Part of the mix cancels in mono (correlation ${formatDecimals(minCorrelation, 2)})."
        if (meanCorrelation > 0.97) warnings += "The stereo image is very narrow (correlation ${formatDecimals(meanCorrelation, 2)})."
        if (monoLossDb < -3.0) warnings += "Summing to mono loses ${formatDecimals(-monoLossDb, 1)} dB."
        return PhaseReport(minCorrelation, meanCorrelation, monoLossDb, warnings)
    }

    private fun correlationOf(left: FloatArray, right: FloatArray, start: Int, count: Int): Double {
        var sumLR = 0.0
        var sumLL = 0.0
        var sumRR = 0.0
        for (i in start until start + count) {
            val l = left[i].toDouble()
            val r = right[i].toDouble()
            sumLR += l * r
            sumLL += l * l
            sumRR += r * r
        }
        if (sumLL <= 0.0 || sumRR <= 0.0) return 1.0
        return sumLR / sqrt(sumLL * sumRR)
    }

    private fun energyOf(data: FloatArray): Double {
        var sum = 0.0
        for (v in data) sum += v.toDouble() * v
        return sum
    }

    private fun energyOfSum(left: FloatArray, right: FloatArray): Double {
        var sum = 0.0
        for (i in left.indices) {
            val v = (left[i] + right[i]).toDouble()
            sum += v * v
        }
        return sum
    }

    /** Runs of near-silence. Measured against a fixed floor so it cannot drift with the material. */
    fun silence(buffer: AudioBuffer, floorDb: Double = -60.0): SilenceReport {
        val floor = Db.toLinear(floorDb)
        val window = (0.02 * buffer.sampleRate).toInt().coerceAtLeast(1)
        var silentWindows = 0
        var totalWindows = 0
        var runs = 0
        var longest = 0
        var currentRun = 0
        var index = 0
        while (index + window <= buffer.frames) {
            var peak = 0.0
            for (c in 0 until buffer.channels) {
                val data = buffer.channelData[c]
                for (i in index until index + window) peak = max(peak, abs(data[i].toDouble()))
            }
            totalWindows++
            if (peak <= floor) {
                silentWindows++
                currentRun++
                longest = max(longest, currentRun)
            } else {
                if (currentRun > 0) runs++
                currentRun = 0
            }
            index += window
        }
        if (currentRun > 0) runs++
        val percent = if (totalWindows == 0) 0.0 else silentWindows * 100.0 / totalWindows
        val longestMs = longest.toDouble() * window * 1000.0 / buffer.sampleRate
        return SilenceReport(percent, longestMs, runs)
    }

    /**
     * Musician-facing summary. Every line names the measurement behind it, so nothing here reads
     * as a machine's opinion dressed up as fact.
     */
    fun narrative(analysis: Analysis): List<String> {
        val lines = ArrayList<String>()
        lines += "Peak ${formatDecimals(analysis.peakDb, 1)} dBFS, RMS ${formatDecimals(analysis.rmsDb, 1)} dBFS, " +
            "crest ${formatDecimals(analysis.crestFactorDb, 1)} dB (measured)."
        lines += "Integrated loudness ${formatDecimals(analysis.integratedLoudnessLufs, 1)} LUFS " +
            "(${formatDecimals(analysis.loudnessRangeLu, 1)} LU range) — estimate."
        if (analysis.clippingDetected) {
            lines += "${analysis.clippingSamples} clipped samples (${formatDecimals(analysis.clippingPercent, 3)} %): " +
                "the material is already over full scale."
        }
        if (analysis.subBandPercent > 30.0) {
            lines += "Low end is heavy: ${formatDecimals(analysis.subBandPercent, 0)} % of the energy is below 60 Hz."
        }
        if (analysis.lowMidBandPercent > 30.0) {
            lines += "Low-mid build-up: ${formatDecimals(analysis.lowMidBandPercent, 0)} % of the energy sits in 250-500 Hz, " +
                "which usually reads as mud."
        }
        if (analysis.highMidBandPercent > 35.0) {
            lines += "Presence region is strong: ${formatDecimals(analysis.highMidBandPercent, 0)} % in 2-6 kHz, " +
                "which can read as harsh."
        }
        if (analysis.phaseWarnings.isNotEmpty()) {
            lines += analysis.phaseWarnings.joinToString(" ")
        }
        if (analysis.silencePercent > 5.0) {
            lines += "${formatDecimals(analysis.silencePercent, 0)} % of the take is below -60 dBFS " +
                "(longest gap ${formatDecimals(analysis.longestSilenceMs / 1000.0, 1)} s)."
        }
        if (analysis.tempoBpm > 0.0) {
            lines += "Tempo ≈ ${formatDecimals(analysis.tempoBpm, 1)} BPM " +
                "(confidence ${formatDecimals(analysis.tempoConfidence * 100.0, 0)} %, estimated)."
        }
        if (analysis.musicalKey != "unknown") {
            lines += "Key ≈ ${analysis.musicalKey} " +
                "(confidence ${formatDecimals(analysis.keyConfidence * 100.0, 0)} %, estimated from chroma)."
        }
        lines += "Noise floor ${formatDecimals(analysis.noiseFloorDb, 1)} dBFS; " +
            "dynamic range ${formatDecimals(analysis.dynamicRangeDb, 1)} dB (measured)."
        return lines
    }
}
