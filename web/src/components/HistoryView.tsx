import { useEffect, useMemo, useState } from 'react'
import { findModel, loadHistory, modelKey, rankByLoss, type History, type ModelHistory } from '../history'
import { useI18n } from '../i18n'
import { TrendLine } from './Charts'

const LIST_SIZE = 8
// One point is not a trend.
const MIN_WEEKS = 3

export function HistoryView() {
  const { t } = useI18n()
  const [history, setHistory] = useState<History | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    let alive = true
    loadHistory(import.meta.env.BASE_URL)
      .then((data) => alive && setHistory(data))
      .catch((reason: unknown) => alive && setError(String(reason)))
    return () => { alive = false }
  }, [])

  if (error) return <p className="card empty">{t.loadError} {error}</p>
  if (!history) return <p className="card empty">{t.loading}</p>
  return (
    <>
      <Depreciation models={history.models} />
      <Ranking models={history.models} />
      <div className="charts">
        <PriceLevel history={history} />
        <Lifetimes history={history} />
      </div>
    </>
  )
}

function Depreciation({ models }: { models: ModelHistory[] }) {
  const { t, num, usd, place, percent } = useI18n()
  const [key, setKey] = useState('')
  const sorted = useMemo(
    () => [...models].sort((a, b) => `${a.make} ${a.model}`.localeCompare(`${b.make} ${b.model}`)), [models])
  const model = findModel(models, key)
  if (!model) return <p className="card empty">{t.noData}</p>
  const name = place(`${model.make} ${model.model}`)
  return (
    <section className="card history-main">
      <div className="history-head">
        <h2>{t.depreciation}</h2>
        <label className="inline">{t.model}
          <select value={modelKey(model)} onChange={(event) => setKey(event.target.value)}>
            {sorted.map((item) => (
              <option key={modelKey(item)} value={modelKey(item)}>{place(`${item.make} ${item.model}`)}</option>
            ))}
          </select>
        </label>
      </div>
      <p className="history-fact"><b>{percent(model.loss)}</b> {t.lossText(name)}</p>
      {model.days !== null && <p>{t.modelDays(num(model.days))}</p>}
      <TrendLine
        title={t.priceByAge}
        points={model.years.map(([year, price, ads]) => ({
          label: String(year), value: price, tip: `${year}: ${usd(price)} (${num(ads)} ${t.ads})`,
        }))}
        format={usd}
      />
      <p className="muted small">{t.depreciationNote}</p>
    </section>
  )
}

function Ranking({ models }: { models: ModelHistory[] }) {
  const { t } = useI18n()
  const ranked = useMemo(() => rankByLoss(models), [models])
  if (ranked.length < LIST_SIZE * 2) return null
  return (
    <div className="charts">
      <LossList title={t.keepValue} models={ranked.slice(0, LIST_SIZE)} />
      <LossList title={t.loseValue} models={ranked.slice(-LIST_SIZE).reverse()} />
    </div>
  )
}

function LossList({ title, models }: { title: string; models: ModelHistory[] }) {
  const { t, place, percent } = useI18n()
  const max = 0.16
  return (
    <section className="card chart">
      <header className="chart-head"><h3>{title}</h3><p className="muted small">{t.lossListNote}</p></header>
      <ol className="bars">
        {models.map((model) => (
          <li key={modelKey(model)}>
            <div className="bar-row">
              <span className="bar-label">{place(`${model.make} ${model.model}`)}</span>
              <span className="bar-track" aria-hidden="true">
                <span className="bar-fill" style={{ width: `${Math.min(100, Math.max(2, (model.loss / max) * 100))}%` }} />
              </span>
              <span className="bar-value">{percent(model.loss)}</span>
            </div>
          </li>
        ))}
      </ol>
    </section>
  )
}

function PriceLevel({ history }: { history: History }) {
  const { t, day, percent } = useI18n()
  const { index, cuts } = history
  return (
    <section className="card chart">
      <header className="chart-head"><h3>{t.priceIndex}</h3><p className="muted small">{t.priceIndexNote}</p></header>
      {index.length >= MIN_WEEKS ? (
        <TrendLine
          title={t.priceIndex}
          fromZero={false}
          points={index.map(({ week, level }) => ({ label: day(week), value: level, tip: `${day(week)}: ${level.toFixed(1)}` }))}
          format={(value) => value.toFixed(1)}
        />
      ) : <p className="collecting">{t.collectingIndex(day(history.since))}</p>}
      <p className="small">{t.cutsText(percent(cuts.share), percent(cuts.median))}</p>
    </section>
  )
}

function Lifetimes({ history }: { history: History }) {
  const { t, day, num, label, percent } = useI18n()
  return (
    <section className="card chart">
      <header className="chart-head"><h3>{t.lifetime}</h3><p className="muted small">{t.lifetimeNote}</p></header>
      {history.lifetimes.length === 0 && <p className="collecting">{t.collectingLifetime(day(history.since))}</p>}
      {history.lifetimes.map((item) => (
        <div key={item.source}>
          <p><b>{label('source', item.source)}:</b> {item.median_days === null ? t.lifetimeLong(num(item.on_sale.length - 1)) : t.lifetimeMedian(num(item.median_days))}</p>
          <TrendLine
            title={`${t.lifetime}, ${label('source', item.source)}`}
            points={item.on_sale.map((share, age) => ({ label: String(age), value: share, tip: t.lifetimeTip(num(age), percent(share)) }))}
            format={(value) => percent(value)}
          />
        </div>
      ))}
    </section>
  )
}
