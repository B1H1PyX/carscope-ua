// Data layer: the dashboard reads two static JSON files written by `carscope export`
// and does all filtering and aggregation in the browser.

export type Source = 'autoria' | 'olx'

export interface Car {
  id: string
  src: Source
  url: string
  make: string
  model: string
  ms: string
  y: number | null
  usd: number | null
  km: number | null
  fuel: string | null
  eng: number | null
  gb: string | null
  body: string | null
  city: string | null
  reg: string | null
  dtp: boolean | null
  img: string | null
  seen: string
  drop: number | null
  hist: (number | null)[] | null
  dup: boolean | null
}

export interface Run {
  source: Source
  started_at: string
  pages_ok: number
  pages_failed: number
  seen: number
  created: number
  price_changes: number
}

export interface Market {
  total: number
  by_source: Partial<Record<Source, number>>
  new_per_day: { day: string; count: number }[]
  runs: Run[]
  generated_at: string
  version: string
  cross_posted: number
}

export interface Filters {
  make: string
  model: string
  region: string
  city: string
  source: '' | Source
  fuel: string
  gearbox: string
  body: string
  yearMin: string
  yearMax: string
  priceMin: string
  priceMax: string
  kmMax: string
  noAccident: boolean
  onlyDrops: boolean
  query: string
}

export const EMPTY_FILTERS: Filters = {
  make: '', model: '', region: '', city: '', source: '', fuel: '', gearbox: '', body: '',
  yearMin: '', yearMax: '', priceMin: '', priceMax: '', kmMax: '', noAccident: false,
  onlyDrops: false, query: '',
}

export type SortKey = 'new' | 'price' | '-price' | '-year' | 'km' | 'drop'

export const LABELS = {
  source: { autoria: 'AUTO.RIA', olx: 'OLX' } as Record<string, string>,
  fuel: {
    petrol: 'Бензин', diesel: 'Дизель', gas_petrol: 'Газ / бензин', hybrid: 'Гібрид',
    electric: 'Електро', other: 'Інше',
  } as Record<string, string>,
  gearbox: { manual: 'Механіка', automatic: 'Автомат' } as Record<string, string>,
  body: {
    sedan: 'Седан', hatchback: 'Хетчбек', wagon: 'Універсал', suv: 'Позашляховик / кросовер',
    minivan: 'Мінівен', coupe: 'Купе', convertible: 'Кабріолет', pickup: 'Пікап', van: 'Фургон',
    other: 'Інше',
  } as Record<string, string>,
}

const toNumber = (value: string): number | null => {
  if (value.trim() === '') return null
  const parsed = Number(value.replace(/\s/g, ''))
  return Number.isFinite(parsed) ? parsed : null
}

export function applyFilters(cars: Car[], f: Filters): Car[] {
  const yearMin = toNumber(f.yearMin)
  const yearMax = toNumber(f.yearMax)
  const priceMin = toNumber(f.priceMin)
  const priceMax = toNumber(f.priceMax)
  const kmMax = toNumber(f.kmMax)
  const query = f.query.trim().toLowerCase()
  return cars.filter((car) => {
    if (f.make && car.make !== f.make) return false
    if (f.model && car.ms !== f.model) return false
    if (f.region && car.reg !== f.region) return false
    if (f.city && car.city !== f.city) return false
    if (f.source && car.src !== f.source) return false
    if (f.fuel && car.fuel !== f.fuel) return false
    if (f.gearbox && car.gb !== f.gearbox) return false
    if (f.body && car.body !== f.body) return false
    // A range filter excludes cars that lack the value: "up to 100 000 km" should
    // not list cars whose mileage is unknown.
    if (yearMin !== null && (car.y === null || car.y < yearMin)) return false
    if (yearMax !== null && (car.y === null || car.y > yearMax)) return false
    if (priceMin !== null && (car.usd === null || car.usd < priceMin)) return false
    if (priceMax !== null && (car.usd === null || car.usd > priceMax)) return false
    if (kmMax !== null && (car.km === null || car.km > kmMax)) return false
    if (f.noAccident && car.dtp) return false
    if (f.onlyDrops && !car.drop) return false
    if (query && !`${car.make} ${car.model} ${car.city ?? ''}`.toLowerCase().includes(query)) return false
    return true
  })
}

const SORTERS: Record<SortKey, (a: Car, b: Car) => number> = {
  new: (a, b) => b.seen.localeCompare(a.seen) || b.id.localeCompare(a.id),
  price: (a, b) => (a.usd ?? Infinity) - (b.usd ?? Infinity),
  '-price': (a, b) => (b.usd ?? -Infinity) - (a.usd ?? -Infinity),
  '-year': (a, b) => (b.y ?? 0) - (a.y ?? 0),
  km: (a, b) => (a.km ?? Infinity) - (b.km ?? Infinity),
  drop: (a, b) => (b.drop ?? 0) - (a.drop ?? 0),
}

