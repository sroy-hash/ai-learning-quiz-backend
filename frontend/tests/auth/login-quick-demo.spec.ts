import { test, expect } from '@playwright/test';

test.describe('Quick Demo Sign-in', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');
  });

  test('should display all four demo account buttons', async ({ page }) => {
    await expect(
      page.getByRole('button', { name: /^Admin Sana$/ })
    ).toBeVisible();

    await expect(
      page.getByRole('button', { name: /^Trainer Rohan$/ })
    ).toBeVisible();

    await expect(
      page.getByRole('button', { name: /^Learner Asha$/ })
    ).toBeVisible();

    await expect(
      page.getByRole('button', { name: /^Super Admin Platform$/ })
    ).toBeVisible();
  });

  test('should sign in as Admin using quick demo sign-in', async ({
    page,
  }) => {
    await page.getByRole('button', { name: /^Admin Sana$/ }).click();

    await expect(page).toHaveURL('/');
  });

  test('should sign in as Trainer using quick demo sign-in', async ({
    page,
  }) => {
    await page.getByRole('button', { name: /^Trainer Rohan$/ }).click();

    await expect(page).toHaveURL('/');
  });

  test('should sign in as Learner using quick demo sign-in', async ({
    page,
  }) => {
    await page.getByRole('button', { name: /^Learner Asha$/ }).click();

    await expect(page).toHaveURL('/');
  });

  test('should sign in as Super Admin and open Platform Console', async ({
    page,
  }) => {
    await page
      .getByRole('button', { name: /^Super Admin Platform$/ })
      .click();

    await expect(page).toHaveURL('/platform');

    await expect(
      page.getByRole('heading', { name: 'Platform Overview' })
    ).toBeVisible();
  });
});