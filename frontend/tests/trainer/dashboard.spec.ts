
import { test, expect } from '@playwright/test';

test.describe('Trainer Dashboard', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');
    await page.getByLabel('Work email').fill('rohan@nisum.com');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/');
    await expect(page.getByText('Welcome back, Rohan')).toBeVisible();
  });

  test('display Trainer welcome heading and designation', async ({ page }) => {
    await expect(page.getByText('Trainer Workspace')).toBeVisible();
    await expect(page.getByText('Lead AI Curriculum Trainer')).toBeVisible();
    await expect(page.getByText('Welcome back, Rohan')).toBeVisible();
  });

  test('display Upload Material and Generate Quiz links', async ({ page }) => {
  await expect(page.getByRole('link', { name: /Upload Material/i })).toBeVisible();
  await expect(page.getByRole('link', { name: /Generate Quiz/i })).toBeVisible();
});

  test('display all four dashboard statistics', async ({ page }) => {
    await expect(page.getByText('Active Courses')).toBeVisible();
    await expect(page.getByText('Enrolled Seats')).toBeVisible();
    await expect(page.getByText('Pending Grading')).toBeVisible();
    await expect(page.getByText('Avg Cohort Score')).toBeVisible();
  });

  test('display Pending Trainer Actions section', async ({ page }) => {
    await expect(page.getByText('Pending Trainer Actions')).toBeVisible();
  });

  test('display Recent Quiz Attempts section', async ({ page }) => {
    await expect(page.getByText('Recent Quiz Attempts')).toBeVisible();
  });

  test('verify Recent Quiz Attempts table headers', async ({ page }) => {
    const table = page.locator('table').filter({
      has: page.getByRole('columnheader', { name: 'Learner' }),
    });

    await expect(table).toBeVisible();
    await expect(table.getByRole('columnheader', { name: 'Learner' })).toBeVisible();
    await expect(table.getByRole('columnheader', { name: 'Quiz' })).toBeVisible();
    await expect(table.getByRole('columnheader', { name: 'Score' })).toBeVisible();
    await expect(table.getByRole('columnheader', { name: 'Date' })).toBeVisible();
  });

  test('display Your Courses section', async ({ page }) => {
    await expect(page.getByText('Your Courses')).toBeVisible();
  });

  test('display course details', async ({ page }) => {
    const coursesSection = page.locator('section').filter({
      has: page.getByText('Your Courses'),
    });

    await expect(coursesSection).toBeVisible();
    await expect(coursesSection.locator('a, button').first()).toBeVisible();
  });

  test('display course navigation links', async ({ page }) => {
    const coursesSection = page.locator('section').filter({
      has: page.getByText('Your Courses'),
    });

    await expect(coursesSection.getByText('Materials').first()).toBeVisible();
    await expect(coursesSection.getByText('Topics').first()).toBeVisible();
    await expect(coursesSection.getByText('Quizzes').first()).toBeVisible();
    await expect(coursesSection.getByText('Assignments').first()).toBeVisible();
    await expect(coursesSection.getByText('AI Quality').first()).toBeVisible();
  });

  test('display AI Quality Snapshot section', async ({ page }) => {
    await expect(page.getByText('AI Quality Snapshot')).toBeVisible();
  });

  test('display Faithfulness and Hallucination Rate metrics', async ({ page }) => {
    await expect(page.getByText('Faithfulness')).toBeVisible();
    await expect(page.getByText('Hallucination Rate')).toBeVisible();
  });

  test('display Full Report navigation', async ({ page }) => {
    await expect(page.getByText('Full Report')).toBeVisible();
  });
});
