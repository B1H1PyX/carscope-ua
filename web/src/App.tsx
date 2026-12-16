import { useDeferredValue, useEffect, useMemo, useState, type ReactNode } from 'react'
import { BarList, DailyLine, Histogram } from './components/Charts'
import { FilterBar } from './components/FilterBar'
import { HistoryView } from './components/HistoryView'
import { Listings } from './components/Listings'
import {
  applyFilters, loadData, sortedNumbers, filtersFromQuery, filtersToQuery, groupBy, percentile, priceBins,
  type Car, type DetailSource, type Filters, type Market,
} from './data'
import { I18nContext, LANG_KEY, detectLang, makeI18n, useI18n, type Lang } from './i18n'

const REPO_URL = 'https://github.com/B1H1PyX/carscope-ua'

type View = 'market' | 'history'

type State =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; cars: Car[]; market: Market; details: DetailSource }

function readStoredLang(): string | null {
  try { return window.localStorage.getItem(LANG_KEY) } catch { return null }
}

export default function App() {
  const [lang, setLangState] = useState<Lang>(() =>
    detectLang(window.location.search, readStoredLang(), navigator.language))
  const i18n = useMemo(() => makeI18n(lang, setLangState), [lang])

  useEffect(() => {
    // Saving here also keeps a one-off ?lang=en link in effect after the URL is rewritten.
    try { window.localStorage.setItem(LANG_KEY, lang) } catch { /* private mode: keep it for this visit */ }
    document.documentElement.lang = lang
    document.title = lang === 'en' ? 'CarScope UA - used-car market' : 'CarScope UA - ринок вживаних авто'
  }, [lang])

  return <I18nContext.Provider value={i18n}><Dashboard /></I18nContext.Provider>
}

function Dashboard() {
  const { t } = useI18n()
  const [state, setState] = useState<State>({ status: 'loading' })
  const [filters, setFilters] = useState<Filters>(() => filtersFromQuery(window.location.search))
  const [view, setView] = useState<View>(() => (window.location.hash === '#history' ? 'history' : 'market'))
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
    if (query !== window.location.search) window.history.replaceState(null, '', `${window.location.pathname}${query}${window.location.hash}`)
  }, [filters])

  const open = (next: View) => {
    setView(next)
    window.history.replaceState(null, '', `${window.location.pathname}${window.location.search}${next === 'history' ? '#history' : ''}`)
    window.scrollTo(0, 0)
  }

  const cars = state.status === 'ready' ? state.cars : []
  const filtered = useMemo(() => applyFilters(cars, deferred), [cars, deferred])

  if (state.status === 'loading') return <Shell><p className="card empty">{t.loading}</p></Shell>
  if (state.status === 'error') {
    return <Shell><p className="card empty">{t.loadError} {state.message}</p></Shell>
  }

  return (
    <Shell market={state.market} tabs={<Tabs view={view} onOpen={open} />}>
      {view === 'history' ? <HistoryView /> : (
        <>
          <FilterBar cars={cars} filters={filters} onChange={setFilters} />
          <Summary cars={filtered} total={cars.length} />
          <Charts cars={filtered} filters={filters} onFilters={setFilters} />
          <Listings cars={filtered} details={state.details} />
        </>
      )}
      <About market={state.market} />
    </Shell>
  )
}

function Tabs({ view, onOpen }: { view: View; onOpen: (view: View) => void }) {
  const { t } = useI18n()
  return (
    <nav className="wrap tabs">
      {(['market', 'history'] as const).map((name) => (
        <button key={name} type="button" aria-current={view === name ? 'page' : undefined} onClick={() => onOpen(name)}>{t.tabs[name]}</button>
      ))}
    </nav>
  )
}

function Shell({ children, market, tabs }: { children: ReactNode; market?: Market; tabs?: ReactNode }) {
  const { t, lang, locale, setLang } = useI18n()
  return (
    <>
      <header className="top">
        <div className="wrap top-inner">
          <a className="brand" href={import.meta.env.BASE_URL}>
            <span className="logo" aria-hidden="true">◆</span> CarScope <span className="muted">UA</span>
          </a>
          <p className="muted small">
            {t.tagline}
            {market && <> · {t.updated} {new Date(market.generated_at).toLocaleString(locale, { dateStyle: 'medium', timeStyle: 'short' })}</>}
          </p>
          <button type="button" className="lang" lang={lang === 'en' ? 'uk' : 'en'}
            onClick={() => setLang(lang === 'en' ? 'uk' : 'en')}>{t.langSwitch}</button>
          <a className="gh" href={REPO_URL} target="_blank" rel="noopener noreferrer">GitHub</a>
        </div>
        {tabs}
      </header>
      <main className="wrap">{children}</main>
      <footer className="wrap foot muted small">
        {t.footer}
      </footer>
    </>
  )
}

