/**
 * ProjectLifecyclePanel — rename, re-describe, archive, restore, delete.
 *
 * The canonical handlers have existed all along (`PUT /solspire/projects/{id}`,
 * `/archive`, `/restore`, `DELETE`), each owner-gated by `require_project_owner`.
 * The console exposed none of them, so a project could be created and opened but
 * never renamed, archived, or removed from the workspace.
 *
 * Two decisions worth stating:
 *
 *  - Delete is a **soft** delete. The handler sets `status = 'deleted'` and
 *    `deleted_at`, and answers `recoverable: true`. The confirmation asks the
 *    user to type the project name because the action is consequential, not
 *    because it is irreversible — and the copy says so rather than implying
 *    permanence it does not have.
 *  - Archive and delete are different states. Archive is the reversible "not in
 *    my working set"; delete is the terminal one. Collapsing them would lose the
 *    distinction the backend already models.
 */
import { useState } from "react";
import { Panel } from "../ui";
import { ApiError, apiRequest } from "../../lib/apiClient";
import {
  solspireProject,
  solspireProjectArchive,
  solspireProjectRestore,
} from "../../lib/endpoints";

export interface LifecycleProject {
  id: string;
  name?: string;
  description?: string;
  status?: string;
}

type Busy = "save" | "archive" | "restore" | "delete" | null;

export function ProjectLifecyclePanel({
  project,
  onChanged,
}: {
  project: LifecycleProject;
  /** Called after any successful mutation so the caller can re-read. */
  onChanged: () => void;
}) {
  const [name, setName] = useState(project.name ?? "");
  const [description, setDescription] = useState(project.description ?? "");
  const [confirmName, setConfirmName] = useState("");
  const [busy, setBusy] = useState<Busy>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const status = (project.status ?? "active").toLowerCase();
  const archived = status === "archived";
  const deleted = status === "deleted";

  const run = async (kind: Exclude<Busy, null>, action: () => Promise<unknown>, done: string) => {
    setBusy(kind);
    setError(null);
    setNotice(null);
    try {
      await action();
      setNotice(done);
      onChanged();
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "The request failed.");
    } finally {
      setBusy(null);
    }
  };

  const save = () => {
    const trimmed = name.trim();
    if (!trimmed) {
      setError("A project needs a name.");
      return;
    }
    void run(
      "save",
      () =>
        apiRequest(solspireProject(project.id), {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ name: trimmed, description }),
        }),
      "Project details saved.",
    );
  };

  const dirty = name !== (project.name ?? "") || description !== (project.description ?? "");
  const confirmMatches =
    confirmName.trim() !== "" && confirmName.trim() === (project.name ?? "").trim();

  return (
    <Panel data-testid="project-lifecycle">
      <p className="mb-3 font-mono text-[11px] uppercase tracking-widest text-white/40">
        Project settings
      </p>

      <div className="flex flex-col gap-3">
        <label className="flex flex-col gap-1">
          <span className="font-mono text-[10px] uppercase tracking-widest text-white/35">Name</span>
          <input
            value={name}
            onChange={(event) => setName(event.target.value)}
            data-testid="project-name-input"
            className="rounded border border-line bg-ink/60 px-3 py-2 text-sm text-white/85 outline-none focus:border-emerald/50"
          />
        </label>

        <label className="flex flex-col gap-1">
          <span className="font-mono text-[10px] uppercase tracking-widest text-white/35">
            Description and instructions
          </span>
          <textarea
            value={description}
            onChange={(event) => setDescription(event.target.value)}
            rows={4}
            data-testid="project-description-input"
            className="rounded border border-line bg-ink/60 px-3 py-2 text-sm text-white/85 outline-none focus:border-emerald/50"
          />
        </label>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={save}
            disabled={busy !== null || !dirty}
            data-testid="project-save"
            className="rounded border border-emerald/40 bg-emerald/10 px-3 py-1.5 font-mono text-[11px] uppercase tracking-widest text-emerald disabled:opacity-40"
          >
            {busy === "save" ? "Saving…" : "Save changes"}
          </button>
          <span className="font-mono text-[10px] uppercase tracking-widest text-white/35">
            status · {status}
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-2 border-t border-line pt-3">
          {archived ? (
            <button
              type="button"
              onClick={() =>
                void run(
                  "restore",
                  () => apiRequest(solspireProjectRestore(project.id), { method: "POST" }),
                  "Project restored.",
                )
              }
              disabled={busy !== null}
              data-testid="project-restore"
              className="rounded border border-azure/40 px-3 py-1.5 font-mono text-[11px] uppercase tracking-widest text-azure disabled:opacity-40"
            >
              {busy === "restore" ? "Restoring…" : "Restore"}
            </button>
          ) : (
            <button
              type="button"
              onClick={() =>
                void run(
                  "archive",
                  () => apiRequest(solspireProjectArchive(project.id), { method: "POST" }),
                  "Project archived.",
                )
              }
              disabled={busy !== null || deleted}
              data-testid="project-archive"
              className="rounded border border-white/20 px-3 py-1.5 font-mono text-[11px] uppercase tracking-widest text-white/60 disabled:opacity-40"
            >
              {busy === "archive" ? "Archiving…" : "Archive"}
            </button>
          )}
        </div>

        <div className="rounded border border-gold/25 bg-gold/5 p-3">
          <p className="font-mono text-[10px] uppercase tracking-widest text-gold">Delete project</p>
          <p className="mt-1 text-xs leading-relaxed text-white/50">
            Deleting retires the project and its sub-resources from the workspace. The record is kept
            with a deletion marker, so it is recoverable rather than erased — but it leaves every list
            and picker. Type the project name to confirm.
          </p>
          <div className="mt-2 flex flex-wrap items-center gap-2">
            <input
              value={confirmName}
              onChange={(event) => setConfirmName(event.target.value)}
              placeholder={project.name ?? "project name"}
              data-testid="project-delete-confirm-input"
              aria-label="Type the project name to confirm deletion"
              className="min-w-0 flex-1 rounded border border-line bg-ink/60 px-3 py-1.5 text-sm text-white/85 outline-none focus:border-gold/50"
            />
            <button
              type="button"
              onClick={() =>
                void run(
                  "delete",
                  () => apiRequest(solspireProject(project.id), { method: "DELETE" }),
                  "Project deleted.",
                )
              }
              disabled={busy !== null || !confirmMatches || deleted}
              data-testid="project-delete"
              className="rounded border border-gold/40 px-3 py-1.5 font-mono text-[11px] uppercase tracking-widest text-gold disabled:opacity-40"
            >
              {busy === "delete" ? "Deleting…" : "Delete"}
            </button>
          </div>
          {deleted && (
            <p className="mt-2 text-xs text-white/40" data-testid="project-deleted-note">
              This project is already deleted.
            </p>
          )}
        </div>

        {notice && (
          <p className="text-xs text-emerald" data-testid="project-lifecycle-notice">
            {notice}
          </p>
        )}
        {error && (
          <p role="alert" className="text-xs text-gold" data-testid="project-lifecycle-error">
            {error}
          </p>
        )}
      </div>
    </Panel>
  );
}
