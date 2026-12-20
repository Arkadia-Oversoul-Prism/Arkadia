/**
 * ProjectRepositoriesPanel — declare which external repositories a project is
 * about, and see whether the caller can actually reach them.
 *
 * The distinction this panel exists to make visible:
 *
 *  - **Linking is a declaration.** `project_repositories` records that a
 *    project is about `owner/name`. It grants nothing, and it survives the
 *    connection that once authorized it.
 *  - **Authorization is a reading.** It is taken with the caller's own GitHub
 *    connection, at link time and again on demand, and it stops applying the
 *    moment that connection is removed. `can_write_observed` reports what
 *    GitHub said about the token, not a permission this app grants.
 *
 * No repository is attached implicitly. In particular the console never
 * assumes the Arkadia repository: a project with nothing linked says so.
 */
import { useCallback, useEffect, useState } from "react";
import { Panel, PanelHead, StatusPill } from "../ui";
import { ApiError, apiRequest } from "../../lib/apiClient";
import {
  solspireProjectRepositories,
  solspireProjectRepositoryResolution,
  solspireProjectRepositoryVerify,
} from "../../lib/endpoints";

interface Authorization {
  state: string;
  authorized: boolean;
  verified_at?: number | null;
  permissions?: Record<string, boolean> | null;
  default_branch?: string | null;
  connection_present: boolean;
}

interface RepositoryRow {
  id: string;
  owner: string;
  repo: string;
  branch: string;
  label?: string | null;
  authorization?: Authorization;
}

interface Observation {
  state: string;
  branch: string;
  head_short?: string | null;
  protected?: boolean | null;
  reason?: string | null;
}

interface ResolvedRow extends RepositoryRow {
  observation: Observation;
}

const STATE_COPY: Record<string, { tone: "live" | "warn" | "off"; label: string }> = {
  verified: { tone: "live", label: "authorized" },
  unverified: { tone: "warn", label: "unverified" },
  no_connection: { tone: "off", label: "no connection" },
  not_found: { tone: "warn", label: "not found" },
  forbidden: { tone: "warn", label: "forbidden" },
  credential_rejected: { tone: "warn", label: "credential rejected" },
  unreachable: { tone: "warn", label: "unreachable" },
  invalid_slug: { tone: "warn", label: "invalid slug" },
};

function stateCopy(state: string) {
  return STATE_COPY[state] ?? { tone: "off" as const, label: state };
}

