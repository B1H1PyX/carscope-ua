import { useState } from 'react'
import { LABELS, formatKm, formatUsd, sortCars, type Car, type SortKey } from '../data'
import { Sparkline } from './Charts'

const PAGE = 24

const SORTS: [SortKey, string][] = [
  ['new', 'Спершу нові'],
  ['price', 'Дешевші'],
  ['-price', 'Дорожчі'],
  ['-year', 'Новіші за роком'],
  ['km', 'Менший пробіг'],
  ['drop', 'Найбільше зниження ціни'],
]

export function Listings({ cars }: { cars: Car[] }) {
  const [sort, setSort] = useState<SortKey>('new')
  const [shown, setShown] = useState(PAGE)
  const sorted = sortCars(cars, sort)
  return (
    <section className="listings" aria-label="Оголошення">
      <header className="listings-head">
        <h2>Оголошення <span className="muted">{cars.length.toLocaleString('uk-UA')}</span></h2>
        <label className="inline">
          <span>Сортування</span>
          <select value={sort} onChange={(event) => { setSort(event.target.value as SortKey); setShown(PAGE) }}>
            {SORTS.map(([key, text]) => <option key={key} value={key}>{text}</option>)}
          </select>
        </label>
      </header>
      {cars.length === 0 ? (
        <p className="card empty">Під ці фільтри нічого не знайшлося. Спробуйте розширити діапазон ціни або року.</p>
      ) : (
        <ul className="grid">
          {sorted.slice(0, shown).map((car) => <CarCard key={car.id} car={car} />)}
        </ul>
      )}
      {shown < sorted.length && (
        <button type="button" className="more" onClick={() => setShown((value) => value + PAGE)}>
          Показати ще {Math.min(PAGE, sorted.length - shown)} з {(sorted.length - shown).toLocaleString('uk-UA')}
        </button>
      )}
    </section>
  )
}

function CarCard({ car }: { car: Car }) {
  const facts = [
    formatKm(car.km),
    car.fuel ? LABELS.fuel[car.fuel] + (car.eng ? `, ${car.eng} л` : '') : null,
    car.gb ? LABELS.gearbox[car.gb] : null,
    car.body ? LABELS.body[car.body] : null,
  ].filter(Boolean)
  return (
    <li className="car card">
      <a href={car.url} target="_blank" rel="noopener noreferrer nofollow" className="car-link">
        <div className="car-photo">
          {car.img ? <img src={car.img} alt="" loading="lazy" referrerPolicy="no-referrer" /> : <span className="muted">без фото</span>}
          <span className={`badge src-${car.src}`}>{LABELS.source[car.src]}</span>
        </div>
        <div className="car-body">
          <h3>{car.make} {car.model} {car.y && <span className="muted">{car.y}</span>}</h3>
          <p className="price">
            {formatUsd(car.usd)}
            {car.drop && <span className="drop" title="Знижено з моменту, коли ми вперше побачили оголошення">-{formatUsd(car.drop)}</span>}
            {car.hist && <Sparkline values={car.hist} />}
          </p>
          <p className="facts">{facts.join(' · ')}</p>
          <p className="place muted">{[car.city, car.reg && `${car.reg} обл.`].filter(Boolean).join(', ') || 'місто не вказано'}</p>
          <p className="tags">
            {car.dtp && <span className="tag warn">після ДТП</span>}
            {car.dup && <span className="tag" title="Схоже, це те саме авто на обох сайтах">є на обох сайтах</span>}
          </p>
        </div>
      </a>
    </li>
  )
}
