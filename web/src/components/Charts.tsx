import { useState } from 'react'
import { formatUsd, type Bin, type GroupStat } from '../data'

// Hand-made SVG/HTML charts: three simple forms do not justify a chart library.
// Every chart has one series (blue), a hover tooltip and readable text labels.

interface BarListProps {
  title: string
  rows: GroupStat[]
  value: 'count' | 'median'
  limit?: number
  active?: string
  onPick?: (key: string) => void
  note?: string
}

/** Horizontal bars with the label left and the value right: names stay readable. */
export function BarList({ title, rows, value, limit = 12, active, onPick, note }: BarListProps) {
  const shown = rows.filter((row) => (value === 'median' ? row.median !== null : true)).slice(0, limit)
  const max = Math.max(1, ...shown.map((row) => (value === 'count' ? row.count : row.median ?? 0)))
  return (
    <section className="card chart">
      <header className="chart-head">
        <h3>{title}</h3>
        {note && <p className="muted small">{note}</p>}
      </header>
      {shown.length === 0 ? (
        <p className="muted empty">Немає даних для цих фільтрів</p>
      ) : (
        <ol className="bars">
          {shown.map((row) => {
            const amount = value === 'count' ? row.count : row.median ?? 0
            const text = value === 'count' ? row.count.toLocaleString('uk-UA') : formatUsd(row.median)
            const tip = `${row.label}: ${row.count.toLocaleString('uk-UA')} оголош., медіана ${formatUsd(row.median)}`
            const content = (
              <>
                <span className="bar-label">{row.label}</span>
                <span className="bar-track" aria-hidden="true">
                  <span className="bar-fill" style={{ width: `${Math.max(2, (amount / max) * 100)}%` }} />
                </span>
                <span className="bar-value">{text}</span>
              </>
            )
            return (
              <li key={row.key} title={tip} className={active === row.key ? 'is-active' : undefined}>
                {onPick ? (
                  <button type="button" className="bar-row" onClick={() => onPick(row.key)} aria-pressed={active === row.key}>
                    {content}
                  </button>
                ) : (
                  <div className="bar-row">{content}</div>
                )}
              </li>
            )
          })}
        </ol>
      )}
    </section>
  )
}

const W = 640
const H = 220
const PAD = { top: 16, right: 12, bottom: 34, left: 44 }

function ticks(max: number, count = 4): number[] {
  if (max <= 0) return [0]
  const raw = max / count
  const magnitude = 10 ** Math.floor(Math.log10(raw))
  const step = Math.max(1, Math.ceil(raw / magnitude) * magnitude)
  const result: number[] = []
  for (let value = 0; value <= max; value += step) result.push(value)
  return result
}

/** Price histogram: vertical bars with a 2px gap, hover shows the range and count. */
export function Histogram({ bins, title }: { bins: Bin[]; title: string }) {
  const [hover, setHover] = useState<number | null>(null)
  const max = Math.max(1, ...bins.map((bin) => bin.count))
  const innerW = W - PAD.left - PAD.right
  const innerH = H - PAD.top - PAD.bottom
  const barW = bins.length ? innerW / bins.length : 0
  const y = (value: number) => PAD.top + innerH - (value / max) * innerH
  const current = hover === null ? null : bins[hover]
  return (
    <section className="card chart">
      <header className="chart-head">
        <h3>{title}</h3>
        <p className="muted small">
          {current
            ? `${hover === bins.length - 1 ? `від ${formatUsd(current.from)}` : `${formatUsd(current.from)} - ${formatUsd(current.to)}`}: ${current.count.toLocaleString('uk-UA')} авто`
            : 'Наведіть на стовпчик, щоб побачити діапазон'}
        </p>
      </header>
      {bins.length === 0 ? (
        <p className="muted empty">Немає цін для цих фільтрів</p>
      ) : (
        <svg viewBox={`0 0 ${W} ${H}`} className="plot" role="img" aria-label={title} onMouseLeave={() => setHover(null)}>
          {ticks(max).map((tick) => (
            <g key={tick}>
              <line x1={PAD.left} x2={W - PAD.right} y1={y(tick)} y2={y(tick)} className="grid" />
              <text x={PAD.left - 6} y={y(tick) + 4} className="axis" textAnchor="end">{tick.toLocaleString('uk-UA')}</text>
            </g>
          ))}
          {bins.map((bin, index) => {
            const x = PAD.left + index * barW
            const top = y(bin.count)
            const height = PAD.top + innerH - top
            return (
              <g key={bin.from} onMouseEnter={() => setHover(index)}>
                {/* Hit target is the whole column, taller than the bar itself. */}
                <rect x={x} y={PAD.top} width={barW} height={innerH} fill="transparent" />
                {bin.count > 0 && (
                  <path
                    d={roundedTop(x + 1, top, Math.max(barW - 2, 1), height, Math.min(4, (barW - 2) / 2, height))}
                    className={hover === index ? 'mark is-hover' : 'mark'}
                  />
                )}
              </g>
            )
          })}
          {bins.map((bin, index) =>
            index % Math.ceil(bins.length / 7) === 0 ? (
              <text key={bin.from} x={PAD.left + index * barW} y={H - 12} className="axis">
                {bin.from >= 1000 ? `$${bin.from / 1000}k` : `$${bin.from}`}
              </text>
            ) : null,
          )}
          <line x1={PAD.left} x2={W - PAD.right} y1={PAD.top + innerH} y2={PAD.top + innerH} className="baseline" />
        </svg>
      )}
    </section>
  )
}

