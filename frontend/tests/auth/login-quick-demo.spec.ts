import { test, expect } from '@playwright/test';

// The one-click demo buttons were removed from the login page; the accounts sign in with the form.
test.describe('Demo account sign-in', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');
  });

  test('should not offer one-click demo sign-in or show a password', async ({ page }) => {
    await expect(page.getByRole('button', { name: 'Log in' })).toBeVisible();
    await expect(page.getByText(/quick demo sign-in/i)).toHaveCount(0);
    await expect(page.getByText('password123')).toHaveCount(0);
  });

  for (const [role, email, url] of [
    ['Admin', 'sana@meridian.io', '/'],
    ['Trainer', 'rohan@nisum.com', '/'],
    ['Learner', 'asha@nisum.com', '/'],
    ['Super Admin', 'superadmin@meridian.io', '/platform'],
  ]) {
    test(`should sign in as ${role}`, async ({ page }) => {
      await page.getByLabel('Work email').fill(email);
      await page.locator('#login-password').fill('password123');
      await page.getByRole('button', { name: 'Log in' }).click();

      await expect(page).toHaveURL(url);
    });
  }
});
