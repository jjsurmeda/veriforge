// Capture crisp screenshots of Veriforge's main views for README documentation.
//
// Uses the running local stack (default http://localhost:5174) and reads
// ADMIN_EMAIL / ADMIN_PASSWORD from the repo root .env. Intercepts GET /chats
// to keep at most 2 chats in the sidebar so the chat list looks clean without
// mutating database state.
//
// Usage:
//   cd apps/web && node e2e/shots-readme.mjs
import { chromium } from '@playwright/test'
import { mkdirSync, readFileSync } from 'node:fs'
import { resolve } from 'node:path'

function loadRootEnv() {
  try {
    const raw = readFileSync(resolve(import.meta.dirname, '../../../.env'), 'utf8')
    const env = {}
    for (const line of raw.split('\n')) {
      const trimmed = line.trim()
      if (!trimmed || trimmed.startsWith('#')) continue
      const idx = trimmed.indexOf('=')
      if (idx === -1) continue
      const key = trimmed.slice(0, idx).trim()
      const val = trimmed.slice(idx + 1).trim().replace(/^["']|["']$/g, '')
      env[key] = val
    }
    return env
  } catch {
    return {}
  }
}

const fileEnv = loadRootEnv()
const WEB_PORT = process.env.WEB_PORT ?? fileEnv.WEB_PORT ?? '5174'
const BASE = process.env.WEB_URL ?? `http://localhost:${WEB_PORT}`
const ADMIN_EMAIL = process.env.ADMIN_EMAIL ?? fileEnv.ADMIN_EMAIL ?? 'eval-admin@example.com'
const ADMIN_PASSWORD = process.env.ADMIN_PASSWORD ?? fileEnv.ADMIN_PASSWORD ?? ''
const OUT = resolve(import.meta.dirname, '../../../docs/media')

mkdirSync(OUT, { recursive: true })

const browser = await chromium.launch()
const context = await browser.newContext({
  viewport: { width: 1440, height: 900 },
  deviceScaleFactor: 2,
})
const page = await context.newPage()

async function setDarkTheme() {
  await page.evaluate(() => {
    localStorage.setItem('veriforge.theme', 'dark')
    document.documentElement.setAttribute('data-theme', 'dark')
  })
  await page.waitForTimeout(300)
}

async function snap(filename, opts = {}) {
  const path = resolve(OUT, filename)
  await page.screenshot({ path, ...opts })
  console.log(`wrote docs/media/${filename}`)
}

// 1. Login / Landing page
await page.goto(`${BASE}/login`, { waitUntil: 'networkidle' })
await setDarkTheme()
await snap('readme-login-dark.png')

// Keep sidebar chat list clean (at most 2 chats) without modifying DB
await page.route(
  (url) => url.pathname === '/chats' || url.pathname === '/api/chats',
  async (route) => {
    if (route.request().method() !== 'GET') return route.continue()
    const res = await route.fetch()
    const json = await res.json().catch(() => null)
    if (Array.isArray(json)) {
      const trimmed = json.slice(0, 2)
      return route.fulfill({ response: res, body: JSON.stringify(trimmed) })
    }
    return route.fulfill({ response: res })
  },
)

// Sign in as admin
await page.fill('input[name="email"]', ADMIN_EMAIL)
await page.fill('input[name="password"]', ADMIN_PASSWORD)
await page.getByRole('button', { name: /sign in/i }).click()
await page.waitForURL((url) => !url.pathname.includes('/login'), { timeout: 15_000 })
await page.waitForLoadState('networkidle')
await setDarkTheme()
await page.waitForTimeout(500)

// 2. Chat workbench (clean sidebar with <=2 chats + active trace/evidence gate)
await snap('readme-chat-workbench-dark.png')

// 3. Chat workbench -> Sources tab (showing chat & shared library documents)
const sourcesTab = page.getByRole('tab', { name: 'Sources' })
if (await sourcesTab.isVisible().catch(() => false)) {
  await sourcesTab.click()
  await page.waitForTimeout(400)
}
await snap('readme-sources-dark.png')

// 4. Admin -> Settings (grouped runtime settings + Service API keys)
await page.goto(`${BASE}/admin`, { waitUntil: 'networkidle' })
await setDarkTheme()
await page.waitForTimeout(600)
await snap('readme-admin-settings-dark.png')

// 5. Admin -> Service API keys & Versions (scrolled down in Settings)
await page.evaluate(() => {
  const main = document.querySelector('main')
  if (main) main.scrollTop = 760
})
await page.waitForTimeout(300)
await snap('readme-admin-keys-versions-dark.png')

// 6. Admin -> Shared library (showing ingested books + upload dropzone)
await page.evaluate(() => {
  const main = document.querySelector('main')
  if (main) main.scrollTop = 0
})
await page.getByRole('button', { name: 'Shared library' }).click()
await page.waitForTimeout(500)
await snap('readme-library-dark.png')

// 6. Admin -> Providers
await page.evaluate(() => {
  const main = document.querySelector('main')
  if (main) main.scrollTop = 0
})
await page.getByRole('button', { name: 'Providers' }).click()
await page.waitForTimeout(400)
await snap('readme-admin-providers-dark.png')

// 8. Admin -> Benchmarks
await page.getByRole('button', { name: 'Benchmarks' }).click()
await page.waitForTimeout(500)
await snap('readme-admin-benchmarks-dark.png')

await browser.close()
console.log('Done capturing README screenshots.')
