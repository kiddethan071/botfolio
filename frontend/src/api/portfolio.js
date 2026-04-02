import { request } from './client.js'

export async function getPortfolio() {
  return request('/portfolio/')
}

export async function createPortfolio(name, startingCapital) {
  return request('/portfolio/', {
    method: 'POST',
    body: JSON.stringify({ name, starting_capital: startingCapital }),
  })
}

export async function getPositions() {
  return request('/portfolio/positions/')
}

export async function syncPortfolio() {
  return request('/portfolio/sync/', { method: 'POST' })
}

export async function getChartData() {
  return request('/portfolio/chart/')
}

export async function getWatchlistPrices(period = '1D') {
  return request(`/portfolio/watchlist-prices/?period=${period}`)
}

export async function getMarketStatus() {
  return request('/portfolio/market-status/')
}
