import React from "react";
import ReactDOM from "react-dom/client";
import { AuthProvider, ProjectProvider } from "./canonical";
import { ArkadiaOneApp } from "./ArkadiaOneApp";
import "./index.css";
import "./workspace.css";
import "./polish.css";
import "./flagship.css";
import "./empty-state.css";
import "./conversation-header.css";
import "./files-activity.css";
import "./mobile-touch.css";
import "./read-aloud.css";

ReactDOM.createRoot(document.getElementById("root") as HTMLElement).render(
  <React.StrictMode>
    <AuthProvider>
      <ProjectProvider>
        <ArkadiaOneApp />
      </ProjectProvider>
    </AuthProvider>
  </React.StrictMode>,
);
