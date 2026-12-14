import { useCallback, useEffect, useState } from 'react'
import { api } from '../api.js'
import DocumentCard from '../components/DocumentCard.jsx'
import FolderImport from '../components/FolderImport.jsx'
import FileViewer from '../components/FileViewer.jsx'

// One page that exercises every endpoint built so far:
//   POST   /documents               upload (one file, or a whole folder)
//   GET    /documents/directory     paginated list of names
//   GET    /documents/{id}          lookup by id
//   GET    /documents/by-filename   lookup by filename
//   GET    /documents/{id}/file     view the original file
//   DELETE /documents?filename=     delete
//   POST   /users, /users/token     create account, log in
export default function DocumentsPage() {
  // Bumping this number tells the directory to reload (after an upload or delete).
  const [refreshKey, setRefreshKey] = useState(0)
  const refreshDirectory = () => setRefreshKey((k) => k + 1)

  // The document currently shown in the lookup panel.
  const [lookup, setLookup] = useState({ doc: null, error: null, loading: false })

  // The document open in the file viewer, or null when it's closed.
  const [viewing, setViewing] = useState(null)
  const closeViewer = useCallback(() => setViewing(null), [])

  async function runLookup(fetchDoc) {
    setLookup({ doc: null, error: null, loading: true })
    try {
      const doc = await fetchDoc()
      setLookup({ doc, error: null, loading: false })
    } catch (err) {
      setLookup({ doc: null, error: err.message, loading: false })
    }
  }

  async function deleteByFilename(filename) {
    // The backend deletes *every* document with this filename.
    if (!window.confirm(`Delete every document named "${filename}"?`)) return
    try {
      await api.deleteDocument(filename)
      if (lookup.doc?.filename === filename) {
        setLookup({ doc: null, error: null, loading: false })
      }
      refreshDirectory()
    } catch (err) {
      window.alert(`Delete failed: ${err.message}`)
    }
  }

  return (
    <>
      <header className="page-head">
        <h1>Documents</h1>
        <p className="muted">Ingest, inspect and manage the corpus.</p>
      </header>

      <div className="grid">
        <UploadPanel
          onUploaded={(doc) => {
            setLookup({ doc, error: null, loading: false })
            refreshDirectory()
          }}
        />
        <LookupPanel lookup={lookup} runLookup={runLookup} onView={setViewing} onDelete={deleteByFilename} />
      </div>

      <FolderImport onImported={refreshDirectory} />

      <DirectoryPanel
        refreshKey={refreshKey}
        onOpen={(name) => runLookup(() => api.getDocumentByFilename(name))}
        onDelete={deleteByFilename}
      />

      <AccountPanel />

      {viewing && <FileViewer key={viewing.id} doc={viewing} onClose={closeViewer} />}
    </>
  )
}

function UploadPanel({ onUploaded }) {
  const [file, setFile] = useState(null)
  const [status, setStatus] = useState({ error: null, message: null, loading: false })

  async function handleSubmit(e) {
    e.preventDefault()
    if (!file) return
    setStatus({ error: null, message: null, loading: true })
    try {
      const doc = await api.uploadDocument(file)
      setStatus({ error: null, message: `Stored "${doc.filename}" as id ${doc.id}`, loading: false })
      setFile(null)
      e.target.reset() // clears the file input
      onUploaded(doc)
    } catch (err) {
      setStatus({ error: err.message, message: null, loading: false })
    }
  }

  return (
    <section className="panel">
      <h2>Upload</h2>
      <p className="muted">PDF, DOCX or plain text.</p>
      <form onSubmit={handleSubmit} className="stack">
        <input type="file" onChange={(e) => setFile(e.target.files[0] ?? null)} />
        <button type="submit" disabled={!file || status.loading}>
          {status.loading ? 'Uploading…' : 'Upload'}
        </button>
      </form>
      {status.message && <p className="success">{status.message}</p>}
      {status.error && <p className="error">{status.error}</p>}
    </section>
  )
}

function LookupPanel({ lookup, runLookup, onView, onDelete }) {
  const [id, setId] = useState('')
  const [filename, setFilename] = useState('')

  return (
    <section className="panel">
      <h2>Find a document</h2>
      <form
        className="row"
        onSubmit={(e) => {
          e.preventDefault()
          if (id) runLookup(() => api.getDocumentById(id))
        }}
      >
        <input type="number" min="1" placeholder="ID" value={id} onChange={(e) => setId(e.target.value)} />
        <button type="submit" disabled={!id}>By ID</button>
      </form>
      <form
        className="row"
        onSubmit={(e) => {
          e.preventDefault()
          if (filename.trim()) runLookup(() => api.getDocumentByFilename(filename.trim()))
        }}
      >
        <input placeholder="Exact filename" value={filename} onChange={(e) => setFilename(e.target.value)} />
        <button type="submit" disabled={!filename.trim()}>By filename</button>
      </form>

      {lookup.loading && <p className="muted">Loading…</p>}
      {lookup.error && <p className="error">{lookup.error}</p>}
      {lookup.doc && <DocumentCard doc={lookup.doc} onView={onView} onDelete={onDelete} />}
    </section>
  )
}

