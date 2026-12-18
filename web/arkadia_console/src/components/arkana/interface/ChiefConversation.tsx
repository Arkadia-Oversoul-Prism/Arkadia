/**
 * The Chief conversation — the one conversational column of the unified
 * interface for a surface that does not own a conversation of its own.
 *
 * Weaver and the Engineering Lab were read-only surfaces with no way to *ask*
 * anything about what they were showing: a question meant leaving the surface
 * for `/arkana` or `/workspace`. The unified interface closes that gap without
 * a second engine:
 *
 *   - the transport is `lib/arkana.ts` (`streamArkana`) — the same module
 *     `ArkanaPage`, `WorkspacePage` and the shell overlay call. There is no
 *     second session id, no second endpoint and no second transport;
 *   - the project scope is `lib/projectContext.tsx` — the one shared answer to
 *     "which project am I in";
 *   - the capability list is the Chief's own declaration, read from the one
 *     capability registry in `lib/capabilities.ts`.
 *
 * It reads and streams; it never authorizes or executes. A turn that cannot
 * reach the backend restores the draft and says why — it never fabricates a
 * reply.
 */
import { useEffect, useRef, useState } from "react";
import { streamArkana, type ArkanaMessage } from "../../../lib/arkana";
import { ApiError } from "../../../lib/apiClient";
import { CHIEF, CHIEF_VERIFIED, chiefPreamble } from "../../../lib/arkadiaChief";
import { useOptionalProjectContext } from "../../../lib/projectContext";
import { useAuth } from "../../../contexts/AuthContext";
import { useRouter } from "../../../lib/router";
import { proposeMission, targetsFromInstruction } from "../../../lib/missionHandoff";
import MarkdownViewer from "../MarkdownViewer";
import { ReadAloud } from "../../ReadAloud";
import { IconHome } from "../../Icons";

interface Turn extends ArkanaMessage {
  id: number;
  status?: string;
}

function isAbortError(error: unknown): boolean {
  if (error instanceof DOMException && error.name === "AbortError") return true;
  if (error instanceof Error && error.name === "AbortError") return true;
  return false;
}

