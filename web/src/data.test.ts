import { describe, expect, it } from 'vitest'
import {
  EMPTY_FILTERS, applyFilters, filtersFromQuery, filtersToQuery, groupBy, percentile, priceBins, sortCars,
  type Car,
} from './data'

const car = (id: string, overrides: Partial<Car> = {}): Car => ({
  id, src: 'autoria', url: `https://example.test/${id}`, make: 'BMW', model: 'X5', ms: 'x5', y: 2018,
  usd: 30000, km: 120000, fuel: 'diesel', eng: 3, gb: 'automatic', body: 'suv', city: 'Київ',
  reg: 'Київська', dtp: null, img: null, seen: '2026-12-10', drop: null, hist: null, dup: null,
  ...overrides,
})

const cars = [
  car('a'),
  car('b', { make: 'Audi', ms: 'a6', model: 'A6', usd: 18000, y: 2014, reg: 'Львівська', city: 'Львів', src: 'olx' }),
  car('c', { usd: 7000, y: 2008, km: null, gb: 'manual', dtp: true, seen: '2026-12-12' }),
  car('d', { usd: null, drop: null }),
  car('e', { usd: 26000, drop: 2000, hist: [28000, 26000], seen: '2026-12-11' }),
]

describe('applyFilters', () => {
  it('returns everything without filters', () => {
    expect(applyFilters(cars, EMPTY_FILTERS)).toHaveLength(5)
  })

  it('combines filters', () => {
    const ids = (f: Partial<typeof EMPTY_FILTERS>) => applyFilters(cars, { ...EMPTY_FILTERS, ...f }).map((c) => c.id)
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
    expect(sortCars(cars, 'price').map((c) => c.id)).toEqual(['c', 'b', 'e', 'a', 'd'])
    expect(sortCars(cars, '-price')[0].id).toBe('a')
    expect(sortCars(cars, 'new')[0].id).toBe('c')
    expect(sortCars(cars, 'drop')[0].id).toBe('e')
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
