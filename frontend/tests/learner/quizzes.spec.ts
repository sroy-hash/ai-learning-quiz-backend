
import { test, expect } from '@playwright/test';

test.describe('Learner Quizzes', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');
    await page.getByLabel('Work email').fill('asha@nisum.com');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/');
    await page.getByRole('link', { name: 'Quizzes' }).first().click();
    await expect(page).toHaveURL('/quizzes');
    await expect(
      page.getByRole('heading', { name: 'Quizzes', exact: true })
    ).toBeVisible();
  });

  test('should display the quizzes page heading and description', async ({ page }) => {
    await expect(
      page.getByRole('heading', { name: 'Quizzes', exact: true })
    ).toBeVisible();

    await expect(
      page.getByText(
        'All published quizzes assigned to your cohort.',
        { exact: false }
      )
    ).toBeVisible();
  });

  test('should display all published quizzes', async ({ page }) => {
    await expect(
      page.getByText('Week 3 Quiz — AsyncIO & Concurrency')
    ).toBeVisible();

    await expect(
      page.getByText('Week 2 Quiz — Structured Outputs & Schemas')
    ).toBeVisible();

    await expect(
      page.getByText('Hybrid Retrieval & Chunking Check')
    ).toBeVisible();
  });

  test('should not display draft quizzes', async ({ page }) => {
    await expect(
      page.getByText('Week 4 Tool Calling Check')
    ).toHaveCount(0);
  });

  test('should display the correct number of published quiz cards', async ({ page }) => {
    await expect(page.locator('article')).toHaveCount(3);
  });

  test('should display the course associated with each quiz', async ({ page }) => {
    const week3Card = page.locator('article').filter({
      hasText: 'Week 3 Quiz — AsyncIO & Concurrency',
    });

    const week2Card = page.locator('article').filter({
      hasText: 'Week 2 Quiz — Structured Outputs & Schemas',
    });

    const ragCard = page.locator('article').filter({
      hasText: 'Hybrid Retrieval & Chunking Check',
    });

    await expect(week3Card).toContainText('GenAI Engineering Foundations');
    await expect(week2Card).toContainText('Python Async Programming');
    await expect(ragCard).toContainText('RAG & Vector Retrieval Systems');
  });

  test('should display quiz difficulty and details', async ({ page }) => {
    const week3Card = page.locator('article').filter({
      hasText: 'Week 3 Quiz — AsyncIO & Concurrency',
    });

    await expect(week3Card).toContainText('Medium');
    await expect(week3Card).toContainText('20 min');
    await expect(week3Card).toContainText('5 questions');
    await expect(week3Card).toContainText('Due Dec 20, 2026');
  });

  test('should display previous quiz scores for attempted quizzes', async ({ page }) => {
    const week3Card = page.locator('article').filter({
      hasText: 'Week 3 Quiz — AsyncIO & Concurrency',
    });

    const week2Card = page.locator('article').filter({
      hasText: 'Week 2 Quiz — Structured Outputs & Schemas',
    });

    await expect(week3Card.getByText('Last Score: 80%')).toBeVisible();
    await expect(week2Card.getByText('Last Score: 100%')).toBeVisible();
  });

  test('should show not attempted status for quizzes without an attempt', async ({ page }) => {
    const ragCard = page.locator('article').filter({
      hasText: 'Hybrid Retrieval & Chunking Check',
    });

    await expect(ragCard.getByText('Not attempted yet')).toBeVisible();
    await expect(ragCard.getByText('Last Score')).toHaveCount(0);
  });

  test('should provide a retake option for previously attempted quizzes', async ({ page }) => {
    const week3Card = page.locator('article').filter({
      hasText: 'Week 3 Quiz — AsyncIO & Concurrency',
    });

    const week2Card = page.locator('article').filter({
      hasText: 'Week 2 Quiz — Structured Outputs & Schemas',
    });

    await expect(
      week3Card.getByRole('link', { name: 'Retake Quiz' })
    ).toBeVisible();

    await expect(
      week2Card.getByRole('link', { name: 'Retake Quiz' })
    ).toBeVisible();
  });

  test('should provide a take option for a quiz not attempted yet', async ({ page }) => {
    const ragCard = page.locator('article').filter({
      hasText: 'Hybrid Retrieval & Chunking Check',
    });

    await expect(
      ragCard.getByRole('link', { name: 'Take Quiz' })
    ).toBeVisible();
  });

  test('should navigate to the selected quiz when Take Quiz is clicked', async ({ page }) => {
    const ragCard = page.locator('article').filter({
      hasText: 'Hybrid Retrieval & Chunking Check',
    });

    await ragCard.getByRole('link', { name: 'Take Quiz' }).click();

    await expect(page).toHaveURL('/quizzes/q-rag-1/take');
  });

  test('should navigate to previous attempt details when the last score is clicked', async ({ page }) => {
    const week3Card = page.locator('article').filter({
      hasText: 'Week 3 Quiz — AsyncIO & Concurrency',
    });

    await week3Card.getByRole('link', { name: 'Last Score: 80%' }).click();

    await expect(page).toHaveURL(/\/attempts\/[^/]+$/);
  });
});
