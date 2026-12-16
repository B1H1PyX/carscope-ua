// Ukrainian is the default; English is a full second language. The choice is saved
// in localStorage and mirrored to <html lang>, and can be forced with ?lang=en.
import { createContext, useContext } from 'react'

export type Lang = 'uk' | 'en'

const uk = {
  tagline: 'Ринок вживаних авто за даними AUTO.RIA та OLX',
  updated: 'оновлено',
  loading: 'Завантажуємо дані…',
  loadError: 'Не вдалося завантажити дані:',
  footer:
    "Дані зібрано з публічних сторінок пошуку з дотриманням robots.txt. Імена й телефони продавців, номерні знаки та VIN не зберігаються. Ціни в USD за курсом НБУ. Це навчальний проєкт, не пов'язаний з AUTO.RIA чи OLX.",
  tabs: { market: 'Ринок зараз', history: 'Історія ринку' },
  trendHint: 'Наведіть на графік, щоб побачити значення',
  depreciation: 'Як дешевшає авто',
  lossText: (model: string) => `ціни втрачає ${model} з кожним роком віку`,
  priceByAge: 'Медіанна ціна за роком випуску',
  depreciationNote: 'Порівняно авто різних років, які продаються зараз. Різниця між поколіннями теж входить у цю цифру.',
  modelDays: (days: string) => `Половина оголошень зникає з AUTO.RIA за ${days} дн.`,
  keepValue: 'Найкраще тримають ціну',
  loseValue: 'Найшвидше дешевшають',
  lossListNote: 'Втрата ціни за рік віку. Моделі, яких у продажу від 800',
  priceIndex: 'Рівень цін на ринку',
  priceIndexNote: 'Перший тиждень = 100. Порівнюються ті самі моделі й роки, тому склад ринку не викривляє результат',
  collectingIndex: (since: string) => `Від ${since} збираємо дані. Графік з'явиться, коли мине три повні тижні.`,
  cutsText: (share: string, cut: string) => `Ціну вже знизили в ${share} оголошень, зазвичай на ${cut}.`,
  lifetime: 'Скільки живе оголошення',
  lifetimeNote: 'Частка оголошень, які ще не зняли. Зняте оголошення не завжди означає продаж',
  collectingLifetime: (since: string) => `Від ${since} стежимо за оголошеннями. Для надійної цифри треба щонайменше тиждень і кілька повних обходів сайтів.`,
  lifetimeMedian: (days: string) => `половину оголошень знімають за ${days} дн.`,
  lifetimeLong: (days: string) => `більше половини оголошень висить довше, ніж ${days} дн.`,
  lifetimeTip: (days: string, share: string) => `Через ${days} дн. ще в продажу ${share}`,
  langSwitch: 'English',
  filters: 'Фільтри',
  search: 'Пошук',
  searchPlaceholder: 'Марка, модель або місто',
  make: 'Марка',
  model: 'Модель',
  allModels: 'Усі моделі',
  makeFirst: 'Спершу марка',
  region: 'Область',
  city: 'Місто / село',
  year: 'Рік',
  price: 'Ціна, $',
  kmMax: 'Пробіг до, км',
  any: 'будь-який',
  fuel: 'Паливо',
  gearbox: 'Коробка',
  body: 'Кузов',
  source: 'Джерело',
  bothSources: 'AUTO.RIA і OLX',
  all: 'Усі',
  from: 'від',
  to: 'до',
  noAccident: 'Без позначки «після ДТП»',
  onlyDrops: 'Тільки зі зниженою ціною',
  reset: 'Скинути фільтри',
  summary: 'Підсумок',
  listings: 'Оголошень',
  allActive: 'усі активні',
  outOf: 'з',
  medianPrice: 'Медіанна ціна',
  halfBetween: (a: string, b: string) => `половина між ${a} і ${b}`,
  medianMileage: 'Медіанний пробіг',
  thousandKm: 'тис. км',
  medianYear: 'Медіанний рік',
  priceCut: 'Знизили ціну',
  sinceFirstSeen: 'відколи ми їх уперше побачили',
  noData: 'Немає даних для цих фільтрів',
  noPrices: 'Немає цін для цих фільтрів',
  barTip: (label: string, count: string, median: string) => `${label}: ${count} оголош., медіана ${median}`,
  modelsOf: (make: string) => `Моделі ${make}: медіанна ціна`,
  modelsNote: 'Найпоширеніші моделі в поточній вибірці',
  byMake: 'Медіанна ціна за марками',
  byMakeNote: '12 найпоширеніших марок. Натисніть, щоб відфільтрувати',
  histogram: 'Розподіл цін, $',
  histogramHint: 'Наведіть на стовпчик, щоб побачити діапазон',
  cars: 'авто',
  fromPrice: 'від',
  citiesOf: (region: string) => `Міста і села: ${region} обл.`,
  citiesNote: 'Кількість оголошень. Натисніть місто, щоб побачити лише його',
  byRegion: 'Оголошень за областями',
  byRegionNote: 'Натисніть область, щоб перейти до її міст і сіл',
  byYear: 'Медіанна ціна за роком випуску',
  byYearNote: 'Останні 15 років випуску у вибірці',
  daily: 'Нові оголошення за днями',
  dailyHint: 'За датою, коли CarScope вперше побачив оголошення',
  newCount: 'нових',
  priceHistory: 'Історія ціни',
  listingsTitle: 'Оголошення',
  sort: 'Сортування',
  sorts: {
    new: 'Спершу нові', price: 'Дешевші', '-price': 'Дорожчі', '-year': 'Новіші за роком',
    km: 'Менший пробіг', drop: 'Найбільше зниження ціни',
  },
  nothingFound: 'Під ці фільтри нічого не знайшлося. Спробуйте розширити діапазон ціни або року.',
  showMore: (n: number, rest: string) => `Показати ще ${n} з ${rest}`,
  noPhoto: 'без фото',
  dropTitle: 'Знижено з моменту, коли ми вперше побачили оголошення',
  mileageUnknown: 'пробіг не вказано',
  brandNew: 'новий',
  litres: 'л',
  oblast: 'обл.',
  cityUnknown: 'місто не вказано',
  accident: 'після ДТП',
  onBothSites: 'є на обох сайтах',
  onBothSitesTitle: 'Схоже, це те саме авто на обох сайтах',
  howItWorks: 'Як це працює',
  aboutText:
    'Щодня GitHub Actions запускає збирач: він читає нові оголошення з пошуку AUTO.RIA та OLX, зводить їх до однієї схеми (марка, модель, рік, пробіг, паливо, коробка, кузов, місто, область), перераховує ціни в долари за курсом НБУ і записує щоденну історію ціни кожного авто. Оголошення, якого не було видно 4 дні, вважається проданим. Однакові авто на двох сайтах позначаються, але не зливаються.',
  crossPosted: 'Схоже на обох сайтах',
  ads: 'оголош.',
  version: 'версія',
  codeAndDocs: 'код і документація',
  runsCaption: 'Останні запуски збирача',
  runsHead: ['Коли', 'Джерело', 'Сторінок', 'Побачено', 'Нових', 'Зміна ціни'],
  errors: 'помил.',
}

