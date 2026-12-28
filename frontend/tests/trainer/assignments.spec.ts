
import { test, expect } from '@playwright/test';

test.describe('Trainer Assignments', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');
    await page.getByLabel('Work email').fill('rohan@nisum.com');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/');
    await page.goto('/courses/c1/assignments');
  });

  test('display Trainer Assignments page heading and description', async ({ page }) => {
    await expect(page.getByRole('heading', { name: 'Trainer Assignments' })).toBeVisible();
    await expect(page.getByText('Create assignments, track learner submissions, and launch the grading workspace.')).toBeVisible();
  });

  test('display New Assignment button', async ({ page }) => {
    await expect(page.getByRole('button', { name: 'New Assignment' })).toBeVisible();
  });

  test('display existing assignment titles', async ({ page }) => {
    await expect(page.getByRole('heading', { name: 'Async HTTP Rate-Limited Fetcher' })).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Prompt Evaluation Harness' })).toBeVisible();
  });

  test('display assignment topics and descriptions', async ({ page }) => {
    await expect(page.getByText('Blocking I/O & Semaphores')).toBeVisible();
    await expect(page.getByText('Prompt Evaluation & Guardrails')).toBeVisible();
    await expect(page.getByText(/Build a resilient async HTTP client/)).toBeVisible();
  });

  test('display assignment status and due date information', async ({ page }) => {
    const firstAssignment = page.locator('article').filter({
      has: page.getByRole('heading', { name: 'Async HTTP Rate-Limited Fetcher' }),
    });

    const secondAssignment = page.locator('article').filter({
      has: page.getByRole('heading', { name: 'Prompt Evaluation Harness' }),
    });

    await expect(firstAssignment.getByText('Published')).toBeVisible();
    await expect(firstAssignment.getByText(/Due Dec 22, 2026/)).toBeVisible();
    await expect(secondAssignment.getByText('Completed')).toBeVisible();
    await expect(secondAssignment.getByText(/Due Dec 08, 2026/)).toBeVisible();
  });

  test('display submission statistics for each assignment', async ({ page }) => {
    const firstAssignment = page.locator('article').filter({
      has: page.getByRole('heading', { name: 'Async HTTP Rate-Limited Fetcher' }),
    });

    const secondAssignment = page.locator('article').filter({
      has: page.getByRole('heading', { name: 'Prompt Evaluation Harness' }),
    });

    const firstStats = firstAssignment.locator('.grid.grid-cols-3');
    const secondStats = secondAssignment.locator('.grid.grid-cols-3');

    await expect(firstStats.locator('div').nth(0).locator('p').first()).toHaveText('1');
    await expect(firstStats.locator('div').nth(1).locator('p').first()).toHaveText('1');
    await expect(firstStats.locator('div').nth(2).locator('p').first()).toHaveText('0');

    await expect(secondStats.locator('div').nth(0).locator('p').first()).toHaveText('1');
    await expect(secondStats.locator('div').nth(1).locator('p').first()).toHaveText('0');
    await expect(secondStats.locator('div').nth(2).locator('p').first()).toHaveText('1');
  });

  test('provide Grade Submissions navigation for assignments', async ({ page }) => {
    const firstAssignment = page.locator('article').filter({
      has: page.getByRole('heading', { name: 'Async HTTP Rate-Limited Fetcher' }),
    });

    await expect(firstAssignment.getByRole('link', { name: 'Grade Submissions' }))
      .toHaveAttribute('href', '/assignments/a1/submissions');
  });

  test('open the New Assignment form', async ({ page }) => {
    await page.getByRole('button', { name: 'New Assignment' }).click();

    await expect(page.getByRole('heading', { name: 'Create Assignment' })).toBeVisible();
    await expect(page.getByLabel('Assignment title')).toBeVisible();
    await expect(page.getByLabel('Assignment topic')).toBeVisible();
    await expect(page.getByLabel('Assignment due date')).toBeVisible();
    await expect(page.getByLabel('Assignment total marks')).toBeVisible();
    await expect(page.getByLabel('Assignment description')).toBeVisible();
  });

  test('close the New Assignment form', async ({ page }) => {
    await page.getByRole('button', { name: 'New Assignment' }).click();
    await page.getByRole('button', { name: 'Close Form' }).click();

    await expect(page.getByRole('heading', { name: 'Create Assignment' })).not.toBeVisible();
  });

  test('require an assignment title before publishing', async ({ page }) => {
    await page.getByRole('button', { name: 'New Assignment' }).click();

    await expect(page.getByLabel('Assignment title')).toHaveAttribute('required', '');
  });

  test('create and publish a new assignment successfully', async ({ page }) => {
    await page.getByRole('button', { name: 'New Assignment' }).click();

    await page.getByLabel('Assignment title').fill('Playwright Testing Assignment');
    await page.getByLabel('Assignment topic').fill('Frontend Testing');
    await page.getByLabel('Assignment description').fill(
      'Create automated tests for the trainer assignments page.'
    );

    await page.getByRole('button', { name: 'Publish Assignment' }).click();

    const newAssignment = page.locator('article').filter({
      has: page.getByRole('heading', { name: 'Playwright Testing Assignment' }),
    });

    await expect(newAssignment).toBeVisible();
    await expect(newAssignment.getByText('Published')).toBeVisible();
    await expect(newAssignment.getByText('Frontend Testing')).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Create Assignment' })).not.toBeVisible();
  });

  test('display Draft with AI option in the creation form', async ({ page }) => {
    await page.getByRole('button', { name: 'New Assignment' }).click();

    await expect(page.getByRole('button', { name: 'Draft with AI' })).toBeVisible();
  });
});
