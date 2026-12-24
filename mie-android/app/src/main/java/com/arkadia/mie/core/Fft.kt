package com.arkadia.mie.core

import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.sin
import kotlin.math.sqrt

/** Iterative radix-2 complex FFT. Input length must be a power of two. */
internal object Fft {

    fun transform(re: DoubleArray, im: DoubleArray) {
        val n = re.size
        require(n == im.size) { "real and imaginary parts must match" }
        require(n > 0 && (n and (n - 1)) == 0) { "FFT length must be a power of two, found $n" }
        if (n == 1) return

        var j = 0
        for (i in 1 until n) {
            var bit = n shr 1
            while (j and bit != 0) {
                j = j xor bit
                bit = bit shr 1
            }
            j = j or bit
            if (i < j) {
                val tr = re[i]; re[i] = re[j]; re[j] = tr
                val ti = im[i]; im[i] = im[j]; im[j] = ti
            }
        }

        var length = 2
        while (length <= n) {
            val angle = -2.0 * PI / length
            val wRe = cos(angle)
            val wIm = sin(angle)
            var start = 0
            while (start < n) {
                var curRe = 1.0
                var curIm = 0.0
                for (k in 0 until length / 2) {
                    val a = start + k
                    val b = a + length / 2
                    val tRe = re[b] * curRe - im[b] * curIm
                    val tIm = re[b] * curIm + im[b] * curRe
                    re[b] = re[a] - tRe
                    im[b] = im[a] - tIm
                    re[a] += tRe
                    im[a] += tIm
                    val nextRe = curRe * wRe - curIm * wIm
                    curIm = curRe * wIm + curIm * wRe
                    curRe = nextRe
                }
                start += length
            }
            length = length shl 1
        }
    }

    /** Hann-windowed magnitude spectrum of the first [size] samples of [samples]. */
    fun magnitudeSpectrum(samples: FloatArray, size: Int): DoubleArray {
        val re = DoubleArray(size)
        val im = DoubleArray(size)
        val count = minOf(size, samples.size)
        for (i in 0 until count) {
            val window = 0.5 * (1.0 - cos(2.0 * PI * i / (size - 1)))
            re[i] = samples[i] * window
        }
        transform(re, im)
        val magnitudes = DoubleArray(size / 2 + 1)
        for (i in magnitudes.indices) {
            magnitudes[i] = sqrt(re[i] * re[i] + im[i] * im[i])
        }
        return magnitudes
    }

    fun binFrequency(bin: Int, size: Int, sampleRate: Int): Double = bin.toDouble() * sampleRate / size
}
