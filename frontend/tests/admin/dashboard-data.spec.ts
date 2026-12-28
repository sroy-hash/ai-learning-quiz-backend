
import { test, expect } from '@playwright/test';

test.describe('Admin Dashboard Data', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');
    await page.getByLabel('Work email').fill('sana@meridian.io');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/');
  });

  test('should display the correct organisation name and admin welcome message', async ({ page }) => {
    await expect(
  page.getByText('Nisum Consulting Pvt Ltd', { exact: true })
).toBeVisible();
    await expect(
      page.getByRole('heading', { name: 'Welcome back, Sana' })
    ).toBeVisible();
  });

  test('should display the correct dashboard summary values', async ({ page }) => {
    const coursesCard = page.getByRole('link', { name: /Active Courses/ });
    await expect(coursesCard).toContainText('6');
    await expect(coursesCard).toContainText('5 active');

    const learnersCard = page.getByRole('link', { name: /Total Learners/ });
    await expect(learnersCard).toContainText('7');
    await expect(learnersCard).toContainText('2 trainers');

    const quizzesCard = page.getByRole('link', { name: /Published Quizzes/ });
    await expect(quizzesCard).toContainText('3');
    await expect(quizzesCard).toContainText('4 total in org');

    const scoreCard = page.getByRole('link', { name: /Average Quiz Score/ });
    await expect(scoreCard).toContainText('85%');
    await expect(scoreCard).toContainText('4 attempts graded');
  });

  test('should display the correct course details in the overview table', async ({ page }) => {
    const table = page.getByRole('table');

    await expect(table.getByText('GenAI Engineering Foundations')).toBeVisible();
    await expect(table.getByText('CRS-101')).toBeVisible();
    await expect(table.getByText('Rohan Mehta').first()).toBeVisible();
    await expect(table.getByText('26', { exact: true })).toBeVisible();
    await expect(table.getByText('86%', { exact: true })).toBeVisible();

    await expect(table.getByText('Python Async Programming')).toBeVisible();
    await expect(table.getByText('CRS-102')).toBeVisible();
    await expect(table.getByText('24', { exact: true })).toBeVisible();
    await expect(table.getByText('85%', { exact: true })).toBeVisible();

    await expect(table.getByText('RAG & Vector Retrieval Systems')).toBeVisible();
    await expect(table.getByText('Prompt Engineering')).toBeVisible();
    await expect(table.getByText('FastAPI Development')).toBeVisible();
  });

  test('should display only the first five courses in the overview table', async ({ page }) => {
    const table = page.getByRole('table');

    await expect(table.locator('tbody tr')).toHaveCount(5);
    await expect(table.getByText('FastAPI Development')).toBeVisible();
    await expect(table.getByText('AI Evaluation & Testing')).toHaveCount(0);
  });

  test('should display the correct pending invitation count', async ({ page }) => {
    await expect(
      page.getByText('2 pending', { exact: true })
    ).toBeVisible();

    await expect(
      page.getByText(/Track onboarding invites sent to trainers and learners/)
    ).toBeVisible();
  });

  test('should display recent workspace activity', async ({ page }) => {
    await expect(
      page.getByRole('heading', { name: 'Recent Workspace Activity' })
    ).toBeVisible();

    const activitySection = page
      .getByRole('heading', { name: 'Recent Workspace Activity' })
      .locator('..');

    await expect(activitySection.locator('ul li').first()).toBeVisible();
  });
});