export type Strings = typeof uk

const en: Strings = {
  tagline: 'Used-car market from AUTO.RIA and OLX listings',
  updated: 'updated',
  loading: 'Loading data…',
  loadError: 'Could not load the data:',
  footer:
    'Collected from public search pages in line with robots.txt. Seller names, phone numbers, licence plates and VINs are not stored. Prices in USD at the National Bank of Ukraine rate. A study project, not affiliated with AUTO.RIA or OLX.',
  tabs: { market: 'Market now', history: 'Market history' },
  trendHint: 'Hover the chart to see values',
  depreciation: 'How cars lose value',
  lossText: (model) => `of its price is lost by a ${model} with each year of age`,
  priceByAge: 'Median price by model year',
  depreciationNote: 'This compares cars of different years on sale now. Differences between generations are part of the figure.',
  modelDays: (days) => `Half of the ads leave AUTO.RIA within ${days} days.`,
  keepValue: 'Keep their value best',
  loseValue: 'Lose value fastest',
  lossListNote: 'Price lost per year of age. Models with at least 800 ads',
  priceIndex: 'Market price level',
  priceIndexNote: 'First week = 100. Only the same models and years are compared, so a changing mix of cars does not distort it',
  collectingIndex: (since) => `Collecting data since ${since}. The chart appears after three full weeks.`,
  cutsText: (share, cut) => `${share} of ads have already cut the price, typically by ${cut}.`,
  lifetime: 'How long ads stay up',
  lifetimeNote: 'Share of ads not yet taken down. A removed ad does not always mean a sale',
  collectingLifetime: (since) => `Watching ads since ${since}. A reliable figure needs at least a week and several full crawls.`,
  lifetimeMedian: (days) => `half of the ads are taken down within ${days} days.`,
  lifetimeLong: (days) => `more than half of the ads stay up longer than ${days} days.`,
  lifetimeTip: (days, share) => `After ${days} days ${share} are still on sale`,
  langSwitch: 'Українська',
  filters: 'Filters',
  search: 'Search',
  searchPlaceholder: 'Make, model or city',
  make: 'Make',
  model: 'Model',
  allModels: 'All models',
  makeFirst: 'Pick a make first',
  region: 'Oblast',
  city: 'City / village',
  year: 'Year',
  price: 'Price, $',
  kmMax: 'Mileage up to, km',
  any: 'any',
  fuel: 'Fuel',
  gearbox: 'Gearbox',
  body: 'Body',
  source: 'Source',
  bothSources: 'AUTO.RIA and OLX',
  all: 'All',
  from: 'from',
  to: 'to',
  noAccident: 'Hide cars marked as damaged',
  onlyDrops: 'Only cars with a price cut',
  reset: 'Reset filters',
  summary: 'Summary',
  listings: 'Listings',
  allActive: 'all active',
  outOf: 'of',
  medianPrice: 'Median price',
  halfBetween: (a, b) => `half are between ${a} and ${b}`,
  medianMileage: 'Median mileage',
  thousandKm: 'k km',
  medianYear: 'Median year',
  priceCut: 'Price cut',
  sinceFirstSeen: 'since we first saw them',
  noData: 'No data for these filters',
  noPrices: 'No prices for these filters',
  barTip: (label, count, median) => `${label}: ${count} listings, median ${median}`,
  modelsOf: (make) => `${make} models: median price`,
  modelsNote: 'Most common models in the current selection',
  byMake: 'Median price by make',
  byMakeNote: 'Top 12 makes. Click one to filter',
  histogram: 'Price distribution, $',
  histogramHint: 'Hover a bar to see its range',
  cars: 'cars',
  fromPrice: 'from',
  citiesOf: (region) => `Cities and villages: ${region} oblast`,
  citiesNote: 'Number of listings. Click a city to see only its cars',
  byRegion: 'Listings by oblast',
  byRegionNote: 'Click an oblast to see its cities and villages',
  byYear: 'Median price by model year',
  byYearNote: 'Latest 15 model years in the selection',
  daily: 'New listings per day',
  dailyHint: 'By the date CarScope first saw the listing',
  newCount: 'new',
  priceHistory: 'Price history',
  listingsTitle: 'Listings',
  sort: 'Sort',
  sorts: {
    new: 'Newest first', price: 'Cheapest', '-price': 'Most expensive', '-year': 'Newest model year',
    km: 'Lowest mileage', drop: 'Biggest price cut',
  },
  nothingFound: 'Nothing matches these filters. Try a wider price or year range.',
  showMore: (n, rest) => `Show ${n} more of ${rest}`,
  noPhoto: 'no photo',
  dropTitle: 'Cut since we first saw the listing',
  mileageUnknown: 'mileage not given',
  brandNew: 'new',
  litres: 'L',
  oblast: 'oblast',
  cityUnknown: 'city not given',
  accident: 'damaged',
  onBothSites: 'on both sites',
  onBothSitesTitle: 'Looks like the same car is listed on both sites',
  howItWorks: 'How it works',
  aboutText:
    'Every day GitHub Actions runs the collector: it reads new listings from AUTO.RIA and OLX search, maps them to one schema (make, model, year, mileage, fuel, gearbox, body, city, oblast), converts prices to US dollars at the National Bank of Ukraine rate and records a daily price history for each car. A listing not seen for 4 days counts as sold. The same car on both sites is flagged, not merged.',
  crossPosted: 'Likely on both sites',
  ads: 'listings',
  version: 'version',
  codeAndDocs: 'code and docs',
  runsCaption: 'Latest collector runs',
  runsHead: ['When', 'Source', 'Pages', 'Seen', 'New', 'Price changes'],
  errors: 'failed',
}

