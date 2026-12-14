import { describe, expect, it } from 'vitest'
import { detectLang, makeI18n, transliterate } from './i18n'

describe('detectLang', () => {
  it('prefers ?lang= over the saved choice and the browser', () => {
    expect(detectLang('?lang=en', 'uk', 'uk-UA')).toBe('en')
  })
  it('uses the saved choice next', () => {
    expect(detectLang('', 'en', 'uk-UA')).toBe('en')
  })
  it('falls back to the browser language, Ukrainian for uk and ru', () => {
    expect(detectLang('', null, 'uk-UA')).toBe('uk')
    expect(detectLang('', null, 'en-US')).toBe('en')
    expect(detectLang('?lang=fr', 'xx', 'de-DE')).toBe('en')
  })
})

describe('makeI18n', () => {
  it('translates labels and oblast names in English', () => {
    const en = makeI18n('en')
    expect(en.label('fuel', 'diesel')).toBe('Diesel')
    expect(en.region('Львівська')).toBe('Lviv')
    expect(en.km(0)).toBe('new')
    expect(en.usd(12500)).toBe('$12,500')
  })
  it('keeps Ukrainian names in Ukrainian', () => {
    const uk = makeI18n('uk')
    expect(uk.region('Львівська')).toBe('Львівська')
    expect(uk.label('gearbox', 'automatic')).toBe('Автомат')
    expect(uk.usd(null)).toBe('-')
  })
})

describe('transliterate', () => {
  it('follows the official Ukrainian romanisation', () => {
    expect(transliterate("Кам'янка-Бузька")).toBe('Kamianka-Buzka')
    expect(transliterate('Яворів')).toBe('Yavoriv')
    expect(transliterate('Згурівка')).toBe('Zghurivka')
    expect(transliterate('Біла Церква')).toBe('Bila Tserkva')
    expect(transliterate('ВАЗ 2110')).toBe('VAZ 2110')
    expect(transliterate('Toyota')).toBe('Toyota')
  })
})
