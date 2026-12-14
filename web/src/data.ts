// Data layer: the dashboard reads static files written by `carscope export` and does
// all filtering and aggregation in the browser. `cars.json` is column-oriented (see the
// exporter); it is turned into one small object per car once, on load.

export type Source = 'autoria' | 'olx'

export interface Car {
  /** Position in the export; also picks the detail file that holds link and photo. */
  i: number
  src: Source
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
  dtp: boolean
  seen: string
  drop: number | null
  dup: boolean
}

/** Link, photo and price history: fetched per detail file, only for cards on screen. */
export interface CarDetail {
  url: string
  img: string | null
  hist: (number | null)[] | null
}

interface CarsFile {
  count: number
  epoch: string
  detail_chunk: number
  sources: Source[]
  makes: string[]
  models: string[]
  model_slugs: string[]
  cities: string[]
  regions: string[]
  fuels: string[]
  gearboxes: string[]
  bodies: string[]
  url_prefixes: Partial<Record<Source, string>>
  columns: Record<
    'src' | 'make' | 'model' | 'y' | 'usd' | 'km' | 'fuel' | 'eng' | 'gb' | 'body' | 'city' | 'reg' | 'flags' | 'seen' | 'drop',
    number[]
  >
}

const DAY_MS = 86_400_000

export function decodeCars(file: CarsFile): Car[] {
  const c = file.columns
  const num = (value: number) => (value < 0 ? null : value)
  const pick = (list: string[], index: number) => (index < 0 ? null : list[index] ?? null)
  const epoch = Date.parse(`${file.epoch}T00:00:00Z`)
  // Few distinct days: format each once instead of once per car.
  const days = new Map<number, string>()
  const day = (offset: number) => {
    let text = days.get(offset)
    if (text === undefined) {
      text = new Date(epoch + offset * DAY_MS).toISOString().slice(0, 10)
      days.set(offset, text)
    }
    return text
  }
  const cars: Car[] = []
  for (let i = 0; i < file.count; i += 1) {
    const model = c.model[i]
    cars.push({
      i,
      src: file.sources[c.src[i]],
      make: file.makes[c.make[i]],
      model: file.models[model],
      ms: file.model_slugs[model],
      y: num(c.y[i]),
      usd: num(c.usd[i]),
      km: num(c.km[i]),
      fuel: pick(file.fuels, c.fuel[i]),
      eng: c.eng[i] < 0 ? null : c.eng[i] / 10,
      gb: pick(file.gearboxes, c.gb[i]),
      body: pick(file.bodies, c.body[i]),
      city: pick(file.cities, c.city[i]),
      reg: pick(file.regions, c.reg[i]),
      dtp: (c.flags[i] & 1) === 1,
      dup: (c.flags[i] & 2) === 2,
      seen: day(c.seen[i]),
      drop: num(c.drop[i]),
    })
  }
  return cars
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
  // The export is already newest first, so position breaks ties.
  new: (a, b) => (a.seen === b.seen ? a.i - b.i : a.seen < b.seen ? 1 : -1),
  price: (a, b) => (a.usd ?? Infinity) - (b.usd ?? Infinity),
  '-price': (a, b) => (b.usd ?? -Infinity) - (a.usd ?? -Infinity),
  '-year': (a, b) => (b.y ?? 0) - (a.y ?? 0),
  km: (a, b) => (a.km ?? Infinity) - (b.km ?? Infinity),
  drop: (a, b) => (b.drop ?? 0) - (a.drop ?? 0),
}

export function sortCars(cars: Car[], key: SortKey): Car[] {
  // The export is newest first and filtering keeps order, so that view needs no sort:
  // with a few hundred thousand cars this saves a noticeable pause on every change.
  if (key === 'new' && isSorted(cars, SORTERS.new)) return cars
  return [...cars].sort(SORTERS[key])
}

function isSorted(cars: Car[], compare: (a: Car, b: Car) => number): boolean {
  for (let i = 1; i < cars.length; i += 1) if (compare(cars[i - 1], cars[i]) > 0) return false
  return true
}

/** Numbers ascending, nulls and zeros dropped; typed arrays sort numbers far faster. */
export function sortedNumbers(values: Iterable<number | null>, keepZero = false): Float64Array {
  const list: number[] = []
  for (const value of values) if (value !== null && (keepZero || value !== 0)) list.push(value)
  return Float64Array.from(list).sort()
}

export function percentile(sorted: ArrayLike<number>, share: number): number | null {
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

// One collator for all sorts: localeCompare with a locale builds a new one per call.
const COLLATOR = new Intl.Collator('uk')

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
      median: percentile(Float64Array.from(prices.get(group) ?? []).sort(), 0.5),
    }))
    .sort((a, b) => b.count - a.count || COLLATOR.compare(a.label, b.label))
}

export interface Bin {
  from: number
  to: number
  count: number
}

/** Price histogram on "nice" steps, cut at the 98th percentile so supercars do not flatten it. */
export function priceBins(cars: Car[], target = 14): Bin[] {
  const prices = sortedNumbers(cars.map((car) => car.usd))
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

export interface DetailSource {
  base: string
  chunk: number
  prefixes: Partial<Record<Source, string>>
}

export async function loadData(base: string): Promise<{ cars: Car[]; market: Market; details: DetailSource }> {
  const [file, market] = await Promise.all([
    fetch(`${base}data/cars.json`).then(checked<CarsFile>),
    fetch(`${base}data/market.json`).then(checked<Market>),
  ])
  return {
    cars: decodeCars(file),
    market,
    details: { base: `${base}data/details/`, chunk: file.detail_chunk, prefixes: file.url_prefixes },
  }
}

const detailFiles = new Map<string, Promise<[string, string | null, (number | null)[] | null][]>>()

/** Details of one car; each detail file is downloaded once and shared by all its cards. */
export async function loadDetail(source: DetailSource, car: Car): Promise<CarDetail | null> {
  const url = `${source.base}${Math.floor(car.i / source.chunk)}.json`
  let file = detailFiles.get(url)
  if (!file) {
    file = fetch(url).then(checked<[string, string | null, (number | null)[] | null][]>)
    // A failed download should be retried on the next render, not cached.
    file.catch(() => detailFiles.delete(url))
    detailFiles.set(url, file)
  }
  const row = (await file)[car.i % source.chunk]
  if (!row) return null
  const [path, img, hist] = row
  return { url: /^https?:/.test(path) ? path : `${source.prefixes[car.src] ?? ''}${path}`, img, hist }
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