type LabelKind = 'fuel' | 'gearbox' | 'body' | 'source'

export const LABELS: Record<Lang, Record<LabelKind, Record<string, string>>> = {
  uk: {
    source: { autoria: 'AUTO.RIA', olx: 'OLX' },
    fuel: { petrol: 'Бензин', diesel: 'Дизель', gas_petrol: 'Газ / бензин', hybrid: 'Гібрид', electric: 'Електро', other: 'Інше' },
    gearbox: { manual: 'Механіка', automatic: 'Автомат' },
    body: {
      sedan: 'Седан', hatchback: 'Хетчбек', wagon: 'Універсал', suv: 'Позашляховик / кросовер', minivan: 'Мінівен',
      coupe: 'Купе', convertible: 'Кабріолет', pickup: 'Пікап', van: 'Фургон', other: 'Інше',
    },
  },
  en: {
    source: { autoria: 'AUTO.RIA', olx: 'OLX' },
    fuel: { petrol: 'Petrol', diesel: 'Diesel', gas_petrol: 'LPG / petrol', hybrid: 'Hybrid', electric: 'Electric', other: 'Other' },
    gearbox: { manual: 'Manual', automatic: 'Automatic' },
    body: {
      sedan: 'Sedan', hatchback: 'Hatchback', wagon: 'Estate', suv: 'SUV / crossover', minivan: 'Minivan',
      coupe: 'Coupe', convertible: 'Convertible', pickup: 'Pickup', van: 'Van', other: 'Other',
    },
  },
}

