
import { test, expect } from '@playwright/test';

test.describe('Signup Page', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/signup');
  });

  test('should display the signup page', async ({ page }) => {
    await expect(
      page.getByRole('heading', { name: 'Create your account' })
    ).toBeVisible();

    await expect(page.getByLabel('Full name')).toBeVisible();
    await expect(page.getByLabel('Work email')).toBeVisible();
    await expect(page.getByLabel('Workspace role')).toBeVisible();
    await expect(page.locator('#signup-password')).toBeVisible();

    await expect(
      page.getByRole('button', { name: 'Create account' })
    ).toBeVisible();
  });

  test('should create a new Learner account successfully', async ({ page }) => {
    await page.getByLabel('Full name').fill('Test Learner');
    await page.getByLabel('Work email').fill('testlearner@example.com');
    await page.locator('#signup-password').fill('testpass123');
    await page.getByLabel('Workspace role').selectOption('learner');

    await page.getByRole('button', { name: 'Create account' }).click();

    await expect(page).toHaveURL('/');
  });

  test('should reject a password shorter than 8 characters', async ({ page }) => {
    await page.getByLabel('Full name').fill('Test User');
    await page.getByLabel('Work email').fill('shortpass@example.com');
    await page.locator('#signup-password').fill('12345');

    await page.getByRole('button', { name: 'Create account' }).click();

    await expect(page.getByRole('alert')).toContainText(
      'Password must be at least 8 characters long.'
    );
  });

  test('should reject an invalid email address', async ({ page }) => {
    await page.getByLabel('Full name').fill('Test User');
    await page.getByLabel('Work email').fill('invalid-email');
    await page.locator('#signup-password').fill('testpass123');

    await page.getByRole('button', { name: 'Create account' }).click();

    await expect(page.getByRole('alert')).toContainText(
      'Please enter a valid work email address.'
    );
  });

  test('should reject an email that already exists', async ({ page }) => {
    await page.getByLabel('Full name').fill('Existing User');
    await page.getByLabel('Work email').fill('sana@meridian.io');
    await page.locator('#signup-password').fill('testpass123');

    await page.getByRole('button', { name: 'Create account' }).click();

    await expect(page.getByRole('alert')).toContainText(
      'An account with this email already exists. Please log in instead.'
    );
  });

  test('should allow selecting different workspace roles', async ({ page }) => {
    const role = page.getByLabel('Workspace role');

    await role.selectOption('learner');
    await expect(role).toHaveValue('learner');

    await role.selectOption('trainer');
    await expect(role).toHaveValue('trainer');

    await role.selectOption('admin');
    await expect(role).toHaveValue('admin');
  });

  test('should navigate to login page', async ({ page }) => {
    await page.getByRole('link', { name: 'Log in' }).click();

    await expect(page).toHaveURL(/\/login$/);
  });
});
