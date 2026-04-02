import { request } from './client.js'

export async function startBacktest(startDate, endDate, speed = 'max') {
  return request('/backtest/start/', {
    method: 'POST',
    body: JSON.stringify({ start_date: startDate, end_date: endDate, speed }),
  })
}

export async function setBacktestSpeed(speed) {
  return request('/backtest/set-speed/', {
    method: 'POST',
    body: JSON.stringify({ speed }),
  })
}

export async function getActiveBacktest() {
  return request('/backtest/active/')
}

export async function getAllBacktests() {
  return request('/backtest/')
}

export async function pauseBacktest() {
  return request('/backtest/pause/', { method: 'POST' })
}

export async function resumeBacktest() {
  return request('/backtest/resume/', { method: 'POST' })
}

export async function stopBacktest() {
  return request('/backtest/stop/', { method: 'POST' })
}

export async function getBacktestResults(id) {
  return request(`/backtest/${id}/results/`)
}
