import { useEffect, useRef, useState } from "react";
import { streamArkana, type ArkanaMessage } from "../lib/arkana";
import type { ArkanaProvenance } from "../components/arkana/arkanaProvenanceContract";
import { ArkanaProvenancePanel } from "../components/arkana/ArkanaProvenancePanel";
import { ApiError, apiRequest } from "../lib/apiClient";
import { endpoints } from "../lib/endpoints";
import { isKnowledgeSearchData, recordDetail, recordTitle } from "./knowledge/knowledgeContracts";
import type { KnowledgeSearchData } from "./knowledge/knowledgeContracts";
import { ArkanaThreadHistory } from "../components/arkana/ArkanaThreadHistory";
import { ReadAloud } from "../components/ReadAloud";
import MarkdownViewer from "../components/arkana/MarkdownViewer";
// The unified Arkana Interface frame. It supplies the one layout every surface
// shares; this page supplies the conversation and the composer.
import { ArkanaInterface } from "../components/arkana/interface/ArkanaInterface";
import { useSurfaceChrome } from "../lib/surfaceChrome";
// Prompt intent analysis decides which capability a turn is about. The surface
// never asks the user to pick an operating mode.
import { analyzeIntent, intentPreamble, INTENT_LENSES, type Intent } from "../lib/intent";

interface ResearchEvidence { id: string; mode: string; title: string; detail: string; }
interface Turn extends ArkanaMessage {
  id: number;
  intent: Intent;
  resonance?: number;
  provenance?: ArkanaProvenance;
  status?: string;
  researchEvidence?: ResearchEvidence[];
}

/**
 * Starting prompts.
 *
 * A suggestion fills the composer; it never submits a task. What the turn is
 * about is read from the message, so a suggestion is an example of a question
 * — not a mode being selected on the user's behalf.
 */
const STARTERS = [
  "Research the Knowledge OS corpus for project continuity",
  "Explain the trade-offs between the SolSpire and Solariun workspaces",
  "Plan the next review step for the active project",
];

const RESEARCH_SEARCH_MODES = ["semantic", "fulltext", "tag", "timeline", "project", "people", "reference"];

function buildResearchPrompt(question: string, evidence: ResearchEvidence[], intent: Intent): string {
  return [
    "ARKANA OPERATING LENS: RESEARCH",
    intent.lensDef.scope,
    intent.capability ? "Capability: " + intent.capability.label + " (@" + intent.capability.token + ")" : "",
    "Synthesize only from the retrieved Knowledge OS evidence below. Do not invent external sources.",
    "Question: " + question,
    "Evidence:",
    JSON.stringify(evidence.map(({id, mode, title, detail}) => ({id, mode, title, detail}))),
  ].filter(Boolean).join("\n\n");
}

function extractResearchEvidence(data: KnowledgeSearchData): ResearchEvidence[] {
  let sequence = 0;
  return Object.entries(data).flatMap(([mode, records]) => records.map((record) => {
    sequence += 1;
    const detail = recordDetail(record);
    return { id: "R" + sequence, mode, title: recordTitle(record, mode, sequence - 1), detail: detail.length > 1400 ? detail.slice(0, 1400) + "…" : detail };
  }));
}

function isAbortError(error: unknown): boolean {
  if (error instanceof DOMException && error.name === "AbortError") return true;
  if (error instanceof Error && error.name === "AbortError") return true;
  return false;
}