function Summary({ cars, total }: { cars: Car[]; total: number }) {
  const { t, num, usd } = useI18n()
  const prices = useMemo(() => sortedNumbers(cars.map((car) => car.usd)), [cars])
  const km = useMemo(() => sortedNumbers(cars.map((car) => car.km), true), [cars])
  const years = useMemo(() => sortedNumbers(cars.map((car) => car.y)), [cars])
  const drops = cars.filter((car) => car.drop).length
  const tiles: [string, string, string?][] = [
    [t.listings, num(cars.length), cars.length === total ? t.allActive : `${t.outOf} ${num(total)}`],
    [t.medianPrice, usd(percentile(prices, 0.5)), prices.length ? t.halfBetween(usd(percentile(prices, 0.25)), usd(percentile(prices, 0.75))) : undefined],
    [t.medianMileage, km.length ? `${num((percentile(km, 0.5) ?? 0) / 1000)} ${t.thousandKm}` : '-'],
    [t.medianYear, years.length ? String(Math.round(percentile(years, 0.5) ?? 0)) : '-'],
    [t.priceCut, num(drops), t.sinceFirstSeen],
  ]
  return (
    <section className="tiles" aria-label={t.summary}>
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
  const { t, label, region, place } = useI18n()
  const byMake = useMemo(() => groupBy(cars, (car) => car.make, place), [cars, place])
  // Only drawn once a make is picked; labels come from one pass, not a search per model.
  const byModel = useMemo(() => {
    if (!filters.make) return []
    const labels = new Map(cars.map((car) => [`${car.make}|${car.ms}`, `${car.make} ${car.model}`]))
    return groupBy(cars, (car) => `${car.make}|${car.ms}`, (key) => place(labels.get(key) ?? key))
  }, [cars, place, filters.make])
  const byRegion = useMemo(() => groupBy(cars, (car) => car.reg, region), [cars, region])
  const byCity = useMemo(() => groupBy(cars, (car) => car.city, place), [cars, place])
  const byBody = useMemo(() => groupBy(cars, (car) => car.body, (key) => label('body', key)), [cars, label])
  const byFuel = useMemo(() => groupBy(cars, (car) => car.fuel, (key) => label('fuel', key)), [cars, label])
  const byYear = useMemo(
    () => groupBy(cars, (car) => (car.y ? String(car.y) : null)).sort((a, b) => Number(b.key) - Number(a.key)),
    [cars],
  )
  const daily = useMemo(() => {
    const counts = new Map<string, number>()
    for (const car of cars) counts.set(car.seen, (counts.get(car.seen) ?? 0) + 1)
    return [...counts.entries()].sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0)).slice(-60).map(([day, count]) => ({ day, count }))
  }, [cars])

  const pick = (key: keyof Filters) => (value: string) =>
    onFilters({ ...filters, [key]: filters[key] === value ? '' : value, ...(key === 'region' ? { city: '' } : {}), ...(key === 'make' ? { model: '' } : {}) })

  return (
    <div className="charts">
      {filters.make ? (
        <BarList title={t.modelsOf(filters.make)} rows={byModel} value="median" note={t.modelsNote} />
      ) : (
        <BarList title={t.byMake} rows={byMake} value="median" onPick={pick('make')}
          note={t.byMakeNote} />
      )}
      <Histogram bins={priceBins(cars)} title={t.histogram} />
      {filters.region ? (
        <BarList title={t.citiesOf(region(filters.region))} rows={byCity} value="count" active={filters.city}
          onPick={pick('city')} note={t.citiesNote} />
      ) : (
        <BarList title={t.byRegion} rows={byRegion} value="count" limit={25} active={filters.region}
          onPick={pick('region')} note={t.byRegionNote} />
      )}
      <BarList title={t.byYear} rows={byYear} value="median" limit={15} note={t.byYearNote} />
      <BarList title={t.fuel} rows={byFuel} value="count" onPick={pick('fuel')} active={filters.fuel} />
      {daily.length >= 3 ? (
        <DailyLine points={daily} title={t.daily} />
      ) : (
        // A daily trend needs a few days of history; until then show body types instead.
        <BarList title={t.body} rows={byBody} value="count" onPick={pick('body')} active={filters.body} />
      )}
    </div>
  )
}

function About({ market }: { market: Market }) {
  const { t, num, day, label } = useI18n()
  const runs = market.runs.slice(0, 6)
  return (
    <section className="card about">
      <h2>{t.howItWorks}</h2>
      <p>
        {t.aboutText}
      </p>
      <p className="muted small">
        {t.crossPosted}: {num(market.cross_posted)} {t.ads} · {t.version} {market.version} ·{' '}
        <a href={REPO_URL} target="_blank" rel="noopener noreferrer">{t.codeAndDocs}</a>
      </p>
      {runs.length > 0 && (
        <div className="table-scroll">
        <table className="runs">
          <caption className="muted small">{t.runsCaption}</caption>
          <thead><tr>{t.runsHead.map((head) => <th key={head}>{head}</th>)}</tr></thead>
          <tbody>
            {runs.map((run) => (
              <tr key={`${run.source}-${run.started_at}`}>
                <td>{day(run.started_at.slice(0, 10))}, {run.started_at.slice(11, 16)} UTC</td>
                <td>{label('source', run.source)}</td>
                <td>{run.pages_ok}{run.pages_failed ? ` (+${run.pages_failed} ${t.errors})` : ''}</td>
                <td>{num(run.seen)}</td>
                <td>{num(run.created)}</td>
                <td>{num(run.price_changes)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        </div>
      )}
    </section>
  )
}
