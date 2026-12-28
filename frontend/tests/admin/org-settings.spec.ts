
import { test, expect } from '@playwright/test';

test.describe('Admin Organisation Settings', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');
    await page.getByLabel('Work email').fill('sana@meridian.io');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/');
    await page.goto('/settings');
  });

  test('display Organisation Settings page heading and description', async ({ page }) => {
    await expect(
      page.getByRole('heading', { name: 'Organisation Settings' })
    ).toBeVisible();

    await expect(
      page.getByText(/Configure workspace identity for/)
    ).toBeVisible();
  });

  test('display Workspace Domain field', async ({ page }) => {
    await expect(
      page.getByLabel('Workspace Domain')
    ).toBeVisible();
  });

  test('keep Workspace Domain field read-only', async ({ page }) => {
    const workspaceField = page.getByLabel('Workspace Domain');

    await expect(workspaceField).toHaveAttribute('readonly', '');
  });

  test('display Organisation Display Name field with existing name', async ({ page }) => {
    const nameField = page.getByLabel('Organisation Display Name');

    await expect(nameField).toBeVisible();
    await expect(nameField).not.toHaveValue('');
  });

  test('allow Admin to edit organisation display name', async ({ page }) => {
    const nameField = page.getByLabel('Organisation Display Name');

    await nameField.fill('Meridian Learning Workspace');

    await expect(nameField).toHaveValue('Meridian Learning Workspace');
  });

  test('save updated organisation display name', async ({ page }) => {
    const nameField = page.getByLabel('Organisation Display Name');
    const updatedName = 'Meridian Updated Workspace';

    await nameField.fill(updatedName);
    await page.getByRole('button', { name: 'Save changes' }).click();

    await expect(nameField).toHaveValue(updatedName);
    await expect(
      page.getByText(`Configure workspace identity for ${updatedName}.`)
    ).toBeVisible();
  });

  test('persist updated organisation display name after refresh', async ({ page }) => {
    const nameField = page.getByLabel('Organisation Display Name');
    const updatedName = 'Persistent Test Workspace';

    await nameField.fill(updatedName);
    await page.getByRole('button', { name: 'Save changes' }).click();

    await page.reload();

    await expect(
      page.getByLabel('Organisation Display Name')
    ).toHaveValue(updatedName);
  });

  test('keep existing organisation name when saving an empty name', async ({ page }) => {
    const nameField = page.getByLabel('Organisation Display Name');
    const originalName = await nameField.inputValue();

    await nameField.fill('   ');
    await page.getByRole('button', { name: 'Save changes' }).click();

    await page.reload();

    await expect(
      page.getByLabel('Organisation Display Name')
    ).toHaveValue(originalName);
  });

  test('restore original organisation name after resetting demo data', async ({ page }) => {
    const nameField = page.getByLabel('Organisation Display Name');
    const originalName = await nameField.inputValue();

    await nameField.fill('Temporary Workspace Name');
    await page.getByRole('button', { name: 'Save changes' }).click();

    await page.getByRole('button', { name: 'Reset demo data' }).click();

    await expect(
      page.getByLabel('Organisation Display Name')
    ).toHaveValue(originalName);
  });

  test('display Reset Demo Workspace Data section', async ({ page }) => {
    await expect(
      page.getByRole('heading', { name: 'Reset Demo Workspace Data' })
    ).toBeVisible();

    await expect(
      page.getByText(/Restores seeded courses, quizzes, attempts/)
    ).toBeVisible();
  });

  test('display Reset demo data button', async ({ page }) => {
    await expect(
      page.getByRole('button', { name: 'Reset demo data' })
    ).toBeVisible();
  });
});
