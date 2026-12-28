
import { test, expect } from '@playwright/test';

test.describe('Trainer Grading Workspace', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');
    await page.getByLabel('Work email').fill('rohan@nisum.com');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/');
    await page.goto('/assignments/a1/submissions');
  });

  test('display assignment title and details', async ({ page }) => {
    await expect(page.getByRole('heading', { name: 'Async HTTP Rate-Limited Fetcher' })).toBeVisible();
    await expect(page.getByText(/Assignment 01/)).toBeVisible();
    await expect(page.getByText(/Max marks: 100/)).toBeVisible();
    await expect(page.getByText(/Due Dec 22, 2026/)).toBeVisible();
  });

  test('display Back to Assignments navigation', async ({ page }) => {
    await expect(page.getByRole('link', { name: 'Back to Assignments' })).toHaveAttribute(
      'href',
      '/courses/c1/assignments'
    );
  });

  test('display submission count and queue', async ({ page }) => {
    await expect(page.getByText('1 submission(s)')).toBeVisible();
    await expect(page.getByText('Submission Queue (1)')).toBeVisible();
  });

  test('display learner name in submission queue', async ({ page }) => {
    await expect(page.getByText('Meera Nair')).toBeVisible();
  });

  test('display learner submitted file details', async ({ page }) => {
    await expect(page.getByText(/\.py$/)).toBeVisible();
  });

  test('display AI suggested marks', async ({ page }) => {
    await expect(page.getByText(/AI Suggested:/)).toBeVisible();
  });

  test('display learner submission summary and benchmark', async ({ page }) => {
    await expect(page.locator('pre')).toBeVisible();
    await expect(page.getByText(/Benchmark:/)).toBeVisible();
  });

  test('display Trainer Evaluation section', async ({ page }) => {
    await expect(page.getByRole('heading', { name: 'Trainer Evaluation' })).toBeVisible();
  });

  test('display Final Marks input with valid range', async ({ page }) => {
    const marks = page.getByLabel(/Final Marks/);

    await expect(marks).toBeVisible();
    await expect(marks).toHaveAttribute('type', 'number');
    await expect(marks).toHaveAttribute('min', '0');
    await expect(marks).toHaveAttribute('max', '100');
  });

  test('allow Trainer to enter feedback', async ({ page }) => {
    const feedback = page.getByLabel(/Trainer Feedback/);

    await expect(feedback).toBeVisible();
    await feedback.fill('Good work. The implementation meets the requirements.');
    await expect(feedback).toHaveValue(
      'Good work. The implementation meets the requirements.'
    );
  });

  test('display Save Draft and Publish Grade buttons', async ({ page }) => {
    await expect(page.getByRole('button', { name: 'Save Draft' })).toBeVisible();
    await expect(page.getByRole('button', { name: /Publish/ })).toBeVisible();
  });

  test('allow Trainer to update final marks', async ({ page }) => {
    const marks = page.getByLabel(/Final Marks/);

    await marks.fill('85');
    await expect(marks).toHaveValue('85');
  });
});
