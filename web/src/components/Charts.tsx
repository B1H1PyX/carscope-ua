import { useState } from 'react'
import { type Bin, type GroupStat } from '../data'
import { useI18n } from '../i18n'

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
  const { t, num, usd } = useI18n()
  const shown = rows.filter((row) => (value === 'median' ? row.median !== null : true)).slice(0, limit)
  const max = Math.max(1, ...shown.map((row) => (value === 'count' ? row.count : row.median ?? 0)))
  return (
    <section className="card chart">
      <header className="chart-head">
        <h3>{title}</h3>
        {note && <p className="muted small">{note}</p>}
      </header>
      {shown.length === 0 ? (
        <p className="muted empty">{t.noData}</p>
      ) : (
        <ol className="bars">
          {shown.map((row) => {
            const amount = value === 'count' ? row.count : row.median ?? 0
            const text = value === 'count' ? num(row.count) : usd(row.median)
            const tip = t.barTip(row.label, num(row.count), usd(row.median))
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
  const { t, num, usd } = useI18n()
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
            ? `${hover === bins.length - 1 ? `${t.fromPrice} ${usd(current.from)}` : `${usd(current.from)} - ${usd(current.to)}`}: ${num(current.count)} ${t.cars}`
            : t.histogramHint}
        </p>
      </header>
      {bins.length === 0 ? (
        <p className="muted empty">{t.noPrices}</p>
      ) : (
        <svg viewBox={`0 0 ${W} ${H}`} className="plot" role="img" aria-label={title} onMouseLeave={() => setHover(null)}>
          {ticks(max).map((tick) => (
            <g key={tick}>
              <line x1={PAD.left} x2={W - PAD.right} y1={y(tick)} y2={y(tick)} className="grid" />
              <text x={PAD.left - 6} y={y(tick) + 4} className="axis" textAnchor="end">{num(tick)}</text>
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
  const { t, num, day } = useI18n()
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
          {current ? `${day(current.day)}: ${num(current.count)} ${t.newCount}` : t.dailyHint}
        </p>
      </header>
      {points.length === 0 ? (
        <p className="muted empty">{t.noData}</p>
      ) : (
        <svg viewBox={`0 0 ${W} ${H}`} className="plot" role="img" aria-label={title} onMouseLeave={() => setHover(null)}>
          {ticks(max).map((tick) => (
            <g key={tick}>
              <line x1={PAD.left} x2={W - PAD.right} y1={y(tick)} y2={y(tick)} className="grid" />
              <text x={PAD.left - 6} y={y(tick) + 4} className="axis" textAnchor="end">{num(tick)}</text>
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
              <text key={point.day} x={x(index)} y={H - 12} className="axis" textAnchor="middle">{day(point.day)}</text>
            ) : null,
          )}
          <line x1={PAD.left} x2={W - PAD.right} y1={PAD.top + innerH} y2={PAD.top + innerH} className="baseline" />
        </svg>
      )}
    </section>
  )
}

/** Tiny inline price history for a listing card. */
export function Sparkline({ values }: { values: (number | null)[] }) {
  const { t, usd } = useI18n()
  const known = values.filter((value): value is number => !!value)
  if (known.length < 2) return null
  const min = Math.min(...known)
  const max = Math.max(...known)
  const span = max - min || 1
  const points = known.map((value, index) => `${(index / (known.length - 1)) * 60},${18 - ((value - min) / span) * 16}`)
  return (
    <svg viewBox="0 0 60 20" className="spark" aria-label={`${t.priceHistory}: ${known.map(usd).join(' → ')}`} role="img">
      <polyline points={points.join(' ')} />
    </svg>
  )
}

export interface TrendPoint { label: string; value: number; tip: string }

/** One series over an ordered axis, with the hovered point read out above the plot. */
export function TrendLine({ title, points, format, fromZero = true }: {
  title: string
  points: TrendPoint[]
  format: (value: number) => string
  fromZero?: boolean
}) {
  const { t } = useI18n()
  const [hover, setHover] = useState<number | null>(null)
  const values = points.map((point) => point.value)
  const high = Math.max(...values)
  const low = fromZero ? 0 : Math.min(...values)
  const pad = fromZero ? 0 : Math.max((high - low) * 0.2, high * 0.01)
  const [bottom, top] = [low - pad, high + pad || 1]
  const left = 62
  const innerH = H - PAD.top - PAD.bottom
  const step = (W - left - PAD.right) / Math.max(points.length - 1, 1)
  const x = (index: number) => left + index * step
  const y = (value: number) => PAD.top + innerH - ((value - bottom) / (top - bottom)) * innerH
  const marks = fromZero
    ? fractionTicks(top)
    : [0, 1, 2, 3].map((part) => bottom + ((top - bottom) * part) / 3)
  const current = hover === null ? null : points[hover]
  const every = Math.ceil(points.length / 8)
  return (
    <div>
      <p className="muted small trend-read">{current ? current.tip : t.trendHint}</p>
      <svg viewBox={`0 0 ${W} ${H}`} className="plot" role="img" onMouseLeave={() => setHover(null)}
        aria-label={`${title}. ${points[0].tip}; ${points[points.length - 1].tip}`}>
        {marks.map((mark) => (
          <g key={mark}>
            <line x1={left} x2={W - PAD.right} y1={y(mark)} y2={y(mark)} className="grid" />
            <text x={left - 6} y={y(mark) + 4} className="axis" textAnchor="end">{format(mark)}</text>
          </g>
        ))}
        <polyline points={points.map((point, index) => `${x(index)},${y(point.value)}`).join(' ')} className="line" />
        {current && hover !== null && (
          <>
            <line x1={x(hover)} x2={x(hover)} y1={PAD.top} y2={PAD.top + innerH} className="crosshair" />
            <circle cx={x(hover)} cy={y(current.value)} r={4} className="dot" />
          </>
        )}
        {points.map((point, index) => (
          <rect key={point.label} x={x(index) - step / 2} y={PAD.top} width={step} height={innerH} fill="transparent"
            onMouseEnter={() => setHover(index)} onClick={() => setHover(index)} />
        ))}
        {points.map((point, index) => index % every === 0 && (
          <text key={point.label} x={x(index)} y={H - 12} className="axis" textAnchor="middle">{point.label}</text>
        ))}
      </svg>
    </div>
  )
}

/** Like `ticks`, but also for values below 1 (shares). */
function fractionTicks(max: number): number[] {
  return max > 4 ? ticks(max) : [0, 0.25, 0.5, 0.75, 1].map((part) => part * max)
}
