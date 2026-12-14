import { useMemo } from 'react'
import { EMPTY_FILTERS, groupBy, type Car, type Filters } from '../data'
import { LABELS, useI18n } from '../i18n'

interface Props {
  cars: Car[]
  filters: Filters
  onChange: (next: Filters) => void
}

/** All filters in one panel above the charts; options come from the data itself. */
export function FilterBar({ cars, filters, onChange }: Props) {
  const { t, lang, region, place } = useI18n()
  const labels = LABELS[lang]
  const set = <K extends keyof Filters>(key: K, value: Filters[K]) => {
    const next = { ...filters, [key]: value }
    // A model or city only makes sense inside its make or region.
    if (key === 'make') next.model = ''
    if (key === 'region') next.city = ''
    onChange(next)
  }

  const makes = useMemo(() => groupBy(cars, (car) => car.make), [cars])
  const models = useMemo(
    () => (filters.make ? groupBy(cars.filter((car) => car.make === filters.make), (car) => car.ms) : []),
    [cars, filters.make],
  )
  const modelLabels = useMemo(() => new Map(cars.map((car) => [car.ms, car.model])), [cars])
  const regions = useMemo(() => groupBy(cars, (car) => car.reg), [cars])
  const cities = useMemo(
    () => groupBy(filters.region ? cars.filter((car) => car.reg === filters.region) : cars, (car) => car.city),
    [cars, filters.region],
  )
  const active = Object.entries(filters).filter(([, value]) => value !== '' && value !== false).length

  return (
    <section className="card filters" aria-label={t.filters}>
      <div className="filter-grid">
        <label className="wide">
          <span>{t.search}</span>
          <input
            type="search"
            placeholder={t.searchPlaceholder}
            value={filters.query}
            maxLength={60}
            onChange={(event) => set('query', event.target.value)}
          />
        </label>
        <Select label={t.make} value={filters.make} onChange={(v) => set('make', v)}
          options={makes.map((m) => [m.key, `${place(m.label)} (${m.count})`])} />
        <Select label={t.model} value={filters.model} onChange={(v) => set('model', v)} disabled={!filters.make}
          placeholder={filters.make ? t.allModels : t.makeFirst}
          options={models.map((m) => [m.key, `${place(modelLabels.get(m.key) ?? m.key)} (${m.count})`])} />
        <Select label={t.region} value={filters.region} onChange={(v) => set('region', v)}
          options={regions.map((r) => [r.key, `${region(r.key)} (${r.count})`])} />
        <Select label={t.city} value={filters.city} onChange={(v) => set('city', v)}
          options={cities.map((c) => [c.key, `${place(c.key)} (${c.count})`])} />
        <Range label={t.year} from={filters.yearMin} to={filters.yearMax} min={1960} max={2030}
          onFrom={(v) => set('yearMin', v)} onTo={(v) => set('yearMax', v)} />
        <Range label={t.price} from={filters.priceMin} to={filters.priceMax} step={500}
          onFrom={(v) => set('priceMin', v)} onTo={(v) => set('priceMax', v)} />
        <label>
          <span>{t.kmMax}</span>
          <input type="number" inputMode="numeric" min={0} step={10000} placeholder={t.any}
            value={filters.kmMax} onChange={(event) => set('kmMax', event.target.value)} />
        </label>
        <Select label={t.fuel} value={filters.fuel} onChange={(v) => set('fuel', v)}
          options={Object.entries(labels.fuel)} />
        <Select label={t.gearbox} value={filters.gearbox} onChange={(v) => set('gearbox', v)}
          options={Object.entries(labels.gearbox)} />
        <Select label={t.body} value={filters.body} onChange={(v) => set('body', v)}
          options={Object.entries(labels.body)} />
        <Select label={t.source} value={filters.source} onChange={(v) => set('source', v as Filters['source'])}
          placeholder={t.bothSources} options={Object.entries(labels.source)} />
      </div>
      <div className="filter-foot">
        <label className="check">
          <input type="checkbox" checked={filters.noAccident} onChange={(event) => set('noAccident', event.target.checked)} />
          {t.noAccident}
        </label>
        <label className="check">
          <input type="checkbox" checked={filters.onlyDrops} onChange={(event) => set('onlyDrops', event.target.checked)} />
          {t.onlyDrops}
        </label>
        <button type="button" className="link" onClick={() => onChange(EMPTY_FILTERS)} disabled={active === 0}>
          {t.reset}{active ? ` (${active})` : ''}
        </button>
      </div>
    </section>
  )
}

interface SelectProps {
  label: string
  value: string
  options: [string, string][]
  onChange: (value: string) => void
  placeholder?: string
  disabled?: boolean
}

function Select({ label, value, options, onChange, placeholder, disabled }: SelectProps) {
  const { t } = useI18n()
  return (
    <label>
      <span>{label}</span>
      <select value={value} onChange={(event) => onChange(event.target.value)} disabled={disabled}>
        <option value="">{placeholder ?? t.all}</option>
        {options.map(([key, text]) => (
          <option key={key} value={key}>{text}</option>
        ))}
      </select>
    </label>
  )
}

interface RangeProps {
  label: string
  from: string
  to: string
  onFrom: (value: string) => void
  onTo: (value: string) => void
  min?: number
  max?: number
  step?: number
}

function Range({ label, from, to, onFrom, onTo, min = 0, max, step = 1 }: RangeProps) {
  const { t } = useI18n()
  return (
    <fieldset className="range">
      <legend>{label}</legend>
      <input type="number" inputMode="numeric" aria-label={`${label} ${t.from}`} placeholder={t.from} min={min} max={max}
        step={step} value={from} onChange={(event) => onFrom(event.target.value)} />
      <input type="number" inputMode="numeric" aria-label={`${label} ${t.to}`} placeholder={t.to} min={min} max={max}
        step={step} value={to} onChange={(event) => onTo(event.target.value)} />
    </fieldset>
  )
}
