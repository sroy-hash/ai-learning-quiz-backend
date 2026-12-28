
import { test, expect } from '@playwright/test';

test.describe('Invitation Navigation and Error Recovery', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/invite/inv-demo-learner-2026');
  });

  test('should display the workspace invitation badge and description', async ({
    page,
  }) => {
    await expect(page.getByText('Workspace Invitation')).toBeVisible();

    await expect(
      page.getByText(
        /You were invited by Sana Tiwari to join as a learner/
      )
    ).toBeVisible();
  });

  test('should navigate back to the login page', async ({ page }) => {
    await page.getByRole('link', { name: 'Back to Login' }).click();

    await expect(page).toHaveURL('/login');

    await expect(
      page.getByRole('heading', { name: 'Welcome back' })
    ).toBeVisible();
  });

  test('should allow accepting an invitation after correcting the password', async ({
    page,
  }) => {
    await page.getByLabel('Full name').fill('Priya Sharma');

    await page
      .getByLabel('Create password (8+ characters)')
      .fill('short');

    await page.getByRole('button', { name: 'Accept invitation & enter' }).click();

    await expect(page.getByRole('alert')).toContainText(
      'Password must be at least 8 characters long.'
    );

    await page
      .getByLabel('Create password (8+ characters)')
      .fill('priyapass123');

    await page.getByRole('button', { name: 'Accept invitation & enter' }).click();

    await expect(page).toHaveURL('/');

    await expect(
      page.getByRole('button', { name: 'Open profile menu' })
    ).toBeVisible();

    await expect(page.getByRole('alert')).toHaveCount(0);
  });
});