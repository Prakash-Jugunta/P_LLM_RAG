import { useCallback, useEffect, useRef, useState } from "react";
import { api, errorMessage } from "../api/client";
import type { DocumentItem, IngestionJob, Visibility } from "../api/types";

export interface Notice {
  kind: "success" | "error" | "info";
  text: string;
}

const ALLOWED = [".pdf", ".docx", ".txt", ".md"];

export function isProcessing(doc: DocumentItem, jobs: Record<string, IngestionJob>): boolean {
  if (doc.status === "pending" || doc.status === "processing") return true;
  const job = jobs[doc.id];
  return job?.status === "queued" || job?.status === "running";
}

export function useDocuments() {
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [jobs, setJobs] = useState<Record<string, IngestionJob>>({});
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [notices, setNotices] = useState<Notice[]>([]);
  const [loadError, setLoadError] = useState("");
  const latestRequest = useRef(0);

  const refresh = useCallback(async () => {
    const requestNumber = ++latestRequest.current;
    try {
      const list = await api.listDocuments();
      if (requestNumber !== latestRequest.current) return;

      // Fetch the latest job only for documents that need status details.
      const detailed = list.filter((doc) =>
        doc.status !== "indexed" ||
        activeReindex.current.has(doc.id)
      );
      const results = await Promise.all(detailed.map(async (doc) => {
        try {
          return [doc.id, await api.status(doc.id)] as const;
        } catch {
          return null;
        }
      }));
      if (requestNumber !== latestRequest.current) return;

      const nextJobs: Record<string, IngestionJob> = {};
      for (const result of results) {
        if (result) {
          nextJobs[result[0]] = result[1];
          if (result[1].status === "completed" || result[1].status === "failed") {
            activeReindex.current.delete(result[0]);
          }
        }
      }

      // A job may finish between the list call and the status call.
      // If that happens, get the list again so the document status is current.
      const finishedBetweenCalls = list.some((doc) =>
        (doc.status === "pending" || doc.status === "processing") &&
        (nextJobs[doc.id]?.status === "completed" || nextJobs[doc.id]?.status === "failed")
      );
      const finalList = finishedBetweenCalls ? await api.listDocuments() : list;
      if (requestNumber !== latestRequest.current) return;

      setDocuments(finalList);
      setJobs(nextJobs);
      setLoadError("");
    } catch (err) {
      if (requestNumber === latestRequest.current) setLoadError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  const activeReindex = useRef(new Set<string>());

  useEffect(() => { void refresh(); }, [refresh]);

  const polling = documents.some((doc) => isProcessing(doc, jobs)) ||
    Object.values(jobs).some((job) => job.status === "queued" || job.status === "running");

  useEffect(() => {
    if (!polling) return;
    let cancelled = false;
    let timer: number;
    const tick = async () => {
      await refresh();
      if (!cancelled) timer = window.setTimeout(tick, 2000);
    };
    timer = window.setTimeout(tick, 2000);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [polling, refresh, documents]);

  async function upload(files: File[], visibility: Visibility): Promise<void> {
    setUploading(true);
    const messages: Notice[] = [];
    try {
      for (const file of files) {
        const extension = file.name.slice(file.name.lastIndexOf(".")).toLowerCase();
        if (!ALLOWED.includes(extension)) {
          messages.push({ kind: "error", text: file.name + ": choose a PDF, DOCX, TXT, or MD file." });
          continue;
        }
        if (file.size === 0) {
          messages.push({ kind: "error", text: file.name + ": the file is empty." });
          continue;
        }
        try {
          const doc = await api.upload(file, visibility);
          if (doc.deduplicated) {
            messages.push({
              kind: "info",
              text: file.name + ": already uploaded as " + doc.filename + ". The existing document was kept unchanged.",
            });
          } else if (doc.status === "failed") {
            messages.push({ kind: "error", text: file.name + ": uploaded, but indexing failed. See the document list for details." });
          } else if (doc.status === "indexed") {
            messages.push({ kind: "success", text: file.name + ": uploaded and indexed." });
          } else {
            messages.push({ kind: "success", text: file.name + ": uploaded. Indexing has started." });
          }
        } catch (err) {
          messages.push({ kind: "error", text: file.name + ": " + errorMessage(err) });
        }
      }
      setNotices(messages);
      await refresh();
    } finally {
      setUploading(false);
    }
  }

  async function reindex(doc: DocumentItem): Promise<void> {
    setBusyId(doc.id);
    try {
      const job = await api.reindex(doc.id);
      if (job.status === "queued" || job.status === "running") {
        activeReindex.current.add(doc.id);
        setJobs((current) => ({ ...current, [doc.id]: job }));
      }
      setNotices([job.status === "failed"
        ? { kind: "error", text: doc.filename + ": re-indexing failed. " + (job.error_message ?? "") }
        : { kind: "info", text: doc.filename + (job.status === "completed" ? ": re-indexing completed." : ": re-indexing started.") },
      ]);
      await refresh();
    } catch (err) {
      setNotices([{ kind: "error", text: errorMessage(err) }]);
    } finally {
      setBusyId(null);
    }
  }

  async function remove(doc: DocumentItem): Promise<void> {
    if (!window.confirm('Delete "' + doc.filename + '"? The file and its search index will be permanently removed.')) return;
    setBusyId(doc.id);
    try {
      await api.delete(doc.id);
      activeReindex.current.delete(doc.id);
      setNotices([{ kind: "success", text: doc.filename + ": deleted." }]);
      await refresh();
    } catch (err) {
      setNotices([{ kind: "error", text: errorMessage(err) }]);
    } finally {
      setBusyId(null);
    }
  }

  return {
    documents, jobs, loading, uploading, busyId, notices, loadError,
    refresh, upload, reindex, remove,
    clearNotices: () => setNotices([]),
  };
}
