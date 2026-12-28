
import { test, expect } from '@playwright/test';

test.describe('Welcome Page', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/welcome');
  });

  test('should display the welcome page heading', async ({ page }) => {
    await expect(
      page.getByRole('heading', {
        level: 1,
        name: /Smarter Learning\. Better Assessments\. Real Progress\./i,
      })
    ).toBeVisible();
  });

  test('should display the main platform features', async ({ page }) => {
    for (const name of ['AI Quiz Studio', 'Grounded AI Tutor', 'Assignments & Grading', 'Learning Analytics']) {
      await expect(page.getByRole('heading', { name })).toBeVisible();
    }
  });

  test('should display the three learning journey steps', async ({ page }) => {
    for (const name of ['Access Your Workspace', 'Learn and Assess', 'Track Your Progress']) {
      await expect(page.getByRole('heading', { name })).toBeVisible();
    }
  });

  test('should navigate to the login page', async ({ page }) => {
    await page.locator('#platform').getByRole('link', { name: 'Sign In' }).click();

    await expect(page).toHaveURL(/\/login$/);
  });

  test('should navigate to the signup page', async ({ page }) => {
    await page.locator('#platform').getByRole('link', { name: 'Get Started' }).click();

    await expect(page).toHaveURL(/\/signup$/);
  });

  test('should display the platform description', async ({ page }) => {
    await expect(page.getByText('AI-Powered Learning & Assessment Platform')).toBeVisible();
  });
});
