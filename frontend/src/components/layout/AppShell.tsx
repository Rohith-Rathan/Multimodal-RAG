import { useEffect, useState, type ReactNode } from "react";
import Notice from "./Notice";
import ThemeToggle from "./ThemeToggle";

const SidebarIcon = () => (
  <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <rect x="3" y="4" width="18" height="16" rx="3" />
    <path d="M9 4v16" />
  </svg>
);
const NewChatIcon = () => (
  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M12 20h9" />
    <path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z" />
  </svg>
);

export default function AppShell({
  sidebar,
  children,
  onNewChat,
  canStartNew = false,
}: {
  sidebar: ReactNode;
  children: ReactNode;
  onNewChat?: () => void;
  canStartNew?: boolean;
}) {
  // Open by default on desktop; a closed drawer on phones. One button serves both.
  const [open, setOpen] = useState(
    () => !(typeof window !== "undefined" && window.matchMedia?.("(max-width: 767px)").matches),
  );
  // Crossing the phone breakpoint (rotating, resizing) resets the sidebar: closed on phones, open on desktop.
  useEffect(() => {
    const query = window.matchMedia?.("(max-width: 767px)");
    if (!query?.addEventListener) return;
    const onChange = (e: MediaQueryListEvent) => setOpen(!e.matches);
    query.addEventListener("change", onChange);
    return () => query.removeEventListener("change", onChange);
  }, []);
  return (
    <div className="shell">
      <header className="header">
        <button
          type="button"
          className="collapse-button icon-button"
          aria-label={open ? "Collapse sidebar" : "Expand sidebar"}
          aria-expanded={open}
          aria-controls="library-drawer"
          title={open ? "Collapse sidebar" : "Expand sidebar"}
          onClick={() => setOpen((o) => !o)}
        >
          <SidebarIcon />
        </button>
        <h1>Multimodal RAG</h1>
        <div className="header-actions">
          {onNewChat && (
            <button type="button" className="new-chat" onClick={onNewChat} disabled={!canStartNew}>
              <NewChatIcon />
              <span>New chat</span>
            </button>
          )}
          <ThemeToggle />
        </div>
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
