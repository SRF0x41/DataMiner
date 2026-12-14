import { useEffect, useState } from 'react'
import { api, documentFileUrl } from '../api.js'

// Types the browser can show by itself: PDFs open in its built-in viewer,
// text shows as plain text (HTML files are stored as TXT, so their source
// is shown rather than rendered). Word files can only be downloaded.
const DISPLAYABLE = new Set(['PDF', 'TXT'])

// Full-screen overlay showing the original file for one document.
// The parent renders it with key={doc.id}, so state resets per document.
export default function FileViewer({ doc, onClose }) {
  const canDisplay = DISPLAYABLE.has(doc.source_type)
  const [file, setFile] = useState({ url: null, error: null })
  const fileUrl = documentFileUrl(doc.id)

  // Fetch the file and give the <iframe> a local blob: URL for it.
  useEffect(() => {
    if (!canDisplay) return
    let cancelled = false
    let objectUrl = null
    api
      .getDocumentFile(doc.id)
      .then((blob) => {
        if (cancelled) return
        objectUrl = URL.createObjectURL(blob)
        setFile({ url: objectUrl, error: null })
      })
      .catch((err) => {
        if (!cancelled) setFile({ url: null, error: err.message })
      })
    return () => {
      cancelled = true
      if (objectUrl) URL.revokeObjectURL(objectUrl) // free the memory
    }
  }, [doc.id, canDisplay])

  // Escape closes; the page behind doesn't scroll while open.
  useEffect(() => {
    const onKey = (e) => {
      if (e.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', onKey)
    const previousOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => {
      window.removeEventListener('keydown', onKey)
      document.body.style.overflow = previousOverflow
    }
  }, [onClose])

  let body
  if (!canDisplay) {
    body = (
      <p className="viewer-message">
        Browsers can't display {doc.source_type} files. Download it to open it.
      </p>
    )
  } else if (file.error) {
    body = <p className="viewer-message error">{file.error}</p>
  } else if (file.url) {
    body = <iframe src={file.url} title={doc.filename} />
  } else {
    body = <p className="viewer-message muted">Loading…</p>
  }

  return (
    <div className="viewer-backdrop" onClick={onClose}>
      <div
        className="viewer"
        role="dialog"
        aria-modal="true"
        aria-label={doc.filename}
        onClick={(e) => e.stopPropagation()} // clicks inside don't close it
      >
        <header className="viewer-head">
          <div className="viewer-title">
            <span className="viewer-type">{doc.source_type}</span>
            <span className="viewer-name">{doc.filename}</span>
          </div>
          <div className="viewer-actions">
            {!file.error && (
              <>
                <a className="btn secondary" href={fileUrl} target="_blank" rel="noreferrer">
                  Open in new tab
                </a>
                <a className="btn secondary" href={fileUrl} download={doc.filename}>
                  Download
                </a>
              </>
            )}
            <button onClick={onClose}>Close</button>
          </div>
        </header>
        <div className="viewer-body">{body}</div>
      </div>
    </div>
  )
}
