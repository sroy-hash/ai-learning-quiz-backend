
import { test, expect } from '@playwright/test';

test.describe('Signup Validation', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/signup');
  });

  test('should display an error when the full name is empty', async ({ page }) => {
    await page.locator('#signup-name').fill('');
    await page.locator('#signup-email').fill('newuser@example.com');
    await page.locator('#signup-password').fill('password123');

    await page.getByRole('button', { name: 'Create account' }).click();

    await expect(page.getByRole('alert')).toContainText(
      'Please enter your full name.'
    );
    await expect(page).toHaveURL('/signup');
  });

  test('should reject a full name with fewer than two characters', async ({ page }) => {
    await page.locator('#signup-name').fill('A');
    await page.locator('#signup-email').fill('newuser@example.com');
    await page.locator('#signup-password').fill('password123');

    await page.getByRole('button', { name: 'Create account' }).click();

    await expect(page.getByRole('alert')).toContainText(
      'Please enter your full name.'
    );
  });

  test('should reject an invalid email address', async ({ page }) => {
    await page.locator('#signup-name').fill('Test User');
    await page.locator('#signup-email').fill('invalid-email');
    await page.locator('#signup-password').fill('password123');

    await page.getByRole('button', { name: 'Create account' }).click();

    await expect(page.getByRole('alert')).toContainText(
      'Please enter a valid work email address.'
    );
    await expect(page).toHaveURL('/signup');
  });

  test('should reject a password shorter than eight characters', async ({ page }) => {
    await page.locator('#signup-name').fill('Test User');
    await page.locator('#signup-email').fill('newuser@example.com');
    await page.locator('#signup-password').fill('pass123');

    await page.getByRole('button', { name: 'Create account' }).click();

    await expect(page.getByRole('alert')).toContainText(
      'Password must be at least 8 characters long.'
    );
    await expect(page).toHaveURL('/signup');
  });

  test('should reject an email address that already exists', async ({ page }) => {
    await page.locator('#signup-name').fill('Existing User');
    await page.locator('#signup-email').fill('sana@meridian.io');
    await page.locator('#signup-password').fill('password123');

    await page.getByRole('button', { name: 'Create account' }).click();

    await expect(page.getByRole('alert')).toContainText(
      'An account with this email already exists. Please log in instead.'
    );
    await expect(page).toHaveURL('/signup');
  });

  test('should create a new Learner account successfully', async ({ page }) => {
    await page.locator('#signup-name').fill('New Learner');
    await page.locator('#signup-email').fill('newlearner@example.com');
    await page.locator('#signup-password').fill('password123');

    await expect(page.locator('#signup-role')).toHaveValue('learner');

    await page.getByRole('button', { name: 'Create account' }).click();

    await expect(page).toHaveURL('/');
    await expect(
      page.getByRole('button', { name: 'Open profile menu' })
    ).toBeVisible();
  });

  test('should create a new Trainer account successfully', async ({ page }) => {
    await page.locator('#signup-name').fill('New Trainer');
    await page.locator('#signup-email').fill('newtrainer@example.com');
    await page.locator('#signup-password').fill('password123');
    await page.locator('#signup-role').selectOption('trainer');

    await expect(page.locator('#signup-role')).toHaveValue('trainer');

    await page.getByRole('button', { name: 'Create account' }).click();

    await expect(page).toHaveURL('/');
    await expect(
      page.getByRole('button', { name: 'Open profile menu' })
    ).toBeVisible();
  });

  test('should create a new Admin account successfully', async ({ page }) => {
    await page.locator('#signup-name').fill('New Admin');
    await page.locator('#signup-email').fill('newadmin@example.com');
    await page.locator('#signup-password').fill('password123');
    await page.locator('#signup-role').selectOption('admin');

    await expect(page.locator('#signup-role')).toHaveValue('admin');

    await page.getByRole('button', { name: 'Create account' }).click();

    await expect(page).toHaveURL('/');
    await expect(
      page.getByRole('button', { name: 'Open profile menu' })
    ).toBeVisible();
  });

  test('should keep the password hidden by default', async ({ page }) => {
    await expect(page.locator('#signup-password')).toHaveAttribute(
      'type',
      'password'
    );
  });

  test('should allow the user to change the workspace role', async ({ page }) => {
    const roleSelect = page.locator('#signup-role');

    await expect(roleSelect).toHaveValue('learner');

    await roleSelect.selectOption('trainer');
    await expect(roleSelect).toHaveValue('trainer');

    await roleSelect.selectOption('admin');
    await expect(roleSelect).toHaveValue('admin');

    await roleSelect.selectOption('learner');
    await expect(roleSelect).toHaveValue('learner');
  });

  test('should trim the full name and normalize the email address', async ({ page }) => {
    await page.locator('#signup-name').fill('  Trimmed User  ');
    await page.locator('#signup-email').fill('  NEWUSER@example.com  ');
    await page.locator('#signup-password').fill('password123');

    await page.getByRole('button', { name: 'Create account' }).click();

    await expect(page).toHaveURL('/');
    await expect(
      page.getByRole('button', { name: 'Open profile menu' })
    ).toBeVisible();
  });

  test('should navigate to the login page using the Log in link', async ({ page }) => {
    await page.getByRole('link', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/login');
    await expect(
      page.getByRole('heading', { name: 'Welcome back' })
    ).toBeVisible();
  });
});
