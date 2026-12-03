import ChatPanel from "./components/chat/ChatPanel";
import AppShell from "./components/layout/AppShell";
import Sidebar from "./components/layout/Sidebar";
import { LibraryProvider } from "./state/LibraryContext";

export default function App() {
  return (
    <LibraryProvider>
      <AppShell sidebar={<Sidebar />}>
        <ChatPanel />
      </AppShell>
    </LibraryProvider>
  );
}
