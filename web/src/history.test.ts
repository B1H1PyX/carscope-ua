import { describe, expect, it } from 'vitest'
import { findModel, modelKey, rankByLoss, type ModelHistory } from './history'

const model = (slug: string, ads: number, loss: number): ModelHistory =>
  ({ make: 'Kia', model: slug, slug, ads, loss, years: [], days: null })

describe('rankByLoss', () => {
  it('starts with models that keep their value and skips rare ones', () => {
    const ranked = rankByLoss([model('rio', 900, 0.08), model('ceed', 1000, 0.05), model('odd', 20, 0.01)])
    expect(ranked.map((item) => item.slug)).toEqual(['ceed', 'rio'])
  })
})

describe('findModel', () => {
  const models = [model('rio', 900, 0.08), model('ceed', 1000, 0.05)]
  it('finds a model by its key', () => expect(findModel(models, modelKey(models[1]))).toBe(models[1]))
  it('falls back to the most advertised one', () => expect(findModel(models, 'Kia|gone')).toBe(models[0]))
})
