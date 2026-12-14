import { useRef, useState } from 'react'
import { api } from '../api.js'

// Browsers can't open a typed-in path, but a folder picker
// (<input webkitdirectory>) hands us every file under the chosen folder,
// subfolders included. Each file is then sent to POST /documents.

// Only types the backend's store_document can parse: PDF, DOCX, or text.
const SUPPORTED = ['.pdf', '.docx', '.txt', '.md', '.html', '.htm']
const CONCURRENCY = 4 // uploads in flight at once

function extensionOf(name) {
  const dot = name.lastIndexOf('.')
  return dot > 0 ? name.slice(dot).toLowerCase() : ''
}

function pathOf(file) {
  return file.webkitRelativePath || file.name
}

// Decide what to upload before sending anything.
function planImport(fileList) {
  const toUpload = []
  const skipped = [] // { path, reason }
  let hidden = 0
  const seenNames = new Set()

  for (const file of fileList) {
    const path = pathOf(file)
    // .DS_Store, .git/…: never documents
    if (path.split('/').some((part) => part.startsWith('.'))) {
      hidden++
      continue
    }
    if (!SUPPORTED.includes(extensionOf(file.name))) {
      skipped.push({ path, reason: 'unsupported type' })
      continue
    }
    // The backend keys documents by filename, so two files with the same
    // name in different subfolders would collide; keep the first one.
    if (seenNames.has(file.name)) {
      skipped.push({ path, reason: 'same filename as another file in this folder' })
      continue
    }
    seenNames.add(file.name)
    toUpload.push(file)
  }

  const folder = fileList.length ? pathOf(fileList[0]).split('/')[0] : ''
  return { folder, toUpload, skipped, hidden }
}

export default function FolderImport({ onImported }) {
  const [plan, setPlan] = useState(null)
  const [run, setRun] = useState(null)
  const stopRequested = useRef(false)

  const running = run?.running ?? false

  function handlePick(e) {
    setRun(null)
    setPlan(e.target.files.length ? planImport(Array.from(e.target.files)) : null)
  }

  async function startImport() {
    const files = plan.toUpload
    stopRequested.current = false
    setRun({ running: true, total: files.length, done: 0, stored: 0, duplicates: [], failures: [], stopped: false })

    let next = 0
    // Each worker keeps taking the next file until none are left (or Stop is pressed).
    async function worker() {
      while (!stopRequested.current && next < files.length) {
        const file = files[next++]
        const path = pathOf(file)
        try {
          await api.uploadDocument(file)
          setRun((r) => ({ ...r, done: r.done + 1, stored: r.stored + 1 }))
        } catch (err) {
          if (err.status === 409) {
            setRun((r) => ({ ...r, done: r.done + 1, duplicates: [...r.duplicates, path] }))
          } else {
            setRun((r) => ({ ...r, done: r.done + 1, failures: [...r.failures, { path, message: err.message }] }))
          }
        }
      }
    }

    await Promise.all(Array.from({ length: Math.min(CONCURRENCY, files.length) }, worker))
    setRun((r) => ({ ...r, running: false, stopped: stopRequested.current }))
    onImported()
  }

  return (
    <section className="panel">
      <h2>Import folder</h2>
      <p className="muted">
        Choose a folder to upload every supported file inside it, including subfolders.
        Supported: {SUPPORTED.join(' ')}
      </p>

      <input type="file" webkitdirectory="" onChange={handlePick} disabled={running} />

      {plan && (
        <div className="import-plan">
          <span>
            <code>{plan.folder}/</code> {plan.toUpload.length} to import
            {plan.skipped.length > 0 && <> · {plan.skipped.length} skipped</>}
            {plan.hidden > 0 && <> · {plan.hidden} hidden ignored</>}
          </span>
          {running ? (
            <button className="secondary" onClick={() => (stopRequested.current = true)}>
              Stop
            </button>
          ) : (
            <button onClick={startImport} disabled={plan.toUpload.length === 0}>
              Import {plan.toUpload.length} files
            </button>
          )}
        </div>
      )}

      {run && (
        <>
          <div className="progress-row">
            <progress value={run.done} max={run.total || 1} />
            <span className="muted">
              {run.done}/{run.total}
              {run.running ? '' : run.stopped ? ' · stopped' : ' · done'}
            </span>
          </div>

          <div className="stats compact">
            <div className="stat">
              <span className="stat-label">Stored</span>
              <span className="stat-value">{run.stored}</span>
            </div>
            <div className="stat neutral">
              <span className="stat-label">Already in DB</span>
              <span className="stat-value">{run.duplicates.length}</span>
            </div>
            <div className="stat bad">
              <span className="stat-label">Failed</span>
              <span className="stat-value">{run.failures.length}</span>
            </div>
          </div>
        </>
      )}

      {run?.failures.length > 0 && (
        <PathList title={`Failed (${run.failures.length})`} open items={run.failures.map((f) => [f.path, f.message])} />
      )}
      {run?.duplicates.length > 0 && (
        <PathList title={`Already in database (${run.duplicates.length})`} items={run.duplicates.map((p) => [p, '409'])} />
      )}
      {plan?.skipped.length > 0 && (
        <PathList title={`Skipped (${plan.skipped.length})`} items={plan.skipped.map((s) => [s.path, s.reason])} />
      )}
    </section>
  )
}

function PathList({ title, items, open = false }) {
  return (
    <details open={open}>
      <summary>{title}</summary>
      <ul className="path-list">
        {items.map(([path, why], i) => (
          <li key={i}>
            <span>{path}</span>
            <span className="why">{why}</span>
          </li>
        ))}
      </ul>
    </details>
  )
}
