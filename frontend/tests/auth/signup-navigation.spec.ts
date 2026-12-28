
import { test, expect } from '@playwright/test';

test.describe('Signup Navigation and Error Recovery', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/signup');
  });

  test('should display the signup page description', async ({ page }) => {
    await expect(
      page.getByText(
        'Start learning, teaching, or managing your training workspace in seconds.'
      )
    ).toBeVisible();
  });

  test('should navigate back to the main page', async ({ page }) => {
    await page.getByRole('link', { name: 'Back to Main page' }).click();

    await expect(page).toHaveURL('/welcome');
    await expect(
      page.getByRole('heading', {
        name: /Train faster, assess deeper/i,
      })
    ).toBeVisible();
  });

  test('should display all available workspace roles', async ({ page }) => {
    const role = page.getByLabel('Workspace role');

    await expect(role.locator('option')).toHaveCount(3);
    await expect(role.locator('option')).toHaveText([
      'Learner',
      'Trainer',
      'Admin',
    ]);
  });

  test('should allow signup after correcting a duplicate email error', async ({
    page,
  }) => {
    await page.getByLabel('Full name').fill('Recovery Test User');
    await page.getByLabel('Work email').fill('sana@meridian.io');
    await page.locator('#signup-password').fill('password123');

    await page.getByRole('button', { name: 'Create account' }).click();

    await expect(page.getByRole('alert')).toContainText(
      'An account with this email already exists.'
    );

    await page.getByLabel('Work email').fill('recoverytest@example.com');

    await page.getByRole('button', { name: 'Create account' }).click();

    await expect(page).toHaveURL('/');
    await expect(page.getByRole('alert')).toHaveCount(0);
  });
});
