import { request } from './client.js'

export async function updateApiKeys(keys) {
  return request('/auth/settings/keys/', {
    method: 'PUT',
    body: JSON.stringify(keys),
  })
}
