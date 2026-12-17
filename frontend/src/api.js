// Every call to the FastAPI backend goes through this file.
// '/api' is proxied to http://localhost:8000 by vite.config.js.
const BASE_URL = import.meta.env.VITE_API_URL ?? '/api'

// Thrown for any non-2xx response. `status` lets callers react to
// specific codes (e.g. 409 = already stored) without parsing the message.
export class ApiError extends Error {
  constructor(status, message) {
    super(`${status}: ${message}`)
    this.status = status
  }
}

async function request(path, options = {}) {
  const res = await fetch(BASE_URL + path, options)

  // 204 No Content (e.g. a successful delete) has no body to parse.
  if (res.status === 204) return null

  const data = await readBody(res)
  if (!res.ok) {
    throw new ApiError(res.status, describeError(data))
  }
  return data
}

async function readBody(res) {
  const text = await res.text()
  try {
    return text ? JSON.parse(text) : null
  } catch {
    return text // e.g. a plain "Internal Server Error" from a 500
  }
}

// FastAPI errors come back as {"detail": "..."} for HTTPException,
// or {"detail": [{loc, msg, ...}]} for 422 validation errors.
function describeError(data) {
  if (!data) return 'No details'
  if (typeof data === 'string') return data
  if (typeof data.detail === 'string') return data.detail
  if (Array.isArray(data.detail)) {
    return data.detail.map((e) => `${e.loc?.join('.')}: ${e.msg}`).join('; ')
  }
  return JSON.stringify(data)
}

function jsonBody(method, body) {
  return {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  }
}

const enc = encodeURIComponent

// GET /documents/{id}/file: the original file, served from disk.
// Usable directly as a link (open in new tab / download).
export function documentFileUrl(id) {
  return `${BASE_URL}/documents/${enc(id)}/file`
}

export const api = {
  // POST /documents  (multipart form, field name "file")
  uploadDocument(file) {
    const form = new FormData()
    form.append('file', file)
    return request('/documents', { method: 'POST', body: form })
  },

  // GET /documents/directory?limit=&offset=  -> {total, limit, offset, doc_names}
  listDocuments(limit, offset) {
    return request(`/documents/directory?limit=${limit}&offset=${offset}`)
  },

  // GET /documents/{document_id}
  getDocumentById(id) {
    return request(`/documents/${enc(id)}`)
  },

  // GET /documents/{id}/file as a Blob. Fetching it (rather than pointing
  // an <iframe> straight at the URL) lets us show a real error message
  // on a 404 instead of raw JSON inside the frame.
  async getDocumentFile(id) {
    const res = await fetch(documentFileUrl(id))
    if (!res.ok) {
      throw new ApiError(res.status, describeError(await readBody(res)))
    }
    return res.blob()
  },

  // GET /documents/by-filename?filename=
  getDocumentByFilename(filename) {
    return request(`/documents/by-filename?filename=${enc(filename)}`)
  },

  // DELETE /documents?filename=   (204 on success, 404 if nothing matched)
  deleteDocument(filename) {
    return request(`/documents?filename=${enc(filename)}`, { method: 'DELETE' })
  },

  // GET /analytics -> {document_count, analyses: [{kind, title, description, latest_run, last_success}]}
  getAnalyticsOverview() {
    return request('/analytics')
  },

  // POST /analytics/{kind}/runs -> 202 with the new run (409 if one is already running)
  startAnalysis(kind) {
    return request(`/analytics/${enc(kind)}/runs`, { method: 'POST' })
  },

  // GET /analytics/{kind} -> latest successful run, including its result
  getAnalysisResult(kind) {
    return request(`/analytics/${enc(kind)}`)
  },

  // GET /analytics/search?q=&limit=
  searchDocuments(q, limit = 10) {
    return request(`/analytics/search?q=${enc(q)}&limit=${limit}`)
  },

  // POST /users  {username, password}
  createUser(username, password) {
    return request('/users', jsonBody('POST', { username, password }))
  },

  // POST /users/token  {username, password} -> {access_token, token_type}
  login(username, password) {
    return request('/users/token', jsonBody('POST', { username, password }))
  },
}