/** Bar with a rounded data end and a square baseline end. */
function roundedTop(x: number, y: number, w: number, h: number, r: number): string {
  const radius = Math.max(0, r)
  return `M${x},${y + h}V${y + radius}Q${x},${y} ${x + radius},${y}H${x + w - radius}Q${x + w},${y} ${x + w},${y + radius}V${y + h}Z`
}

/** Daily line with a crosshair: how many new ads matching the filters appeared each day. */
export function DailyLine({ points, title }: { points: { day: string; count: number }[]; title: string }) {
  const [hover, setHover] = useState<number | null>(null)
  const max = Math.max(1, ...points.map((point) => point.count))
  const innerW = W - PAD.left - PAD.right
  const innerH = H - PAD.top - PAD.bottom
  const x = (index: number) => PAD.left + (points.length <= 1 ? innerW / 2 : (index / (points.length - 1)) * innerW)
  const y = (value: number) => PAD.top + innerH - (value / max) * innerH
  const path = points.map((point, index) => `${index ? 'L' : 'M'}${x(index)},${y(point.count)}`).join('')
  const current = hover === null ? null : points[hover]
  const step = points.length > 1 ? innerW / (points.length - 1) : innerW
  return (
    <section className="card chart">
      <header className="chart-head">
        <h3>{title}</h3>
        <p className="muted small">
          {current ? `${formatDay(current.day)}: ${current.count.toLocaleString('uk-UA')} нових` : 'За датою, коли CarScope вперше побачив оголошення'}
        </p>
      </header>
      {points.length === 0 ? (
        <p className="muted empty">Немає даних</p>
      ) : (
        <svg viewBox={`0 0 ${W} ${H}`} className="plot" role="img" aria-label={title} onMouseLeave={() => setHover(null)}>
          {ticks(max).map((tick) => (
            <g key={tick}>
              <line x1={PAD.left} x2={W - PAD.right} y1={y(tick)} y2={y(tick)} className="grid" />
              <text x={PAD.left - 6} y={y(tick) + 4} className="axis" textAnchor="end">{tick.toLocaleString('uk-UA')}</text>
            </g>
          ))}
          <path d={path} className="line" />
          {points.length === 1 && <circle cx={x(0)} cy={y(points[0].count)} r={4} className="dot" />}
          {current && hover !== null && (
            <>
              <line x1={x(hover)} x2={x(hover)} y1={PAD.top} y2={PAD.top + innerH} className="crosshair" />
              <circle cx={x(hover)} cy={y(current.count)} r={4} className="dot" />
            </>
          )}
          {points.map((point, index) => (
            <rect
              key={point.day}
              x={x(index) - Math.max(step, 6) / 2}
              y={PAD.top}
              width={Math.max(step, 6)}
              height={innerH}
              fill="transparent"
              onMouseEnter={() => setHover(index)}
            />
          ))}
          {points.map((point, index) =>
            index % Math.ceil(points.length / 6) === 0 ? (
              <text key={point.day} x={x(index)} y={H - 12} className="axis" textAnchor="middle">{formatDay(point.day)}</text>
            ) : null,
          )}
          <line x1={PAD.left} x2={W - PAD.right} y1={PAD.top + innerH} y2={PAD.top + innerH} className="baseline" />
        </svg>
      )}
    </section>
  )
}

export const formatDay = (day: string): string =>
  new Date(`${day}T00:00:00`).toLocaleDateString('uk-UA', { day: 'numeric', month: 'short' })

/** Tiny inline price history for a listing card. */
export function Sparkline({ values }: { values: (number | null)[] }) {
  const known = values.filter((value): value is number => !!value)
  if (known.length < 2) return null
  const min = Math.min(...known)
  const max = Math.max(...known)
  const span = max - min || 1
  const points = known.map((value, index) => `${(index / (known.length - 1)) * 60},${18 - ((value - min) / span) * 16}`)
  return (
    <svg viewBox="0 0 60 20" className="spark" aria-label={`Історія ціни: ${known.map(formatUsd).join(' → ')}`} role="img">
      <polyline points={points.join(' ')} />
    </svg>
  )
}
