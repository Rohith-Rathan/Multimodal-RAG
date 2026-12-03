import { useState, type ReactNode } from "react";
import Notice from "./Notice";

export default function AppShell({ sidebar, children }: { sidebar: ReactNode; children: ReactNode }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="shell">
      <header className="header">
        <button
          type="button"
          className="menu-button"
          aria-label="Toggle library"
          aria-expanded={open}
          aria-controls="library-drawer"
          onClick={() => setOpen((o) => !o)}
        >
          ☰
        </button>
        <h1>Multimodal RAG</h1>
      </header>
      <Notice />
      <div className="body">
        <aside id="library-drawer" className={`sidebar${open ? " open" : ""}`} aria-label="Library">
          {sidebar}
        </aside>
        <main className="main">{children}</main>
      </div>
    </div>
  );
}
