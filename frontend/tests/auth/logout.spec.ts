
import { test, expect } from '@playwright/test';

test.describe('Logout', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');

    await page.getByLabel('Work email').fill('sana@meridian.io');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/');
  });

  test('should log out successfully from the profile menu', async ({ page }) => {
    await page.getByRole('button', { name: 'Open profile menu' }).click();

    const profileMenu = page.getByRole('banner');

    await expect(
      profileMenu.getByRole('button', { name: 'Log out' })
    ).toBeVisible();

    await profileMenu.getByRole('button', { name: 'Log out' }).click();

    await expect(page).toHaveURL('/login');
    await expect(
      page.getByRole('heading', { name: 'Welcome back' })
    ).toBeVisible();
  });

  test('should log out successfully from the sidebar', async ({ page }) => {
    if (test.info().project.name === 'mobile-chrome') {
      await page.getByRole('button', { name: 'Open navigation menu' }).click();
    }

    const sidebar = page.getByRole('complementary');

    await expect(
      sidebar.getByRole('button', { name: 'Log out' })
    ).toBeVisible();

    await sidebar.getByRole('button', { name: 'Log out' }).click();

    await expect(page).toHaveURL('/login');
    await expect(
      page.getByRole('heading', { name: 'Welcome back' })
    ).toBeVisible();
  });

  test('should prevent access to dashboard after logout', async ({ page }) => {
    await page.getByRole('button', { name: 'Open profile menu' }).click();
    await page.getByRole('banner').getByRole('button', { name: 'Log out' }).click();

    await expect(page).toHaveURL('/login');

    await page.goto('/');

    await expect(page).toHaveURL('/login');
  });

  test('should prevent access to Admin analytics after logout', async ({ page }) => {
    await page.getByRole('button', { name: 'Open profile menu' }).click();
    await page.getByRole('banner').getByRole('button', { name: 'Log out' }).click();

    await expect(page).toHaveURL('/login');

    await page.goto('/analytics');

    await expect(page).toHaveURL('/login');
  });
});
