import { useRef, useState } from "react";
import type { Visibility } from "../api/types";

interface Props {
  uploading: boolean;
  onUpload: (files: File[], visibility: Visibility) => Promise<void>;
}

export function UploadBox({ uploading, onUpload }: Props) {
  const input = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [visibility, setVisibility] = useState<Visibility>("private");

  return (
    <div className="stack small-gap">
      <button
        type="button"
        className={"dropzone" + (dragging ? " dragging" : "")}
        disabled={uploading}
        onClick={() => input.current?.click()}
        onDragOver={(e) => { e.preventDefault(); if (!uploading) setDragging(true); }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          const files = Array.from(e.dataTransfer.files);
          if (!uploading && files.length) void onUpload(files, visibility);
        }}
      >
        <span className="upload-icon" aria-hidden="true">↑</span>
        <strong>{uploading ? "Uploading and indexing…" : "Drop files here or click to browse"}</strong>
        <small>PDF, DOCX, TXT, MD</small>
      </button>
      <input ref={input} type="file" accept=".pdf,.docx,.txt,.md" multiple hidden
        onChange={(e) => {
          const files = Array.from(e.target.files ?? []);
          e.target.value = ""; // Allow selecting the same file again.
          if (files.length) void onUpload(files, visibility);
        }} />
      <label className="inline-label">
        Visibility
        <select value={visibility} disabled={uploading} onChange={(e) => setVisibility(e.target.value as Visibility)}>
          <option value="private">Private — only me</option>
          <option value="tenant">Shared — my workspace</option>
        </select>
      </label>
    </div>
  );
}
