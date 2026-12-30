import { useEffect, useRef, useState, type FormEvent } from "react";
import type { DocumentItem, RetrievalMode } from "../api/types";
import type { useChat } from "../hooks/useChat";

type Chat = ReturnType<typeof useChat>;
import { AnswerCard } from "./AnswerCard";

interface Props {
  chat: Chat;
  documents: DocumentItem[];
}

export function ChatPanel({ chat, documents }: Props) {
  const [question, setQuestion] = useState("");
  const bottom = useRef<HTMLDivElement>(null);
  const availableIds = documents.map((doc) => doc.id);
  const selected = documents.filter((doc) => chat.selectedIds.includes(doc.id));
  const missingFilter = chat.selectedIds.length > 0 && selected.length === 0;

  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [chat.turns]);

  function submit(event?: FormEvent): void {
    event?.preventDefault();
    if (chat.pending || question.trim().length < 2 || missingFilter) return;
    const scope = selected.length
      ? selected.length === 1 ? selected[0].filename : selected.length + " selected documents"
      : "All accessible documents";
    void chat.ask(question, selected.length ? selected.map((doc) => doc.id) : availableIds, scope);
    setQuestion("");
  }

  function toggleDocument(id: string): void {
    chat.setSelectedIds((current) =>
      current.includes(id) ? current.filter((item) => item !== id) : [...current, id],
    );
  }

  return (
    <section className="panel chat-panel" aria-label="Ask your documents">
      <div className="panel-header">
        <div>
          <h2>Ask your documents</h2>
          <p className="muted">Each question is answered independently from your documents.</p>
        </div>
        {chat.turns.length > 0 && <button className="secondary" disabled={chat.pending} onClick={chat.clear}>Clear chat</button>}
      </div>

      <div className="search-options">
        <label>
          Retrieval mode
          <select value={chat.mode} onChange={(e) => chat.setMode(e.target.value as RetrievalMode)}>
            <option value="hybrid">Hybrid</option>
            <option value="dense">Semantic (dense)</option>
            <option value="keyword">Keyword</option>
          </select>
        </label>
        <label className="top-k">
          Top-K passages
          <input type="number" min={1} max={20} value={chat.topK}
            onChange={(e) => {
              const value = Number(e.target.value);
              chat.setTopK(Math.min(20, Math.max(1, Math.trunc(value) || 1)));
            }} />
        </label>
        <details className="doc-filter">
          <summary>{selected.length ? selected.length + " document(s) selected" : "All documents"}</summary>
          <div className="filter-menu">
            <button type="button" className="link" onClick={() => chat.setSelectedIds([])}>Search all documents</button>
            {documents.length === 0 && <p className="muted">No documents available.</p>}
            {documents.map((doc) => (
              <label key={doc.id} className="check-label">
                <input type="checkbox" checked={chat.selectedIds.includes(doc.id)} onChange={() => toggleDocument(doc.id)} />
                <span>{doc.filename}</span>
              </label>
            ))}
          </div>
        </details>
      </div>

      <div className="chat-history" aria-live="polite">
        {chat.turns.length === 0 && (
          <div className="chat-empty">
            <div className="empty-icon" aria-hidden="true">?</div>
            <h3>What would you like to know?</h3>
            <p className="muted">Ask a question about your uploaded documents.<br />Answers include citations so you can verify the source.</p>
          </div>
        )}
        {chat.turns.map((turn) => <AnswerCard key={turn.id} turn={turn} />)}
        <div ref={bottom} />
      </div>

      <form className="chat-compose" onSubmit={submit}>
        {missingFilter && (
          <div className="notice info">
            The selected documents are no longer available.{" "}
            <button type="button" className="link" onClick={() => chat.setSelectedIds([])}>Reset filter</button>
          </div>
        )}
        <div className="compose-row">
          <textarea aria-label="Question" value={question} onChange={(e) => setQuestion(e.target.value)}
            placeholder="Ask a question about your documents…" rows={2} maxLength={2000}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
                e.preventDefault();
                submit();
              }
            }} />
          <button className="primary" disabled={chat.pending || question.trim().length < 2 || missingFilter}>
            {chat.pending ? "Asking…" : "Ask"}
          </button>
        </div>
        <small className="subtle">Enter to send · Shift + Enter for a new line</small>
      </form>
    </section>
  );
}