const PAGE_SIZES = [10, 20, 50, 100] // backend allows 1–100

function DirectoryPanel({ refreshKey, onOpen, onDelete }) {
  const [limit, setLimit] = useState(10)
  const [offset, setOffset] = useState(0)
  const [page, setPage] = useState(null) // {total, limit, offset, doc_names}
  const [error, setError] = useState(null)
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    let cancelled = false // ignore responses that arrive after we've moved on
    setLoading(true)
    setError(null)
    api
      .listDocuments(limit, offset)
      .then((data) => {
        if (cancelled) return
        // A delete can empty the last page; step back one page if so.
        if (data.doc_names.length === 0 && offset > 0) {
          setOffset(Math.max(0, offset - limit))
          return
        }
        setPage(data)
      })
      .catch((err) => {
        if (cancelled) return
        setPage(null)
        setError(err.message)
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [limit, offset, refreshKey])

  const shownFrom = page && page.doc_names.length ? offset + 1 : 0
  const shownTo = page ? offset + page.doc_names.length : 0
  const hasNext = page ? offset + limit < page.total : false

  return (
    <section className="panel">
      <div className="panel-head">
        <h2>Directory</h2>
        <label className="muted">
          Per page{' '}
          <select
            value={limit}
            onChange={(e) => {
              setLimit(Number(e.target.value))
              setOffset(0)
            }}
          >
            {PAGE_SIZES.map((n) => (
              <option key={n} value={n}>{n}</option>
            ))}
          </select>
        </label>
      </div>

      {error && <p className="error">{error}</p>}

      {page && page.doc_names.length === 0 && <p className="muted">No documents yet. Upload one above.</p>}

      {page && page.doc_names.length > 0 && (
        <ol className="doc-list" style={{ '--start': offset }}>
          {page.doc_names.map((name, i) => (
            <li key={`${offset + i}-${name}`}>
              <button className="link" onClick={() => onOpen(name)}>{name}</button>
              <button className="danger small" onClick={() => onDelete(name)}>Delete</button>
            </li>
          ))}
        </ol>
      )}

      <div className="pager">
        <button disabled={offset === 0 || loading} onClick={() => setOffset(Math.max(0, offset - limit))}>
          ← Prev
        </button>
        <span className="muted">
          {loading ? 'Loading…' : page ? `${shownFrom}–${shownTo} of ${page.total}` : '—'}
        </span>
        <button disabled={!hasNext || loading} onClick={() => setOffset(offset + limit)}>
          Next →
        </button>
      </div>
    </section>
  )
}

const TOKEN_KEY = 'dataminer_token'

function AccountPanel() {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [status, setStatus] = useState({ error: null, message: null })
  const [token, setToken] = useState(() => localStorage.getItem(TOKEN_KEY))

  const canSubmit = username.trim() && password

  async function createAccount() {
    setStatus({ error: null, message: null })
    try {
      const user = await api.createUser(username.trim(), password)
      setStatus({ error: null, message: `Created user "${user.username}" (id ${user.id}). You can log in now.` })
    } catch (err) {
      setStatus({ error: err.message, message: null })
    }
  }

  async function logIn(e) {
    e.preventDefault()
    setStatus({ error: null, message: null })
    try {
      const { access_token } = await api.login(username.trim(), password)
      // Saved for later: no endpoint requires the token yet.
      localStorage.setItem(TOKEN_KEY, access_token)
      setToken(access_token)
      setPassword('')
      setStatus({ error: null, message: `Logged in as "${username.trim()}".` })
    } catch (err) {
      setStatus({ error: err.message, message: null })
    }
  }

  function logOut() {
    localStorage.removeItem(TOKEN_KEY)
    setToken(null)
    setStatus({ error: null, message: 'Logged out.' })
  }

  return (
    <section className="panel">
      <h2>Account</h2>
      <form className="row" onSubmit={logIn}>
        <input placeholder="Username" autoComplete="username" value={username} onChange={(e) => setUsername(e.target.value)} />
        <input type="password" placeholder="Password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />
        <button type="submit" disabled={!canSubmit}>Log in</button>
        <button type="button" className="secondary" disabled={!canSubmit} onClick={createAccount}>
          Create account
        </button>
      </form>
      {status.message && <p className="success">{status.message}</p>}
      {status.error && <p className="error">{status.error}</p>}
      {token && (
        <p className="muted token">
          Token: <code>{token.slice(0, 24)}…</code>{' '}
          <button className="link" onClick={logOut}>Log out</button>
        </p>
      )}
    </section>
  )
}
