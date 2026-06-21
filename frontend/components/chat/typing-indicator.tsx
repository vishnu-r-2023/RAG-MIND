export function TypingIndicator() {
  return (
    <div className="flex gap-1.5 px-4 py-2 bg-white/5 border border-white/5 rounded-xl w-fit" aria-label="Assistant is typing">
      <div className="typing-dot" />
      <div className="typing-dot" />
      <div className="typing-dot" />
    </div>
  );
}
