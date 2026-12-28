import { test, expect } from '@playwright/test';

test.describe('Learner Progress', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');
    await page.getByLabel('Work email').fill('asha@nisum.com');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/');
    await page.goto('/progress');

    await expect(
      page.getByRole('heading', { name: 'Weak Topics & Progress' })
    ).toBeVisible();
  });

  test('should display the progress page heading and description', async ({ page }) => {
    await expect(
      page.getByRole('heading', { name: 'Weak Topics & Progress' })
    ).toBeVisible();

    await expect(
      page.getByText(/Pinpoint knowledge gaps automatically derived from your quiz attempts/)
    ).toBeVisible();
  });

  test('should display the overall quiz average', async ({ page }) => {
    await expect(page.getByText('Overall Quiz Avg')).toBeVisible();
    await expect(page.getByText('90%', { exact: true })).toBeVisible();
  });

  test('should display all weak topics', async ({ page }) => {
    await expect(page.getByText('Topics Needing Attention')).toBeVisible();
    await expect(page.getByText('Blocking I/O & Semaphores')).toBeVisible();
    await expect(page.getByText('Hybrid Retrieval & Reranking')).toBeVisible();
    await expect(page.getByText('TaskGroups & ExceptionGroup')).toBeVisible();
  });

  test('should display weak topic mastery percentages', async ({ page }) => {
    const blockingTopic = page.locator('article').filter({
      hasText: 'Blocking I/O & Semaphores',
    });

    const retrievalTopic = page.locator('article').filter({
      hasText: 'Hybrid Retrieval & Reranking',
    });

    const taskGroupsTopic = page.locator('article').filter({
      hasText: 'TaskGroups & ExceptionGroup',
    });

    await expect(blockingTopic).toContainText('58% mastery');
    await expect(retrievalTopic).toContainText('66% mastery');
    await expect(taskGroupsTopic).toContainText('71% mastery');
  });

  test('should display missed question counts for weak topics', async ({ page }) => {
    const blockingTopic = page.locator('article').filter({
      hasText: 'Blocking I/O & Semaphores',
    });

    const retrievalTopic = page.locator('article').filter({
      hasText: 'Hybrid Retrieval & Reranking',
    });

    const taskGroupsTopic = page.locator('article').filter({
      hasText: 'TaskGroups & ExceptionGroup',
    });

    await expect(blockingTopic).toContainText('3 missed question(s)');
    await expect(retrievalTopic).toContainText('2 missed question(s)');
    await expect(taskGroupsTopic).toContainText('1 missed question(s)');
  });

  test('should display descriptions for weak topics', async ({ page }) => {
    await expect(
      page.getByText(/asyncio\.Lock, asyncio\.Semaphore/)
    ).toBeVisible();

    await expect(
      page.getByText(/Reciprocal Rank Fusion/)
    ).toBeVisible();

    await expect(
      page.getByText(/except\* filtering syntax/)
    ).toBeVisible();
  });

  test('should display all strong topics', async ({ page }) => {
    await expect(page.getByText('Strong Topics')).toBeVisible();

    await expect(
      page.getByText('Structured Outputs & Pydantic v2')
    ).toBeVisible();

    await expect(
      page.getByText('Event Loop & Coroutines')
    ).toBeVisible();

    await expect(
      page.getByText('Prompt Evaluation & Guardrails')
    ).toBeVisible();
  });

  test('should display strong topic mastery percentages', async ({ page }) => {
    await expect(page.getByText('96%', { exact: true })).toBeVisible();
    await expect(page.getByText('91%', { exact: true })).toBeVisible();
    await expect(page.getByText('89%', { exact: true })).toBeVisible();
  });

  test('should display the recent attempts section', async ({ page }) => {
    await expect(page.getByText('Recent Attempts')).toBeVisible();

    await expect(
      page.getByRole('link', {
        name: 'Week 3 Quiz — AsyncIO & Concurrency',
      })
    ).toBeVisible();

    await expect(
      page.getByRole('link', {
        name: 'Week 2 Quiz — Structured Outputs & Schemas',
      })
    ).toBeVisible();
  });

  test('should display recent attempt scores and dates', async ({ page }) => {
    await expect(page.getByText('80%', { exact: true })).toBeVisible();
    await expect(page.getByText('100%', { exact: true })).toBeVisible();

    await expect(page.getByText('Dec 15, 2026')).toBeVisible();
    await expect(page.getByText('Dec 10, 2026')).toBeVisible();
  });

  test('should navigate to the Week 3 quiz result', async ({ page }) => {
    await page.getByRole('link', {
      name: 'Week 3 Quiz — AsyncIO & Concurrency',
    }).click();

    await expect(page).toHaveURL('/attempts/attempt-week3');
  });

  test('should navigate to the AI Tutor from a weak topic', async ({ page }) => {
    const blockingTopic = page.locator('article').filter({
      hasText: 'Blocking I/O & Semaphores',
    });

    await blockingTopic.getByRole('link', {
      name: 'Ask AI Tutor',
    }).click();

    await expect(page).toHaveURL('/courses/c1/tutor');
  });

  test('should navigate to published quizzes for practice', async ({ page }) => {
    const blockingTopic = page.locator('article').filter({
      hasText: 'Blocking I/O & Semaphores',
    });

    await blockingTopic.getByRole('link', {
      name: 'Practice Quiz',
    }).click();

    await expect(page).toHaveURL('/quizzes');
  });
});