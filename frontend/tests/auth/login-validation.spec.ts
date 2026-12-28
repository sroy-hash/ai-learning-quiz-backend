
import { test, expect } from '@playwright/test';

test.describe('Login Validation', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');
  });

  test('should display an error for an incorrect password', async ({ page }) => {
    await page.getByLabel('Work email').fill('sana@meridian.io');
    await page.locator('#login-password').fill('wrongpassword');

    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page.getByRole('alert')).toBeVisible();
    await expect(page.getByRole('alert')).not.toBeEmpty();
    await expect(page).toHaveURL('/login');
  });

  test('should display an error for an unregistered email', async ({ page }) => {
    await page.getByLabel('Work email').fill('unknown@example.com');
    await page.locator('#login-password').fill('password123');

    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page.getByRole('alert')).toBeVisible();
    await expect(page).toHaveURL('/login');
  });

  test('should display an error when email and password are empty', async ({ page }) => {
    await page.getByLabel('Work email').fill('');
    await page.locator('#login-password').fill('');

    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page.getByRole('alert')).toBeVisible();
    await expect(page).toHaveURL('/login');
  });

  test('should toggle password visibility', async ({ page }) => {
    const passwordInput = page.locator('#login-password');

    await expect(passwordInput).toHaveAttribute('type', 'password');

    await page.getByRole('button', { name: 'Show password' }).click();

    await expect(passwordInput).toHaveAttribute('type', 'text');

    await page.getByRole('button', { name: 'Hide password' }).click();

    await expect(passwordInput).toHaveAttribute('type', 'password');
  });

  test('should switch to password reset mode', async ({ page }) => {
    await page.getByRole('button', { name: 'Forgot password?' }).click();

    await expect(
      page.getByRole('heading', { name: 'Reset your password' })
    ).toBeVisible();

    await expect(
      page.getByRole('button', { name: 'Send reset link' })
    ).toBeVisible();

    await expect(page.locator('#login-password')).toHaveCount(0);
  });

  test('should display an error for an invalid password reset email', async ({ page }) => {
    await page.getByRole('button', { name: 'Forgot password?' }).click();

    await page.getByLabel('Work email').fill('invalid-email');

    await page.getByRole('button', { name: 'Send reset link' }).click();

    await expect(
      page.getByRole('alert').locator('p')
    ).toHaveText('Enter a valid work email address.');

    await expect(
      page.getByRole('heading', { name: 'Reset your password' })
    ).toBeVisible();
  });

  test('should show a success message after submitting a valid password reset email', async ({ page }) => {
    const email = 'sana@meridian.io';

    await page.getByRole('button', { name: 'Forgot password?' }).click();

    await page.getByLabel('Work email').fill(email);

    await page.getByRole('button', { name: 'Send reset link' }).click();

    await expect(
      page.getByText(`Password reset instructions sent to ${email}.`)
    ).toBeVisible();

    await expect(
      page.getByRole('heading', { name: 'Welcome back' })
    ).toBeVisible();

    await expect(page.locator('#login-password')).toBeVisible();
  });

  test('should return to login mode from password reset mode', async ({ page }) => {
    await page.getByRole('button', { name: 'Forgot password?' }).click();

    await page.getByRole('button', { name: 'Back to log in' }).click();

    await expect(
      page.getByRole('heading', { name: 'Welcome back' })
    ).toBeVisible();

    await expect(page.locator('#login-password')).toBeVisible();
  });
});