export function ProjectRepositoriesPanel({ projectId }: { projectId: string }) {
  const [rows, setRows] = useState<RepositoryRow[]>([]);
  const [hasConnection, setHasConnection] = useState(false);
  const [resolved, setResolved] = useState<ResolvedRow[] | null>(null);
  const [owner, setOwner] = useState("");
  const [repo, setRepo] = useState("");
  const [branch, setBranch] = useState("main");
  const [busy, setBusy] = useState<"link" | "resolve" | string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const data = await apiRequest<{ repositories: RepositoryRow[]; github_connection: boolean }>(
        solspireProjectRepositories(projectId),
      );
      setRows(data.repositories ?? []);
      setHasConnection(Boolean(data.github_connection));
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Could not read this project's repositories");
    }
  }, [projectId]);

  useEffect(() => {
    setResolved(null);
    setNotice(null);
    void load();
  }, [load]);

  const link = async () => {
    setBusy("link");
    setError(null);
    setNotice(null);
    try {
      const row = await apiRequest<RepositoryRow>(solspireProjectRepositories(projectId), {
        method: "POST",
        body: JSON.stringify({ owner: owner.trim(), repo: repo.trim(), branch: branch.trim() || "main" }),
      });
      const state = row.authorization?.state ?? "unverified";
      setNotice(
        state === "verified"
          ? `Linked ${row.owner}/${row.repo} — access confirmed.`
          : `Linked ${row.owner}/${row.repo} as a declaration. Access is ${stateCopy(state).label}.`,
      );
      setOwner("");
      setRepo("");
      await load();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Could not link that repository");
    } finally {
      setBusy(null);
    }
  };

  const verify = async (id: string) => {
    setBusy(id);
    setError(null);
    setNotice(null);
    try {
      await apiRequest(solspireProjectRepositoryVerify(projectId, id), { method: "POST" });
      await load();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Could not re-check that repository");
    } finally {
      setBusy(null);
    }
  };

  const unlink = async (row: RepositoryRow) => {
    setBusy(row.id);
    setError(null);
    setNotice(null);
    try {
      await apiRequest(solspireProjectRepositories(projectId) + `/${encodeURIComponent(row.id)}`, {
        method: "DELETE",
      });
      setNotice(`Unlinked ${row.owner}/${row.repo}. The external repository is untouched.`);
      await load();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Could not unlink that repository");
    } finally {
      setBusy(null);
    }
  };

  const resolve = async () => {
    setBusy("resolve");
    setError(null);
    setNotice(null);
    try {
      const data = await apiRequest<{ repositories: ResolvedRow[]; resolved: boolean }>(
        solspireProjectRepositoryResolution(projectId),
      );
      setResolved(data.repositories ?? []);
      if (!data.resolved) {
        setNotice("No repository is both authorized and readable right now.");
      }
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Could not resolve this project's repositories");
    } finally {
      setBusy(null);
    }
  };

  return (
    <Panel data-testid="project-repositories">
      <PanelHead
        label="Repositories"
        hint="Declared by this project · access read with your own GitHub connection"
        action={
          <StatusPill
            state={hasConnection ? "live" : "off"}
            label={hasConnection ? "github connected" : "no github connection"}
          />
        }
      />

      {!hasConnection && (
        <p className="mt-3 text-sm text-white/50">
          No GitHub connection. A repository can still be declared, but its access cannot be
          confirmed until you connect one in Settings.
        </p>
      )}

      {rows.length === 0 ? (
        <p className="mt-3 text-sm text-white/50" data-testid="project-repositories-empty">
          This project has not selected a repository. Nothing is attached implicitly.
        </p>
      ) : (
        <ul className="mt-3 flex flex-col gap-2" data-testid="project-repositories-list">
          {rows.map((row) => {
            const auth = row.authorization;
            const copy = stateCopy(auth?.state ?? "unverified");
            const observation = resolved?.find((r) => r.id === row.id)?.observation;
            return (
              <li
                key={row.id}
                className="rounded border border-line/60 px-3 py-2"
                data-testid={`project-repository-${row.owner}-${row.repo}`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-mono text-[12px] text-white/85">
                    {row.owner}/{row.repo}
                    <span className="text-white/40"> @ {row.branch}</span>
                  </span>
                  <StatusPill state={copy.tone} label={copy.label} />
                </div>

                {auth?.permissions && (
                  <p className="mt-1 font-mono text-[10px] uppercase tracking-[0.14em] text-white/40">
                    token reports: {Object.entries(auth.permissions).filter(([, v]) => v).map(([k]) => k).join(", ") || "none"}
                    {auth.default_branch ? ` · default ${auth.default_branch}` : ""}
                  </p>
                )}

                {observation && (
                  <p className="mt-1 font-mono text-[10px] text-white/45" data-testid="project-repository-observation">
                    {observation.state === "observed"
                      ? `head ${observation.head_short}${observation.protected ? " · protected" : ""}`
                      : `not read: ${observation.reason ?? observation.state}`}
                  </p>
                )}

                <div className="mt-2 flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={() => void verify(row.id)}
                    disabled={busy === row.id}
                    data-testid={`project-repository-verify-${row.owner}-${row.repo}`}
                    className="rounded border border-azure/40 bg-azure/10 px-2.5 py-1 font-mono text-[10px] uppercase tracking-widest text-azure disabled:opacity-40"
                  >
                    {busy === row.id ? "checking…" : "Check access"}
                  </button>
                  <button
                    type="button"
                    onClick={() => void unlink(row)}
                    disabled={busy === row.id}
                    data-testid={`project-repository-unlink-${row.owner}-${row.repo}`}
                    className="rounded border border-line px-2.5 py-1 font-mono text-[10px] uppercase tracking-widest text-white/60 hover:border-red-400/40 hover:text-red-300 disabled:opacity-40"
                  >
                    Unlink
                  </button>
                </div>
              </li>
            );
          })}
        </ul>
      )}

      <div className="mt-4 flex flex-wrap items-end gap-2">
        <label className="flex flex-col gap-1">
          <span className="font-mono text-[9.5px] uppercase tracking-[0.16em] text-white/40">owner</span>
          <input
            value={owner}
            onChange={(e) => setOwner(e.target.value)}
            data-testid="project-repository-owner"
            placeholder="Personal-Writer"
            className="w-36 rounded border border-line bg-black/30 px-2 py-1 font-mono text-[12px] text-white/85"
          />
        </label>
        <label className="flex flex-col gap-1">
          <span className="font-mono text-[9.5px] uppercase tracking-[0.16em] text-white/40">repository</span>
          <input
            value={repo}
            onChange={(e) => setRepo(e.target.value)}
            data-testid="project-repository-name"
            placeholder="novel"
            className="w-36 rounded border border-line bg-black/30 px-2 py-1 font-mono text-[12px] text-white/85"
          />
        </label>
        <label className="flex flex-col gap-1">
          <span className="font-mono text-[9.5px] uppercase tracking-[0.16em] text-white/40">branch</span>
          <input
            value={branch}
            onChange={(e) => setBranch(e.target.value)}
            data-testid="project-repository-branch"
            className="w-28 rounded border border-line bg-black/30 px-2 py-1 font-mono text-[12px] text-white/85"
          />
        </label>
        <button
          type="button"
          onClick={() => void link()}
          disabled={busy === "link" || !owner.trim() || !repo.trim()}
          data-testid="project-repository-link"
          className="rounded border border-emerald/40 bg-emerald/10 px-3 py-1.5 font-mono text-[10px] uppercase tracking-widest text-emerald disabled:opacity-40"
        >
          {busy === "link" ? "linking…" : "Select repository"}
        </button>
        <button
          type="button"
          onClick={() => void resolve()}
          disabled={busy === "resolve" || rows.length === 0}
          data-testid="project-repository-resolve"
          className="rounded border border-line px-3 py-1.5 font-mono text-[10px] uppercase tracking-widest text-white/60 hover:border-gold/40 hover:text-white disabled:opacity-40"
        >
          {busy === "resolve" ? "resolving…" : "Resolve access"}
        </button>
      </div>

      {notice && (
        <p className="mt-3 text-sm text-emerald/80" data-testid="project-repositories-notice">
          {notice}
        </p>
      )}
      {error && (
        <p className="mt-3 text-sm text-red-300/90" data-testid="project-repositories-error">
          {error}
        </p>
      )}
    </Panel>
  );
}
