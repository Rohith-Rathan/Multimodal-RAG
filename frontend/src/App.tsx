import ChatPanel from "./components/chat/ChatPanel";
import AppShell from "./components/layout/AppShell";
import Sidebar from "./components/layout/Sidebar";
import { LibraryProvider } from "./state/LibraryContext";
import { useChat } from "./state/useChat";

export default function App() {
  const chat = useChat();
  return (
    <LibraryProvider>
      <AppShell sidebar={<Sidebar />} onNewChat={chat.reset} canStartNew={chat.messages.length > 0}>
        <ChatPanel chat={chat} />
      </AppShell>
    </LibraryProvider>
  );
}
