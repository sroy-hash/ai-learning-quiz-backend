
import { test, expect } from '@playwright/test';

test.describe('Trainer Quiz Results', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');
    await page.getByLabel('Work email').fill('rohan@nisum.com');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/');
    await page.goto('/quizzes/q-week3/results');

    await expect(
      page.getByRole('heading', {
        name: 'Week 3 Quiz — AsyncIO & Concurrency',
      })
    ).toBeVisible();
  });

  test('display quiz title and analytics heading', async ({ page }) => {
    await expect(page.getByText('Trainer Quiz Analytics')).toBeVisible();

    await expect(
      page.getByRole('heading', {
        name: 'Week 3 Quiz — AsyncIO & Concurrency',
      })
    ).toBeVisible();
  });

  test('display quiz question count, difficulty and due date', async ({ page }) => {
    await expect(
      page.getByText('5 questions · Medium · Due Dec 20, 2026')
    ).toBeVisible();
  });

  test('display Edit Quiz navigation link', async ({ page }) => {
    const link = page.getByRole('link', { name: 'Edit Quiz' });

    await expect(link).toBeVisible();
    await expect(link).toHaveAttribute('href', '/quizzes/q-week3/edit');
  });

  test('display Remind Pending button', async ({ page }) => {
    await expect(
      page.getByRole('button', { name: 'Remind Pending' })
    ).toBeVisible();
  });

  test('allow Trainer to send pending learner reminders', async ({ page }) => {
    await page.getByRole('button', { name: 'Remind Pending' }).click();

    await expect(
      page.getByText('Reminder sent to pending learners.')
    ).toBeVisible();
  });

  test('display total number of submissions', async ({ page }) => {
    await expect(page.getByText('Submissions', { exact: true })).toBeVisible();

    const submissionsCard = page.locator('section').nth(1);

    await expect(submissionsCard.getByText('3', { exact: true })).toBeVisible();
  });

  test('display cohort average score', async ({ page }) => {
    await expect(page.getByText('Cohort Average')).toBeVisible();
    await expect(page.getByText('80%', { exact: true }).first()).toBeVisible();
  });

  test('display learner pass rate', async ({ page }) => {
    await expect(page.getByText('Pass Rate (≥70%)')).toBeVisible();
    await expect(page.getByText('67%', { exact: true })).toBeVisible();
  });

  test('display Learner Attempts table and column headers', async ({ page }) => {
    await expect(
      page.getByRole('heading', { name: 'Learner Attempts' })
    ).toBeVisible();

    const table = page.getByRole('table');

    await expect(table.getByRole('columnheader', { name: 'Learner' })).toBeVisible();
    await expect(table.getByRole('columnheader', { name: 'Score' })).toBeVisible();
    await expect(table.getByRole('columnheader', { name: 'Correct' })).toBeVisible();
    await expect(table.getByRole('columnheader', { name: 'Duration' })).toBeVisible();
    await expect(table.getByRole('columnheader', { name: 'Status' })).toBeVisible();
    await expect(table.getByRole('columnheader', { name: 'Completed' })).toBeVisible();
  });

  test('display learner names and quiz scores', async ({ page }) => {
    const table = page.getByRole('table');

    await expect(table.getByText('Asha Kulkarni')).toBeVisible();
    await expect(table.getByText('Vikram Rao')).toBeVisible();
    await expect(table.getByText('Meera Nair')).toBeVisible();

    await expect(table.getByText('80%', { exact: true })).toBeVisible();
    await expect(table.getByText('60%', { exact: true })).toBeVisible();
    await expect(table.getByText('100%', { exact: true })).toBeVisible();
  });

  test('display correct answer counts and attempt durations', async ({ page }) => {
    const table = page.getByRole('table');

    await expect(table.getByText('4 / 5')).toBeVisible();
    await expect(table.getByText('3 / 5')).toBeVisible();
    await expect(table.getByText('5 / 5')).toBeVisible();

    await expect(table.getByText('12m 40s')).toBeVisible();
    await expect(table.getByText('16m 05s')).toBeVisible();
    await expect(table.getByText('10m 52s')).toBeVisible();
  });

  test('display learner statuses and completion dates', async ({ page }) => {
    const table = page.getByRole('table');

    await expect(table.getByText('Passed').first()).toBeVisible();
    await expect(table.getByText('Needs Review')).toBeVisible();

    await expect(table.getByText('Dec 15, 2026').first()).toBeVisible();
    await expect(table.getByText('Dec 14, 2026')).toBeVisible();
  });
});
