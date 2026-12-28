
import { test, expect } from '@playwright/test';

test.describe('Admin Team Management Actions', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');
    await page.getByLabel('Work email').fill('sana@meridian.io');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/');
    await page.goto('/settings/team');

    await page.getByRole('button', { name: /^Invitations/ }).click();

    await expect(
      page.getByRole('heading', { name: 'Send New Invitation' })
    ).toBeVisible();
  });

  test('should display a success notification after sending an invitation', async ({ page }) => {
    const email = 'notification.test@nisum.com';

    await page.getByLabel('Work email').fill(email);
    await page.locator('form').getByLabel('Role').selectOption('learner');
    await page.getByRole('button', { name: 'Send Invite' }).click();

    await expect(
      page.getByText(`Invitation sent to ${email}.`, { exact: false })
    ).toBeVisible();
  });

  test('should normalise invitation email to lowercase and remove surrounding spaces', async ({ page }) => {
    await page.getByLabel('Work email').fill('  NEW.TEST.MEMBER@NISUM.COM  ');
    await page.locator('form').getByLabel('Role').selectOption('trainer');
    await page.getByRole('button', { name: 'Send Invite' }).click();

    await expect(
      page.getByText('new.test.member@nisum.com', { exact: true })
    ).toBeVisible();

    await expect(
      page.getByText('NEW.TEST.MEMBER@NISUM.COM', { exact: true })
    ).toHaveCount(0);
  });

  test('should display a notification after revoking an invitation', async ({ page }) => {
    const invitationRow = page
      .getByRole('row')
      .filter({ hasText: 'arjun.kapoor@nisum.com' });

    await expect(invitationRow).toBeVisible();

    await invitationRow.getByRole('button', { name: 'Revoke' }).click();

    await expect(
      page.getByText('Invitation revoked.', { exact: true })
    ).toBeVisible();

    await expect(
      page.getByText('arjun.kapoor@nisum.com', { exact: true })
    ).toHaveCount(0);
  });

  test('should retain the selected invitation role when entering an email', async ({ page }) => {
    const roleSelect = page.locator('form').getByLabel('Role');

    await roleSelect.selectOption('admin');
    await page.getByLabel('Work email').fill('role.check@nisum.com');

    await expect(roleSelect).toHaveValue('admin');
    await expect(page.getByLabel('Work email')).toHaveValue('role.check@nisum.com');
  });
});
