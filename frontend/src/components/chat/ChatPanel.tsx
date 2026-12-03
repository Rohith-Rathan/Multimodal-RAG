import { useChat } from "../../state/useChat";
import Composer from "./Composer";
import MessageList from "./MessageList";

export default function ChatPanel() {
  const { messages, pending, send, retry } = useChat();
  return (
    <section className="chat" aria-label="Chat">
      <MessageList messages={messages} onRetry={retry} />
      <Composer pending={pending} onSend={send} />
    </section>
  );
}
