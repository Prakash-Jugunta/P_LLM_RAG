import type { DocumentItem, IngestionJob } from "../api/types";
import { isProcessing } from "../hooks/useDocuments";

interface Props {
  documents: DocumentItem[];
  jobs: Record<string, IngestionJob>;
  loading: boolean;
  busyId: string | null;
  onReindex: (doc: DocumentItem) => Promise<void>;
  onDelete: (doc: DocumentItem) => Promise<void>;
}

function formatSize(bytes: number): string {
  if (bytes < 1024) return bytes + " B";
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + " KB";
  return (bytes / (1024 * 1024)).toFixed(1) + " MB";
}

export function DocumentList({ documents, jobs, loading, busyId, onReindex, onDelete }: Props) {
  if (loading) return <p className="empty">Loading documents…</p>;
  if (!documents.length) return <p className="empty">No documents yet. Upload a file to get started.</p>;

  return (
    <ul className="document-list">
      {documents.map((doc) => {
        const processing = isProcessing(doc, jobs);
        const status = processing ? "processing" : doc.status;
        const disabled = busyId !== null;
        return (
          <li key={doc.id} className="document-item">
            <div className="document-heading">
              <strong title={doc.filename}>{doc.filename}</strong>
              <span className={"badge " + status}>{status}</span>
            </div>
            <div className="muted document-meta">
              {formatSize(doc.size_bytes)} · {doc.page_count} pages · {doc.chunk_count} chunks · {doc.visibility === "tenant" ? "Shared" : "Private"}
            </div>
            {doc.status === "failed" && jobs[doc.id]?.error_message && (
              <p className="document-error">{jobs[doc.id].error_message}</p>
            )}
            <div className="document-actions">
              <button className="link" disabled={disabled || processing} onClick={() => void onReindex(doc)}>
                {busyId === doc.id ? "Working…" : "Re-index"}
              </button>
              <button className="link danger" disabled={disabled} onClick={() => void onDelete(doc)}>Delete</button>
            </div>
          </li>
        );
      })}
    </ul>
  );
}
