// Small display helpers shared by the analytics views.

export function fmt(n) {
  return n == null ? '—' : n.toLocaleString()
}

// 1,284 / 12.9K / 3.4M
export function compact(n) {
  if (n == null) return '—'
  const abs = Math.abs(n)
  if (abs >= 1e6) return `${trim(n / 1e6)}M`
  if (abs >= 1e4) return `${trim(n / 1e3)}K`
  return n.toLocaleString()
}

function trim(x) {
  return x.toFixed(1).replace(/\.0$/, '')
}

export function timeAgo(iso) {
  if (!iso) return '—'
  const seconds = Math.round((Date.now() - new Date(iso).getTime()) / 1000)
  if (seconds < 60) return 'just now'
  if (seconds < 3600) return `${Math.round(seconds / 60)} min ago`
  if (seconds < 86400) return `${Math.round(seconds / 3600)} h ago`
  return new Date(iso).toLocaleDateString()
}

export function duration(run) {
  if (!run?.finished_at) return null
  const seconds = (new Date(run.finished_at) - new Date(run.started_at)) / 1000
  return seconds < 10 ? `${seconds.toFixed(1)}s` : `${Math.round(seconds)}s`
}

// "data/pdf/asrs/callback-547.pdf" -> "callback-547.pdf" (full path in a tooltip)
export function basename(path) {
  return path.split('/').pop()
}
