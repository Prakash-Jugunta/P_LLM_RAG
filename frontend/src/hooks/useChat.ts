import { useRef, useState } from "react";
import { api, errorMessage } from "../api/client";
import type { QueryResponse, RetrievalMode } from "../api/types";

export interface ChatTurn {
  id: number;
  question: string;
  scope: string;
  response?: QueryResponse;
  error?: string;
}

export function useChat() {
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [pending, setPending] = useState(false);
  const [mode, setMode] = useState<RetrievalMode>("hybrid");
  const [topK, setTopK] = useState(5);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const nextId = useRef(1);

  async function ask(question: string, availableIds: string[], scope: string): Promise<void> {
    const text = question.trim();
    if (pending || text.length < 2) return;

    // Drop filters for documents that have since been deleted.
    const filters = selectedIds.filter((id) => availableIds.includes(id));
    const id = nextId.current++;
    setTurns((current) => [...current, { id, question: text, scope }]);
    setPending(true);
    try {
      const response = await api.query({
        question: text,
        retrieval_mode: mode,
        top_k: topK,
        document_ids: filters.length ? filters : null,
      });
      setTurns((current) => current.map((turn) => turn.id === id ? { ...turn, response } : turn));
    } catch (err) {
      setTurns((current) => current.map((turn) => turn.id === id ? { ...turn, error: errorMessage(err) } : turn));
    } finally {
      setPending(false);
    }
  }

  return {
    turns, pending, mode, setMode, topK, setTopK, selectedIds, setSelectedIds, ask,
    clear: () => setTurns([]),
  };
}
