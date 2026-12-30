import type { ChatTurn } from "../hooks/useChat";

export function AnswerCard({ turn }: { turn: ChatTurn }) {
  const response = turn.response;

  return (
    <article className="turn">
      <div className="question">
        <p>{turn.question}</p>
        <small>{turn.scope}</small>
      </div>
      <div className="answer">
        {!response && !turn.error && <p className="muted" role="status"><span className="spinner" /> Searching documents and generating an answer…</p>}
        {turn.error && <div className="notice error" role="alert">{turn.error}</div>}
        {response && (
          <>
            {response.abstained ? (
              <div className="abstained">
                <strong>Not enough evidence to answer</strong>
                <p>{response.answer}</p>
                {response.reason && <small>{response.reason}</small>}
              </div>
            ) : (
              <p className="answer-text">{response.answer}</p>
            )}

            {response.citations.length > 0 && (
              <div className="citations">
                <h3>Sources</h3>
                {response.citations.map((citation, index) => {
                  // Citation contains IDs; the matching retrieved passage contains the filename and text.
                  const passage = response.passages.find((p) => p.chunk_id === citation.chunk_id);
                  return (
                    <div className="citation" key={citation.chunk_id}>
                      <div className="citation-title">
                        <span className="citation-number">{index + 1}</span>
                        <strong>{passage?.filename ?? "Document " + citation.document_id}</strong>
                        <span className="muted">Page {citation.page}</span>
                      </div>
                      {passage && <p>{passage.excerpt}</p>}
                    </div>
                  );
                })}
              </div>
            )}

            {response.dropped_citation_ids.length > 0 && (
              <p className="subtle">Invalid source references were removed from this answer.</p>
            )}
            {response.passages.length > 0 && (
              <details className="retrieved">
                <summary>Retrieved passages ({response.passages.length})</summary>
                {response.passages.map((passage) => (
                  <div className="citation" key={passage.chunk_id}>
                    <div className="citation-title">
                      <strong>{passage.filename}</strong>
                      <span className="muted">Page {passage.page_number}</span>
                    </div>
                    <p>{passage.excerpt}</p>
                  </div>
                ))}
              </details>
            )}
            <div className="subtle answer-meta">
              {Math.round(response.latency_ms)} ms · {response.model}
            </div>
          </>
        )}
      </div>
    </article>
  );
}
