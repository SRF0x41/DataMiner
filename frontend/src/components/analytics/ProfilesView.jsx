import { Fragment, useMemo, useState } from 'react'
import { basename, fmt } from './format.js'

// 2. Text profiles: a sortable table, one row per document; click to expand.
const COLUMNS = [
  { key: 'filename', label: 'Document', text: true },
  { key: 'source_type', label: 'Type', text: true },
  { key: 'word_count', label: 'Words', title: 'Words at upload' },
  { key: 'unique_words', label: 'Unique', title: 'Distinct words' },
  { key: 'lexical_diversity', label: 'Diversity', title: 'Unique ÷ total words, per 1,000-word window (0–1)' },
  { key: 'flesch_reading_ease', label: 'Ease', title: 'Flesch reading ease: higher is easier; under 30 is academic' },
  { key: 'grade_level', label: 'Grade', title: 'Flesch–Kincaid US school grade' },
  { key: 'avg_sentence_length', label: 'Words/sent.', title: 'Average sentence length' },
]

export default function ProfilesView({ result, onOpen }) {
  const [sort, setSort] = useState({ key: 'word_count', desc: true })
  const [filter, setFilter] = useState('')
  const [open, setOpen] = useState(null) // id of the expanded row

  const rows = useMemo(() => {
    const needle = filter.trim().toLowerCase()
    const col = COLUMNS.find((c) => c.key === sort.key)
    return result.documents
      .filter((d) => !needle || d.filename.toLowerCase().includes(needle))
      .sort((a, b) => {
        const x = a[sort.key]
        const y = b[sort.key]
        if (x == null) return 1 // missing values (empty documents) always last
        if (y == null) return -1
        const order = col.text ? String(x).localeCompare(String(y)) : x - y
        return sort.desc ? -order : order
      })
  }, [result, sort, filter])

  return (
    <>
      <section className="panel">
        <h2>Most frequent terms in the corpus</h2>
        <p className="muted small">Stop words removed. Count = total uses; the second number is how many documents use it.</p>
        <TermChips terms={result.corpus_top_terms.map((t) => ({ term: t.term, n: `${fmt(t.count)} · ${t.documents}` }))} />
      </section>

      <section className="panel">
        <div className="panel-head">
          <h2>Documents ({rows.length})</h2>
          <input className="compact" placeholder="Filter by filename" value={filter} onChange={(e) => setFilter(e.target.value)} />
        </div>
        <div className="table-scroll">
          <table className="data">
            <thead>
              <tr>
                {COLUMNS.map((c) => (
                  <th
                    key={c.key}
                    title={c.title}
                    className={c.text ? '' : 'num'}
                    aria-sort={sort.key === c.key ? (sort.desc ? 'descending' : 'ascending') : 'none'}
                    onClick={() => setSort((s) => ({ key: c.key, desc: s.key === c.key ? !s.desc : !c.text }))}
                  >
                    {c.label}
                    {sort.key === c.key ? (sort.desc ? ' ↓' : ' ↑') : ''}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((d) => (
                <Fragment key={d.id}>
                  <tr className={open === d.id ? 'open' : ''} onClick={() => setOpen(open === d.id ? null : d.id)}>
                    <td title={d.filename}>{basename(d.filename)}</td>
                    <td>{d.source_type}</td>
                    <td className="num">{fmt(d.word_count)}</td>
                    <td className="num">{fmt(d.unique_words)}</td>
                    <td className="num">{d.lexical_diversity ?? '—'}</td>
                    <td className="num">{d.flesch_reading_ease ?? '—'}</td>
                    <td className="num">{d.grade_level ?? '—'}</td>
                    <td className="num">{d.avg_sentence_length ?? '—'}</td>
                  </tr>
                  {open === d.id && (
                    <tr className="detail">
                      <td colSpan={COLUMNS.length}>
                        <div className="detail-grid">
                          <div>
                            <h3>Most frequent</h3>
                            <TermChips terms={d.top_terms.map((t) => ({ term: t.term, n: t.count }))} />
                          </div>
                          <div>
                            <h3>Most distinctive (TF-IDF)</h3>
                            <TermChips terms={d.distinctive_terms.map((t) => ({ term: t.term, n: t.score.toFixed(2) }))} />
                          </div>
                        </div>
                        <button className="secondary small" onClick={() => onOpen(d)}>View file</button>
                      </td>
                    </tr>
                  )}
                </Fragment>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  )
}

export function TermChips({ terms }) {
  if (terms.length === 0) return <p className="muted small">None</p>
  return (
    <ul className="chips">
      {terms.map((t) => (
        <li key={t.term}>
          {t.term}
          {t.n != null && <span className="chip-n">{t.n}</span>}
        </li>
      ))}
    </ul>
  )
}
