import { useChat } from "../../state/useChat";
import Composer from "./Composer";
import MessageList from "./MessageList";

export default function ChatPanel({ chat }: { chat?: ReturnType<typeof useChat> }) {
  const own = useChat();
  const { messages, pending, send, retry } = chat ?? own;
  return (
    <section className="chat" aria-label="Chat">
      <MessageList messages={messages} onRetry={retry} onSuggest={(t) => send(t)} />
      <Composer pending={pending} onSend={send} />
    </section>
  );
}
