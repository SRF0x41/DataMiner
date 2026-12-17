import { useRef, useState } from 'react'
import { fmt } from './format.js'

// Plain HTML/SVG charts, no library. Each is a single series in the accent
// color, values printed at the bar ends, and a hover tooltip for the details.

// ----- Tooltip that follows the mouse inside a chart -----

export function useTooltip() {
  const ref = useRef(null) // the chart container (position: relative)
  const [tip, setTip] = useState(null)
  function show(e, content) {
    const box = ref.current.getBoundingClientRect()
    setTip({ x: e.clientX - box.left, y: e.clientY - box.top, content })
  }
  return { ref, tip, show, hide: () => setTip(null) }
}

export function Tooltip({ tip }) {
  if (!tip) return null
  return (
    <div className="chart-tip" style={{ left: tip.x + 14, top: tip.y + 14 }}>
      {tip.content}
    </div>
  )
}

// ----- Horizontal bars: one row per item, value at the tip -----

export function BarList({ items, label, value, tooltip, onSelect, format = fmt }) {
  const { ref, tip, show, hide } = useTooltip()
  const max = Math.max(...items.map(value)) || 1 // || 1: avoid dividing by zero

  return (
    <div className="barlist" ref={ref} onMouseLeave={hide}>
      {items.map((item, i) => {
        const v = value(item)
        return (
          <div
            key={i}
            className={`barlist-row${onSelect ? ' clickable' : ''}`}
            onMouseMove={(e) => show(e, tooltip ? tooltip(item) : `${label(item)}: ${format(v)}`)}
            onClick={onSelect ? () => onSelect(item) : undefined}
          >
            <span className="barlist-label">{label(item)}</span>
            <span className="barlist-track">
              {/* Bars share the track with their value label, so scale to what's left. */}
              <span className="barlist-bar" style={{ width: `calc((100% - 4.5rem) * ${v / max})` }} />
              <span className="barlist-value">{format(v)}</span>
            </span>
          </div>
        )
      })}
      <Tooltip tip={tip} />
    </div>
  )
}

// ----- Vertical columns over ordered buckets (a histogram) -----

export function ColumnChart({ items, label, value, tooltip, format = fmt }) {
  const { ref, tip, show, hide } = useTooltip()
  const max = Math.max(...items.map(value)) || 1 // || 1: avoid dividing by zero

  return (
    <div className="columns" ref={ref} onMouseLeave={hide}>
      {items.map((item, i) => {
        const v = value(item)
        return (
          <div key={i} className="column" onMouseMove={(e) => show(e, tooltip ? tooltip(item) : format(v))}>
            <div className="column-plot">
              <span className="column-value">{format(v)}</span>
              <span className="column-bar" style={{ height: `${(v / max) * 100}%` }} />
            </div>
            <span className="column-label">{label(item)}</span>
          </div>
        )
      })}
      <Tooltip tip={tip} />
    </div>
  )
}

// ----- Scatter plot of documents (the cluster map) -----

const W = 640
const H = 380
const PAD = 18

// points: [{key, x, y, active, selected, tooltip}]
export function Scatter({ points, onSelect, caption }) {
  const { ref, tip, show, hide } = useTooltip()
  if (points.length === 0) return null

  const xs = points.map((p) => p.x)
  const ys = points.map((p) => p.y)
  const scale = (v, lo, hi, size) => PAD + ((v - lo) / (hi - lo || 1)) * (size - 2 * PAD)
  const sx = (x) => scale(x, Math.min(...xs), Math.max(...xs), W)
  const sy = (y) => H - scale(y, Math.min(...ys), Math.max(...ys), H) // SVG y grows downward

  // Inactive points first, so highlighted ones are drawn on top.
  const ordered = [...points].sort((a, b) => a.active - b.active || a.selected - b.selected)

  return (
    <figure className="scatter" ref={ref} onMouseLeave={hide}>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={caption}>
        <rect x="0.5" y="0.5" width={W - 1} height={H - 1} className="scatter-frame" />
        {ordered.map((p) => (
          <g key={p.key}>
            {p.selected && <circle cx={sx(p.x)} cy={sy(p.y)} r="10" className="scatter-halo" />}
            <circle
              cx={sx(p.x)}
              cy={sy(p.y)}
              r={p.selected ? 6 : 4.5}
              className={p.active ? 'scatter-dot active' : 'scatter-dot'}
            />
            {/* Invisible, larger circle: an easier target than the dot itself. */}
            <circle
              cx={sx(p.x)}
              cy={sy(p.y)}
              r="10"
              className="scatter-hit"
              onMouseMove={(e) => show(e, p.tooltip)}
              onClick={() => onSelect?.(p.key)}
            />
          </g>
        ))}
      </svg>
      {caption && <figcaption className="muted">{caption}</figcaption>}
      <Tooltip tip={tip} />
    </figure>
  )
}