// Oblast names are stored in Ukrainian; English readers get the usual romanised names.
const REGIONS_EN: Record<string, string> = {
  'Вінницька': 'Vinnytsia', 'Волинська': 'Volyn', 'Дніпропетровська': 'Dnipropetrovsk', 'Донецька': 'Donetsk',
  'Житомирська': 'Zhytomyr', 'Закарпатська': 'Zakarpattia', 'Запорізька': 'Zaporizhzhia',
  'Івано-Франківська': 'Ivano-Frankivsk', 'Київська': 'Kyiv', 'Кіровоградська': 'Kirovohrad', 'Луганська': 'Luhansk',
  'Львівська': 'Lviv', 'Миколаївська': 'Mykolaiv', 'Одеська': 'Odesa', 'Полтавська': 'Poltava', 'Рівненська': 'Rivne',
  'Сумська': 'Sumy', 'Тернопільська': 'Ternopil', 'Харківська': 'Kharkiv', 'Херсонська': 'Kherson',
  'Хмельницька': 'Khmelnytskyi', 'Черкаська': 'Cherkasy', 'Чернівецька': 'Chernivtsi', 'Чернігівська': 'Chernihiv',
}

// Official Ukrainian romanisation (Cabinet of Ministers resolution 55, 2010), so English
// readers see "Kamianka-Buzka" rather than Cyrillic. Word-initial є/ї/й/ю/я differ.
const TRANSLIT: Record<string, [string, string?]> = {
  а: ['a'], б: ['b'], в: ['v'], г: ['h'], ґ: ['g'], д: ['d'], е: ['e'], є: ['ie', 'ye'], ж: ['zh'], з: ['z'],
  и: ['y'], і: ['i'], ї: ['i', 'yi'], й: ['i', 'y'], к: ['k'], л: ['l'], м: ['m'], н: ['n'], о: ['o'], п: ['p'],
  р: ['r'], с: ['s'], т: ['t'], у: ['u'], ф: ['f'], х: ['kh'], ц: ['ts'], ч: ['ch'], ш: ['sh'], щ: ['shch'],
  ю: ['iu', 'yu'], я: ['ia', 'ya'], ь: [''], ы: ['y'], э: ['e'], ё: ['io', 'yo'], ъ: [''], "'": [''], '’': [''],
}

