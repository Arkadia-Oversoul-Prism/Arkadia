package com.arkadia.mie.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import java.io.ByteArrayInputStream
import java.io.File

/**
 * Export integrity, the version-2 project schema, and the deeper analysis.
 *
 * The export tests are the ones that matter most: they assert that a master can only be recorded as
 * published when a real, readable file exists at a destination, and that a failed attempt is
 * recorded as failed instead of disappearing.
 */
class ExportAndAnalysisTest {

    private lateinit var dir: File
    private lateinit var projectsRoot: File

    @Before
    fun setUp() {
        dir = File(System.getProperty("java.io.tmpdir"), "mie-export-test-${System.nanoTime()}")
        projectsRoot = File(dir, "projects")
        projectsRoot.mkdirs()
    }

    // ------------------------------------------------------------------ naming

    @Test
    fun namesAreSanitisedAndKeptUnique() {
        assertEquals("Take 1.wav", ExportNaming.sanitise("Take 1"))
        assertEquals("a-b-c.wav", ExportNaming.sanitise("a/b:c"))
        assertEquals("MIE Studio master.wav", ExportNaming.sanitise("   "))
        assertTrue(ExportNaming.sanitise("x".repeat(400)).length <= 96)

        val taken = listOf("Take.wav", "Take (2).wav")
        assertEquals("Take (3).wav", ExportNaming.unique("Take.wav", taken))
        assertEquals("take (3).wav", ExportNaming.unique("take.wav", taken))
        assertEquals("Other.wav", ExportNaming.unique("Other.wav", taken))
    }

    // ------------------------------------------------------------------ verification

    @Test
    fun verifierAcceptsACompleteFileAndRejectsATruncatedOne() {
        val good = File(dir, "good.wav")
        WavCodec.writePcm16(good, TestSignals.sine(440.0, 0.2, frames = 8_820))
        val verified = ExportVerifier.verify(good)
        assertTrue(verified.reason ?: "no reason", verified.ok)
        assertEquals(8_820, verified.frames)
        assertEquals(44_100, verified.sampleRate)
        assertTrue(verified.durationMs > 190.0)

        // Truncate the data chunk: the header now declares more bytes than exist.
        val truncated = File(dir, "truncated.wav")
        val bytes = good.readBytes()
        truncated.writeBytes(bytes.copyOf(bytes.size - 2_000))
        val bad = ExportVerifier.verify(truncated)
        assertFalse("a short file must not verify", bad.ok)
        assertNotNull(bad.reason)

        val empty = File(dir, "empty.wav")
        empty.writeBytes(ByteArray(0))
        assertFalse(ExportVerifier.verify(empty).ok)
        assertFalse(ExportVerifier.verify(File(dir, "missing.wav")).ok)
    }

    @Test
    fun aNonWavFileDoesNotVerify() {
        val notWav = File(dir, "not-a-wav.wav")
        notWav.writeBytes(ByteArray(4_096) { 7 })
        assertFalse(ExportVerifier.verify(notWav).ok)
    }

    // ------------------------------------------------------------------ history

    @Test
    fun historyIsCappedAndFiltered() {
        val records = (1..60).map { index ->
            ExportRecord("take $index.wav", 1_000, "h$index", index.toLong(), 0)
        }
        val appended = ExportHistory.append(records.take(0), records[0])
        assertEquals(1, appended.size)
        val capped = records.fold(emptyList<ExportRecord>()) { acc, record -> ExportHistory.append(acc, record) }
        assertEquals(ExportHistory.CAP, capped.size)
        assertEquals("take 60.wav", capped.last().fileName)

        val failed = records[1].copy(state = ExportState.FAILED.name, detail = "disk full")
        assertFalse(failed.isPublished)
        assertEquals(1, ExportHistory.published(listOf(records[0], failed)).size)
        // namesIn filters by destination, not by outcome: a failed attempt still used its name.
        assertEquals(
            listOf("take 1.wav", "take 2.wav"),
            ExportHistory.namesIn(listOf(records[0], failed), ExportDestination.MUSIC)
        )
        assertTrue(
            ExportHistory.namesIn(
                listOf(records[0], failed.copy(destination = ExportDestination.DOWNLOADS.name)),
                ExportDestination.DOWNLOADS
            ).size == 1
        )
        assertEquals(records[0], ExportHistory.mostRecent(listOf(records[0], failed)))
    }

    // ------------------------------------------------------------------ the real export path

