import { request } from './client.js'

export async function getTrades(page = 1) {
  return request(`/trades/?page=${page}`)
}
