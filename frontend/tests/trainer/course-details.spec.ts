
import { test, expect } from '@playwright/test';

test.describe('Trainer Course Details', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');
    await page.getByLabel('Work email').fill('rohan@nisum.com');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/');
    await page.goto('/courses/c1');
    await expect(page.getByText('Course Overview & Curriculum')).toBeVisible();
  });

  test('display course overview and description', async ({ page }) => {
    await expect(page.getByText('Course Overview & Curriculum')).toBeVisible();
    await expect(
      page.getByText(
        'Foundation models, structured generation, async Python patterns, evaluation harnesses, and production LLM integration.'
      )
    ).toBeVisible();
  });

  test('display course progress percentage', async ({ page }) => {
    await expect(page.getByText('75%', { exact: true })).toBeVisible();
    await expect(page.getByText('3 of 4 lessons done')).toBeVisible();
  });

  test('display all course modules', async ({ page }) => {
    await expect(
      page.getByRole('heading', { name: 'Module 1: Structured Generation' })
    ).toBeVisible();

    await expect(
      page.getByRole('heading', { name: 'Module 2: Evaluation Harnesses' })
    ).toBeVisible();
  });

  test('display all course lessons', async ({ page }) => {
    await expect(page.getByText('Designing resilient JSON schemas')).toBeVisible();
    await expect(page.getByText('Validating tool-call outputs with Pydantic')).toBeVisible();
    await expect(page.getByText('Regression suites & golden datasets')).toBeVisible();

    await expect(
      page.getByRole('button', { name: /Measuring p95 latency and token cost/ })
    ).toBeVisible();
  });

  test('display lesson durations', async ({ page }) => {
    await expect(page.getByText('16 min')).toBeVisible();
    await expect(page.getByText('19 min')).toBeVisible();
    await expect(page.getByText('24 min')).toBeVisible();
    await expect(page.getByText('18 min')).toBeVisible();
  });

  test('display module completion counts', async ({ page }) => {
    await expect(page.getByText('2/2 complete').first()).toBeVisible();
    await expect(page.getByText('1/2 complete')).toBeVisible();
  });

  test('display Up Next lesson information', async ({ page }) => {
    const upNext = page.getByRole('complementary');

    await expect(upNext.getByRole('heading', { name: 'Up Next' })).toBeVisible();
    await expect(upNext.getByText('Module 2 · Evaluation Harnesses')).toBeVisible();
    await expect(
      upNext.getByText('Measuring p95 latency and token cost')
    ).toBeVisible();
  });

  test('display instructor information', async ({ page }) => {
    await expect(page.getByText('Instructor', { exact: true })).toBeVisible();
    await expect(
      page.getByText('Rohan Mehta · Lead AI Trainer', { exact: true })
    ).toBeVisible();
  });

  test('display Generate Quiz navigation link', async ({ page }) => {
    const link = page.getByRole('link', { name: 'Generate Quiz' });

    await expect(link).toBeVisible();
    await expect(link).toHaveAttribute('href', '/courses/c1/quizzes/new');
  });

  test('display Manage Materials navigation link', async ({ page }) => {
    const link = page.getByRole('link', { name: 'Manage Materials' });

    await expect(link).toBeVisible();
    await expect(link).toHaveAttribute('href', '/courses/c1/material');
  });

  test('display Manage Assignments navigation link', async ({ page }) => {
    const link = page.getByRole('link', { name: 'Manage Assignments' });

    await expect(link).toBeVisible();
    await expect(link).toHaveAttribute('href', '/courses/c1/assignments');
  });

  test('allow Trainer to update lesson completion', async ({ page }) => {
    const lessonButton = page.getByRole('button', {
      name: /Measuring p95 latency and token cost/,
    });

    await expect(page.getByText('3 of 4 lessons done')).toBeVisible();
    await lessonButton.click();

    await expect(page.getByText('4 of 4 lessons done')).toBeVisible();
    await expect(page.getByText('2/2 complete').first()).toBeVisible();
  });
});
