
import { expect, test } from '@playwright/test';

test.describe('Error and fallback routes', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');

    await page.getByLabel('Work email').fill('sana@meridian.io');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/');
  });

  test('should display the Not Found page for an invalid route', async ({
    page,
  }) => {
    await page.goto('/this-page-does-not-exist');

    await expect(
      page.getByRole('heading', { name: 'Page not found' })
    ).toBeVisible();

    await expect(
      page.getByText(
        'The route you tried to open does not exist or may have moved.'
      )
    ).toBeVisible();

    await expect(
      page.getByRole('link', { name: 'Return to Dashboard' })
    ).toBeVisible();
  });

  test('should return to the dashboard from the Not Found page', async ({
    page,
  }) => {
    await page.goto('/invalid-route');

    await page.getByRole('link', { name: 'Return to Dashboard' }).click();

    await expect(page).toHaveURL('/');
  });

  test('should redirect the dashboard shortcut to the home route', async ({
    page,
  }) => {
    await page.goto('/dashboard');

    await expect(page).toHaveURL('/');
  });

  test('should display the Unauthorized page', async ({ page }) => {
    await page.goto('/unauthorized');

    await expect(
      page.getByRole('heading', { name: 'Access restricted' })
    ).toBeVisible();

    await expect(
      page.getByText(/Your current role \(admin\) does not have permission/)
    ).toBeVisible();

    await expect(
      page.getByRole('link', { name: 'Go to My Dashboard' })
    ).toBeVisible();
  });

  test('should return to the dashboard from the Unauthorized page', async ({
    page,
  }) => {
    await page.goto('/unauthorized');

    await page.getByRole('link', { name: 'Go to My Dashboard' }).click();

    await expect(page).toHaveURL('/');
  });
});
