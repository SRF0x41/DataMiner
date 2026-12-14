import { useEffect, useState } from 'react'
import { api } from '../api.js'

// Placeholder for the analytics work coming next.
// The document count is real (from GET /documents/directory); add
// new stats and charts here as the analytics endpoints get built.
export default function AnalyticsPage() {
  const [total, setTotal] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    // limit=1: we only need the total, not the names.
    api
      .listDocuments(1, 0)
      .then((data) => setTotal(data.total))
      .catch((err) => setError(err.message))
  }, [])

  return (
    <>
      <header className="page-head">
        <h1>Analytics</h1>
        <p className="muted">Corpus-level analytics will live here.</p>
      </header>

      <div className="stats">
        <div className="stat">
          <span className="stat-label">Documents</span>
          <span className="stat-value">{error ? '—' : total ?? '…'}</span>
        </div>
      </div>
      {error && <p className="error">{error}</p>}

      <section className="panel placeholder">
        <p>Charts and metrics coming next.</p>
      </section>
    </>
  )
}
