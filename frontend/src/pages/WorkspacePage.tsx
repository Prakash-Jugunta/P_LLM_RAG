import { useDocuments, isProcessing } from "../hooks/useDocuments";
import { useChat } from "../hooks/useChat";
import type { User } from "../api/types";
import { UploadBox } from "../components/UploadBox";
import { DocumentList } from "../components/DocumentList";
import { ChatPanel } from "../components/ChatPanel";

export function WorkspacePage({ user, onLogout }: { user: User; onLogout: () => void }) {
  const docs = useDocuments();
  const chat = useChat();
  const processingCount = docs.documents.filter((doc) => isProcessing(doc, docs.jobs)).length;

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand"><span className="brand-mark">D</span><span>Document Intelligence</span></div>
        <div className="account">
          <span className="account-email" title={user.email}>{user.email}</span>
          <button className="secondary" onClick={onLogout}>Log out</button>
        </div>
      </header>
      <main className="workspace">
        <aside className="panel sidebar">
          <div className="panel-header"><h2>Documents</h2><span className="count">{docs.documents.length}</span></div>
          <div className="sidebar-upload">
            <UploadBox uploading={docs.uploading} onUpload={docs.upload} />
            {docs.notices.length > 0 && (
              <div className="notices" aria-live="polite">
                {docs.notices.map((notice, index) => (
                  <div key={index} className={"notice " + notice.kind}>{notice.text}</div>
                ))}
                <button className="link dismiss" onClick={docs.clearNotices}>Dismiss</button>
              </div>
            )}
            {docs.loadError && (
              <div className="notice error" role="alert">
                {docs.loadError} <button className="link" onClick={() => void docs.refresh()}>Retry</button>
              </div>
            )}
          </div>
          <div className="list-header">
            <span>{processingCount ? processingCount + " document(s) processing…" : "Your library"}</span>
            <button className="link" onClick={() => void docs.refresh()}>Refresh</button>
          </div>
          <div className="sidebar-list">
            <DocumentList documents={docs.documents} jobs={docs.jobs} loading={docs.loading}
              busyId={docs.busyId} onReindex={docs.reindex} onDelete={docs.remove} />
          </div>
        </aside>
        <ChatPanel chat={chat} documents={docs.documents} />
      </main>
    </div>
  );
}
