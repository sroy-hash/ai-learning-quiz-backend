
import { test, expect } from '@playwright/test';

test.describe('Landing Page Responsive Layout', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/welcome');
  });

  test('should display the main page sections', async ({ page }) => {
    for (const id of ['main', '#platform', '#features', '#how-it-works', '#why-meridian', 'footer']) {
      await expect(page.locator(id)).toBeVisible();
    }
  });

  test('should display all six feature cards', async ({ page }) => {
    const features = page.locator('#features');

    await expect(features.locator('article')).toHaveCount(6);
    for (const name of [
      'AI Quiz Studio',
      'Grounded AI Tutor',
      'Course & Content Management',
      'Assignments & Grading',
      'Learning Analytics',
      'Secure Role-Based Access',
    ]) {
      await expect(features.getByRole('heading', { name })).toBeVisible();
    }
  });

  test('should display all three how it works steps', async ({ page }) => {
    await expect(page.locator('#how-it-works article')).toHaveCount(3);
  });

  test('should display the desktop navigation on desktop', async ({ page }, testInfo) => {
    test.skip(testInfo.project.name === 'mobile-chrome', 'This test is for the desktop layout.');

    const nav = page.getByRole('navigation', { name: 'Primary navigation' });

    for (const name of ['Platform', 'Features', 'How It Works', 'Accept Invite']) {
      await expect(nav.getByRole('link', { name })).toBeVisible();
    }
  });

  test('should hide the desktop navigation on mobile', async ({ page }, testInfo) => {
    test.skip(
      testInfo.project.name !== 'mobile-chrome',
      'This test is for the mobile layout.'
    );

    await expect(page.getByRole('navigation')).toBeHidden();
  });

  test('should keep the login and signup links reachable on mobile', async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== 'mobile-chrome', 'This test is for the mobile layout.');

    await expect(page.locator('#platform').getByRole('link', { name: 'Sign In' })).toBeVisible();
    await expect(page.locator('#platform').getByRole('link', { name: 'Get Started' })).toBeVisible();
  });

  test('should display the main heading on mobile', async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== 'mobile-chrome', 'This test is for the mobile layout.');

    await expect(
      page.getByRole('heading', { level: 1, name: /Smarter Learning\. Better Assessments\. Real Progress\./i })
    ).toBeVisible();
  });
});
