import { BarList, ColumnChart } from './charts.jsx'
import { basename, compact, fmt } from './format.js'

// 1. Corpus statistics
export default function StatsView({ result, onOpen }) {
  return (
    <>
      <div className="stats">
        <Stat label="Documents" value={fmt(result.document_count)} />
        <Stat label="Total words" value={compact(result.total_words)} />
        <Stat label="Median words" value={compact(result.median_words)} />
        <Stat label="Average words" value={compact(Math.round(result.average_words))} />
        <Stat label="Empty documents" value={fmt(result.empty_documents)} tone={result.empty_documents ? 'bad' : 'neutral'} />
      </div>

      <div className="grid">
        <section className="panel">
          <h2>Documents by type</h2>
          <BarList
            items={result.by_type}
            label={(t) => t.source_type}
            value={(t) => t.documents}
            tooltip={(t) => `${t.source_type}: ${fmt(t.documents)} documents, ${fmt(t.words)} words`}
          />
        </section>
        <section className="panel">
          <h2>Document size (words)</h2>
          <ColumnChart
            items={result.word_count_histogram}
            label={(b) => b.label}
            value={(b) => b.count}
            tooltip={(b) => `${fmt(b.count)} documents with ${b.label} words`}
          />
        </section>
      </div>

      <div className="grid">
        <DocList title="Largest" docs={result.largest} onOpen={onOpen} />
        <DocList title="Smallest" docs={result.smallest} onOpen={onOpen} />
      </div>
    </>
  )
}

function Stat({ label, value, tone }) {
  return (
    <div className={`stat${tone ? ` ${tone}` : ''}`}>
      <span className="stat-label">{label}</span>
      <span className="stat-value">{value}</span>
    </div>
  )
}

function DocList({ title, docs, onOpen }) {
  return (
    <section className="panel">
      <h2>{title}</h2>
      <ul className="path-list flush">
        {docs.map((d) => (
          <li key={d.id}>
            <button className="link" title={d.filename} onClick={() => onOpen(d)}>
              {basename(d.filename)}
            </button>
            <span className="why">{fmt(d.word_count)} words</span>
          </li>
        ))}
      </ul>
    </section>
  )
}