export function ChiefConversation({
  entry,
  placeholder,
}: {
  /** The interface lens this conversation is speaking from. */
  entry: string;
  placeholder?: string;
}) {
  const [turns, setTurns] = useState<Turn[]>([]);
  const [draft, setDraft] = useState("");
  const [sending, setSending] = useState(false);
  const [status, setStatus] = useState("Online");
  const [error, setError] = useState<string | null>(null);
  const nextId = useRef(0);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const endRef = useRef<HTMLDivElement>(null);
  const abortRef = useRef<AbortController | null>(null);
  const project = useOptionalProjectContext();
  const projectName = project?.activeProject?.name ?? null;
  const projectId = project?.activeProjectId ?? null;
  const { user } = useAuth();
  const { navigate } = useRouter();

  /**
   * Carry this turn into the Lab as a *draft* mission.
   *
   * This is the one action that closes the instruction → mission loop, and it
   * deliberately stops short of creating anything: it writes the objective and
   * the paths the instruction named, then navigates. The operator still presses
   * Create mission, Authorize and Execute in the Lab. A button that created a
   * session here would make a human authorization a side effect of a click in a
   * chat, which is exactly the boundary the mission workspace exists to hold.
   */
  function proposeFromTurn(content: string) {
    const uid = user?.uid ?? null;
    if (!uid) {
      setError("Sign in to propose a mission — a mission is recorded against an identity.");
      return;
    }
    proposeMission(content, targetsFromInstruction(content), uid, entry);
    navigate("engineering-lab");
  }

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [turns, sending]);

  async function send() {
    const message = draft.trim();
    if (!message || sending) return;
    setDraft("");
    setError(null);
    setSending(true);
    setStatus("Chief");

    const history: ArkanaMessage[] = turns.map(({ role, content }) => ({ role, content }));
    const userTurn: Turn = { id: nextId.current++, role: "user", content: message };
    const assistantId = nextId.current++;
    setTurns([...turns, userTurn, { id: assistantId, role: "assistant", content: "" }]);

    const controller = new AbortController();
    abortRef.current = controller;
    const prompt = chiefPreamble(entry, projectName) + "\n\nTask: " + message;

    try {
      const result = await streamArkana(
        prompt,
        history,
        {
          onStatus: (label: string) => setStatus(label),
          onDelta: (delta: string) =>
            setTurns((prev) =>
              prev.map((turn) =>
                turn.id === assistantId ? { ...turn, content: turn.content + delta } : turn,
              ),
            ),
          signal: controller.signal,
        },
        projectId ?? undefined,
      );
      setTurns((prev) =>
        prev.map((turn) =>
          turn.id === assistantId ? { ...turn, content: result.reply, status: undefined } : turn,
        ),
      );
    } catch (caught) {
      if (isAbortError(caught)) {
        setTurns((prev) =>
          prev.map((turn) =>
            turn.id === assistantId
              ? { ...turn, status: turn.content.trim() ? "Stopped" : "Cancelled" }
              : turn,
          ),
        );
        return;
      }
      const detail =
        caught instanceof ApiError ? caught.message : "The Chief could not complete this request.";
      setError(detail);
      setTurns((prev) => prev.filter((turn) => turn.id !== userTurn.id && turn.id !== assistantId));
      setDraft(message);
    } finally {
      if (abortRef.current === controller) abortRef.current = null;
      setSending(false);
      setStatus("Online");
      inputRef.current?.focus();
    }
  }

  function stop() {
    abortRef.current?.abort();
    abortRef.current = null;
    setSending(false);
    setStatus("Online");
  }

  return (
    <div className="aki-chat" data-testid="chief-conversation">
      {turns.length === 0 ? (
        <div className="aki-chat-empty" data-testid="chief-conversation-empty">
          <span className="aki-chat-mark" aria-hidden="true"><IconHome /></span>
          <p className="aki-chat-title">What are we working on?</p>
          <p className="aki-chat-sub">{CHIEF.summary}</p>
          <div className="aki-chat-chips">
            {CHIEF_VERIFIED.slice(0, 8).map((capability) => (
              <button
                key={capability.id}
                type="button"
                className="aki-chip"
                data-testid={`chief-start-${capability.token}`}
                onClick={() => {
                  setDraft("@" + capability.token + " ");
                  inputRef.current?.focus();
                }}
              >
                @{capability.token}
              </button>
            ))}
          </div>
        </div>
      ) : (
        <ul className="aki-chat-list">
          {turns.map((turn) => (
            <li
              key={turn.id}
              className={"aki-chat-turn " + (turn.role === "user" ? "is-user" : "is-chief")}
            >
              <p className="aki-eyebrow">
                {turn.role === "user" ? "you" : "arkana chief"}
                {turn.status ? " · " + turn.status : ""}
              </p>
              <div className="mt-2">
                {turn.content ? (
                  <MarkdownViewer content={turn.content} compact presentationMode="denseConversation" />
                ) : (
                  <p className="aki-pulse">Working…</p>
                )}
              </div>
              {turn.role === "assistant" && turn.content ? (
                <div className="aki-chat-actions">
                  <ReadAloud text={turn.content} label="Listen" testId={`chief-listen-${turn.id}`} />
                </div>
              ) : null}
              {turn.role === "user" && turn.content ? (
                <div className="aki-chat-actions">
                  <button
                    type="button"
                    className="aki-btn"
                    data-testid={`chief-propose-mission-${turn.id}`}
                    title="Open the Engineering Lab with this instruction as a draft mission. Nothing is created or authorized until you press Create mission."
                    onClick={() => proposeFromTurn(turn.content)}
                  >
                    Propose mission
                  </button>
                </div>
              ) : null}
            </li>
          ))}
        </ul>
      )}

      {sending ? (
        <p className="aki-pulse" data-testid="chief-synthesising">
          {status}…
        </p>
      ) : null}
      <div ref={endRef} />

      <div className="aki-chat-composer">
        <label className="sr-only" htmlFor="chief-composer-input">
          Message the Arkadia Chief
        </label>
        <textarea
          id="chief-composer-input"
          ref={inputRef}
          rows={2}
          value={draft}
          data-testid="chief-composer-input"
          placeholder={placeholder ?? "Ask the Chief, or type @ to scope a capability…"}
          className="aki-chat-input"
          onChange={(event) => setDraft(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.shiftKey) {
              event.preventDefault();
              void send();
            }
          }}
        />
        <div className="aki-chat-toolbar">
          <span className="aki-eyebrow">
            {projectName ? "project · " + projectName : "unscoped"}
          </span>
          <div className="flex items-center gap-2">
            {sending ? (
              <button type="button" className="aki-btn" data-testid="chief-stop" onClick={stop}>
                Stop
              </button>
            ) : null}
            <button
              type="button"
              className="aki-btn aki-btn-primary"
              data-testid="chief-send"
              disabled={sending || !draft.trim()}
              onClick={() => void send()}
            >
              {sending ? "Working…" : "Send"}
            </button>
          </div>
        </div>
        {error ? (
          <p className="aki-error" data-testid="chief-error" role="alert">
            {error}
          </p>
        ) : null}
      </div>
    </div>
  );
}
