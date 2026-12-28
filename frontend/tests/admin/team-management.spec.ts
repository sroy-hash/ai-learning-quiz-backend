
import { test, expect } from '@playwright/test';

test.describe('Admin Team Management', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');
    await page.getByLabel('Work email').fill('sana@meridian.io');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/');
    await page.goto('/settings/team');
  });

  test('should display the Team and Invitations page', async ({ page }) => {
    await expect(
      page.getByRole('heading', { name: 'Team & Invitations' })
    ).toBeVisible();

    await expect(
      page.getByRole('button', { name: /Members/ })
    ).toBeVisible();

    await expect(
      page.getByRole('button', { name: /Invitations/ })
    ).toBeVisible();
  });

  test('should display organisation members and their details', async ({ page }) => {
    await expect(
      page.getByRole('columnheader', { name: 'Member' })
    ).toBeVisible();

    await expect(
      page.getByRole('columnheader', { name: 'Email' })
    ).toBeVisible();

    await expect(
      page.getByRole('columnheader', { name: 'Role' })
    ).toBeVisible();

    await expect(
      page.getByRole('columnheader', { name: 'Courses' })
    ).toBeVisible();

    await expect(
      page.getByRole('columnheader', { name: 'Status' })
    ).toBeVisible();

    const membersTable = page.getByRole('table');

    await expect(
      membersTable.getByText('Sana Tiwari', { exact: true })
    ).toBeVisible();

    await expect(
      membersTable.getByText('sana@meridian.io', { exact: true })
    ).toBeVisible();
  });

  test('should allow an Admin to update a member role', async ({ page }) => {
    const role = page.getByLabel('Role for Rohan Mehta');

    await expect(role).toBeVisible();
    await role.selectOption('learner');

    await expect(role).toHaveValue('learner');
  });

  test('should display the existing organisation invitations', async ({ page }) => {
    await page.getByRole('button', { name: /Invitations/ }).click();

    await expect(
      page.getByRole('heading', { name: 'Send New Invitation' })
    ).toBeVisible();

    await expect(
      page.getByText('priya.sharma@nisum.com')
    ).toBeVisible();

    await expect(
      page.getByText('arjun.kapoor@nisum.com')
    ).toBeVisible();

    await expect(
      page.getByText('asha@nisum.com')
    ).toBeVisible();
  });

  test('should allow selecting different invitation roles', async ({ page }) => {
    await page.getByRole('button', { name: /Invitations/ }).click();

    const role = page.locator('form').getByLabel('Role');

    await role.selectOption('learner');
    await expect(role).toHaveValue('learner');

    await role.selectOption('trainer');
    await expect(role).toHaveValue('trainer');

    await role.selectOption('admin');
    await expect(role).toHaveValue('admin');
  });

  test('should send a new invitation successfully', async ({ page }) => {
    await page.getByRole('button', { name: /Invitations/ }).click();

    await page.getByLabel('Work email').fill('new.test.member@nisum.com');
    await page.locator('form').getByLabel('Role').selectOption('trainer');

    await page.getByRole('button', { name: 'Send Invite' }).click();

    await expect(
      page.getByText('new.test.member@nisum.com', { exact: true })
    ).toBeVisible();
  });

  test('should revoke an existing pending invitation', async ({ page }) => {
    await page.getByRole('button', { name: /Invitations/ }).click();

    const invitationRow = page
      .getByRole('row')
      .filter({ hasText: 'arjun.kapoor@nisum.com' });

    await expect(invitationRow).toBeVisible();

    await invitationRow.getByRole('button', { name: 'Revoke' }).click();

    await expect(
      page.getByText('arjun.kapoor@nisum.com')
    ).not.toBeVisible();
  });
});
