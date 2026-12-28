
import { expect, test, type Page } from '@playwright/test';

async function loginAs(page: Page, email: string) {
  await page.goto('/login');

  await page.getByLabel('Work email').fill(email);
  await page.locator('#login-password').fill('password123');
  await page.getByRole('button', { name: 'Log in' }).click();
}

test.describe('Role-based route access', () => {
  test('should redirect unauthenticated users to login', async ({ page }) => {
    const restrictedRoutes = [
      '/platform',
      '/analytics',
      '/courses/course-1/material',
      '/progress',
    ];

    for (const route of restrictedRoutes) {
      await page.goto(route);
      await expect(page).toHaveURL('/login');
    }
  });

  test('Admin should access everything a trainer can', async ({ page }) => {
    await loginAs(page, 'sana@meridian.io');

    await expect(page).toHaveURL('/');

    await page.goto('/courses/course-1/material');

    await expect(page).toHaveURL('/courses/course-1/material');
  });

  test('Admin should not access Learner-only routes', async ({ page }) => {
    await loginAs(page, 'sana@meridian.io');

    await page.goto('/progress');

    await expect(page).toHaveURL('/unauthorized');
  });

  test('Trainer should not access Admin-only routes', async ({ page }) => {
    await loginAs(page, 'rohan@nisum.com');

    await page.goto('/analytics');

    await expect(page).toHaveURL('/unauthorized');
  });

  test('Trainer should not access Learner-only routes', async ({ page }) => {
    await loginAs(page, 'rohan@nisum.com');

    await page.goto('/progress');

    await expect(page).toHaveURL('/unauthorized');
  });

  test('Learner should not access Admin-only routes', async ({ page }) => {
    await loginAs(page, 'asha@nisum.com');

    await page.goto('/settings/team');

    await expect(page).toHaveURL('/unauthorized');
  });

  test('Learner should not access Trainer-only routes', async ({ page }) => {
    await loginAs(page, 'asha@nisum.com');

    await page.goto('/courses/course-1/material');

    await expect(page).toHaveURL('/unauthorized');
  });

  test('non-Super Admin users should not access the Platform Console', async ({
    page,
  }) => {
    await loginAs(page, 'sana@meridian.io');

    await page.goto('/platform');

    await expect(page).toHaveURL('/unauthorized');
  });

  test('non-Super Admin users should not access AI Usage and Cost', async ({
    page,
  }) => {
    await loginAs(page, 'rohan@nisum.com');

    await page.goto('/platform/usage');

    await expect(page).toHaveURL('/unauthorized');
  });

  test('Super Admin should be redirected to Platform Console from Admin-only routes', async ({
    page,
  }) => {
    await loginAs(page, 'superadmin@meridian.io');

    await expect(page).toHaveURL('/platform');

    await page.goto('/analytics');

    await expect(page).toHaveURL('/platform');
  });

  test('Super Admin should access the Platform Console', async ({ page }) => {
    await loginAs(page, 'superadmin@meridian.io');

    await expect(page).toHaveURL('/platform');

    await expect(
      page.getByRole('heading', { name: 'Platform Overview' })
    ).toBeVisible();
  });

  test('Super Admin should access AI Usage and Cost', async ({ page }) => {
    await loginAs(page, 'superadmin@meridian.io');

    await page.goto('/platform/usage');

    await expect(page).toHaveURL('/platform/usage');
  });
});
