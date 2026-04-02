import { request } from './client.js'

export async function getBotConfig() {
  return request('/bot/config/')
}

export async function updateBotConfig(config) {
  return request('/bot/config/', {
    method: 'PUT',
    body: JSON.stringify(config),
  })
}

export async function startBot() {
  return request('/bot/start/', { method: 'POST' })
}

export async function stopBot() {
  return request('/bot/stop/', { method: 'POST' })
}

export async function getPendingDecisions() {
  return request('/bot/decisions/')
}

export async function approveDecision(id) {
  return request(`/bot/decisions/${id}/approve/`, { method: 'POST' })
}

export async function rejectDecision(id) {
  return request(`/bot/decisions/${id}/reject/`, { method: 'POST' })
}