export function transliterate(text: string): string {
  let out = ''
  let prev = ''
  for (const char of text) {
    const lower = char.toLowerCase()
    const rule = TRANSLIT[lower]
    if (!rule) { out += char; prev = char; continue }
    const initial = !/[\p{L}'’]/u.test(prev)
    let latin = initial && rule[1] !== undefined ? rule[1] : rule[0]
    if (lower === 'г' && prev.toLowerCase() === 'з') latin = 'gh'
    if (char !== lower && latin) latin = latin[0].toUpperCase() + latin.slice(1)
    out += latin
    prev = char
  }
  return out
}

export const LANG_KEY = 'carscope-lang'

export function detectLang(search: string, stored: string | null, browser: string): Lang {
  const forced = new URLSearchParams(search).get('lang')
  if (forced === 'en' || forced === 'uk') return forced
  if (stored === 'en' || stored === 'uk') return stored
  const code = browser.toLowerCase()
  return code.startsWith('uk') || code.startsWith('ru') ? 'uk' : 'en'
}

export interface I18n {
  lang: Lang
  t: Strings
  locale: string
  setLang: (lang: Lang) => void
  num: (value: number) => string
  percent: (share: number) => string
  usd: (value: number | null | undefined) => string
  km: (value: number | null) => string
  day: (isoDay: string) => string
  label: (kind: LabelKind, key: string) => string
  region: (name: string) => string
  place: (name: string) => string
}

export function makeI18n(lang: Lang, setLang: (lang: Lang) => void = () => {}): I18n {
  const t = lang === 'en' ? en : uk
  const locale = lang === 'en' ? 'en-GB' : 'uk-UA'
  const num = (value: number) => Math.round(value).toLocaleString(locale)
  return {
    lang, t, locale, setLang, num,
    percent: (share) => `${(share * 100).toLocaleString(locale, { maximumFractionDigits: 1 })}%`,
    usd: (value) => (value === null || value === undefined ? '-' : `$${num(value)}`),
    km: (value) =>
      value === null ? t.mileageUnknown : value === 0 ? t.brandNew : `${num(value / 1000)} ${t.thousandKm}`,
    day: (isoDay) => new Date(`${isoDay}T00:00:00`).toLocaleDateString(locale, { day: 'numeric', month: 'short' }),
    label: (kind, key) => LABELS[lang][kind][key] ?? key,
    region: (name) => (lang === 'en' ? REGIONS_EN[name] ?? transliterate(name) : name),
    place: (name) => (lang === 'en' ? transliterate(name) : name),
  }
}

export const I18nContext = createContext<I18n>(makeI18n('uk'))
export const useI18n = (): I18n => useContext(I18nContext)
