import { useDeferredValue, useEffect, useMemo, useState, type ReactNode } from 'react'
import { BarList, DailyLine, Histogram, formatDay } from './components/Charts'
import { FilterBar } from './components/FilterBar'
import { Listings } from './components/Listings'
import {
  LABELS, applyFilters, loadData, filtersFromQuery, filtersToQuery, formatUsd, groupBy, percentile, priceBins,
  type Car, type Filters, type Market,
} from './data'

const REPO_URL = 'https://github.com/B1H1PyX/carscope-ua'

type State =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; cars: Car[]; market: Market }

export default function App() {
  const [state, setState] = useState<State>({ status: 'loading' })
  const [filters, setFilters] = useState<Filters>(() => filtersFromQuery(window.location.search))
  // Filtering thousands of rows on each keystroke is cheap, but deferring keeps typing smooth.
  const deferred = useDeferredValue(filters)

  useEffect(() => {
    let alive = true
    loadData(import.meta.env.BASE_URL)
      .then((data) => alive && setState({ status: 'ready', ...data }))
      .catch((error: unknown) => alive && setState({ status: 'error', message: String(error) }))
    return () => { alive = false }
  }, [])

  useEffect(() => {
    const query = filtersToQuery(filters)
    if (query !== window.location.search) window.history.replaceState(null, '', `${window.location.pathname}${query}`)
  }, [filters])

  const cars = state.status === 'ready' ? state.cars : []
  const filtered = useMemo(() => applyFilters(cars, deferred), [cars, deferred])

  if (state.status === 'loading') return <Shell><p className="card empty">Завантажуємо дані…</p></Shell>
  if (state.status === 'error') {
    return <Shell><p className="card empty">Не вдалося завантажити дані: {state.message}</p></Shell>
  }

  return (
    <Shell market={state.market}>
      <FilterBar cars={cars} filters={filters} onChange={setFilters} />
      <Summary cars={filtered} total={cars.length} />
      <Charts cars={filtered} filters={filters} onFilters={setFilters} />
      <Listings cars={filtered} />
      <About market={state.market} />
    </Shell>
  )
}

function Shell({ children, market }: { children: ReactNode; market?: Market }) {
  return (
    <>
      <header className="top">
        <div className="wrap top-inner">
          <a className="brand" href={import.meta.env.BASE_URL}>
            <span className="logo" aria-hidden="true">◆</span> CarScope <span className="muted">UA</span>
          </a>
          <p className="muted small">
            Ринок вживаних авто за даними AUTO.RIA та OLX
            {market && <> · оновлено {new Date(market.generated_at).toLocaleString('uk-UA', { dateStyle: 'medium', timeStyle: 'short' })}</>}
          </p>
          <a className="gh" href={REPO_URL} target="_blank" rel="noopener noreferrer">GitHub</a>
        </div>
      </header>
      <main className="wrap">{children}</main>
      <footer className="wrap foot muted small">
        Дані зібрано з публічних сторінок пошуку з дотриманням robots.txt. Імена й телефони продавців, номерні
        знаки та VIN не зберігаються. Ціни в USD за курсом НБУ. Це навчальний проєкт, не пов'язаний з AUTO.RIA чи OLX.
      </footer>
    </>
  )
}

function Summary({ cars, total }: { cars: Car[]; total: number }) {
  const prices = cars.map((car) => car.usd).filter((p): p is number => !!p).sort((a, b) => a - b)
  const km = cars.map((car) => car.km).filter((v): v is number => v !== null).sort((a, b) => a - b)
  const years = cars.map((car) => car.y).filter((v): v is number => v !== null).sort((a, b) => a - b)
  const drops = cars.filter((car) => car.drop).length
  const tiles: [string, string, string?][] = [
    ['Оголошень', cars.length.toLocaleString('uk-UA'), cars.length === total ? 'усі активні' : `з ${total.toLocaleString('uk-UA')}`],
    ['Медіанна ціна', formatUsd(percentile(prices, 0.5)), prices.length ? `половина між ${formatUsd(percentile(prices, 0.25))} і ${formatUsd(percentile(prices, 0.75))}` : undefined],
    ['Медіанний пробіг', km.length ? `${Math.round((percentile(km, 0.5) ?? 0) / 1000)} тис. км` : '-'],
    ['Медіанний рік', years.length ? String(Math.round(percentile(years, 0.5) ?? 0)) : '-'],
    ['Знизили ціну', drops.toLocaleString('uk-UA'), 'відколи ми їх уперше побачили'],
  ]
  return (
    <section className="tiles" aria-label="Підсумок">
      {tiles.map(([label, value, note]) => (
        <div className="card tile" key={label}>
          <p className="muted small">{label}</p>
          <p className="tile-value">{value}</p>
          {note && <p className="muted small">{note}</p>}
        </div>
      ))}
    </section>
  )
}

interface ChartsProps {
  cars: Car[]
  filters: Filters
  onFilters: (next: Filters) => void
}

