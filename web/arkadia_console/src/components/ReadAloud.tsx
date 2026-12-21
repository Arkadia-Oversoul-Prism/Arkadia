/**
 * ReadAloud — listen to any scroll, note, or reply content.
 *
 * Recovers the archived Prism's read-aloud capability
 * (`ScrollListenButton.tsx`, `OracleVoicePlayer.tsx`, `SonataBar.tsx` — 3
 * components, all reaching `POST /api/tts`) on top of the current console. The
 * backend contract is live and anonymously readable; the console simply never
 * called it.
 *
 * What this deliberately does **not** do:
 *
 *  - It does not offer a voice the active engine cannot deliver. `aetheria` is
 *    declared `requires_elevenlabs` by `kernel/tts.py`; without a key the
 *    backend substitutes the Edge voice. The option is shown as locked with the
 *    reason, rather than presented as honoured.
 *  - It does not report success from an empty or failed synthesis. A failure is
 *    surfaced with the backend's own detail.
 *  - It does not autoplay. Synthesis is a real backend call; it happens on an
 *    explicit user action.
 */
import { useCallback, useEffect, useRef, useState } from "react";
import { Panel } from "./ui";
import { ApiError } from "../lib/apiClient";
import {
  fetchTtsStatus,
  fetchVoiceCatalog,
  speakableText,
  speechChunks,
  synthesiseSpeech,
  voiceIsDeliverable,
  type TtsStatus,
  type VoiceDef,
} from "../lib/voice";

type PlayerState = "idle" | "synthesising" | "playing" | "paused" | "error";

const PREF_KEY = "arkadia_voice_pref";
const SPEEDS = [0.75, 1, 1.25, 1.5] as const;

/** The persisted voice choice, shared by every read-aloud control. */
function readVoicePref(fallback: string): string {
  if (typeof window === "undefined") return fallback;
  return window.localStorage.getItem(PREF_KEY) || fallback;
}

function writeVoicePref(voice: string): void {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(PREF_KEY, voice);
}

