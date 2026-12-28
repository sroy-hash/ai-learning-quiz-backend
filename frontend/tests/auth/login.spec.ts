
import { test, expect } from '@playwright/test';

test.describe('Authentication', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');
  });

  test('should display the login page', async ({ page }) => {
    await expect(
      page.getByRole('heading', { name: 'Welcome back' })
    ).toBeVisible();

    await expect(page.getByLabel('Work email')).toBeVisible();
    await expect(page.locator('#login-password')).toBeVisible();
    await expect(
      page.getByRole('button', { name: 'Log in' })
    ).toBeVisible();
  });

  test('should log in successfully as Admin', async ({ page }) => {
    await page.getByLabel('Work email').fill('sana@meridian.io');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/');
  });

  test('should display an error for invalid credentials', async ({ page }) => {
    await page.getByLabel('Work email').fill('wrong@example.com');
    await page.locator('#login-password').fill('wrongpassword');
    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page.getByRole('alert')).toBeVisible();
  });

  test('should show and hide the password', async ({ page }) => {
    const password = page.locator('#login-password');

    await expect(password).toHaveAttribute('type', 'password');

    await page.getByRole('button', { name: 'Show password' }).click();
    await expect(password).toHaveAttribute('type', 'text');

    await page.getByRole('button', { name: 'Hide password' }).click();
    await expect(password).toHaveAttribute('type', 'password');
  });

  test('should display password reset confirmation', async ({ page }) => {
    await page.getByRole('button', { name: 'Forgot password?' }).click();

    await expect(
      page.getByRole('heading', { name: 'Reset your password' })
    ).toBeVisible();

    await page.getByRole('button', { name: 'Send reset link' }).click();

    await expect(
      page.getByText(/Password reset instructions sent to/)
    ).toBeVisible();
  });
});
