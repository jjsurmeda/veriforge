// Capture a live successful Veriforge run showing all workbench tabs & features:
//   - Inline citations, faithfulness score, tokens/credits, suggested follow-ups
//   - Composer controls (Deep, Web, Filters, Model selector)
//   - All 4 right-panel tabs: Trace, Citations, Metrics, Sources
//
// Uses the running local stack (default http://localhost:5174) and trims the
// sidebar via route interception so only 2 chats appear without mutating DB history.
//
// Usage:
//   cd apps/web && node e2e/shots-readme-run.mjs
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
  await page.waitForTimeout(250)
}

async function snap(filename) {
  const path = resolve(OUT, filename)
  await page.screenshot({ path })
  console.log(`wrote docs/media/${filename}`)
}

// Keep sidebar clean (at most 2 chats)
await page.route(
  (url) => url.pathname === '/chats' || url.pathname === '/api/chats',
  async (route) => {
    if (route.request().method() !== 'GET') return route.continue()
    const res = await route.fetch()
    const json = await res.json().catch(() => null)
    if (Array.isArray(json)) {
      return route.fulfill({ response: res, body: JSON.stringify(json.slice(0, 2)) })
    }
    return route.fulfill({ response: res })
  },
)

// Sign in
await page.goto(`${BASE}/login`, { waitUntil: 'networkidle' })
await setDarkTheme()
await page.fill('input[name="email"]', ADMIN_EMAIL)
await page.fill('input[name="password"]', ADMIN_PASSWORD)
await page.getByRole('button', { name: /sign in/i }).click()
await page.waitForURL((url) => !url.pathname.includes('/login'), { timeout: 15_000 })
await page.waitForLoadState('networkidle')
await setDarkTheme()

// Start a fresh chat and ask a grounded question against Pride and Prejudice
const newChatBtn = page.getByRole('button', { name: /new chat/i }).first()
await newChatBtn.click()
await page.waitForTimeout(400)

const textarea = page.locator('textarea').first()
await textarea.fill(
  "Why did Elizabeth Bennet reject Mr. Darcy's first proposal, and what changed her mind later?",
)
await page.keyboard.press('Enter')

// Wait for the run to complete: feedback thumbs + faithfulness/tokens metadata appear
console.log('Waiting for live RAG run to complete (streaming + review + follow-ups)...')
await page.getByRole('button', { name: 'Helpful', exact: true }).first().waitFor({ timeout: 90_000 })
// Give follow-up suggestions a moment to render after completion
await page.waitForTimeout(3500)

// Scroll transcript to bottom so answer, citations, faithfulness, tokens/credits, and follow-ups are visible
await page.evaluate(() => {
  const scrollers = Array.from(document.querySelectorAll('div')).filter(
    (el) => el.scrollHeight > el.clientHeight + 50 && getComputedStyle(el).overflowY !== 'visible',
  )
  for (const el of scrollers) {
    if (el.textContent?.includes('Elizabeth') && el.textContent?.includes('credits')) {
      el.scrollTop = el.scrollHeight
    }
  }
})
await page.waitForTimeout(500)

// 1. Successful answer + Trace tab
const traceTab = page.getByRole('tab', { name: 'Trace' })
if (await traceTab.isVisible().catch(() => false)) {
  await traceTab.click()
  await page.waitForTimeout(400)
}
await snap('readme-answer-trace-dark.png')

// 2. Successful answer + Citations tab
const citationsTab = page.getByRole('tab', { name: 'Citations' })
if (await citationsTab.isVisible().catch(() => false)) {
  await citationsTab.click()
  await page.waitForTimeout(400)
}
await snap('readme-answer-citations-dark.png')

// 3. Successful answer + Metrics tab
const metricsTab = page.getByRole('tab', { name: 'Metrics' })
if (await metricsTab.isVisible().catch(() => false)) {
  await metricsTab.click()
  await page.waitForTimeout(500)
}
await snap('readme-answer-metrics-dark.png')

// 4. Successful answer + Sources tab
const sourcesTab = page.getByRole('tab', { name: 'Sources' })
if (await sourcesTab.isVisible().catch(() => false)) {
  await sourcesTab.click()
  await page.waitForTimeout(400)
}
await snap('readme-answer-sources-dark.png')

// 5. Composer controls (Filters popover open showing reranker / source controls + Deep / Web / Model picker)
await traceTab.click()
await page.waitForTimeout(200)
const filtersBtn = page.getByRole('button', { name: /filters/i })
if (await filtersBtn.isVisible().catch(() => false)) {
  await filtersBtn.click()
  await page.waitForTimeout(350)
}
await snap('readme-composer-controls-dark.png')

await browser.close()
console.log('Done capturing successful run screenshots.')