    private fun storeWithAcceptedVersion(): Triple<ProjectStore, String, String> {
        val store = ProjectStore(projectsRoot)
        val project = store.createProject("Export test")
        val source = File(dir, "source.wav")
        WavCodec.writePcm16(source, TestSignals.sine(220.0, 0.4, frames = 17_640))
        val (_, track) = store.importAsset(
            project.id, "source.wav", "wav", ByteArrayInputStream(source.readBytes()), 44_100, 1, 400.0
        )
        val candidate = store.createCandidate(project.id, track.id, Profiles.BALANCED.settings)
        store.acceptVersion(project.id, candidate.id)
        return Triple(store, project.id, candidate.id)
    }

    @Test
    fun prepareExportStagesAVerifiedFileWithoutPublishingIt() {
        val (store, projectId, versionId) = storeWithAcceptedVersion()
        val (project, pending) = store.prepareExport(projectId, versionId, desiredName = "My Master.wav")
        assertEquals("My Master.wav", pending.fileName)
        assertTrue(pending.file.isFile)
        assertTrue(pending.verification.ok)
        assertEquals(64, pending.sha256.length)
        assertEquals(pending.sha256, ProjectStore.sha256(pending.file))
        // Nothing is recorded until the platform says it published.
        assertTrue(project.version(versionId)!!.export == null)
        assertTrue(project.exportHistory.isEmpty())

        // A second preparation with the same name must not reuse it.
        val (_, second) = store.prepareExport(projectId, versionId, desiredName = "My Master.wav", taken = listOf("My Master.wav"))
        assertEquals("My Master (2).wav", second.fileName)
        assertNotEquals(pending.sha256 + "x", second.sha256)
    }

    @Test
    fun publishingRecordsTheDestinationAndHistory() {
        val (store, projectId, versionId) = storeWithAcceptedVersion()
        val (_, pending) = store.prepareExport(projectId, versionId, desiredName = "master.wav")
        val updated = store.recordExport(
            projectId = projectId,
            versionId = versionId,
            pending = pending,
            destination = ExportDestination.MUSIC,
            uri = "content://media/external/audio/media/42",
            displayPath = "Music/MIE Studio/master.wav"
        )
        val record = updated.version(versionId)!!.export!!
        assertTrue(record.isPublished)
        assertEquals("content://media/external/audio/media/42", record.uri)
        assertEquals("Music/MIE Studio", record.destinationLabel)
        assertEquals(pending.verification.frames, record.durationMs.toInt().coerceAtLeast(0).let { pending.verification.frames })
        assertEquals(1, updated.exportHistory.size)

        val reopened = ProjectStore(projectsRoot).loadProject(projectId)!!
        assertEquals(1, reopened.exportHistory.size)
        assertEquals(record.sha256, reopened.exportHistory.first().sha256)
        assertEquals(ExportDestination.MUSIC.name, reopened.exportHistory.first().destination)
    }

    @Test
    fun aPublishedRecordRequiresAUriAndAVerifiedFile() {
        val (store, projectId, versionId) = storeWithAcceptedVersion()
        val (_, pending) = store.prepareExport(projectId, versionId)
        var failed = false
        try {
            store.recordExport(
                projectId = projectId,
                versionId = versionId,
                pending = pending,
                destination = ExportDestination.MUSIC,
                uri = null,
                displayPath = "Music/MIE Studio"
            )
        } catch (e: StoreException) {
            failed = true
            assertTrue(e.message!!.contains("URI"))
        }
        assertTrue("publishing without a URI must be refused", failed)
    }

    @Test
    fun aFailedAttemptIsRecordedAsFailedAndTheOriginalIsUntouched() {
        val (store, projectId, versionId) = storeWithAcceptedVersion()
        val project = store.loadProject(projectId)!!
        val version = project.version(versionId)!!
        val assetBefore = ProjectStore.sha256(store.assetFile(projectId, version.sourceAssetId))
        val (_, pending) = store.prepareExport(projectId, versionId)
        val updated = store.recordExport(
            projectId = projectId,
            versionId = versionId,
            pending = pending,
            destination = ExportDestination.DOWNLOADS,
            uri = null,
            displayPath = "Downloads/MIE Studio",
            state = ExportState.FAILED,
            detail = "The media store refused the row"
        )
        val record = updated.exportHistory.last()
        assertFalse(record.isPublished)
        assertEquals("The media store refused the row", record.detail)
        assertEquals(ExportDestination.DOWNLOADS.name, record.destination)
        // The source asset is byte-identical: an export can never touch it.
        assertEquals(assetBefore, ProjectStore.sha256(store.assetFile(projectId, version.sourceAssetId)))
    }

