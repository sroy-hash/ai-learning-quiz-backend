
import { expect, test } from '@playwright/test';

test.describe('Super Admin View As Exit', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');

    await page.getByLabel('Work email').fill('superadmin@meridian.io');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/platform');

    await page.goto('/platform');
    await page.locator('#platform-account-search').fill('rohan');

    const rohanRow = page.getByRole('row').filter({
      hasText: 'Rohan Mehta',
    });

    await expect(rohanRow).toBeVisible();
    await rohanRow.getByRole('button', { name: 'View As' }).click();

    const membershipDialog = page.getByRole('dialog');

    await expect(
      membershipDialog.getByRole('heading', {
        name: 'Select Organisation Membership',
      })
    ).toBeVisible();

    const meridianAdminMembership = membershipDialog
      .getByRole('button')
      .filter({ hasText: 'Meridian AI Academy' })
      .filter({ hasText: 'Role: admin' });

    await meridianAdminMembership.click();

    await expect(page).toHaveURL('/');
    await expect(page.getByRole('alert')).toContainText(
      'Viewing Rohan Mehta as Admin'
    );
    await expect(page.getByRole('alert')).toContainText(
      'Read-only mode. Changes are disabled.'
    );
  });

  test('displays the View As banner with account, role, organisation and read-only status', async ({
    page,
  }) => {
    const banner = page.getByRole('alert');

    await expect(banner).toContainText('Viewing Rohan Mehta as Admin');
    await expect(banner).toContainText('Meridian AI Academy');
    await expect(banner).toContainText(
      'Read-only mode. Changes are disabled.'
    );

    await expect(
      banner.getByRole('button', { name: 'Leave View As' })
    ).toBeVisible();
  });

  test('shows View As status in the profile menu', async ({ page }) => {
    await page.getByRole('button', { name: 'Open profile menu' }).click();

    const profileMenu = page.locator('.meridian-surface-in');

    await expect(
      profileMenu.getByText('View As (Admin · Read-Only)')
    ).toBeVisible();

    await expect(
      profileMenu.getByRole('button', { name: 'Leave View As' })
    ).toBeVisible();
  });

  test('exits View As mode using the banner action', async ({ page }) => {
    const banner = page.getByRole('alert');

    await banner.getByRole('button', { name: 'Leave View As' }).click();

    await expect(page).toHaveURL('/platform');

    await expect(
      page.getByRole('heading', { name: 'Platform Overview' })
    ).toBeVisible();

    await expect(page.getByRole('alert')).toHaveCount(0);
  });

  test('exits View As mode using the profile menu action', async ({
    page,
  }) => {
    await page.getByRole('button', { name: 'Open profile menu' }).click();

    const profileMenu = page.locator('.meridian-surface-in');

    await profileMenu
      .getByRole('button', { name: 'Leave View As' })
      .click();

    await expect(page).toHaveURL('/platform');

    await expect(
      page.getByRole('heading', { name: 'Platform Overview' })
    ).toBeVisible();

    await expect(page.getByRole('alert')).toHaveCount(0);
  });

  test('restores the Super Admin identity after exiting View As', async ({
    page,
  }) => {
    await page.getByRole('alert')
      .getByRole('button', { name: 'Leave View As' })
      .click();

    await expect(page).toHaveURL('/platform');

    await page.getByRole('button', { name: 'Open profile menu' }).click();

    const profileMenu = page.locator('.meridian-surface-in');

    await expect(
      profileMenu.getByText('Super Admin', { exact: true })
    ).toBeVisible();

    await expect(
      profileMenu.getByText('View As (Admin · Read-Only)')
    ).toHaveCount(0);
  });
});
