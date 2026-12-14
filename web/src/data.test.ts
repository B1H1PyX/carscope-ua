import { describe, expect, it } from 'vitest'
import {
  EMPTY_FILTERS, applyFilters, decodeCars, filtersFromQuery, filtersToQuery, groupBy, percentile, priceBins,
  sortCars, type Car,
} from './data'

const NAMES = 'abcde'
const car = (name: string, overrides: Partial<Car> = {}): Car => ({
  i: NAMES.indexOf(name), src: 'autoria', make: 'BMW', model: 'X5', ms: 'x5', y: 2018,
  usd: 30000, km: 120000, fuel: 'diesel', eng: 3, gb: 'automatic', body: 'suv', city: 'Київ',
  reg: 'Київська', dtp: false, seen: '2026-12-10', drop: null, dup: false,
  ...overrides,
})
const name = (c: Car) => NAMES[c.i]

const cars = [
  car('a'),
  car('b', { make: 'Audi', ms: 'a6', model: 'A6', usd: 18000, y: 2014, reg: 'Львівська', city: 'Львів', src: 'olx' }),
  car('c', { usd: 7000, y: 2008, km: null, gb: 'manual', dtp: true, seen: '2026-12-12' }),
  car('d', { usd: null, drop: null }),
  car('e', { usd: 26000, drop: 2000, seen: '2026-12-11' }),
]

describe('applyFilters', () => {
  it('returns everything without filters', () => {
    expect(applyFilters(cars, EMPTY_FILTERS)).toHaveLength(5)
  })

  it('combines filters', () => {
    const ids = (f: Partial<typeof EMPTY_FILTERS>) => applyFilters(cars, { ...EMPTY_FILTERS, ...f }).map(name)
    expect(ids({ make: 'Audi' })).toEqual(['b'])
    expect(ids({ region: 'Львівська', city: 'Львів' })).toEqual(['b'])
    expect(ids({ source: 'olx' })).toEqual(['b'])
    expect(ids({ priceMin: '10000', priceMax: '27000' })).toEqual(['b', 'e'])
    expect(ids({ yearMax: '2010' })).toEqual(['c'])
    expect(ids({ kmMax: '150000' })).toEqual(['a', 'b', 'd', 'e'])
    expect(ids({ noAccident: true })).toEqual(['a', 'b', 'd', 'e'])
    expect(ids({ onlyDrops: true })).toEqual(['e'])
    expect(ids({ gearbox: 'manual' })).toEqual(['c'])
    expect(ids({ query: 'львів' })).toEqual(['b'])
  })
})

describe('sorting and stats', () => {
  it('sorts with unknown prices last', () => {
    expect(sortCars(cars, 'price').map(name)).toEqual(['c', 'b', 'e', 'a', 'd'])
    expect(name(sortCars(cars, '-price')[0])).toBe('a')
    expect(name(sortCars(cars, 'new')[0])).toBe('c')
    expect(name(sortCars(cars, 'drop')[0])).toBe('e')
  })

  it('computes percentiles and groups', () => {
    expect(percentile([], 0.5)).toBeNull()
    expect(percentile([1, 2, 3, 4], 0.5)).toBe(2.5)
    const groups = groupBy(cars, (c) => c.make)
    expect(groups[0]).toEqual({ key: 'BMW', label: 'BMW', count: 4, median: 26000 })
    expect(groups[1].key).toBe('Audi')
  })

  it('bins prices on round steps', () => {
    const bins = priceBins(cars, 5)
    expect(bins[0].from).toBe(0)
    expect(bins.reduce((sum, bin) => sum + bin.count, 0)).toBe(4)
    expect(new Set(bins.map((bin) => bin.to - bin.from)).size).toBe(1)
    expect(priceBins([])).toEqual([])
  })
})

describe('decodeCars', () => {
  it('rebuilds cars from columns and lookup lists', () => {
    const [first, second] = decodeCars({
      count: 2, epoch: '2026-12-01', detail_chunk: 1000, sources: ['autoria', 'olx'],
      makes: ['BMW', 'ВАЗ'], models: ['X5', '2107'], model_slugs: ['x5', '2107'], cities: ['Львів'],
      regions: ['Львівська'], fuels: ['petrol', 'diesel'], gearboxes: ['manual', 'automatic'], bodies: ['sedan'],
      url_prefixes: {},
      columns: {
        src: [0, 1], make: [0, 1], model: [0, 1], y: [2018, -1], usd: [30000, 1500], km: [-1, 90000],
        fuel: [1, -1], eng: [30, -1], gb: [1, 0], body: [-1, 0], city: [0, -1], reg: [0, -1],
        flags: [3, 0], seen: [13, 0], drop: [-1, 200],
      },
    })
    expect(first).toEqual({
      i: 0, src: 'autoria', make: 'BMW', model: 'X5', ms: 'x5', y: 2018, usd: 30000, km: null, fuel: 'diesel',
      eng: 3, gb: 'automatic', body: null, city: 'Львів', reg: 'Львівська', dtp: true, dup: true,
      seen: '2026-12-14', drop: null,
    })
    expect([second.src, second.make, second.y, second.dtp, second.seen, second.drop]).toEqual(
      ['olx', 'ВАЗ', null, false, '2026-12-01', 200],
    )
  })
})

describe('URL state', () => {
  it('round-trips filters', () => {
    const filters = { ...EMPTY_FILTERS, make: 'BMW', priceMax: '20000', noAccident: true }
    const query = filtersToQuery(filters)
    expect(query).toBe('?make=BMW&priceMax=20000&noAccident=1')
    expect(filtersFromQuery(query)).toEqual(filters)
    expect(filtersToQuery(EMPTY_FILTERS)).toBe('')
  })

  it('rejects junk values', () => {
    const parsed = filtersFromQuery('?priceMax=abc&source=ebay&yearMin=2015')
    expect(parsed.priceMax).toBe('')
    expect(parsed.source).toBe('')
    expect(parsed.yearMin).toBe('2015')
  })
})
