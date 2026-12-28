
import { test, expect } from '@playwright/test';

test.describe('Learner AI Tutor', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');
    await page.getByLabel('Work email').fill('asha@nisum.com');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();
    await expect(page).toHaveURL('/');
    await page.goto('/courses/c1/tutor');
  });

  test('should display the AI Tutor page and existing conversation', async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 900 });

    await expect(
      page.getByRole('heading', { name: 'AI Tutor · GenAI' })
    ).toBeVisible();

    await expect(page.getByText('Recent Chats')).toBeVisible();
    await expect(page.getByText('TaskGroup vs asyncio.gather()')).toBeVisible();

    await expect(
      page.getByText(/When should I pick asyncio\.TaskGroup/)
    ).toBeVisible();

    await expect(
      page.getByText(/Use.*asyncio\.TaskGroup/)
    ).toBeVisible();
  });

  test('should display citations for an existing assistant response', async ({ page }) => {
    await expect(
      page.getByText('Week_03_AsyncIO_Concurrency.pdf · p. 18')
    ).toBeVisible();

    await expect(
      page.getByText('python_asyncio_deep_dive.pdf · p. 11')
    ).toBeVisible();
  });

  test('should switch to another conversation', async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 900 });

    await page.getByText('BM25 + Dense Hybrid Fusion').click();

    await expect(
      page.getByText(/Why did my RAG recall@5 drop/)
    ).toBeVisible();

    await expect(
      page.getByText(/Dense embeddings compress semantics/)
    ).toBeVisible();

    await expect(
      page.getByText('hybrid_retrieval_guide.pdf · p. 11')
    ).toBeVisible();
  });

  test('should create a new chat', async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 900 });

    await page.getByRole('button', { name: 'New Chat' }).click();

    await expect(
      page.getByRole('heading', { name: /Ask anything about/ })
    ).toBeVisible();

    await expect(
      page.getByText('TaskGroup vs asyncio.gather()')
    ).toBeVisible();
  });

  test('should display starter prompts in an empty conversation', async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 900 });

    await page.getByRole('button', { name: 'New Chat' }).click();

    await expect(
      page.getByRole('button', {
        name: /Compare asyncio\.TaskGroup\(\) vs asyncio\.gather\(\)/,
      })
    ).toBeVisible();

    await expect(
      page.getByRole('button', {
        name: /Why does hybrid BM25 \+ dense retrieval/,
      })
    ).toBeVisible();

    await expect(
      page.getByRole('button', {
        name: /Explain how asyncio\.Semaphore/,
      })
    ).toBeVisible();
  });

  test('should send a question and display the AI response', async ({ page }) => {
    const question = 'Explain asyncio.TaskGroup and asyncio.gather';

    await page.getByLabel('Ask AI Tutor a question').fill(question);
    await page.locator('form button[type="submit"]').click();

    await expect(page.getByText(question, { exact: true })).toBeVisible();

    await expect(
      page.getByText(/Great question about/)
    ).toBeVisible({ timeout: 15000 });

    await expect(
      page.getByText(/structured concurrency/)
    ).toBeVisible();
  });

  test('should display citations after sending a question', async ({ page }) => {
    await page.getByLabel('Ask AI Tutor a question').fill(
      'Explain asyncio.TaskGroup'
    );

    await page.locator('form button[type="submit"]').click();

    await expect(
      page.getByText(/Great question about/)
    ).toBeVisible({ timeout: 15000 });

    await expect(
      page.getByText('Week_03_AsyncIO_Concurrency.pdf · p. 14')
    ).toBeVisible();

    await expect(
      page.getByText('RAG_Evaluation_Playbook.pdf · p. 4')
    ).toBeVisible();
  });

  test('should send a starter prompt', async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 900 });

    await page.getByRole('button', { name: 'New Chat' }).click();

    await page.getByRole('button', {
      name: /Compare asyncio\.TaskGroup\(\) vs asyncio\.gather\(\)/,
    }).click();

    await expect(
      page.getByText(/Compare asyncio\.TaskGroup\(\) vs asyncio\.gather\(\)/)
    ).toBeVisible();

    await expect(
      page.getByText(/Great question about/)
    ).toBeVisible({ timeout: 15000 });
  });

  test('should mark an assistant response as helpful', async ({ page }) => {
    const helpfulButton = page.getByRole('button', {
      name: 'Helpful',
      exact: true,
    }).first();

    await helpfulButton.click();

    await expect(helpfulButton).toHaveClass(/text-success/);
  });

  test('should mark an assistant response as not helpful', async ({ page }) => {
    const notHelpfulButton = page.getByRole('button', {
      name: 'Not helpful',
      exact: true,
    }).first();

    await notHelpfulButton.click();

    await expect(notHelpfulButton).toHaveClass(/text-error/);
  });

  test('should allow changing feedback from helpful to not helpful', async ({ page }) => {
    const helpfulButton = page.getByRole('button', {
      name: 'Helpful',
      exact: true,
    }).first();

    const notHelpfulButton = page.getByRole('button', {
      name: 'Not helpful',
      exact: true,
    }).first();

    await helpfulButton.click();

    await expect(helpfulButton).toHaveClass(/text-success/);

    await notHelpfulButton.click();

    await expect(notHelpfulButton).toHaveClass(/text-error/);
    await expect(helpfulButton).not.toHaveClass(/text-success/);
  });

  test('should delete a conversation', async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 900 });

    await page.getByRole('button', { name: 'Delete conversation' }).first().click();

    await expect(
      page.getByText('TaskGroup vs asyncio.gather()')
    ).not.toBeVisible();
  });

  test('should collapse and reopen chat history', async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 900 });

    await page.getByRole('button', { name: 'Collapse chat history' }).click();

    await expect(
      page.getByRole('button', { name: 'Show chat history' })
    ).toBeVisible();

    await page.getByRole('button', { name: 'Show chat history' }).click();

    await expect(
      page.getByRole('button', { name: 'Collapse chat history' })
    ).toBeVisible();
  });

  test('should keep Send disabled when the message is empty', async ({ page }) => {
    await page.getByLabel('Ask AI Tutor a question').fill('');

    await expect(
      page.locator('form button[type="submit"]')
    ).toBeDisabled();
  });

  test('should keep Send disabled when the message contains only spaces', async ({ page }) => {
    await page.getByLabel('Ask AI Tutor a question').fill('   ');

    await expect(
      page.locator('form button[type="submit"]')
    ).toBeDisabled();
  });
});

