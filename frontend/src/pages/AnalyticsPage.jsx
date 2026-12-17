import { useCallback, useEffect, useState } from 'react'
import { api } from '../api.js'
import FileViewer from '../components/FileViewer.jsx'
import ClustersView from '../components/analytics/ClustersView.jsx'
import EntitiesView from '../components/analytics/EntitiesView.jsx'
import ProfilesView from '../components/analytics/ProfilesView.jsx'
import SearchView from '../components/analytics/SearchView.jsx'
import StatsView from '../components/analytics/StatsView.jsx'
import { duration, fmt, timeAgo } from '../components/analytics/format.js'

// Every analysis runs on demand:
//   POST /analytics/{kind}/runs   start one (202; the work happens in the background)
//   GET  /analytics               status of all of them, polled while any is running
//   GET  /analytics/{kind}        latest successful result
//   GET  /analytics/search        query the search index
const TABS = [
  { kind: 'corpus_stats', label: 'Corpus', View: StatsView },
  { kind: 'text_profiles', label: 'Profiles', View: ProfilesView },
  { kind: 'search_index', label: 'Search' }, // SearchView needs no stored result
  { kind: 'clusters', label: 'Clusters', View: ClustersView },
  { kind: 'entities', label: 'Entities', View: EntitiesView },
]

const POLL_MS = 1000

export default function AnalyticsPage() {
  const [overview, setOverview] = useState(null)
  const [error, setError] = useState(null)
  const [tab, setTab] = useState(TABS[0].kind)
  const [viewing, setViewing] = useState(null)
  const closeViewer = useCallback(() => setViewing(null), [])

  const refresh = useCallback(
    () =>
      api
        .getAnalyticsOverview()
        .then((data) => {
          setOverview(data)
          setError(null)
        })
        .catch((err) => setError(err.message)),
    [],
  )

  useEffect(() => {
    refresh()
  }, [refresh])

  // Poll only while something is running; stop as soon as everything is done.
  const anyRunning = overview?.analyses.some((a) => a.latest_run?.status === 'running') ?? false
  useEffect(() => {
    if (!anyRunning) return
    const timer = setInterval(refresh, POLL_MS)
    return () => clearInterval(timer)
  }, [anyRunning, refresh])

  const byKind = Object.fromEntries((overview?.analyses ?? []).map((a) => [a.kind, a]))
  const current = byKind[tab]

  return (
    <>
      <header className="page-head">
        <h1>Analytics</h1>
        <p className="muted">
          Run an analysis to compute it over the current corpus{overview && ` (${fmt(overview.document_count)} documents)`};
          results are kept until the next run.
        </p>
      </header>

      {error && <p className="error">{error}</p>}
      {overview && <RunConsole overview={overview} onChanged={refresh} onShow={setTab} />}

      <nav className="tabs" role="tablist">
        {TABS.map((t) => (
          <button
            key={t.kind}
            role="tab"
            aria-selected={tab === t.kind}
            className={tab === t.kind ? 'active' : ''}
            onClick={() => setTab(t.kind)}
          >
            {t.label}
            {byKind[t.kind]?.latest_run?.status === 'running' && <span className="tab-dot" aria-label="running" />}
          </button>
        ))}
      </nav>

      {current && (
        <ResultArea
          key={tab}
          tab={TABS.find((t) => t.kind === tab)}
          analysis={current}
          documentCount={overview.document_count}
          onOpen={setViewing}
        />
      )}

      {viewing && <FileViewer key={viewing.id} doc={viewing} onClose={closeViewer} />}
    </>
  )
}

// ----- The table of analyses with a Run button each -----

function RunConsole({ overview, onChanged, onShow }) {
  const [startErrors, setStartErrors] = useState({})

  async function start(kind) {
    setStartErrors((e) => ({ ...e, [kind]: null }))
    try {
      await api.startAnalysis(kind)
    } catch (err) {
      setStartErrors((e) => ({ ...e, [kind]: err.message }))
    }
    onChanged() // pick up the new "running" status right away
  }

  return (
    <section className="panel run-console">
      <h2>Analyses</h2>
      <table className="data runs">
        <thead>
          <tr>
            <th>Analysis</th>
            <th>Last run</th>
            <th>Status</th>
            <th aria-label="Actions" />
          </tr>
        </thead>
        <tbody>
          {overview.analyses.map((a) => {
            const run = a.latest_run
            const running = run?.status === 'running'
            return (
              <tr key={a.kind}>
                <td>
                  <button className="link strong" onClick={() => onShow(a.kind)}>{a.title}</button>
                  <div className="muted small">{a.description}</div>
                </td>
                <td className="nowrap">
                  {run ? (
                    <>
                      {timeAgo(run.started_at)}
                      {duration(run) && <div className="muted small">took {duration(run)}</div>}
                    </>
                  ) : (
                    <span className="muted">Never</span>
                  )}
                </td>
                <td className="status-cell">
                  <RunStatus analysis={a} documentCount={overview.document_count} />
                  {startErrors[a.kind] && <p className="error">{startErrors[a.kind]}</p>}
                </td>
                <td className="nowrap">
                  <button onClick={() => start(a.kind)} disabled={running}>
                    {running ? 'Running…' : a.last_success ? 'Re-run' : 'Run'}
                  </button>
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </section>
  )
}

function RunStatus({ analysis, documentCount }) {
  const run = analysis.latest_run
  const success = analysis.last_success
  if (!run) return <span className="muted">No results yet</span>

  if (run.status === 'running') {
    return (
      <div className="progress-row tight">
        <progress value={run.progress} max={1} />
        <span className="muted">{Math.round(run.progress * 100)}%</span>
      </div>
    )
  }
  if (run.status === 'failed') {
    return (
      <>
        <span className="badge bad">Failed</span>
        <div className="muted small" title={run.error}>{run.error}</div>
        {success && <div className="muted small">Showing the run from {timeAgo(success.finished_at)}.</div>}
      </>
    )
  }
  const stale = success.document_count !== documentCount
  return (
    <>
      <span className="badge good">Done</span>{' '}
      <span className="muted small">{fmt(success.document_count)} documents</span>
      {stale && <div className="muted small">Corpus changed since: re-run to update.</div>}
    </>
  )
}

// ----- The selected tab's results -----

function ResultArea({ tab, analysis, documentCount, onOpen }) {
  const success = analysis.last_success
  const [state, setState] = useState({ data: null, error: null })

  // Fetch the result whenever a newer successful run appears.
  useEffect(() => {
    if (!success || !tab.View) return
    let cancelled = false
    api
      .getAnalysisResult(tab.kind)
      .then((data) => !cancelled && setState({ data, error: null }))
      .catch((err) => !cancelled && setState({ data: null, error: err.message }))
    return () => {
      cancelled = true
    }
  }, [tab, success?.id])

  if (!success) {
    return (
      <section className="panel placeholder">
        <p>Run “{analysis.title}” above to see results here.</p>
      </section>
    )
  }
  if (!tab.View) return <SearchView indexRun={success} documentCount={documentCount} onOpen={onOpen} />
  if (state.error) return <p className="error">{state.error}</p>
  if (!state.data || state.data.id !== success.id) return <p className="muted">Loading results…</p>
  return <tab.View result={state.data.result} onOpen={onOpen} />
}
