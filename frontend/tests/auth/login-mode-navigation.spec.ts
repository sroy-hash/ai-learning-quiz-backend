import { test, expect } from '@playwright/test';

test.describe('Login Mode Navigation', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');
  });

  test('should switch to password reset mode and back to login', async ({ page }) => {
    await page.getByRole('button', { name: 'Forgot password?' }).click();

    await expect(page.getByRole('heading', { name: 'Reset your password' })).toBeVisible();
    await expect(page.locator('#login-password')).toHaveCount(0);

    await page.getByRole('button', { name: 'Back to log in' }).click();

    await expect(page.getByRole('heading', { name: 'Welcome back' })).toBeVisible();
    await expect(page.locator('#login-password')).toBeVisible();
  });

  test('should preserve email and password when switching between login and password reset modes', async ({
    page,
  }) => {
    const email = page.getByLabel('Work email');
    const password = page.locator('#login-password');

    await email.fill('rohan@nisum.com');
    await password.fill('password123');

    await page.getByRole('button', { name: 'Forgot password?' }).click();

    await expect(email).toHaveValue('rohan@nisum.com');

    await page.getByRole('button', { name: 'Back to log in' }).click();

    await expect(email).toHaveValue('rohan@nisum.com');
    await expect(password).toHaveValue('password123');
  });
});
