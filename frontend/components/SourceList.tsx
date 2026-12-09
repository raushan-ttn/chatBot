import type { Source } from "../lib/api";

export function SourceList({ sources }: { sources: Source[] }) {
  return (
    <aside className="rail">
      <h2>Documents you can use</h2>
      {sources.length === 0 ? (
        <p className="empty">No documents are available for this team yet.</p>
      ) : (
        <ul className="source-list">
          {sources.map((source) => (
            <li key={source.doc_id}>
              <strong>{source.title}</strong>
              <span>
                v{source.version} · {source.updated_at}
              </span>
            </li>
          ))}
        </ul>
      )}
    </aside>
  );
}
