// Shows one DocumentOut: {id, filename, source_type, word_count, rel_path}
export default function DocumentCard({ doc, onView, onDelete }) {
  return (
    <div className="doc-card">
      <dl>
        <dt>ID</dt>
        <dd>{doc.id}</dd>
        <dt>Filename</dt>
        <dd>{doc.filename}</dd>
        <dt>Type</dt>
        <dd>{doc.source_type}</dd>
        <dt>Words</dt>
        <dd>{doc.word_count.toLocaleString()}</dd>
        <dt>Path</dt>
        <dd><code>{doc.rel_path}</code></dd>
      </dl>
      <div className="doc-card-actions">
        {onView && <button onClick={() => onView(doc)}>View file</button>}
        {onDelete && (
          <button className="danger" onClick={() => onDelete(doc.filename)}>
            Delete
          </button>
        )}
      </div>
    </div>
  )
}
