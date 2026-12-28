import { createClient } from '@supabase/supabase-js'

const env = import.meta.env
const centralUrl = env.VITE_IDENTITY_SUPABASE_URL || env.VITE_SUPABASE_URL
const centralKey = env.VITE_IDENTITY_SUPABASE_PUBLISHABLE_KEY || env.VITE_SUPABASE_PUBLISHABLE_KEY

// Normal KNOVA sessions are issued by the SAGE identity authority. The local
// KNOVA Auth client remains available only for the one-time legacy migration.
export const supabase = createClient(centralUrl, centralKey)
export const legacySupabase = createClient(env.VITE_SUPABASE_URL, env.VITE_SUPABASE_PUBLISHABLE_KEY)

const apiBase = () => `${env.VITE_API_URL.replace(/\/$/, '')}/api`

async function request(path, method, body, token) {
  let response
  try {
    response = await fetch(`${apiBase()}${path}`, {
      method,
      headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
      body: body && JSON.stringify(body),
    })
  } catch {
    throw new Error('Cannot reach KNOVA. Check your connection and try again.')
  }
  const result = await response.json().catch(() => ({}))
  if (!response.ok) {
    throw new Error(typeof result.detail === 'string' ? result.detail : 'Check what you entered and try again.')
  }
  return result
}

export async function api(path, method = 'GET', body) {
  const { data } = await supabase.auth.getSession()
  if (!data.session?.access_token) throw new Error('Sign in to continue.')
  return request(path, method, body, data.session.access_token)
}

export async function migrateLegacyAccount() {
  const { data } = await legacySupabase.auth.getSession()
  if (!data.session?.access_token) throw new Error('Sign in with your existing KNOVA account first.')
  return request('/identity/migrate', 'POST', undefined, data.session.access_token)
}

async function authorised(path, options, client = supabase) {
  const { data } = await client.auth.getSession()
  if (!data.session?.access_token) throw new Error('Sign in to continue.')
  try {
    return await fetch(`${apiBase()}${path}`, {
      ...options,
      headers: { Authorization: `Bearer ${data.session.access_token}`, ...(options.headers || {}) },
    })
  } catch {
    throw new Error('Cannot reach KNOVA. Check your connection and try again.')
  }
}

// Sends a file. The question upload lists every problem it finds, so they are shown in full.
export async function upload(path, file) {
  const form = new FormData()
  form.append('file', file)
  const response = await authorised(path, { method: 'POST', body: form })
  const result = await response.json().catch(() => ({}))
  if (!response.ok) {
    const d = result.detail
    if (typeof d === 'string') throw new Error(d)
    if (d?.errors) throw new Error(d.errors.join('\n') + (d.total > d.errors.length ? `\n…and ${d.total - d.errors.length} more` : ''))
    throw new Error('The upload failed. Check the file and try again.')
  }
  return result
}

export async function download(path, filename) {
  const response = await authorised(path, {})
  if (!response.ok) throw new Error('Could not download the file.')
  const url = URL.createObjectURL(await response.blob())
  const link = Object.assign(document.createElement('a'), { href: url, download: filename })
  link.click()
  URL.revokeObjectURL(url)
}
