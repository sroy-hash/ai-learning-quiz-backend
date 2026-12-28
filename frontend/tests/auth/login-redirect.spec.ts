
import { expect, test } from '@playwright/test';

test.describe('Login redirect behaviour', () => {
  test('should return Admin to the originally requested route after login', async ({
    page,
  }) => {
    await page.goto('/analytics');

    await expect(page).toHaveURL('/login');

    await page.getByLabel('Work email').fill('sana@meridian.io');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/analytics');
  });

  test('should return Trainer to the originally requested route after login', async ({
    page,
  }) => {
    await page.goto('/courses');

    await expect(page).toHaveURL('/login');

    await page.getByLabel('Work email').fill('rohan@nisum.com');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/courses');
  });

  test('should return Learner to the originally requested route after login', async ({
    page,
  }) => {
    await page.goto('/progress');

    await expect(page).toHaveURL('/login');

    await page.getByLabel('Work email').fill('asha@nisum.com');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/progress');
  });

  test('should redirect Super Admin to Platform Console after login', async ({
    page,
  }) => {
    await page.goto('/login');

    await page.getByLabel('Work email').fill('superadmin@meridian.io');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/platform');

    await expect(
      page.getByRole('heading', { name: 'Platform Overview' })
    ).toBeVisible();
  });

  test('should redirect to dashboard when login page is the original destination', async ({
    page,
  }) => {
    await page.goto('/login');

    await page.getByLabel('Work email').fill('sana@meridian.io');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/');
  });
});
