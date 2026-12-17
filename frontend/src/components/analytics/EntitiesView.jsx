import { useMemo, useState } from 'react'
import { BarList } from './charts.jsx'
import { basename, fmt } from './format.js'
import { TermChips } from './ProfilesView.jsx'

// 5. Information extraction: flight phases, aircraft, named entities.
// Bars count documents (how widespread something is); the tooltip adds total
// mentions, which one long document can inflate.
export default function EntitiesView({ result, onOpen }) {
  const labels = Object.keys(result.labels)
  const [label, setLabel] = useState(labels[0])
  const [docId, setDocId] = useState('')

  const sortedDocs = useMemo(
    () => [...result.documents].sort((a, b) => basename(a.filename).localeCompare(basename(b.filename))),
    [result],
  )
  const doc = result.documents.find((d) => String(d.id) === docId)

  const mentionTooltip = (name) => (x) => `${x[name]}: in ${fmt(x.documents)} documents, ${fmt(x.mentions)} mentions`

  return (
    <>
      <p className="muted small">
        Named entities from spaCy ({result.model}) over the first {fmt(result.entity_char_limit)} characters of each
        document. Aircraft and flight phases come from regular expressions over the full text.
      </p>

      <div className="grid">
        <section className="panel">
          <h2>Phases of flight</h2>
          <BarList
            items={result.corpus.flight_phases}
            label={(p) => p.phase}
            value={(p) => p.documents}
            tooltip={mentionTooltip('phase')}
          />
        </section>
        <section className="panel">
          <h2>Aircraft types</h2>
          {result.corpus.aircraft.length === 0 ? (
            <p className="muted small">None found.</p>
          ) : (
            <BarList
              items={result.corpus.aircraft}
              label={(a) => a.name}
              value={(a) => a.documents}
              tooltip={mentionTooltip('name')}
            />
          )}
        </section>
      </div>

      <section className="panel">
        <div className="panel-head">
          <h2>Named entities</h2>
          <div className="segmented" role="tablist">
            {labels.map((l) => (
              <button
                key={l}
                role="tab"
                aria-selected={l === label}
                className={l === label ? 'active' : ''}
                onClick={() => setLabel(l)}
              >
                {result.labels[l]}
              </button>
            ))}
          </div>
        </div>
        {result.corpus.entities[label].length === 0 ? (
          <p className="muted small">None found.</p>
        ) : (
          <BarList
            items={result.corpus.entities[label]}
            label={(e) => e.text}
            value={(e) => e.documents}
            tooltip={mentionTooltip('text')}
          />
        )}
      </section>

      <section className="panel">
        <div className="panel-head">
          <h2>One document</h2>
          <select value={docId} onChange={(e) => setDocId(e.target.value)}>
            <option value="">Choose a document…</option>
            {sortedDocs.map((d) => (
              <option key={d.id} value={d.id}>
                {basename(d.filename)}
              </option>
            ))}
          </select>
        </div>
        {doc ? (
          <>
            <div className="detail-grid">
              <div>
                <h3>Aircraft</h3>
                <TermChips terms={doc.aircraft.map((a) => ({ term: a.name, n: a.count }))} />
              </div>
              <div>
                <h3>Phases of flight</h3>
                <TermChips terms={doc.flight_phases.map((p) => ({ term: p.phase, n: p.count }))} />
              </div>
              {labels.map((l) => (
                <div key={l}>
                  <h3>{result.labels[l]}</h3>
                  <TermChips terms={(doc.entities[l] ?? []).map((e) => ({ term: e.text, n: e.count }))} />
                </div>
              ))}
            </div>
            <button className="secondary small" onClick={() => onOpen(doc)}>View file</button>
          </>
        ) : (
          <p className="muted small">Pick a document to see what was extracted from it.</p>
        )}
      </section>
    </>
  )
}