export function ArkanaPage() {
  const [turns, setTurns] = useState<Turn[]>([]);
  const [draft, setDraft] = useState("");
  const [sending, setSending] = useState(false);
  const [activityLabel, setActivityLabel] = useState("Online");
  const [error, setError] = useState<string | null>(null);
  const nextId = useRef(0);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const endRef = useRef<HTMLDivElement>(null);
  const abortRef = useRef<AbortController | null>(null);

  // Intent analysis runs on the draft as it is typed, so the lens and the
  // capability a turn will be answered from are visible *before* sending
  // rather than chosen by hand.
  const reading = analyzeIntent(draft);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [turns, sending]);

  function stopGeneration() {
    abortRef.current?.abort();
    abortRef.current = null;
    setSending(false);
    setActivityLabel("Online");
  }

  /** Run a turn for an explicit user message (composer, regenerate). */
  async function runTurn(message: string, priorTurns: Turn[]) {
    const intent = analyzeIntent(message);
    setError(null);
    setSending(true);
    setActivityLabel(
      intent.lens === "research" ? "Searching Knowledge OS" : intent.lensDef.label + " lens",
    );

    const history: ArkanaMessage[] = priorTurns.map(({ role, content }) => ({ role, content }));
    const userTurn: Turn = { id: nextId.current++, role: "user", content: message, intent };
    const assistantId = nextId.current++;
    setTurns([...priorTurns, userTurn, { id: assistantId, role: "assistant", content: "", intent }]);

    const controller = new AbortController();
    abortRef.current = controller;

    try {
      let runtimeMessage: string;
      if (intent.lens === "research") {
        const payload = await apiRequest<unknown>(endpoints.knowledgeSearch, {
          method: "POST",
          body: JSON.stringify({ query: message, modes: RESEARCH_SEARCH_MODES, top_k: 12 }),
          signal: controller.signal,
        });
        if (
          !isKnowledgeSearchData(payload) ||
          !Object.values(payload).every((records) =>
            records.every((record) => typeof record === "object" && record !== null && !Array.isArray(record)),
          )
        ) {
          throw new ApiError("The Knowledge OS search contract returned an unrecognised shape.", {
            kind: "UNKNOWN",
            path: endpoints.knowledgeSearch,
          });
        }
        const evidence = extractResearchEvidence(payload);
        if (evidence.length === 0) {
          setTurns((prev) =>
            prev.map((turn) =>
              turn.id === assistantId
                ? {
                    ...turn,
                    content:
                      "No records were returned by the accessible Knowledge OS corpus for this query. No research synthesis was generated.",
                    status: "No corpus records",
                    researchEvidence: [],
                  }
                : turn,
            ),
          );
          return;
        }
        setActivityLabel("Synthesising retrieved evidence");
        setTurns((prev) =>
          prev.map((turn) =>
            turn.id === assistantId
              ? { ...turn, status: "Retrieved Knowledge OS evidence", researchEvidence: evidence }
              : turn,
          ),
        );
        runtimeMessage = buildResearchPrompt(message, evidence, intent);
      } else {
        runtimeMessage = intentPreamble(intent, message);
      }

      const result = await streamArkana(
        runtimeMessage,
        history,
        {
          onStatus: (label) => setActivityLabel(label),
          onDelta: (delta) =>
            setTurns((prev) =>
              prev.map((turn) =>
                turn.id === assistantId ? { ...turn, content: turn.content + delta } : turn,
              ),
            ),
          signal: controller.signal,
        },
      );
      setTurns((prev) =>
        prev.map((turn) =>
          turn.id === assistantId
            ? {
                ...turn,
                content: result.reply,
                resonance: result.resonance,
                provenance: result.provenance,
                status: undefined,
              }
            : turn,
        ),
      );
    } catch (caught) {
      if (isAbortError(caught)) {
        setTurns((prev) =>
          prev.map((turn) =>
            turn.id === assistantId
              ? {
                  ...turn,
                  status: turn.content.trim() ? "Stopped" : "Cancelled",
                }
              : turn,
          ),
        );
        return;
      }
      const detail = caught instanceof ApiError ? caught.message : "Arkana could not complete this request.";
      setError(detail);
      setTurns((prev) => prev.filter((turn) => turn.id !== userTurn.id && turn.id !== assistantId));
      setDraft(message);
      requestAnimationFrame(() => inputRef.current?.focus());
    } finally {
      if (abortRef.current === controller) abortRef.current = null;
      setSending(false);
      setActivityLabel("Online");
      inputRef.current?.focus();
    }
  }

  async function send() {
    const message = draft.trim();
    if (!message || sending) return;
    setDraft("");
    await runTurn(message, turns);
  }

  /** Re-run the last user turn (conversation regenerate). */
  async function regenerate(assistantTurnId: number) {
    if (sending) return;
    const assistantIndex = turns.findIndex((t) => t.id === assistantTurnId && t.role === "assistant");
    if (assistantIndex <= 0) return;
    const userTurn = turns[assistantIndex - 1];
    if (!userTurn || userTurn.role !== "user") return;
    await runTurn(userTurn.content, turns.slice(0, assistantIndex - 1));
  }

  const empty = turns.length === 0 && !sending;

  const composer = (
    <div className="arkana-composer-wrap">
      <div className="arkana-composer">
        <label className="sr-only" htmlFor="arkana-composer-input">
          Message Arkana
        </label>
        <textarea
          id="arkana-composer-input"
          ref={inputRef}
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          placeholder="Message Arkana"
          rows={2}
          data-testid="arkana-input"
          className="arkana-composer-input"
          disabled={sending}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.shiftKey) {
              event.preventDefault();
              void send();
            }
          }}
        />
        <div className="arkana-composer-footer">
          {/* The reading is *stated*, never offered as a control: the prompt
              decides the lens and the capability, and the user is told what was
              read before the turn is sent. */}
          <p className="arkana-composer-hint" data-testid="arkana-intent-read">
            {draft.trim()
              ? reading.lensDef.label + " · " + (reading.capability ? "@" + reading.capability.token : "no capability named")
              : "Arkana reads each message and picks the capability it needs"}
          </p>
          <div className="flex items-center gap-2">
            {sending ? (
              <div className="arkana-turn-tools">
                <button type="button" data-testid="arkana-stop" onClick={stopGeneration}>
                  Stop
                </button>
              </div>
            ) : null}
            <button
              type="button"
              className="arkana-send-button"
              data-testid="arkana-send"
              disabled={sending || !draft.trim()}
              onClick={() => void send()}
            >
              {sending ? "Working…" : "Send"}
            </button>
          </div>
        </div>
      </div>
    </div>
  );

  /**
   * Publish the conversation-history rail and the live status line to the one
   * shell. The rail is not rendered here — the canonical `Shell` owns the single
   * navigation column and the single header, so Arkana contributes content and
   * the shell supplies the chrome.
   */
  useSurfaceChrome({
    rail: <ArkanaThreadHistory />,
    railLabel: "Conversation history",
    status: sending ? activityLabel : "Arkana · online",
  });

  return (
    <ArkanaInterface entry="arkana" composer={composer} status={sending ? activityLabel : "Online"}>
      {empty ? (
        <div className="arkana-welcome" data-testid="arkana-empty">
          <div className="arkana-orbit" aria-hidden="true">
            <span />
            <i />
            <b />
          </div>
          <h1>What are we thinking?</h1>
          <p className="arkana-welcome-copy">
            Ask in your own words. Arkana reads the prompt, picks the capability it needs and
            answers from it — there is no mode to choose first.
          </p>
          <div className="arkana-suggestions" data-testid="arkana-starters">
            {STARTERS.map((starter) => (
              <button
                key={starter}
                type="button"
                onClick={() => {
                  setDraft(starter);
                  requestAnimationFrame(() => inputRef.current?.focus());
                }}
              >
                <span className="arkana-suggestion-symbol" aria-hidden="true">
                  ✦
                </span>
                {starter}
              </button>
            ))}
          </div>
          <p className="arkana-composer-hint mt-6">
            {INTENT_LENSES.map((lens) => lens.label).join(" · ")} — read from the message, never selected.
          </p>
        </div>
      ) : (
        <div className="arkana-conversation" data-testid="arkana-conversation-canvas">
          <ul className="arkana-turn-list">
            {turns.map((turn) => (
              <li
                key={turn.id}
                className={"arkana-turn " + (turn.role === "user" ? "arkana-turn-user" : "arkana-turn-assistant")}
              >
                {turn.role === "assistant" ? (
                  <span className="arkana-mark arkana-assistant-mark" aria-hidden="true">
                    A
                  </span>
                ) : null}
                <div className="arkana-turn-body">
                  <p className="arkana-turn-label">
                    {turn.role === "user" ? "You" : "Arkana"}
                    {turn.role === "assistant"
                      ? " · " + turn.intent.lensDef.label.toLowerCase() + " lens" +
                        (turn.intent.capability ? " · @" + turn.intent.capability.token : "")
                      : ""}
                    {turn.resonance !== undefined ? " · resonance " + turn.resonance : ""}
                    {turn.status ? " · " + turn.status : ""}
                  </p>
                  {turn.content ? (
                    <div className="arkana-turn-text">
                      <MarkdownViewer content={turn.content} compact presentationMode="denseConversation" />
                    </div>
                  ) : (
                    <p className="arkana-thinking" aria-label="Working">
                      <span />
                      <span />
                      <span />
                    </p>
                  )}
                  {turn.researchEvidence?.length ? (
                    <section className="mt-4" data-testid="arkana-research-evidence">
                      <p className="mb-2 font-mono text-[10px] uppercase tracking-widest text-emerald/65">
                        Knowledge OS evidence · {turn.researchEvidence.length} retrieved record(s)
                      </p>
                      <ol className="flex flex-col gap-2">
                        {turn.researchEvidence.map((item) => (
                          <li key={item.id} className="border-l border-emerald/25 pl-3">
                            <p className="text-xs text-white/80">
                              [{item.id}] {item.title}
                            </p>
                            <p className="mt-1 text-[11px] leading-relaxed text-white/45">
                              {item.mode}
                              {item.detail ? " · " + item.detail : ""}
                            </p>
                          </li>
                        ))}
                      </ol>
                    </section>
                  ) : null}
                  {turn.role === "assistant" && (
                    <div className="arkana-turn-tools">
                      <ReadAloud text={turn.content} label="Listen" testId={"arkana-listen-" + turn.id} />
                      {turn.content ? (
                        <button
                          type="button"
                          data-testid={"arkana-regenerate-" + turn.id}
                          disabled={sending}
                          onClick={() => void regenerate(turn.id)}
                        >
                          Regenerate
                        </button>
                      ) : null}
                    </div>
                  )}
                  {turn.provenance ? (
                    <div className="mt-3">
                      <ArkanaProvenancePanel provenance={turn.provenance} />
                    </div>
                  ) : null}
                </div>
              </li>
            ))}
          </ul>
          {sending ? (
            <p className="arkana-composer-hint mt-4" data-testid="arkana-synthesising">
              {activityLabel}…
            </p>
          ) : null}
          <div ref={endRef} />
        </div>
      )}

      {error ? (
        <div className="arkana-error" data-testid="arkana-error" role="alert">
          <span className="arkana-error-icon" aria-hidden="true">
            !
          </span>
          <div>
            <strong>Arkana could not complete this turn</strong>
            <p>{error}</p>
          </div>
        </div>
      ) : null}
    </ArkanaInterface>
  );
}
