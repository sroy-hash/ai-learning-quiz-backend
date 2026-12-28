
import { test, expect } from '@playwright/test';

test.describe('Not Found Page', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');

    await page.getByLabel('Work email').fill('sana@meridian.io');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/');
    await page.goto('/this-page-does-not-exist');
  });

  test('should display the not found page heading', async ({ page }) => {
    await expect(
      page.getByRole('heading', { name: 'Page not found' })
    ).toBeVisible();
  });

  test('should display the not found page description', async ({ page }) => {
    await expect(
      page.getByText(/The route you tried to open does not exist or may have moved\./)
    ).toBeVisible();
  });

  test('should display the return to dashboard link', async ({ page }) => {
    await expect(
      page.getByRole('link', { name: 'Return to Dashboard' })
    ).toBeVisible();
  });

  test('should navigate to the dashboard when clicking return to dashboard', async ({ page }) => {
    await page.getByRole('link', { name: 'Return to Dashboard' }).click();

    await expect(page).toHaveURL('/');
  });

  test('should display the not found page for an unknown nested route', async ({ page }) => {
    await page.goto('/unknown/nested/page');

    await expect(
      page.getByRole('heading', { name: 'Page not found' })
    ).toBeVisible();
  });

  test('should display the not found page for an unknown route with query parameters', async ({ page }) => {
    await page.goto('/unknown-page?source=test');

    await expect(
      page.getByRole('heading', { name: 'Page not found' })
    ).toBeVisible();
  });
});
