
import { test, expect } from '@playwright/test';

test.describe('Error Route Navigation', () => {
  test('should redirect an unauthenticated user from an invalid route to login', async ({
    page,
  }) => {
    await page.goto('/this-route-does-not-exist');

    await expect(page).toHaveURL(/\/login$/);
    await expect(
      page.getByRole('heading', { name: 'Welcome back' })
    ).toBeVisible();
  });

  test('should redirect an unauthenticated user from the unauthorized route to login', async ({
    page,
  }) => {
    await page.goto('/unauthorized');

    await expect(page).toHaveURL(/\/login$/);
    await expect(
      page.getByRole('heading', { name: 'Welcome back' })
    ).toBeVisible();
  });

  test('should preserve the Not Found page after refreshing an invalid route', async ({
    page,
  }) => {
    await page.goto('/login');

    await page.getByLabel('Work email').fill('sana@meridian.io');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/');

    await page.goto('/invalid-refresh-route');

    await expect(
      page.getByRole('heading', { name: 'Page not found' })
    ).toBeVisible();

    await page.reload();

    await expect(
      page.getByRole('heading', { name: 'Page not found' })
    ).toBeVisible();
  });
});
