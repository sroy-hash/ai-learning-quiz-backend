
import { test, expect } from '@playwright/test';

test.describe('Landing Page Navigation and Content', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/welcome');
  });

  test('should navigate to welcome page when clicking the logo', async ({ page }) => {
    await page.getByRole('banner').getByRole('link', { name: 'Meridian Learn' }).click();

    await expect(page).toHaveURL('/welcome');
  });

  test('should navigate to login using the header sign in link', async ({ page }, testInfo) => {
    if (testInfo.project.name === 'mobile-chrome') {
      await page.getByRole('button', { name: 'Open navigation menu' }).click();
    }

    await page.getByRole('banner').getByRole('link', { name: 'Sign In' }).click();

    await expect(page).toHaveURL('/login');
  });

  test('should navigate to signup using the header get started link', async ({ page }, testInfo) => {
    if (testInfo.project.name === 'mobile-chrome') {
      await page.getByRole('button', { name: 'Open navigation menu' }).click();
    }

    await page.getByRole('banner').getByRole('link', { name: 'Get Started' }).click();

    await expect(page).toHaveURL('/signup');
  });

  test('should navigate to the features section', async ({ page }, testInfo) => {
    if (testInfo.project.name === 'mobile-chrome') {
      await page.getByRole('button', { name: 'Open navigation menu' }).click();
    }

    await page.getByRole('banner').getByRole('link', { name: 'Features' }).click();

    await expect(page).toHaveURL(/#features$/);
    await expect(
      page.getByRole('heading', { name: 'Everything You Need to Learn, Teach and Grow' })
    ).toBeInViewport();
  });

  test('should navigate to the how it works section', async ({ page }, testInfo) => {
    if (testInfo.project.name === 'mobile-chrome') {
      await page.getByRole('button', { name: 'Open navigation menu' }).click();
    }

    await page.getByRole('banner').getByRole('link', { name: 'How It Works' }).click();

    await expect(page).toHaveURL(/#how-it-works$/);
    await expect(
      page.getByRole('heading', { name: 'Your Learning Journey, Simplified' })
    ).toBeInViewport();
  });

  test('should navigate to the invitation page', async ({ page }, testInfo) => {
    if (testInfo.project.name === 'mobile-chrome') {
      await page.getByRole('button', { name: 'Open navigation menu' }).click();
    }

    await page.getByRole('banner').getByRole('link', { name: 'Accept Invite' }).click();

    await expect(page).toHaveURL('/invite/inv-demo-learner-2026');
  });

  test('should display the illustrative workspace preview', async ({ page }) => {
    const preview = page.getByLabel('Illustrative preview of the Meridian Learn workspace');

    for (const label of ['Course Overview', 'Quiz & Assessment', 'Learning Activity', 'Assignment Overview']) {
      await expect(preview.getByText(label)).toBeVisible();
    }
  });

  test('should display descriptions for all platform features', async ({ page }) => {
    for (const text of [
      /Create, review and manage curriculum-grounded assessments/i,
      /Explore course materials and receive context-aware explanations/i,
      /Organize courses, topics and learning resources/i,
      /Manage assignments, submissions, feedback and grading/i,
      /Track assessment performance, learning progress/i,
      /dedicated workspace experiences based on their assigned permissions/i,
    ]) {
      await expect(page.getByText(text)).toBeVisible();
    }
  });

  test('should display the reasons to choose the platform', async ({ page }) => {
    const section = page.locator('#why-meridian');

    for (const name of [
      'Course-grounded AI assistance',
      'Unified learning and assessment workflows',
      'Personalized role-based workspaces',
      'Clear learning progress and insights',
    ]) {
      await expect(section.getByRole('heading', { name })).toBeVisible();
    }
  });

  test('should navigate to login from the footer', async ({ page }) => {
    await page.getByRole('contentinfo').getByRole('link', { name: 'Sign In' }).click();

    await expect(page).toHaveURL('/login');
  });

  test('should navigate to signup from the footer', async ({ page }) => {
    await page.getByRole('contentinfo').getByRole('link', { name: 'Create Account' }).click();

    await expect(page).toHaveURL('/signup');
  });

  test('should navigate to the invitation page from the footer', async ({ page }) => {
    await page.getByRole('contentinfo').getByRole('link', { name: 'Accept Invite' }).click();

    await expect(page).toHaveURL('/invite/inv-demo-learner-2026');
  });

  test('should display the platform footer', async ({ page }) => {
    await expect(
      page.getByRole('contentinfo').getByText(/AI-powered learning and assessment platform/i)
    ).toBeVisible();
  });
});
