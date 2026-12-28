
import { test, expect } from '@playwright/test';

test.describe('Super Admin View As Management', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');

    await page.getByLabel('Work email').fill('superadmin@meridian.io');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/platform');

    await expect(
      page.getByRole('heading', { name: 'Platform Overview' })
    ).toBeVisible();
  });

  test('should enter View As directly for an account with one membership', async ({
    page,
  }) => {
    await page.locator('#platform-account-search').fill('elena@nisum.com');

    const row = page
      .locator('#accounts tbody tr')
      .filter({ hasText: 'elena@nisum.com' });

    await expect(row).toBeVisible();

    await row.getByRole('button', { name: 'View As' }).click();

    await expect(page).toHaveURL('/');

    await expect(
      page.getByText('Viewing Elena Gomez as learner (read-only).')
    ).toBeVisible();
  });

  test('should display membership selection for an account with multiple memberships', async ({
    page,
  }) => {
    await page.locator('#platform-account-search').fill('rohan@nisum.com');

    const row = page
      .locator('#accounts tbody tr')
      .filter({ hasText: 'rohan@nisum.com' });

    await expect(row).toBeVisible();

    await row.getByRole('button', { name: 'View As' }).click();

    const dialog = page.getByRole('dialog');

    await expect(dialog).toBeVisible();

    await expect(
      dialog.getByRole('heading', {
        name: 'Select Organisation Membership',
      })
    ).toBeVisible();

    await expect(dialog.getByText('Rohan Mehta')).toBeVisible();

    await expect(dialog.getByText('Nisum Consulting Pvt Ltd')).toBeVisible();

    await expect(dialog.getByText('Meridian AI Academy')).toBeVisible();

    await expect(dialog.getByText('Role: trainer')).toBeVisible();

    await expect(dialog.getByText('Role: admin')).toBeVisible();

    await expect(
      dialog.getByRole('button', { name: 'Cancel' })
    ).toBeVisible();
  });

  test('should cancel membership selection without entering View As', async ({
    page,
  }) => {
    await page.locator('#platform-account-search').fill('rohan@nisum.com');

    const row = page
      .locator('#accounts tbody tr')
      .filter({ hasText: 'rohan@nisum.com' });

    await row.getByRole('button', { name: 'View As' }).click();

    const dialog = page.getByRole('dialog');

    await expect(dialog).toBeVisible();

    await dialog.getByRole('button', { name: 'Cancel' }).click();

    await expect(dialog).not.toBeVisible();

    await expect(page).toHaveURL('/platform');

    await expect(
      page.getByRole('heading', { name: 'Platform Overview' })
    ).toBeVisible();
  });

  test('should enter View As with the selected organisation membership', async ({
    page,
  }) => {
    await page.locator('#platform-account-search').fill('rohan@nisum.com');

    const row = page
      .locator('#accounts tbody tr')
      .filter({ hasText: 'rohan@nisum.com' });

    await row.getByRole('button', { name: 'View As' }).click();

    const dialog = page.getByRole('dialog');

    await expect(dialog).toBeVisible();

    await dialog
      .getByRole('button', { name: /Meridian AI Academy/ })
      .click();

    await expect(page).toHaveURL('/');

    await expect(
      page.getByText('Viewing Rohan Mehta as admin (read-only).')
    ).toBeVisible();
  });

  test('should close membership selection using the close button', async ({
    page,
  }) => {
    await page.locator('#platform-account-search').fill('rohan@nisum.com');

    const row = page
      .locator('#accounts tbody tr')
      .filter({ hasText: 'rohan@nisum.com' });

    await row.getByRole('button', { name: 'View As' }).click();

    const dialog = page.getByRole('dialog');

    await expect(dialog).toBeVisible();

    await dialog.getByRole('button', { name: 'Close modal' }).click();

    await expect(dialog).not.toBeVisible();

    await expect(page).toHaveURL('/platform');
  });
});
