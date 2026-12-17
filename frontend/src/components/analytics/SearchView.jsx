import { useState } from 'react'
import { api } from '../../api.js'
import { basename, fmt, timeAgo } from './format.js'

// 3. Full-text search over the latest search index.
export default function SearchView({ indexRun, documentCount, onOpen }) {
  const [query, setQuery] = useState('')
  const [state, setState] = useState({ data: null, error: null, loading: false })

  async function handleSubmit(e) {
    e.preventDefault()
    if (!query.trim()) return
    setState({ data: null, error: null, loading: true })
    try {
      setState({ data: await api.searchDocuments(query.trim(), 20), error: null, loading: false })
    } catch (err) {
      setState({ data: null, error: err.message, loading: false })
    }
  }

  const { data } = state
  return (
    <section className="panel">
      <h2>Search documents</h2>
      <form className="row" onSubmit={handleSubmit}>
        <input placeholder="e.g. engine failure on takeoff" value={query} onChange={(e) => setQuery(e.target.value)} />
        <button type="submit" disabled={!query.trim() || state.loading}>
          {state.loading ? 'Searching…' : 'Search'}
        </button>
      </form>
      <p className="muted small">
        Index built {timeAgo(indexRun.finished_at)} over {fmt(indexRun.document_count)} documents.
        {indexRun.document_count !== documentCount &&
          ` The corpus now has ${fmt(documentCount)}: rebuild the index to include changes.`}
      </p>

      {state.error && <p className="error">{state.error}</p>}
      {data && (
        <>
          <p className="muted small">
            {data.terms.length === 0
              ? 'None of those words are in the index (common words like "the" are ignored).'
              : `${fmt(data.total)} matching documents for: ${data.terms.join(', ')}`}
          </p>
          <ol className="results">
            {data.results.map((r) => (
              <li key={r.id}>
                <div className="result-head">
                  <button className="link" title={r.filename} onClick={() => onOpen(r)}>
                    {basename(r.filename)}
                  </button>
                  <span className="viewer-type">{r.source_type}</span>
                  <span className="result-score" title="Cosine similarity between the query and the document">
                    {r.score.toFixed(3)}
                  </span>
                </div>
                <p className="snippet">
                  <Highlight text={r.snippet} terms={data.terms} />
                </p>
              </li>
            ))}
          </ol>
        </>
      )}
    </section>
  )
}

// Wraps whole-word matches of any term in <mark>.
function Highlight({ text, terms }) {
  if (terms.length === 0) return text
  const escaped = terms.map((t) => t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'))
  // A capture group makes split() keep the matched words in the output.
  const parts = text.split(new RegExp(`\\b(${escaped.join('|')})\\b`, 'gi'))
  return parts.map((part, i) => (i % 2 === 1 ? <mark key={i}>{part}</mark> : part))
}
