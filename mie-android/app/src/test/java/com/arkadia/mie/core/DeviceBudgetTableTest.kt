package com.arkadia.mie.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * Pins the device-capability table published in
 * `docs/control-plane/evidence/mie-studio-workstation-engine-01/DEVICE-ACCEPTANCE.md`.
 *
 * The table tells a tester how long a take may be before the finishing engine refuses it, so it is
 * a user-facing claim, not an implementation detail. Deriving it by hand once and pasting it into a
 * document lets the document drift away from [AudioBudget]; these assertions make the document's
 * numbers executable.
 */
class DeviceBudgetTableTest {

    private val stereo = 2
    private val mono = 1
    private val sampleRate = 44_100

    @Test
    fun publishedStereoLimitsMatchTheBudgetArithmetic() {
        // Values from the published table: heap -> longest stereo 44.1 kHz take that can be rendered.
        val published = mapOf(
            192L * 1024 * 1024 to 171,
            256L * 1024 * 1024 to 228,
            512L * 1024 * 1024 to 456
        )
        for ((heap, expectedSeconds) in published) {
            assertEquals(
                "heap ${heap / (1024 * 1024)} MiB",
                expectedSeconds,
                AudioBudget.maxSeconds(AudioBudget.budgetFor(heap), stereo, sampleRate)
            )
        }
    }

    @Test
    fun aMonoTakeMayBeAboutTwiceAsLongAsTheSameStereoTake() {
        // Not exactly double: frames are truncated per channel count before the division into
        // seconds, so mono can land one second above twice the stereo figure (observed at
        // 512 MiB: 913 s vs 2 x 456 s). The published table must therefore not promise exactness.
        for (heap in listOf(192L, 256L, 512L).map { it * 1024 * 1024 }) {
            val budget = AudioBudget.budgetFor(heap)
            val stereoSeconds = AudioBudget.maxSeconds(budget, stereo, sampleRate)
            val monoTolerance = kotlin.math.abs(AudioBudget.maxSeconds(budget, mono, sampleRate) - stereoSeconds * 2)
            assertTrue(
                "mono should be about twice stereo at heap ${heap / (1024 * 1024)} MiB, off by $monoTolerance s",
                monoTolerance <= 1
            )
        }
    }

    @Test
    fun theRefusalNamesTheLimitTheTablePublishes() {
        val heap = 192L * 1024 * 1024
        val budget = AudioBudget.budgetFor(heap)
        val overLimitFrames = AudioBudget.maxFrames(budget, stereo) + 1
        val required = AudioBudget.renderPeakBytes(overLimitFrames, stereo)
        assertTrue("the take must exceed the budget", !AudioBudget.fits(required, budget))

        val message = AudioBudget.refusal(
            durationMs = overLimitFrames.toDouble() / sampleRate * 1000.0,
            channels = stereo,
            sampleRate = sampleRate,
            requiredBytes = required,
            budgetBytes = budget
        )
        assertTrue("refusal should name the published limit: $message", message.contains("2 min 51 s"))
        assertTrue("refusal should say what the take needs: $message", message.contains("needs about"))
    }

    @Test
    fun theHeapFloorStillRendersSomethingUseful() {
        // A tiny heap falls back to the 32 MiB floor rather than refusing everything.
        val budget = AudioBudget.budgetFor(1L)
        assertTrue(AudioBudget.maxSeconds(budget, stereo, sampleRate) >= 30)
    }
}
