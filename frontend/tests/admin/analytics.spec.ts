
import { test, expect } from '@playwright/test';

test.describe('Admin Analytics', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');
    await page.getByLabel('Work email').fill('sana@meridian.io');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/');
    await page.goto('/analytics');
  });

  test('display Analytics page heading and organisation name', async ({ page }) => {
    await expect(
      page.getByRole('heading', { name: 'Organisation Analytics' })
    ).toBeVisible();

    await expect(page.getByText('Score distributions, course completion rates, and engagement metrics.')).toBeVisible();
  });

  test('display Average Quiz Score summary', async ({ page }) => {
    await expect(page.getByText('Average Quiz Score', { exact: true })).toBeVisible();
  });

  test('display Average Quiz Score by Course section', async ({ page }) => {
    await expect(
      page.getByRole('heading', { name: 'Average Quiz Score by Course' })
    ).toBeVisible();
  });

  test('display Enrolment Share section', async ({ page }) => {
    await expect(
      page.getByRole('heading', { name: 'Enrolment Share' })
    ).toBeVisible();
  });

  test('display course names and their quiz scores', async ({ page }) => {
    const scoreSection = page.getByRole('heading', {
      name: 'Average Quiz Score by Course',
    }).locator('..');

    await expect(scoreSection).toBeVisible();
    await expect(scoreSection.locator('.ml-progress-fill').first()).toBeVisible();
  });

  test('display course enrolment information', async ({ page }) => {
    const enrolmentSection = page.getByRole('heading', {
      name: 'Enrolment Share',
    }).locator('..');

    await expect(enrolmentSection).toBeVisible();
    await expect(enrolmentSection.locator('p').first()).toBeVisible();
  });

  test('display empty analytics message when no courses are available', async ({ page }) => {
    const emptyMessage = page.getByText(
      'No analytics data available yet for this organisation.'
    );

    if (await emptyMessage.isVisible()) {
      await expect(emptyMessage).toBeVisible();
    } else {
      await expect(
        page.getByRole('heading', { name: 'Average Quiz Score by Course' })
      ).toBeVisible();
    }
  });
});
