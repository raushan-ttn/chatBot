import type { Citation } from "../lib/api";

export function CitationList({ citations }: { citations: Citation[] }) {
  if (citations.length === 0) {
    return null;
  }
  return (
    <div className="citations">
      {citations.map((citation) => (
        <div className="citation" key={`${citation.doc_id}-${citation.section_id}`}>
          <b>{citation.title}</b>
          <span>
            {citation.section_title} · v{citation.version} · {citation.updated_at}
          </span>
        </div>
      ))}
    </div>
  );
}
