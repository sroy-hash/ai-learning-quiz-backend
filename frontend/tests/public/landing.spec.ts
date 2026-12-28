
import { test, expect } from '@playwright/test';

test.describe('Welcome Page', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/welcome');
  });

  test('should display the welcome page heading', async ({ page }) => {
    await expect(
      page.getByRole('heading', {
        name: /Train faster, assess deeper, and guide every learner/i,
      })
    ).toBeVisible();
  });

  test('should display the main platform features', async ({ page }) => {
    await expect(page.getByText('AI Quiz Studio')).toBeVisible();
    await expect(page.getByText('Grounded AI Tutor')).toBeVisible();
    await expect(page.getByText('Assignments & Grading')).toBeVisible();
    await expect(page.getByText('Role-Based Analytics')).toBeVisible();
  });

  test('should display the three user roles', async ({ page }) => {
  await expect(page.getByRole('heading', { name: 'Admin Portal' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Trainer Portal' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Learner Portal' })).toBeVisible();
});

  test('should navigate to the login page', async ({ page }) => {
    await page.getByRole('link', { name: 'Sign in to workspace' }).click();

    await expect(page).toHaveURL(/\/login$/);
  });

  test('should navigate to the signup page', async ({ page }) => {
    await page.getByRole('link', { name: 'Create workspace account' }).click();

    await expect(page).toHaveURL(/\/signup$/);
  });

  test('should display the platform description', async ({ page }) => {
    await expect(
      page.getByText('AI-Powered Learning & Quiz Platform')
    ).toBeVisible();
  });
});
