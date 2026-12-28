
import { test, expect } from '@playwright/test';

test.describe('Session Persistence', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');

    await page.getByLabel('Work email').fill('sana@meridian.io');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/');
  });

  test('should keep the user logged in after refreshing the dashboard', async ({
    page,
  }) => {
    await page.reload();

    await expect(page).toHaveURL('/');
    await expect(
      page.getByRole('button', { name: 'Open profile menu' })
    ).toBeVisible();
  });

  test('should preserve the authenticated session after refreshing a protected page', async ({
    page,
  }) => {
    await page.goto('/analytics');

    await expect(page).toHaveURL('/analytics');

    await page.reload();

    await expect(page).toHaveURL('/analytics');
    await expect(
      page.getByRole('button', { name: 'Open profile menu' })
    ).toBeVisible();
  });

  test('should preserve the session when navigating between protected pages', async ({
    page,
  }) => {
    await page.goto('/settings/team');

    await expect(page).toHaveURL('/settings/team');

    await page.reload();

    await expect(page).toHaveURL('/settings/team');
  });
});

test.describe('Logged Out Session Persistence', () => {
  test('should remain logged out after refreshing the login page', async ({
    page,
  }) => {
    await page.goto('/login');
    await page.reload();

    await expect(page).toHaveURL('/login');
    await expect(
      page.getByRole('heading', { name: 'Welcome back' })
    ).toBeVisible();
  });
});
