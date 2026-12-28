
import { test, expect } from '@playwright/test';

test.describe('Super Admin Account Status Management', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');

    await page.getByLabel('Work email').fill('superadmin@meridian.io');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/platform');

    await expect(
      page.getByRole('heading', { name: 'Platform Overview' })
    ).toBeVisible();

    const search = page.locator('#platform-account-search');

    await search.fill('asha@nisum.com');

    await expect(
      page.locator('#accounts').getByText('asha@nisum.com', {
        exact: true,
      })
    ).toBeVisible();
  });

  test('should display the active status and deactivate action for an eligible account', async ({
    page,
  }) => {
    const row = page
      .locator('#accounts tbody tr')
      .filter({ hasText: 'asha@nisum.com' });

    await expect(row.getByText('Active', { exact: true })).toBeVisible();

    await expect(
      row.getByRole('button', { name: 'Deactivate' })
    ).toBeVisible();
  });

  test('should open and cancel the deactivate account dialog', async ({
    page,
  }) => {
    const row = page
      .locator('#accounts tbody tr')
      .filter({ hasText: 'asha@nisum.com' });

    await row.getByRole('button', { name: 'Deactivate' }).click();

    const dialog = page.getByRole('dialog');

    await expect(dialog).toBeVisible();

    await expect(
      dialog.getByRole('heading', { name: 'Deactivate Account' })
    ).toBeVisible();

    await expect(
      dialog.getByText('Asha Kulkarni')
    ).toBeVisible();

    await expect(
      dialog.getByText('asha@nisum.com')
    ).toBeVisible();

    await expect(
      dialog.getByText(
        'Are you sure you want to deactivate this account? The user will lose access across all organisations.'
      )
    ).toBeVisible();

    await dialog.getByRole('button', { name: 'Cancel' }).click();

    await expect(dialog).not.toBeVisible();

    await expect(row.getByText('Active', { exact: true })).toBeVisible();
  });

  test('should deactivate and reactivate an account', async ({ page }) => {
    let row = page
      .locator('#accounts tbody tr')
      .filter({ hasText: 'asha@nisum.com' });

    await row.getByRole('button', { name: 'Deactivate' }).click();

    let dialog = page.getByRole('dialog');

    await dialog
      .getByRole('button', { name: 'Deactivate Account' })
      .click();

    await expect(dialog).not.toBeVisible();

    row = page
      .locator('#accounts tbody tr')
      .filter({ hasText: 'asha@nisum.com' });

    await expect(row.getByText('Inactive', { exact: true })).toBeVisible();

    await expect(
      row.getByRole('button', { name: 'Reactivate' })
    ).toBeVisible();

    await page.reload();

    await expect(
      page.getByRole('heading', { name: 'Platform Overview' })
    ).toBeVisible();

    const search = page.locator('#platform-account-search');

    await search.fill('asha@nisum.com');

    row = page
      .locator('#accounts tbody tr')
      .filter({ hasText: 'asha@nisum.com' });

    await expect(row.getByText('Inactive', { exact: true })).toBeVisible();

    await row.getByRole('button', { name: 'Reactivate' }).click();

    dialog = page.getByRole('dialog');

    await expect(
      dialog.getByRole('heading', { name: 'Reactivate Account' })
    ).toBeVisible();

    await expect(
      dialog.getByText(
        'Are you sure you want to reactivate this account? The user will regain access to their existing organisation memberships.'
      )
    ).toBeVisible();

    await dialog
      .getByRole('button', { name: 'Reactivate Account' })
      .click();

    await expect(dialog).not.toBeVisible();

    row = page
      .locator('#accounts tbody tr')
      .filter({ hasText: 'asha@nisum.com' });

    await expect(row.getByText('Active', { exact: true })).toBeVisible();

    await expect(
      row.getByRole('button', { name: 'Deactivate' })
    ).toBeVisible();
  });

  test('should protect the Super Admin account from status changes', async ({
    page,
  }) => {
    const search = page.locator('#platform-account-search');

    await search.fill('superadmin@meridian.io');

    const row = page
      .locator('#accounts tbody tr')
      .filter({ hasText: 'superadmin@meridian.io' });

    await expect(row).toBeVisible();

    await expect(row.getByText('Protected')).toBeVisible();

    await expect(
      row.getByRole('button', { name: 'Deactivate' })
    ).toHaveCount(0);

    await expect(
      row.getByRole('button', { name: 'Reactivate' })
    ).toHaveCount(0);
  });
});