function Charts({ cars, filters, onFilters }: ChartsProps) {
  const byMake = useMemo(() => groupBy(cars, (car) => car.make), [cars])
  const byModel = useMemo(() => groupBy(cars, (car) => `${car.make}|${car.ms}`, (key) => {
    const car = cars.find((c) => `${c.make}|${c.ms}` === key)
    return car ? `${car.make} ${car.model}` : key
  }), [cars])
  const byRegion = useMemo(() => groupBy(cars, (car) => car.reg), [cars])
  const byCity = useMemo(() => groupBy(cars, (car) => car.city), [cars])
  const byBody = useMemo(() => groupBy(cars, (car) => car.body, (key) => LABELS.body[key] ?? key), [cars])
  const byFuel = useMemo(() => groupBy(cars, (car) => car.fuel, (key) => LABELS.fuel[key] ?? key), [cars])
  const byYear = useMemo(
    () => groupBy(cars, (car) => (car.y ? String(car.y) : null)).sort((a, b) => b.key.localeCompare(a.key)),
    [cars],
  )
  const daily = useMemo(() => {
    const counts = new Map<string, number>()
    for (const car of cars) counts.set(car.seen, (counts.get(car.seen) ?? 0) + 1)
    return [...counts.entries()].sort(([a], [b]) => a.localeCompare(b)).slice(-60).map(([day, count]) => ({ day, count }))
  }, [cars])

  const pick = (key: keyof Filters) => (value: string) =>
    onFilters({ ...filters, [key]: filters[key] === value ? '' : value, ...(key === 'region' ? { city: '' } : {}), ...(key === 'make' ? { model: '' } : {}) })

  return (
    <div className="charts">
      {filters.make ? (
        <BarList title={`Моделі ${filters.make}: медіанна ціна`} rows={byModel} value="median" note="Найпоширеніші моделі в поточній вибірці" />
      ) : (
        <BarList title="Медіанна ціна за марками" rows={byMake} value="median" onPick={pick('make')}
          note="12 найпоширеніших марок. Натисніть, щоб відфільтрувати" />
      )}
      <Histogram bins={priceBins(cars)} title="Розподіл цін, $" />
      {filters.region ? (
        <BarList title={`Міста і села: ${filters.region} обл.`} rows={byCity} value="count" active={filters.city}
          onPick={pick('city')} note="Кількість оголошень. Натисніть місто, щоб побачити лише його" />
      ) : (
        <BarList title="Оголошень за областями" rows={byRegion} value="count" limit={25} active={filters.region}
          onPick={pick('region')} note="Натисніть область, щоб перейти до її міст і сіл" />
      )}
      <BarList title="Медіанна ціна за роком випуску" rows={byYear} value="median" limit={15} note="Останні 15 років випуску у вибірці" />
      <BarList title="Паливо" rows={byFuel} value="count" onPick={pick('fuel')} active={filters.fuel} />
      {daily.length >= 3 ? (
        <DailyLine points={daily} title="Нові оголошення за днями" />
      ) : (
        // A daily trend needs a few days of history; until then show body types instead.
        <BarList title="Тип кузова" rows={byBody} value="count" onPick={pick('body')} active={filters.body} />
      )}
    </div>
  )
}

function About({ market }: { market: Market }) {
  const runs = market.runs.slice(0, 6)
  return (
    <section className="card about">
      <h2>Як це працює</h2>
      <p>
        Щодня GitHub Actions запускає збирач: він читає нові оголошення з пошуку AUTO.RIA та OLX, зводить їх до
        однієї схеми (марка, модель, рік, пробіг, паливо, коробка, кузов, місто, область), перераховує ціни в долари
        за курсом НБУ і записує щоденну історію ціни кожного авто. Оголошення, якого не було видно 4 дні, вважається
        проданим. Однакові авто на двох сайтах позначаються, але не зливаються.
      </p>
      <p className="muted small">
        Схоже на обох сайтах: {market.cross_posted.toLocaleString('uk-UA')} оголош. · версія {market.version} ·{' '}
        <a href={REPO_URL} target="_blank" rel="noopener noreferrer">код і документація</a>
      </p>
      {runs.length > 0 && (
        <div className="table-scroll">
        <table className="runs">
          <caption className="muted small">Останні запуски збирача</caption>
          <thead><tr><th>Коли</th><th>Джерело</th><th>Сторінок</th><th>Побачено</th><th>Нових</th><th>Зміна ціни</th></tr></thead>
          <tbody>
            {runs.map((run) => (
              <tr key={`${run.source}-${run.started_at}`}>
                <td>{formatDay(run.started_at.slice(0, 10))}, {run.started_at.slice(11, 16)} UTC</td>
                <td>{LABELS.source[run.source]}</td>
                <td>{run.pages_ok}{run.pages_failed ? ` (+${run.pages_failed} помил.)` : ''}</td>
                <td>{run.seen.toLocaleString('uk-UA')}</td>
                <td>{run.created.toLocaleString('uk-UA')}</td>
                <td>{run.price_changes.toLocaleString('uk-UA')}</td>
              </tr>
            ))}
          </tbody>
        </table>
        </div>
      )}
    </section>
  )
}
