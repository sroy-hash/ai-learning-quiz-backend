
import { test, expect } from '@playwright/test';

test.describe('Landing Page Responsive Layout', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/welcome');
  });

  test('should display the main page sections', async ({ page }) => {
    await expect(page.locator('main')).toBeVisible();
    await expect(page.locator('#features')).toBeVisible();
    await expect(page.locator('#roles')).toBeVisible();
    await expect(page.locator('footer')).toBeVisible();
  });

  test('should display all four feature cards', async ({ page }) => {
    const featureCards = page.locator('#features article');

    await expect(featureCards).toHaveCount(4);

    await expect(
      page.locator('#features').getByRole('heading', { name: 'AI Quiz Studio' })
    ).toBeVisible();

    await expect(
      page.locator('#features').getByRole('heading', { name: 'Grounded AI Tutor' })
    ).toBeVisible();

    await expect(
      page.locator('#features').getByRole('heading', { name: 'Assignments & Grading' })
    ).toBeVisible();

    await expect(
      page.locator('#features').getByRole('heading', { name: 'Role-Based Analytics' })
    ).toBeVisible();
  });

  test('should display all three role cards', async ({ page }) => {
    const roleCards = page.locator('#roles article');

    await expect(roleCards).toHaveCount(3);

    await expect(
      page.locator('#roles').getByRole('heading', { name: 'Admin Portal' })
    ).toBeVisible();

    await expect(
      page.locator('#roles').getByRole('heading', { name: 'Trainer Portal' })
    ).toBeVisible();

    await expect(
      page.locator('#roles').getByRole('heading', { name: 'Learner Portal' })
    ).toBeVisible();
  });

  test('should display the desktop navigation on desktop', async ({ page }, testInfo) => {
    test.skip(
      testInfo.project.name === 'mobile-chrome',
      'This test is for the desktop layout.'
    );

    await expect(page.getByRole('navigation')).toBeVisible();
    await expect(
      page.getByRole('navigation').getByRole('link', { name: 'Platform' })
    ).toBeVisible();
    await expect(
      page.getByRole('navigation').getByRole('link', { name: 'Roles' })
    ).toBeVisible();
    await expect(
      page.getByRole('navigation').getByRole('link', { name: 'Accept Invite' })
    ).toBeVisible();
  });

  test('should hide the desktop navigation on mobile', async ({ page }, testInfo) => {
    test.skip(
      testInfo.project.name !== 'mobile-chrome',
      'This test is for the mobile layout.'
    );

    await expect(page.getByRole('navigation')).toBeHidden();
  });

  test('should keep the login and signup links visible on mobile', async ({ page }, testInfo) => {
    test.skip(
      testInfo.project.name !== 'mobile-chrome',
      'This test is for the mobile layout.'
    );

    await expect(
      page.getByRole('link', { name: 'Log in' })
    ).toBeVisible();

    await expect(
      page.getByRole('link', { name: 'Get started' })
    ).toBeVisible();
  });

  test('should display the main heading on mobile', async ({ page }, testInfo) => {
    test.skip(
      testInfo.project.name !== 'mobile-chrome',
      'This test is for the mobile layout.'
    );

    await expect(
      page.getByRole('heading', {
        level: 1,
        name: /Train faster, assess deeper, and guide every learner with grounded AI/i,
      })
    ).toBeVisible();
  });
});