export function sortCars(cars: Car[], key: SortKey): Car[] {
  return [...cars].sort(SORTERS[key])
}

export function percentile(sorted: number[], share: number): number | null {
  if (sorted.length === 0) return null
  const position = (sorted.length - 1) * share
  const lower = Math.floor(position)
  const upper = Math.min(lower + 1, sorted.length - 1)
  return sorted[lower] + (sorted[upper] - sorted[lower]) * (position - lower)
}

export interface GroupStat {
  key: string
  label: string
  count: number
  median: number | null
}

/** Count and median USD price per group, biggest groups first. */
export function groupBy(
  cars: Car[],
  key: (car: Car) => string | null,
  label: (key: string) => string = (k) => k,
): GroupStat[] {
  const prices = new Map<string, number[]>()
  const counts = new Map<string, number>()
  for (const car of cars) {
    const group = key(car)
    if (group === null) continue
    counts.set(group, (counts.get(group) ?? 0) + 1)
    if (car.usd) {
      const list = prices.get(group) ?? []
      list.push(car.usd)
      prices.set(group, list)
    }
  }
  return [...counts.entries()]
    .map(([group, count]) => ({
      key: group,
      label: label(group),
      count,
      median: percentile((prices.get(group) ?? []).sort((a, b) => a - b), 0.5),
    }))
    .sort((a, b) => b.count - a.count || a.label.localeCompare(b.label, 'uk'))
}

export interface Bin {
  from: number
  to: number
  count: number
}

/** Price histogram on "nice" steps, cut at the 98th percentile so supercars do not flatten it. */
export function priceBins(cars: Car[], target = 14): Bin[] {
  const prices = cars.map((car) => car.usd).filter((p): p is number => !!p).sort((a, b) => a - b)
  if (prices.length === 0) return []
  const top = Math.max(percentile(prices, 0.98) ?? prices[prices.length - 1], 1)
  const step = niceStep(top / target)
  const bins: Bin[] = []
  for (let from = 0; from < top; from += step) bins.push({ from, to: from + step, count: 0 })
  for (const price of prices) {
    const index = Math.min(Math.floor(price / step), bins.length - 1)
    bins[index].count += 1
  }
  return bins
}

function niceStep(raw: number): number {
  const magnitude = 10 ** Math.floor(Math.log10(Math.max(raw, 1)))
  for (const factor of [1, 2, 2.5, 5, 10]) {
    if (factor * magnitude >= raw) return factor * magnitude
  }
  return 10 * magnitude
}

export const formatUsd = (value: number | null | undefined): string =>
  value === null || value === undefined ? '-' : `$${Math.round(value).toLocaleString('uk-UA')}`

export const formatKm = (value: number | null): string =>
  value === null
    ? 'пробіг не вказано'
    : value === 0
      ? 'новий'
      : `${Math.round(value / 1000).toLocaleString('uk-UA')} тис. км`

export async function loadData(base: string): Promise<{ cars: Car[]; market: Market }> {
  const [cars, market] = await Promise.all([
    fetch(`${base}data/listings.json`).then(checked<Car[]>),
    fetch(`${base}data/market.json`).then(checked<Market>),
  ])
  return { cars, market }
}

async function checked<T>(response: Response): Promise<T> {
  if (!response.ok) throw new Error(`${response.url}: HTTP ${response.status}`)
  return (await response.json()) as T
}

// Filters live in the URL so a filtered view can be shared as a link.
const NUMERIC_KEYS = new Set(['yearMin', 'yearMax', 'priceMin', 'priceMax', 'kmMax'])

export function filtersFromQuery(search: string): Filters {
  const params = new URLSearchParams(search)
  const result: Filters = { ...EMPTY_FILTERS }
  for (const key of Object.keys(EMPTY_FILTERS) as (keyof Filters)[]) {
    const value = params.get(key)
    if (value === null) continue
    if (key === 'noAccident' || key === 'onlyDrops') result[key] = value === '1'
    else if (key === 'source') result.source = value === 'autoria' || value === 'olx' ? value : ''
    else if (NUMERIC_KEYS.has(key)) result[key] = /^\d{1,9}$/.test(value) ? value : ''
    else result[key] = value.slice(0, 96)
  }
  return result
}

export function filtersToQuery(f: Filters): string {
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(f)) {
    if (value === '' || value === false) continue
    params.set(key, value === true ? '1' : String(value))
  }
  const text = params.toString()
  return text ? `?${text}` : ''
}
