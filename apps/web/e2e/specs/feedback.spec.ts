import { execFileSync } from 'node:child_process'
import { randomUUID } from 'node:crypto'
import path from 'node:path'

import { expect, test } from '@playwright/test'

import { createChat, login } from '../support/auth'
import { makeTestUser, repoRoot, type TestUser } from '../support/seed'

function seedAdminUser(user: TestUser): void {
  const apiDir = path.join(repoRoot, 'apps', 'api')
  const py = path.join(apiDir, '.venv', 'bin', 'python')
  const hash = execFileSync(
    py,
    ['-c', 'import sys; from auth.passwords import hash_password; print(hash_password(sys.argv[1]))', user.password],
    { cwd: apiDir, encoding: 'utf8' },
  ).trim()
  const safeEmail = user.email.replaceAll("'", "''")
  const safeHash = hash.replaceAll("'", "''")
  const userId = randomUUID()
  const sql = `
    INSERT INTO users (id, email, password_hash, role, plan_id, status)
    VALUES (
      '${userId}',
      '${safeEmail}',
      '${safeHash}',
      'admin',
      (SELECT id FROM plans ORDER BY created_at ASC LIMIT 1),
      'active'
    );
  `
  execFileSync(
    'docker',
    ['compose', 'exec', '-T', 'db', 'psql', '-U', 'veriforge', '-d', 'veriforge', '-v', 'ON_ERROR_STOP=1', '-c', sql],
    { cwd: repoRoot, encoding: 'utf8' },
  )
}

function seedCompletedTurn(chatId: string, question: string, answer: string): void {
  const userMsgId = randomUUID()
  const assistantMsgId = randomUUID()
  const runId = randomUUID()
  const safeQ = question.replaceAll("'", "''")
  const safeA = answer.replaceAll("'", "''")
  const sql = `
    INSERT INTO messages (id, chat_id, role, content, status, created_at)
    VALUES
      ('${userMsgId}', '${chatId}', 'user', '${safeQ}', 'complete', now() - interval '2 seconds'),
      ('${assistantMsgId}', '${chatId}', 'assistant', '${safeA}', 'complete', now() - interval '1 second');
    INSERT INTO runs (id, message_id, mode, source, model_id, status, metrics)
    VALUES
      ('${runId}', '${assistantMsgId}', 'auto', 'upload', 'openai/gpt-4o-mini', 'completed', '{"faithfulness": 0.94}'::jsonb);
  `
  execFileSync(
    'docker',
    ['compose', 'exec', '-T', 'db', 'psql', '-U', 'veriforge', '-d', 'veriforge', '-v', 'ON_ERROR_STOP=1', '-c', sql],
    { cwd: repoRoot, encoding: 'utf8' },
  )
}

test('user rates a response, submits dislike feedback, persists across reload, and sees it in Admin Feedback', async ({
  page,
}) => {
  const user = makeTestUser()
  const uniqueComment = `E2E citation mismatch ${randomUUID().slice(0, 8)}`
  const question = 'What is the warranty period for the Kestrel unit?'
  const answer = 'The warranty period is two years from purchase.'

  seedAdminUser(user)
  await login(page, user)

  const chatId = await createChat(page)
  seedCompletedTurn(chatId, question, answer)

  await page.reload()
  await expect(page.getByText(answer)).toBeVisible()

  const helpfulBtn = page.getByRole('button', { name: 'Helpful', exact: true })
  const notHelpfulBtn = page.getByRole('button', { name: 'Not helpful', exact: true })
  await expect(helpfulBtn).toBeVisible()
  await expect(notHelpfulBtn).toBeVisible()

  // Dislike saves immediately and opens the inline feedback tray.
  await notHelpfulBtn.click()
  await expect(notHelpfulBtn).toHaveAttribute('aria-pressed', 'true')
  const tray = page.getByRole('region', { name: 'Dislike feedback' })
  await expect(tray).toBeVisible()

  // No horizontal overflow with the tray open (verified on both 1440px and 390px).
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth > window.innerWidth,
  )
  expect(overflow).toBe(false)

  await tray.getByRole('button', { name: 'Bad citations' }).click()
  await tray.getByLabel('Feedback comment').fill(uniqueComment)
  await tray.getByRole('button', { name: 'Submit' }).click()

  await expect(tray).toBeHidden()
  await expect(page.getByText('Feedback saved')).toBeVisible()

  // Reload to confirm persistence in Postgres.
  await page.reload()
  await expect(notHelpfulBtn).toHaveAttribute('aria-pressed', 'true')
  await page.getByRole('button', { name: 'Edit note' }).click()
  await expect(page.getByLabel('Feedback comment')).toHaveValue(uniqueComment)
  await page.getByRole('button', { name: 'Dismiss', exact: true }).click()

  // Switch to Helpful, then back to Not helpful with the comment for Admin inspection.
  await helpfulBtn.click()
  await expect(helpfulBtn).toHaveAttribute('aria-pressed', 'true')
  await expect(notHelpfulBtn).toHaveAttribute('aria-pressed', 'false')

  await notHelpfulBtn.click()
  await page.getByRole('button', { name: 'Bad citations' }).click()
  await page.getByLabel('Feedback comment').fill(uniqueComment)
  await page.getByRole('button', { name: 'Submit' }).click()
  await expect(page.getByText('Feedback saved')).toBeVisible()

  // Open Admin -> Feedback and verify the stored row + expandable detail.
  await page.goto('/admin')
  await expect(page.getByRole('heading', { name: 'System control room' })).toBeVisible()
  const navButton = page.getByRole('button', { name: 'Feedback', exact: true })
  if (await navButton.isVisible()) {
    await navButton.click()
  } else {
    await page.locator('select').first().selectOption('feedback')
  }

  await expect(page.getByText('Response feedback')).toBeVisible()
  await expect(page.getByText(uniqueComment)).toBeVisible()

  // Expand the row to verify question & answer snippets.
  await page.getByText(uniqueComment).click()
  await expect(page.getByText(question)).toBeVisible()
  await expect(page.getByText(answer)).toBeVisible()
})
