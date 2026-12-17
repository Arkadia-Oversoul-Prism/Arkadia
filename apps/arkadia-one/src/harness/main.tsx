/**
 * Verification harness entry point.
 *
 * It mounts the REAL `ArkadiaOneApp` — the same providers, shell, console,
 * inspector and lenses — against deterministic local fixtures instead of the
 * backend. It exists so the responsive and interaction evidence can be captured
 * without an authenticated session and without touching any real project.
 *
 * Every image produced from this entry point is harness evidence, never an
 * authenticated acceptance run.
 */
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "../index.css";
import "../workspace.css";
import "../polish.css";

const NOW = Math.floor(Date.now() / 1000);
const PROJECT_ID = "7f3c2a1e-0000-4000-8000-00000000c0de";
const PROJECT_NAME = "Aurora Continuity";
