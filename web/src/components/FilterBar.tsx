import { useMemo } from 'react'
import { EMPTY_FILTERS, LABELS, groupBy, type Car, type Filters } from '../data'

interface Props {
  cars: Car[]
  filters: Filters
  onChange: (next: Filters) => void
}

/** All filters in one panel above the charts; options come from the data itself. */
export function FilterBar({ cars, filters, onChange }: Props) {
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
    <section className="card filters" aria-label="Фільтри">
      <div className="filter-grid">
        <label className="wide">
          <span>Пошук</span>
          <input
            type="search"
            placeholder="Марка, модель або місто"
            value={filters.query}
            maxLength={60}
            onChange={(event) => set('query', event.target.value)}
          />
        </label>
        <Select label="Марка" value={filters.make} onChange={(v) => set('make', v)}
          options={makes.map((m) => [m.key, `${m.label} (${m.count})`])} />
        <Select label="Модель" value={filters.model} onChange={(v) => set('model', v)} disabled={!filters.make}
          placeholder={filters.make ? 'Усі моделі' : 'Спершу марка'}
          options={models.map((m) => [m.key, `${modelLabels.get(m.key) ?? m.key} (${m.count})`])} />
        <Select label="Область" value={filters.region} onChange={(v) => set('region', v)}
          options={regions.map((r) => [r.key, `${r.key} (${r.count})`])} />
        <Select label="Місто / село" value={filters.city} onChange={(v) => set('city', v)}
          options={cities.map((c) => [c.key, `${c.key} (${c.count})`])} />
        <Range label="Рік" from={filters.yearMin} to={filters.yearMax} min={1960} max={2030}
          onFrom={(v) => set('yearMin', v)} onTo={(v) => set('yearMax', v)} />
        <Range label="Ціна, $" from={filters.priceMin} to={filters.priceMax} step={500}
          onFrom={(v) => set('priceMin', v)} onTo={(v) => set('priceMax', v)} />
        <label>
          <span>Пробіг до, км</span>
          <input type="number" inputMode="numeric" min={0} step={10000} placeholder="будь-який"
            value={filters.kmMax} onChange={(event) => set('kmMax', event.target.value)} />
        </label>
        <Select label="Паливо" value={filters.fuel} onChange={(v) => set('fuel', v)}
          options={Object.entries(LABELS.fuel)} />
        <Select label="Коробка" value={filters.gearbox} onChange={(v) => set('gearbox', v)}
          options={Object.entries(LABELS.gearbox)} />
        <Select label="Кузов" value={filters.body} onChange={(v) => set('body', v)}
          options={Object.entries(LABELS.body)} />
        <Select label="Джерело" value={filters.source} onChange={(v) => set('source', v as Filters['source'])}
          placeholder="AUTO.RIA і OLX" options={Object.entries(LABELS.source)} />
      </div>
      <div className="filter-foot">
        <label className="check">
          <input type="checkbox" checked={filters.noAccident} onChange={(event) => set('noAccident', event.target.checked)} />
          Без позначки «після ДТП»
        </label>
        <label className="check">
          <input type="checkbox" checked={filters.onlyDrops} onChange={(event) => set('onlyDrops', event.target.checked)} />
          Тільки зі зниженою ціною
        </label>
        <button type="button" className="link" onClick={() => onChange(EMPTY_FILTERS)} disabled={active === 0}>
          Скинути фільтри{active ? ` (${active})` : ''}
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

function Select({ label, value, options, onChange, placeholder = 'Усі', disabled }: SelectProps) {
  return (
    <label>
      <span>{label}</span>
      <select value={value} onChange={(event) => onChange(event.target.value)} disabled={disabled}>
        <option value="">{placeholder}</option>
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
  return (
    <fieldset className="range">
      <legend>{label}</legend>
      <input type="number" inputMode="numeric" aria-label={`${label} від`} placeholder="від" min={min} max={max}
        step={step} value={from} onChange={(event) => onFrom(event.target.value)} />
      <input type="number" inputMode="numeric" aria-label={`${label} до`} placeholder="до" min={min} max={max}
        step={step} value={to} onChange={(event) => onTo(event.target.value)} />
    </fieldset>
  )
}
