// `history.json`: depreciation, ad lifetimes and the weekly price index (see market_history.py).
import type { Source } from './data'

export interface ModelHistory {
  make: string
  model: string
  slug: string
  ads: number
  /** Share of the price lost per year of age. */
  loss: number
  /** [model year, median USD, ads] */
  years: [number, number, number][]
  /** Median days an ad stays up, once enough ads have gone. */
  days: number | null
}

export interface Lifetime {
  source: Source
  gone: number
  median_days: number | null
  /** Share of ads still on sale N days after posting. */
  on_sale: number[]
}

export interface History {
  since: string
  watched_days: number
  models: ModelHistory[]
  cuts: { share: number; median: number }
  lifetimes: Lifetime[]
  index: { week: string; level: number }[]
}

export async function loadHistory(base: string): Promise<History> {
  const response = await fetch(`${base}data/history.json`)
  if (!response.ok) throw new Error(`history.json: HTTP ${response.status}`)
  return (await response.json()) as History
}

/** Models that keep or lose value fastest; only popular ones, so a few odd ads do not win. */
export function rankByLoss(models: ModelHistory[], minAds = 800): ModelHistory[] {
  return models.filter((model) => model.ads >= minAds).sort((a, b) => a.loss - b.loss)
}

export function findModel(models: ModelHistory[], key: string): ModelHistory | undefined {
  return models.find((model) => modelKey(model) === key) ?? models[0]
}

export const modelKey = (model: ModelHistory): string => `${model.make}|${model.slug}`
