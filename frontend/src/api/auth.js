import { request, setTokens, clearTokens } from './client.js'

export async function login(username, password) {
  const data = await request('/auth/login/', {
    method: 'POST',
    body: JSON.stringify({ username, password }),
  })
  setTokens({ access: data.access, refresh: data.refresh })
  return data
}

export async function register(username, email, password, password2) {
  return request('/auth/register/', {
    method: 'POST',
    body: JSON.stringify({ username, email, password, password2 }),
  })
}

export async function logout() {
  clearTokens()
}

export async function getMe() {
  return request('/auth/me/')
}
