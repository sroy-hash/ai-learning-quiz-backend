
import { test, expect } from '@playwright/test';

test.describe('Admin Organisation Settings Actions', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');
    await page.getByLabel('Work email').fill('sana@meridian.io');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/');
    await page.goto('/settings');
  });

  test('should display a success notification after saving organisation settings', async ({ page }) => {
    await page.getByLabel('Organisation Display Name').fill('Action Test Workspace');
    await page.getByRole('button', { name: 'Save changes' }).click();

    await expect(
      page.getByText('Organisation settings saved.', { exact: true })
    ).toBeVisible();
  });

  test('should display a notification after resetting demo data', async ({ page }) => {
    await page.getByLabel('Organisation Display Name').fill('Temporary Workspace');
    await page.getByRole('button', { name: 'Save changes' }).click();

    await page.getByRole('button', { name: 'Reset demo data' }).click();

    await expect(
      page.getByText('Demo data reset to defaults.', { exact: true })
    ).toBeVisible();

    await expect(
      page.getByLabel('Organisation Display Name')
    ).not.toHaveValue('Temporary Workspace');
  });
});