export function ReadAloud({
  text,
  label = "Read aloud",
  testId = "read-aloud",
}: {
  text: string;
  label?: string;
  testId?: string;
}) {
  const [state, setState] = useState<PlayerState>("idle");
  const [error, setError] = useState<string | null>(null);
  const [engine, setEngine] = useState<string | null>(null);
  const [catalog, setCatalog] = useState<Record<string, VoiceDef>>({});
  const [status, setStatus] = useState<TtsStatus | null>(null);
  const [voice, setVoice] = useState<string>(() => readVoicePref("aria"));
  const [speed, setSpeed] = useState<number>(1);
  const [showVoices, setShowVoices] = useState(false);
  const [chunkIndex, setChunkIndex] = useState(0);
  const [chunkTotal, setChunkTotal] = useState(0);
  const [progress, setProgress] = useState(0);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const urlRef = useRef<string | null>(null);
  // A run is one pass over the document. Incrementing it cancels an in-flight
  // synthesis for a run the user has already stopped or restarted, so a late
  // response cannot start playing after the fact.
  const runRef = useRef(0);

  // Read the two read-only voice contracts once. Both are anonymous-readable;
  // if either is unavailable the control still works with the backend default
  // rather than inventing a catalogue.
  useEffect(() => {
    const controller = new AbortController();
    Promise.all([fetchVoiceCatalog(controller.signal), fetchTtsStatus(controller.signal)])
      .then(([cat, st]) => {
        setCatalog(cat.voices ?? {});
        setStatus(st);
        setVoice((current) => (current in (cat.voices ?? {}) ? current : cat.default || "aria"));
      })
      .catch(() => {
        /* The catalogue is an enhancement; synthesis reports its own failures. */
      });
    return () => controller.abort();
  }, []);

  const release = useCallback(() => {
    if (urlRef.current) {
      URL.revokeObjectURL(urlRef.current);
      urlRef.current = null;
    }
    if (audioRef.current) {
      audioRef.current.onended = null;
      audioRef.current.ontimeupdate = null;
      audioRef.current.onerror = null;
      audioRef.current.pause();
      audioRef.current = null;
    }
  }, []);

  // Object URLs and the audio element outlive the component otherwise.
  useEffect(
    () => () => {
      runRef.current += 1;
      release();
    },
    [release],
  );

  const stop = useCallback(() => {
    runRef.current += 1;
    release();
    setState("idle");
    setProgress(0);
  }, [release]);

  /**
   * Speak chunk `index`, then continue with the next one.
   *
   * Each chunk is synthesised on demand rather than all up front: a long
   * document would otherwise issue a burst of backend calls before the first
   * word is heard.
   */
  const speak = useCallback(
    async (chunks: string[], index: number, run: number) => {
      if (run !== runRef.current) return;
      if (index >= chunks.length) {
        release();
        setState("idle");
        setProgress(1);
        return;
      }
      setChunkIndex(index);
      setChunkTotal(chunks.length);
      setState("synthesising");
      try {
        const { blob, engine: usedEngine } = await synthesiseSpeech(chunks[index], voice, speed);
        if (run !== runRef.current) return;
        release();
        const url = URL.createObjectURL(blob);
        urlRef.current = url;
        setEngine(usedEngine);
        const audio = new Audio(url);
        audioRef.current = audio;
        audio.playbackRate = speed;
        audio.ontimeupdate = () => {
          const within = audio.duration ? audio.currentTime / audio.duration : 0;
          setProgress((index + within) / chunks.length);
        };
        audio.onended = () => {
          release();
          void speak(chunks, index + 1, run);
        };
        audio.onerror = () => {
          release();
          setError("The audio the backend returned could not be played.");
          setState("error");
        };
        await audio.play();
        if (run !== runRef.current) return;
        setState("playing");
      } catch (caught) {
        if (run !== runRef.current) return;
        release();
        setError(caught instanceof ApiError ? caught.message : "Read aloud failed.");
        setState("error");
      }
    },
    [release, speed, voice],
  );

  const play = useCallback(async () => {
    const spoken = speakableText(text);
    const chunks = speechChunks(spoken);
    if (chunks.length === 0) {
      setError("There is no speakable text in this content.");
      setState("error");
      return;
    }
    setError(null);
    setProgress(0);
    runRef.current += 1;
    await speak(chunks, 0, runRef.current);
  }, [speak, text]);

  const pause = useCallback(() => {
    audioRef.current?.pause();
    setState("paused");
  }, []);

  const resume = useCallback(() => {
    const audio = audioRef.current;
    if (!audio) {
      void play();
      return;
    }
    void audio.play();
    setState("playing");
  }, [play]);

  const restart = useCallback(() => {
    void play();
  }, [play]);

  const changeSpeed = useCallback((next: number) => {
    setSpeed(next);
    if (audioRef.current) audioRef.current.playbackRate = next;
  }, []);

  const selected = catalog[voice];
  const deliverable = voiceIsDeliverable(selected, status);
  const voiceEntries = Object.entries(catalog);
  const busy = state === "synthesising";
  const active = state === "playing" || state === "paused";

  const transport = "rounded border px-2.5 py-1.5 font-mono text-[11px] uppercase tracking-widest disabled:opacity-40";

  return (
    <div data-testid={testId} className="mt-3">
      <div className="flex flex-wrap items-center gap-2">
        <button
          type="button"
          onClick={() => (active ? stop() : void play())}
          disabled={busy}
          data-testid={`${testId}-button`}
          aria-pressed={active}
          className={`${transport} border-azure/40 text-azure`}
        >
          {active ? "Stop" : busy ? "Synthesising…" : label}
        </button>

        {active && (
          <button
            type="button"
            onClick={() => (state === "playing" ? pause() : resume())}
            data-testid={`${testId}-pause`}
            className={`${transport} border-white/20 text-white/70`}
          >
            {state === "playing" ? "Pause" : "Resume"}
          </button>
        )}

        {active && (
          <button
            type="button"
            onClick={restart}
            data-testid={`${testId}-restart`}
            className={`${transport} border-white/15 text-white/50`}
          >
            Restart
          </button>
        )}

        {voiceEntries.length > 0 && (
          <button
            type="button"
            onClick={() => setShowVoices((v) => !v)}
            aria-expanded={showVoices}
            data-testid={`${testId}-voice-toggle`}
            className="rounded border border-white/15 px-2 py-1 font-mono text-[10px] uppercase tracking-widest text-white/50 hover:text-white/80"
          >
            {selected?.name ?? voice}
            {!deliverable && " 🔒"}
          </button>
        )}

        {engine && (
          <span className="font-mono text-[10px] uppercase tracking-widest text-white/35" data-testid={`${testId}-engine`}>
            engine · {engine}
          </span>
        )}

        <label className="flex items-center gap-1 font-mono text-[10px] uppercase tracking-widest text-white/40">
          speed
          <select
            value={speed}
            onChange={(event) => changeSpeed(Number(event.target.value))}
            data-testid={`${testId}-speed`}
            aria-label="Playback speed"
            className="rounded border border-white/15 bg-transparent px-1 py-0.5 text-white/70"
          >
            {SPEEDS.map((value) => (
              <option key={value} value={value} className="bg-black">
                {value}×
              </option>
            ))}
          </select>
        </label>
      </div>

      {(active || busy) && (
        <div className="mt-2" data-testid={`${testId}-progress`}>
          <div className="h-0.5 w-full overflow-hidden rounded bg-white/10">
            <div
              className="h-full bg-azure transition-[width] duration-200"
              style={{ width: `${Math.min(100, Math.max(0, progress * 100))}%` }}
              role="progressbar"
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={Math.round(progress * 100)}
            />
          </div>
          {chunkTotal > 1 && (
            <p className="mt-1 font-mono text-[10px] uppercase tracking-widest text-white/35">
              part {Math.min(chunkIndex + 1, chunkTotal)} of {chunkTotal}
            </p>
          )}
        </div>
      )}

      {showVoices && (
        <ul className="mt-2 flex flex-wrap gap-2" data-testid={`${testId}-voices`}>
          {voiceEntries.map(([key, def]) => {
            const usable = voiceIsDeliverable(def, status);
            return (
              <li key={key}>
                <button
                  type="button"
                  disabled={!usable}
                  onClick={() => {
                    setVoice(key);
                    writeVoicePref(key);
                    setShowVoices(false);
                  }}
                  aria-pressed={key === voice}
                  data-testid={`${testId}-voice-${key}`}
                  className={`rounded px-2 py-1 font-mono text-[10px] uppercase tracking-widest ${
                    usable
                      ? "border border-white/15 text-white/60 hover:text-white/90"
                      : "cursor-not-allowed border border-dashed border-white/20 text-white/30"
                  }`}
                >
                  {def.name}
                  {!usable && " 🔒"}
                </button>
              </li>
            );
          })}
        </ul>
      )}

      {showVoices && !deliverable && selected && (
        <p className="mt-2 text-xs text-white/40" data-testid={`${testId}-locked-reason`}>
          {selected.name} is delivered by the ElevenLabs engine only. This deployment has no
          ElevenLabs key configured, so the request would fall back to a different voice — the
          option is locked rather than substituted silently.
        </p>
      )}

      {error && (
        <Panel className="mt-2 border-gold/30">
          <p className="font-mono text-[11px] uppercase tracking-widest text-gold">Read aloud unavailable</p>
          <p className="mt-1 text-sm text-white/60" data-testid={`${testId}-error`}>{error}</p>
        </Panel>
      )}
    </div>
  );
}
