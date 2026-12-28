
import { test, expect } from '@playwright/test';

test.describe('Admin Team Management Validation', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');

    await page.getByLabel('Work email').fill('sana@meridian.io');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/');
    await page.goto('/settings/team');

    await expect(
      page.getByRole('heading', { name: 'Team & Invitations' })
    ).toBeVisible();
  });

  test('should prevent sending an invitation without an email', async ({ page }) => {
    await page.getByRole('button', { name: /^Invitations/ }).click();

    const emailInput = page.getByLabel('Work email');

    await page.getByRole('button', { name: 'Send Invite' }).click();

    const isValid = await emailInput.evaluate(
      (element) => (element as HTMLInputElement).validity.valid
    );

    expect(isValid).toBe(false);
  });

  test('should reject an invalid invitation email', async ({ page }) => {
    await page.getByRole('button', { name: /^Invitations/ }).click();

    const emailInput = page.getByLabel('Work email');

    await emailInput.fill('invalid-email');
    await page.getByRole('button', { name: 'Send Invite' }).click();

    const isValid = await emailInput.evaluate(
      (element) => (element as HTMLInputElement).validity.valid
    );

    expect(isValid).toBe(false);
  });

  test('should open the invitation page through Preview Link', async ({ page }) => {
    await page.getByRole('button', { name: /^Invitations/ }).click();

    const previewLink = page.getByRole('link', { name: 'Preview Link' }).first();

    await expect(previewLink).toBeVisible();
    await previewLink.click();

    await expect(page).toHaveURL(/\/invite\/.+/);
    await expect(
      page.getByRole('heading', { name: /Join/i })
    ).toBeVisible();
  });

  test('should navigate between Members and Invitations tabs', async ({ page }) => {
    await page.getByRole('button', { name: /^Invitations/ }).click();

    await expect(page).toHaveURL(/tab=invitations/);
    await expect(
      page.getByRole('heading', { name: 'Send New Invitation' })
    ).toBeVisible();

    await page.getByRole('button', { name: /^Members/ }).click();

    await expect(page).toHaveURL(/\/settings\/team$/);
    await expect(
      page.getByRole('columnheader', { name: 'Member' })
    ).toBeVisible();
  });

  test('should retain a member role change after refreshing the page', async ({ page }) => {
    const roleSelect = page.getByRole('combobox', {
      name: 'Role for Rohan Mehta',
    });

    await expect(roleSelect).toBeVisible();

    await roleSelect.selectOption('learner');

    await expect(roleSelect).toHaveValue('learner');

    await page.reload();

    await expect(
      page.getByRole('combobox', { name: 'Role for Rohan Mehta' })
    ).toHaveValue('learner');
  });
});
