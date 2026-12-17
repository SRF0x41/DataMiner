import { useMemo, useState } from 'react'
import { BarList, Scatter } from './charts.jsx'
import { basename, fmt } from './format.js'
import { TermChips } from './ProfilesView.jsx'

// 4. Similarity & clusters. Pick a cluster to highlight it on the map;
// pick a document (map or list) to see the documents most similar to it.
export default function ClustersView({ result, onOpen }) {
  const [cluster, setCluster] = useState(null)
  const [docId, setDocId] = useState(null)

  const docs = useMemo(() => new Map(result.documents.map((d) => [d.id, d])), [result])
  const selected = docId != null ? docs.get(docId) : null
  const members = cluster != null ? result.documents.filter((d) => d.cluster === cluster) : []

  const points = result.documents.map((d) => ({
    key: d.id,
    x: d.x,
    y: d.y,
    active: cluster == null || d.cluster === cluster,
    selected: d.id === docId,
    tooltip: `${basename(d.filename)} · cluster ${d.cluster + 1}`,
  }))

  return (
    <>
      <div className="stats compact">
        <Stat label="Clusters (k)" value={result.k} />
        <Stat label="Silhouette" value={result.silhouette.toFixed(3)} />
        <Stat label="Clustered documents" value={fmt(result.clustered_documents)} />
        <Stat label="Near-duplicate pairs" value={fmt(result.near_duplicates.length)} />
      </div>

      <div className="split">
        <section className="panel">
          <h2>Clusters</h2>
          <ul className="cluster-list">
            {result.clusters.map((c) => (
              <li key={c.id}>
                <button
                  className={`cluster-card${cluster === c.id ? ' active' : ''}`}
                  aria-pressed={cluster === c.id}
                  onClick={() => setCluster(cluster === c.id ? null : c.id)}
                >
                  <span className="cluster-title">
                    Cluster {c.id + 1} <span className="muted">· {fmt(c.size)} documents</span>
                  </span>
                  <TermChips terms={c.top_terms.slice(0, 6).map((t) => ({ term: t.term }))} />
                </button>
              </li>
            ))}
          </ul>
        </section>

        <section className="panel">
          <h2>Map</h2>
          <Scatter
            points={points}
            onSelect={setDocId}
            caption="Each dot is a document, placed by its two main LSA directions (PCA). Nearby dots use similar vocabulary. Click a dot to see its most similar documents."
          />
        </section>
      </div>

      <div className="grid">
        {cluster != null && (
          <section className="panel">
            <h2>Cluster {cluster + 1} documents</h2>
            <ul className="path-list flush tall">
              {members.map((d) => (
                <li key={d.id}>
                  <button className="link" title={d.filename} onClick={() => setDocId(d.id)}>
                    {basename(d.filename)}
                  </button>
                  <span className="why">{d.source_type}</span>
                </li>
              ))}
            </ul>
          </section>
        )}
        <section className="panel">
          <h2>{selected ? `Most similar to ${basename(selected.filename)}` : 'Similar documents'}</h2>
          {selected ? (
            <>
              <ul className="path-list flush">
                {selected.similar.map((s) => (
                  <li key={s.id}>
                    <button className="link" title={s.filename} onClick={() => setDocId(s.id)}>
                      {basename(s.filename)}
                    </button>
                    <span className="why" title="Cosine similarity, 0–1">{s.similarity.toFixed(3)}</span>
                  </li>
                ))}
              </ul>
              <div className="doc-card-actions">
                <button className="secondary small" onClick={() => onOpen(selected)}>View file</button>
              </div>
            </>
          ) : (
            <p className="muted small">Select a document on the map or in a cluster.</p>
          )}
        </section>
      </div>

      <div className="grid">
        <section className="panel">
          <h2>Choosing k</h2>
          <p className="muted small">k-means was run for each k; the highest silhouette (cleanest separation) wins.</p>
          <BarList
            items={result.k_scores}
            label={(s) => `k = ${s.k}${s.k === result.k ? ' ✓' : ''}`}
            value={(s) => Math.max(s.silhouette, 0)}
            format={(v) => v.toFixed(3)}
            tooltip={(s) => `k = ${s.k}: silhouette ${s.silhouette.toFixed(3)}`}
          />
        </section>
        <section className="panel">
          <h2>Near-duplicates (similarity ≥ {result.near_duplicate_threshold})</h2>
          {result.near_duplicates.length === 0 ? (
            <p className="muted small">None found.</p>
          ) : (
            <ul className="path-list flush">
              {result.near_duplicates.map((p, i) => (
                <li key={i}>
                  <span>
                    <button className="link" title={p.a.filename} onClick={() => onOpen(p.a)}>{basename(p.a.filename)}</button>
                    {' ≈ '}
                    <button className="link" title={p.b.filename} onClick={() => onOpen(p.b)}>{basename(p.b.filename)}</button>
                  </span>
                  <span className="why">{p.similarity.toFixed(3)}</span>
                </li>
              ))}
            </ul>
          )}
          {result.excluded.length > 0 && (
            <p className="muted small">
              Not clustered (no words): {result.excluded.map((d) => basename(d.filename)).join(', ')}
            </p>
          )}
        </section>
      </div>
    </>
  )
}

function Stat({ label, value }) {
  return (
    <div className="stat">
      <span className="stat-label">{label}</span>
      <span className="stat-value">{value}</span>
    </div>
  )
}
