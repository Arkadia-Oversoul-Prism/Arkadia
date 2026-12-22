package com.arkadia.mie.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test

class FinishingAdvisorTest {

    @Test
    fun clippedMaterialProducesALevelRepairSuggestionFirst() {
        val analysis = Analyzer.analyze(TestSignals.clippedSquare())
        val plan = Advisor.plan(analysis)
        assertTrue(plan.findings.any { it.id == "clipping" })
        assertEquals("repair-clipping", plan.suggestions.first().id)
        val repair = plan.suggestions.first()
        assertTrue("suggestion must cite the measurement", repair.rationale.contains("samples"))
        assertTrue(repair.settings.inputGainDb < 0.0)
    }

    @Test
    fun quietMaterialIsSuggestedALiftBoundedByTheTarget() {
        val analysis = Analyzer.analyze(TestSignals.sine(440.0, 0.02, frames = 44_100))
        val plan = Advisor.plan(analysis)
        val lift = plan.suggestions.firstOrNull { it.id == "raise-level" }
        assertNotNull("a quiet take must get a level suggestion", lift)
        assertTrue(lift!!.settings.inputGainDb in 0.1..12.0)
        assertTrue(lift.rationale.contains("LUFS"))
    }

    @Test
    fun hotMaterialIsToldToLeaveHeadroom() {
        val analysis = Analyzer.analyze(TestSignals.sine(440.0, 0.99, frames = 44_100))
        val plan = Advisor.plan(analysis)
        assertTrue(plan.suggestions.any { it.id == "headroom" || it.id == "repair-clipping" })
    }

    @Test
    fun silentMaterialYieldsNoSuggestionsAndIsFlagged() {
        val analysis = Analyzer.analyze(TestSignals.silence(frames = 4_410))
        val plan = Advisor.plan(analysis)
        assertTrue(plan.suggestions.isEmpty())
        assertTrue(plan.findings.any { it.id == "silent" || it.id == "empty" })
    }

    @Test
    fun lowHeavyMaterialGetsATightenLowsSuggestion() {
        val analysis = Analyzer.analyze(TestSignals.sine(60.0, 0.5, frames = 16_384))
        val plan = Advisor.plan(analysis)
        assertTrue("expected trim-lows in ${plan.suggestions.map { it.id }}", plan.suggestions.any { it.id == "trim-lows" })
    }

    @Test
    fun adviceIsDeterministic() {
        val analysis = Analyzer.analyze(TestSignals.noise(0.3, frames = 16_384))
        val first = Advisor.plan(analysis)
        val second = Advisor.plan(analysis)
        assertEquals(first.suggestions.map { it.id }, second.suggestions.map { it.id })
        assertEquals(first.findings.map { it.id }, second.findings.map { it.id })
        assertEquals(first.suggestedProfile.id, second.suggestedProfile.id)
    }

    @Test
    fun everySuggestedSettingsValueRendersWithoutClipping() {
        val source = TestSignals.sine(440.0, 0.8, frames = 22_050, channels = 2)
        val analysis = Analyzer.analyze(source)
        val plan = Advisor.plan(analysis)
        for (suggestion in plan.suggestions) {
            val result = ProcessingChain.apply(source, suggestion.settings)
            assertTrue(
                "suggestion ${suggestion.id} clipped at ${result.output.peak()}",
                result.output.peak() <= Db.toLinear(suggestion.settings.sanitised().limiterCeilingDb) + 1e-4
            )
            assertEquals(0, result.limiterClampedSamples)
        }
    }

    @Test
    fun everyProfileIsValidAndRendersCleanly() {
        val source = TestSignals.noise(0.5, frames = 22_050)
        for (profile in Profiles.all) {
            assertTrue("profile ${profile.id} needs a name", profile.name.isNotBlank())
            val result = ProcessingChain.apply(source, profile.settings)
            val ceiling = Db.toLinear(profile.settings.sanitised().limiterCeilingDb)
            assertTrue(
                "profile ${profile.id} clipped at ${result.output.peak()}",
                result.output.peak() <= ceiling + 1e-4
            )
            assertEquals("profile ${profile.id} clamped samples", 0, result.limiterClampedSamples)
            assertTrue("profile ${profile.id} must report stages", result.stages.size > 2)
        }
        assertEquals(Profiles.all.size, Profiles.all.map { it.id }.toSet().size)
        assertNotNull(Profiles.byId("vocal"))
    }

    @Test
    fun profileSelectionIsARuleOverMeasurements() {
        val bass = Analyzer.analyze(TestSignals.sine(70.0, 0.5, frames = 16_384))
        assertEquals(Profiles.RAP.id, Advisor.profileFor(bass).id)
        val bright = Analyzer.analyze(TestSignals.sine(6_000.0, 0.5, frames = 16_384))
        assertEquals(Profiles.BALANCED.id, Advisor.profileFor(bright).id)
    }

    @Test
    fun everySuggestionExplainsWhatItChanges() {
        val analysis = Analyzer.analyze(TestSignals.sine(60.0, 0.02, frames = 16_384))
        val plan = Advisor.plan(analysis)
        for (suggestion in plan.suggestions) {
            assertTrue(suggestion.title.isNotBlank())
            assertTrue(
                "suggestion ${suggestion.id} must cite evidence, got '${suggestion.rationale}'",
                suggestion.rationale.length > 40
            )
            val stages = ProcessingChain.apply(TestSignals.sine(60.0, 0.02, frames = 4_000), suggestion.settings).stages
            assertTrue(stages.isNotEmpty())
        }
    }
}