test.describe('AI Tutor in Super Admin Read-only View As', () => {
  test.beforeEach(async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 900 });

    await page.goto('/login');

    await page.getByLabel('Work email').fill('superadmin@meridian.io');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/platform');

    await page.locator('#platform-account-search').fill('asha@nisum.com');

    const row = page
      .locator('#accounts tbody tr')
      .filter({ hasText: 'asha@nisum.com' });

    await expect(row).toBeVisible();

    await row.getByRole('button', { name: 'View As' }).click();

    const dialog = page.getByRole('dialog');

    await expect(dialog).toBeVisible();

    await dialog
      .getByRole('button', { name: /Nisum Consulting Pvt Ltd/ })
      .click();

    await expect(page).toHaveURL('/');

    await expect(
      page.getByText('Viewing Asha Kulkarni as learner (read-only).')
    ).toBeVisible();

    await page.goto('/courses/c1/tutor');
  });

  test('should disable AI Tutor messaging in read-only mode', async ({ page }) => {
    const input = page.getByLabel('Ask AI Tutor a question');
    const sendButton = page.locator('form button[type="submit"]');

    await expect(input).toBeDisabled();
    await expect(sendButton).toBeDisabled();

    await expect(input).toHaveAttribute(
      'placeholder',
      'Read-only View As mode: messaging disabled'
    );
  });

  test('should prevent creating a new chat in read-only mode', async ({ page }) => {
    await expect(
      page.getByText('TaskGroup vs asyncio.gather()')
    ).toBeVisible();

    await page.getByRole('button', { name: 'New Chat' }).click();

    await expect(
      page.getByText('TaskGroup vs asyncio.gather()')
    ).toBeVisible();

    await expect(
      page.getByRole('heading', { name: /Ask anything about/ })
    ).not.toBeVisible();
  });
});
