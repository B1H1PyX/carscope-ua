import { useEffect, useMemo, useState } from 'react'
import { loadDetail, sortCars, type Car, type CarDetail, type DetailSource, type SortKey } from '../data'
import { useI18n } from '../i18n'
import { Sparkline } from './Charts'

const PAGE = 24

const SORT_KEYS: SortKey[] = ['new', 'price', '-price', '-year', 'km', 'drop']

export function Listings({ cars, details }: { cars: Car[]; details: DetailSource }) {
  const { t, num } = useI18n()
  const [sort, setSort] = useState<SortKey>('new')
  const [shown, setShown] = useState(PAGE)
  const sorted = useMemo(() => sortCars(cars, sort), [cars, sort])
  return (
    <section className="listings" aria-label={t.listingsTitle}>
      <header className="listings-head">
        <h2>{t.listingsTitle} <span className="muted">{num(cars.length)}</span></h2>
        <label className="inline">
          <span>{t.sort}</span>
          <select value={sort} onChange={(event) => { setSort(event.target.value as SortKey); setShown(PAGE) }}>
            {SORT_KEYS.map((key) => <option key={key} value={key}>{t.sorts[key]}</option>)}
          </select>
        </label>
      </header>
      {cars.length === 0 ? (
        <p className="card empty">{t.nothingFound}</p>
      ) : (
        <ul className="grid">
          {sorted.slice(0, shown).map((car) => <CarCard key={car.i} car={car} details={details} />)}
        </ul>
      )}
      {shown < sorted.length && (
        <button type="button" className="more" onClick={() => setShown((value) => value + PAGE)}>
          {t.showMore(Math.min(PAGE, sorted.length - shown), num(sorted.length - shown))}
        </button>
      )}
    </section>
  )
}

function CarCard({ car, details }: { car: Car; details: DetailSource }) {
  const [detail, setDetail] = useState<CarDetail | null>(null)
  useEffect(() => {
    let alive = true
    loadDetail(details, car).then((value) => alive && setDetail(value)).catch(() => {})
    return () => { alive = false }
  }, [details, car])
  const { t, usd, km, label, region, place } = useI18n()
  const facts = [
    km(car.km),
    car.fuel ? label('fuel', car.fuel) + (car.eng ? `, ${car.eng} ${t.litres}` : '') : null,
    car.gb ? label('gearbox', car.gb) : null,
    car.body ? label('body', car.body) : null,
  ].filter(Boolean)
  return (
    <li className="car card">
      <a href={detail?.url} target="_blank" rel="noopener noreferrer nofollow" className="car-link">
        <div className="car-photo">
          {detail?.img ? <img src={detail.img} alt="" loading="lazy" referrerPolicy="no-referrer" />
            : detail && <span className="muted">{t.noPhoto}</span>}
          <span className={`badge src-${car.src}`}>{label('source', car.src)}</span>
        </div>
        <div className="car-body">
          <h3>{place(car.make)} {place(car.model)} {car.y && <span className="muted">{car.y}</span>}</h3>
          <p className="price">
            {usd(car.usd)}
            {car.drop && <span className="drop" title={t.dropTitle}>-{usd(car.drop)}</span>}
            {detail?.hist && <Sparkline values={detail.hist} />}
          </p>
          <p className="facts">{facts.join(' · ')}</p>
          <p className="place muted">{[car.city && place(car.city), car.reg && `${region(car.reg)} ${t.oblast}`].filter(Boolean).join(', ') || t.cityUnknown}</p>
          <p className="tags">
            {car.dtp && <span className="tag warn">{t.accident}</span>}
            {car.dup && <span className="tag" title={t.onBothSitesTitle}>{t.onBothSites}</span>}
          </p>
        </div>
      </a>
    </li>
  )
}