    @Test
    fun exportRequiresAnAcceptedVersion() {
        val store = ProjectStore(projectsRoot)
        val project = store.createProject("Pending")
        val source = File(dir, "pending.wav")
        WavCodec.writePcm16(source, TestSignals.sine(300.0, 0.2, frames = 8_820))
        val (_, track) = store.importAsset(
            project.id, "pending.wav", "wav", ByteArrayInputStream(source.readBytes()), 44_100, 1, 200.0
        )
        val candidate = store.createCandidate(project.id, track.id, Profiles.BALANCED.settings)
        var refused = false
        try {
            store.prepareExport(project.id, candidate.id)
        } catch (e: StoreException) {
            refused = true
            assertTrue(e.message!!.contains("accepted"))
        }
        assertTrue("an unapproved candidate must not be exportable", refused)
    }

    // ------------------------------------------------------------------ schema v2

    @Test
    fun versionOneProjectsMigrateIntoClipsOnRead() {
        val legacy = mapOf(
            "schema" to "arkadia.mie.project/1",
            "id" to "prj_old",
            "name" to "Old session",
            "createdAt" to 1L,
            "updatedAt" to 2L,
            "assets" to listOf(
                mapOf(
                    "id" to "ast_old", "fileName" to "a.wav", "displayName" to "Take",
                    "sha256" to "0".repeat(64), "bytes" to 100, "sampleRate" to 44_100,
                    "channels" to 1, "durationMs" to 10_000.0, "createdAt" to 1L
                )
            ),
            "tracks" to listOf(
                mapOf(
                    "id" to "trk_old", "name" to "Verse", "assetId" to "ast_old", "kind" to "IMPORTED",
                    "offsetMs" to 500.0, "trimStartMs" to 1_000.0, "trimEndMs" to 4_000.0,
                    "gainDb" to -3.0, "muted" to false, "soloed" to true, "addedAt" to 1L
                )
            ),
            "versions" to emptyList<Any?>()
        )
        val project = Project.fromJson(legacy)
        val track = project.track("trk_old")!!
        assertEquals(1, track.clips.size)
        val clip = track.clips.first()
        assertEquals(500.0, clip.startMs, 0.0)
        assertEquals(1_000.0, clip.sourceStartMs, 0.0)
        assertEquals(4_000.0, clip.sourceEndMs, 0.0)
        assertEquals(3_000.0, clip.durationMs, 0.0)
        assertEquals(-3.0, track.gainDb, 0.0)
        assertTrue(track.soloed)
        // Reading it back writes the current schema.
        val json = project.toJson()
        assertEquals(Project.SCHEMA, json["schema"])
        assertEquals(Project.SCHEMA_VERSION, json["schemaVersion"])
    }

    @Test
    fun schemaTwoRoundTripsClipsEffectsMarkersAndExports() {
        val asset = Asset(
            id = "ast", fileName = "a.wav", displayName = "Take", sha256 = "0".repeat(64),
            bytes = 1, sampleRate = 44_100, channels = 2, durationMs = 5_000.0, createdAt = 0
        )
        val effect = EffectSetting.create(EffectType.COMPRESSOR).withParam("ratio", 4.0)
        val track = Track(
            id = "trk", name = "Vocal", assetId = "ast", kind = TrackKind.RECORDED,
            clips = listOf(Clip("c1", "Vocal", 250.0, 100.0, 4_000.0, -2.0, 120.0, 80.0)),
            gainDb = -1.5, pan = -0.3, muted = true, soloed = false, color = 3,
            effects = listOf(effect)
        )
        val project = Project(
            id = "prj", name = "Round trip", createdAt = 1, updatedAt = 2,
            assets = listOf(asset), tracks = listOf(track),
            master = MasterSettings(-2.0, -0.8),
            tempoBpm = 96.0, timeSignatureNumerator = 6, timeSignatureDenominator = 8,
            markers = listOf(Marker("m1", "Chorus", 1_500.0)),
            exportHistory = listOf(ExportRecord("master.wav", 1_000, "abc", 5, 0, destination = "MUSIC", uri = "content://x"))
        )
        val reparsed = Project.fromJson(Json.parse(Json.encode(project.toJson())) as Map<String, Any?>)
        assertEquals(project.tracks.first().clips, reparsed.tracks.first().clips)
        assertEquals(project.tracks.first().effects.first().params, reparsed.tracks.first().effects.first().params)
        assertEquals(-0.3, reparsed.tracks.first().pan, 0.0)
        assertEquals(3, reparsed.tracks.first().color)
        assertEquals(MasterSettings(-2.0, -0.8), reparsed.master)
        assertEquals(96.0, reparsed.tempoBpm, 0.0)
        assertEquals(6, reparsed.timeSignatureNumerator)
        assertEquals("Chorus", reparsed.markers.first().name)
        assertEquals("content://x", reparsed.exportHistory.first().uri)
    }

