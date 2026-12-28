
import { test, expect } from '@playwright/test';

test.describe('Admin Dashboard Navigation', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');
    await page.getByLabel('Work email').fill('sana@meridian.io');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/');
  });

  test('Active Courses card should navigate to Courses page', async ({ page }) => {
    await page.getByRole('link', { name: /Active Courses/ }).click();

    await expect(page).toHaveURL('/courses');
  });

  test('Total Learners card should navigate to Team page', async ({ page }) => {
    await page.getByRole('link', { name: /Total Learners/ }).click();

    await expect(page).toHaveURL('/settings/team');
  });

  test('Published Quizzes card should navigate to Quizzes page', async ({ page }) => {
    await page.getByRole('link', { name: /Published Quizzes/ }).click();

    await expect(page).toHaveURL('/quizzes');
  });

  test('Average Quiz Score card should navigate to Analytics page', async ({ page }) => {
    await page.getByRole('link', { name: /Average Quiz Score/ }).click();

    await expect(page).toHaveURL('/analytics');
  });

  test('course title should navigate to its course details page', async ({ page }) => {
    await page.getByRole('link', { name: 'GenAI Engineering Foundations' }).click();

    await expect(page).toHaveURL(/\/courses\/c1$/);
  });

  test('View all should navigate to Courses page', async ({ page }) => {
    await page.getByRole('link', { name: 'View all' }).click();

    await expect(page).toHaveURL('/courses');
  });

  test('Manage Invitations should navigate to Invitations tab', async ({ page }) => {
    await page.getByRole('link', { name: 'Manage Invitations' }).click();

    await expect(page).toHaveURL(/\/settings\/team\?tab=invitations$/);
  });
});
