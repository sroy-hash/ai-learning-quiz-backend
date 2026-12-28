
import { test, expect } from '@playwright/test';

test.describe('Admin Analytics Data', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');
    await page.getByLabel('Work email').fill('sana@meridian.io');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/');
    await page.goto('/analytics');
  });

  test('should display the active organisation name', async ({ page }) => {
    await expect(
      page.getByText('Nisum Consulting Pvt Ltd', { exact: true })
    ).toBeVisible();
  });

  test('should display the correct overall average quiz score', async ({ page }) => {
    await expect(
      page.getByText('Average Quiz Score', { exact: true })
    ).toBeVisible();

    await expect(
      page.getByText('85%', { exact: true })
    ).toBeVisible();
  });

  test('should display calculated average scores for courses', async ({ page }) => {
    const firstCourse = page
      .getByText('GenAI Engineering Foundations', { exact: true })
      .locator('..');

    const secondCourse = page
      .getByText('Python Async Programming', { exact: true })
      .locator('..');

    await expect(firstCourse.getByText('80%', { exact: true })).toBeVisible();
    await expect(secondCourse.getByText('100%', { exact: true })).toBeVisible();
  });

  test('should display the correct course enrolment details', async ({ page }) => {
    const firstCourse = page.getByText('CRS-101', { exact: true }).locator('..');
    const secondCourse = page.getByText('CRS-102', { exact: true }).locator('..');

    await expect(firstCourse.getByText('26', { exact: true })).toBeVisible();
    await expect(
      firstCourse.getByText('GenAI Engineering', { exact: true })
    ).toBeVisible();

    await expect(secondCourse.getByText('24', { exact: true })).toBeVisible();
    await expect(
      secondCourse.getByText('Python Async', { exact: true })
    ).toBeVisible();
  });
});