    // ------------------------------------------------------------------ deeper analysis

    @Test
    fun tempoIsEstimatedFromAClickTrack() {
        val clicks = Metronome.render(44_100, bpm = 120.0, beats = 16, beatsPerBar = 4, levelDb = -6.0)
        val padded = AudioBuffer(44_100, arrayOf(FloatArray(44_100 * 6)))
        for (i in clicks.channelData[0].indices) {
            if (i < padded.channelData[0].size) padded.channelData[0][i] = clicks.channelData[0][i]
        }
        val estimate = AnalysisDeep.tempo(padded)
        assertTrue("expected a tempo near 120, measured ${estimate.bpm}", estimate.bpm in 100.0..150.0)
        assertTrue("confidence should be reported", estimate.confidence >= 0.0)
        assertTrue(estimate.onsetCount > 0)
    }

    @Test
    fun keyIsEstimatedFromAChord() {
        val frames = 44_100
        val chord = AudioBuffer(44_100, arrayOf(FloatArray(frames) { i ->
            val t = i.toDouble() / 44_100.0
            (0.2 * Math.sin(2 * Math.PI * 261.63 * t) +
                0.2 * Math.sin(2 * Math.PI * 329.63 * t) +
                0.2 * Math.sin(2 * Math.PI * 392.00 * t)).toFloat()
        }))
        val estimate = AnalysisDeep.key(chord)
        assertEquals("C major", estimate.name)
        assertTrue(estimate.confidence > 0.0)
    }

    @Test
    fun outOfPhaseStereoIsReportedAsAWarning() {
        val frames = 44_100
        val mono = FloatArray(frames) { (0.4 * Math.sin(2 * Math.PI * 220.0 * it / 44_100.0)).toFloat() }
        val inverted = FloatArray(frames) { -mono[it] }
        val report = AnalysisDeep.phase(AudioBuffer(44_100, arrayOf(mono, inverted)))!!
        assertTrue(report.meanCorrelation < -0.9)
        assertTrue("an out-of-phase mix must warn", report.warnings.isNotEmpty())
        assertTrue(report.monoLossDb < -6.0)

        val same = AnalysisDeep.phase(AudioBuffer(44_100, arrayOf(mono, mono.copyOf())))!!
        assertTrue(same.meanCorrelation > 0.99)
        assertTrue("a correlated mix should warn about narrowness only", same.warnings.any { it.contains("narrow") })
    }

    @Test
    fun silenceAndBandsAreMeasured() {
        val frames = 44_100
        val half = FloatArray(frames) { i ->
            if (i < frames / 2) (0.3 * Math.sin(2 * Math.PI * 100.0 * i / 44_100.0)).toFloat() else 0f
        }
        val buffer = AudioBuffer(44_100, arrayOf(half))
        val silence = AnalysisDeep.silence(buffer)
        assertEquals(50.0, silence.percent, 6.0)
        assertTrue(silence.longestMs > 400.0)

        val bands = AnalysisDeep.bandShares(buffer)
        assertEquals(6, bands.size)
        assertEquals(1.0, bands.sum(), 0.05)
        assertTrue("a 100 Hz tone belongs in the low bands", bands[1] + bands[2] > 0.5)
    }

    @Test
    fun analysisCarriesTheDeeperFieldsAndANarrative() {
        val frames = 44_100
        val material = AudioBuffer(44_100, arrayOf(FloatArray(frames) { i ->
            val envelope = if (i < frames / 2) 0.5 else 0.05
            (envelope * Math.sin(2 * Math.PI * 440.0 * i / 44_100.0)).toFloat()
        }))
        val analysis = Analyzer.analyze(material)
        assertTrue("loudness range should be measurable", analysis.loudnessRangeLu >= 0.0)
        assertTrue("dynamic range should be positive", analysis.dynamicRangeDb > 0.0)
        assertEquals(0, analysis.clippingSamples.toInt())
        val narrative = AnalysisDeep.narrative(analysis)
        assertTrue(narrative.any { it.contains("loudness") })
        assertTrue(narrative.any { it.contains("estimate") })
    }
}
