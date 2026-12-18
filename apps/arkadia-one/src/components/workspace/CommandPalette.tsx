/**
 * The command palette (\u2318K / Ctrl+K).
 *
 * Keyboard-first: type to filter, \u2191/\u2193 to move, Enter to run, Escape to close.
 * It searches only real records the workspace already holds \u2014 conversations,
 * projects, files, artifacts, sections and actions. Recent choices are kept in
 * localStorage (a UI preference, never a data store) and float to the top.
 */
import { useEffect, useMemo, useRef, useState } from "react";
import { Icon, type IconName } from "../ui/Icon";

export interface PaletteItem {
  id: string;
  label: string;
  detail?: string;
  group: string;
  icon: IconName;
  keywords?: string;
  run: () => void;
}

const RECENT_KEY = "arkadia-one.palette.recent";

function readRecent(): string[] {
  try {
    const raw = window.localStorage.getItem(RECENT_KEY);
    const parsed = raw ? (JSON.parse(raw) as unknown) : [];
    return Array.isArray(parsed) ? parsed.filter((value): value is string => typeof value === "string") : [];
  } catch {
    return [];
  }
}

function writeRecent(ids: string[]): void {
  try {
    window.localStorage.setItem(RECENT_KEY, JSON.stringify(ids.slice(0, 8)));
  } catch {
    /* storage unavailable \u2014 recents are a convenience, not state */
  }
}

/** Subsequence fuzzy match; returns a score (higher is better) or -1. */
export function fuzzyScore(query: string, text: string): number {
  const q = query.trim().toLowerCase();
  if (!q) return 0;
  const t = text.toLowerCase();
  const direct = t.indexOf(q);
  if (direct >= 0) return 1000 - direct;
  let score = 0;
  let cursor = 0;
  let streak = 0;
  for (const char of q) {
    const found = t.indexOf(char, cursor);
    if (found < 0) return -1;
    streak = found === cursor ? streak + 1 : 0;
    score += 10 + streak * 4 - Math.min(found - cursor, 8);
    cursor = found + 1;
  }
  return score;
}

export function CommandPalette({
  open,
  onClose,
  items,
}: {
  open: boolean;
  onClose: () => void;
  items: PaletteItem[];
}) {
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);
  const [recent, setRecent] = useState<string[]>(() => readRecent());
  const inputRef = useRef<HTMLInputElement>(null);
  const listRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    setQuery("");
    setActive(0);
    setRecent(readRecent());
    const timer = window.setTimeout(() => inputRef.current?.focus(), 0);
    return () => window.clearTimeout(timer);
  }, [open]);

  const results = useMemo(() => {
    const scored = items
      .map((item) => {
        const haystack = `${item.label} ${item.detail ?? ""} ${item.keywords ?? ""} ${item.group}`;
        const score = fuzzyScore(query, haystack);
        if (score < 0) return null;
        const recentIndex = recent.indexOf(item.id);
        const recentBoost = recentIndex >= 0 ? 500 - recentIndex * 10 : 0;
        return { item, score: score + recentBoost };
      })
      .filter((entry): entry is { item: PaletteItem; score: number } => entry !== null)
      .sort((a, b) => b.score - a.score);
    return scored.map((entry) => entry.item);
  }, [items, query, recent]);

  useEffect(() => {
    setActive((current) => Math.min(current, Math.max(results.length - 1, 0)));
  }, [results.length]);

  useEffect(() => {
    if (!open) return;
    const node = listRef.current?.querySelector<HTMLElement>(`[data-index="${active}"]`);
    node?.scrollIntoView?.({ block: "nearest" });
  }, [active, open]);

  if (!open) return null;

  const choose = (item: PaletteItem) => {
    const next = [item.id, ...recent.filter((id) => id !== item.id)].slice(0, 8);
    writeRecent(next);
    setRecent(next);
    onClose();
    item.run();
  };

  const onKeyDown = (event: React.KeyboardEvent) => {
    if (event.key === "Escape") {
      event.preventDefault();
      onClose();
    } else if (event.key === "ArrowDown") {
      event.preventDefault();
      setActive((current) => (results.length ? (current + 1) % results.length : 0));
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      setActive((current) => (results.length ? (current - 1 + results.length) % results.length : 0));
    } else if (event.key === "Enter") {
      event.preventDefault();
      const item = results[active];
      if (item) choose(item);
    }
  };

  let lastGroup = "";

  return (
    <div className="palette-layer" data-testid="command-palette-layer">
      <button
        type="button"
        className="palette-backdrop"
        aria-label="Close command palette"
        onClick={onClose}
        data-testid="command-palette-backdrop"
      />
      <div
        className="palette"
        role="dialog"
        aria-modal="true"
        aria-label="Command palette"
        data-testid="command-palette"
        onKeyDown={onKeyDown}
      >
        <div className="palette-input-row">
          <Icon name="search" size={16} />
          <input
            ref={inputRef}
            type="text"
            value={query}
            onChange={(event) => {
              setQuery(event.target.value);
              setActive(0);
            }}
            placeholder="Jump to a conversation, project, file, artifact or action\u2026"
            aria-label="Search commands"
            data-testid="command-palette-input"
            autoComplete="off"
            spellCheck={false}
          />
          <kbd className="palette-kbd">esc</kbd>
        </div>
        <div className="palette-results" ref={listRef} role="listbox" data-testid="command-palette-results">
          {results.length === 0 ? (
            <p className="palette-empty" data-testid="command-palette-empty">
              Nothing matches \u201c{query.trim()}\u201d.
            </p>
          ) : (
            results.map((item, index) => {
              const showGroup = item.group !== lastGroup;
              lastGroup = item.group;
              return (
                <div key={item.id}>
                  {showGroup ? <p className="palette-group">{item.group}</p> : null}
                  <button
                    type="button"
                    role="option"
                    aria-selected={index === active}
                    data-index={index}
                    className={`palette-item${index === active ? " is-active" : ""}`}
                    onMouseEnter={() => setActive(index)}
                    onClick={() => choose(item)}
                    data-testid={`command-palette-item-${item.id}`}
                  >
                    <span className="palette-item-icon" aria-hidden>
                      <Icon name={item.icon} size={15} />
                    </span>
                    <span className="palette-item-body">
                      <span className="palette-item-label">{item.label}</span>
                      {item.detail ? <span className="palette-item-detail">{item.detail}</span> : null}
                    </span>
                    {index === active ? <Icon name="arrow" size={13} /> : null}
                  </button>
                </div>
              );
            })
          )}
        </div>
        <div className="palette-foot">
          <span><kbd>\u2191</kbd><kbd>\u2193</kbd> navigate</span>
          <span><kbd>\u21b5</kbd> open</span>
          <span><kbd>esc</kbd> close</span>
        </div>
      </div>
    </div>
  );
}
