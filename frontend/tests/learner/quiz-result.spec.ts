
import { test, expect } from '@playwright/test';

test.describe('Learner Quiz Result', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');
    await page.getByLabel('Work email').fill('asha@nisum.com');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/');
    await page.goto('/attempts/attempt-week3');
  });

  test('should display the quiz result summary', async ({ page }) => {
    await expect(
      page.getByRole('heading', {
        name: 'Week 3 Quiz — AsyncIO & Concurrency',
      })
    ).toBeVisible();

    await expect(page.getByText('Passed', { exact: true })).toBeVisible();
    await expect(page.getByText('80%', { exact: true })).toBeVisible();
    await expect(page.getByText('4 / 5 correct')).toBeVisible();
    await expect(
      page.getByText(/GenAI Engineering Foundations/)
    ).toBeVisible();
    await expect(page.getByText(/Dec 15, 2026/)).toBeVisible();
    await expect(page.getByText(/12m 40s/)).toBeVisible();
  });

  test('should display the question-by-question review section', async ({ page }) => {
    await expect(
      page.getByRole('heading', { name: 'Question-by-Question Review' })
    ).toBeVisible();

    await expect(page.getByText('Q1 · TaskGroups & Exception Handling')).toBeVisible();
    await expect(page.getByText('Q5 · Event Loop & Coroutines')).toBeVisible();
  });

  test('should display correct answers with explanations', async ({ page }) => {
    await expect(page.getByText('Correct', { exact: true })).toHaveCount(4);

    await expect(
      page.getByText(
        'asyncio.TaskGroup implements structured concurrency and bundles failures in an ExceptionGroup.'
      )
    ).toBeVisible();

    await expect(
      page.getByText(
        'await is only valid inside an async def coroutine function body.'
      )
    ).toBeVisible();
  });

  test('should display an incorrect answer and its correct answer', async ({ page }) => {
    await expect(page.getByText('Incorrect', { exact: true })).toHaveCount(1);

    await expect(
      page.getByText('Your answer:', { exact: true }).nth(2)
    ).toBeVisible();

    await expect(page.getByText('asyncio.Lock', { exact: true })).toBeVisible();

    await expect(
      page.getByText('Correct answer:', { exact: true })
    ).toBeVisible();

    await expect(
      page.getByText('asyncio.Semaphore(8)', { exact: true })
    ).toBeVisible();

    await expect(
      page.getByText(
        'asyncio.Lock allows only 1 holder at a time; asyncio.Semaphore(8) caps concurrency at 8.'
      )
    ).toBeVisible();
  });

  test('should navigate to the quiz when Retake Quiz is clicked', async ({ page }) => {
    await page.getByRole('link', { name: 'Retake Quiz' }).click();

    await expect(page).toHaveURL('/quizzes/q-week3/take');
  });

  test('should navigate to the AI Tutor when Review with AI Tutor is clicked', async ({ page }) => {
    await page.getByRole('link', { name: 'Review with AI Tutor' }).click();

    await expect(page).toHaveURL('/courses/c1/tutor');
  });

  test('should navigate to Progress when View Progress is clicked', async ({ page }) => {
    await page.getByRole('link', { name: 'View Progress' }).click();

    await expect(page).toHaveURL('/progress');
  });

  test('should display a not found message for an invalid result', async ({ page }) => {
    await page.goto('/attempts/invalid-attempt-id');

    await expect(
      page.getByRole('heading', {
        name: 'Quiz result not found in this organisation',
      })
    ).toBeVisible();

    await expect(
      page.getByRole('link', { name: 'Back to Quizzes' })
    ).toBeVisible();
  });

  test('should navigate back to Quizzes from the not found page', async ({ page }) => {
    await page.goto('/attempts/invalid-attempt-id');
    await page.getByRole('link', { name: 'Back to Quizzes' }).click();

    await expect(page).toHaveURL('/quizzes');
  });

  test('should display a result without question review when answers are empty', async ({ page }) => {
    await page.goto('/attempts/attempt-week2');

    await expect(
      page.getByRole('heading', {
        name: 'Week 2 Quiz — Structured Outputs & Schemas',
      })
    ).toBeVisible();

    await expect(page.getByText('100%', { exact: true })).toBeVisible();

    await expect(
      page.getByRole('heading', { name: 'Question-by-Question Review' })
    ).not.toBeVisible();
  });
});

test.describe('Learner Low Score Quiz Result', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');
    await page.getByLabel('Work email').fill('vikram@nisum.com');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/');
    await page.goto('/attempts/attempt-v-1');
  });

  test('should display the low score with warning styling', async ({ page }) => {
    await expect(
      page.getByRole('heading', {
        name: 'Week 3 Quiz — AsyncIO & Concurrency',
      })
    ).toBeVisible();

    await expect(
      page.getByText('Needs Review', { exact: true })
    ).toBeVisible();

    await expect(
      page.getByText('60%', { exact: true })
    ).toHaveClass(/text-warning/);

    await expect(page.getByText('3 / 5 correct')).toBeVisible();

    await expect(
      page.getByRole('heading', { name: 'Question-by-Question Review' })
    ).not.toBeVisible();
  });
});
