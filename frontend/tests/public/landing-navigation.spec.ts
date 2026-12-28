
import { test, expect } from '@playwright/test';

test.describe('Landing Page Navigation and Content', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/welcome');
  });

  test('should navigate to welcome page when clicking the logo', async ({ page }) => {
    await page.getByRole('link', { name: /Meridian Learn/i }).click();

    await expect(page).toHaveURL('/welcome');
  });

  test('should navigate to login using the header login link', async ({ page }) => {
    await page.getByRole('link', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/login');
  });

  test('should navigate to signup using the header get started link', async ({ page }) => {
    await page.getByRole('link', { name: 'Get started' }).click();

    await expect(page).toHaveURL('/signup');
  });

  test('should navigate to the features section', async ({ page }, testInfo) => {
    test.skip(
      testInfo.project.name === 'mobile-chrome',
      'Platform navigation is hidden on mobile.'
    );

    await page.getByRole('link', { name: 'Platform' }).click();

    await expect(page).toHaveURL(/#features$/);
    await expect(
      page.getByRole('heading', { name: 'Everything in one unified platform' })
    ).toBeVisible();
  });

  test('should navigate to the roles section', async ({ page }, testInfo) => {
    test.skip(
      testInfo.project.name === 'mobile-chrome',
      'Roles navigation is hidden on mobile.'
    );

    await page.getByRole('link', { name: 'Roles' }).click();

    await expect(page).toHaveURL(/#roles$/);
    await expect(
      page.getByRole('heading', { name: 'Admin Portal' })
    ).toBeVisible();
  });

  test('should navigate to the invitation page', async ({ page }, testInfo) => {
    test.skip(
      testInfo.project.name === 'mobile-chrome',
      'Accept Invite navigation is hidden on mobile.'
    );

    await page.getByRole('link', { name: 'Accept Invite' }).click();

    await expect(page).toHaveURL('/invite/inv-demo-learner-2026');
  });

  test('should display all cohort snapshot metrics', async ({ page }) => {
    await expect(page.getByText('94.2% Faithful')).toBeVisible();
    await expect(page.getByText('Active Courses')).toBeVisible();
    await expect(page.getByText('Cohort Quiz Avg')).toBeVisible();
    await expect(page.getByText('Active Learners')).toBeVisible();
    await expect(page.getByText('Mean AI Latency')).toBeVisible();
  });

  test('should display descriptions for all platform features', async ({ page }) => {
    await expect(
      page.getByText(/Generate, review, edit, and publish curriculum-grounded assessments/i)
    ).toBeVisible();

    await expect(
      page.getByText(/Learners chat directly with indexed course documents/i)
    ).toBeVisible();

    await expect(
      page.getByText(/Streamline submissions, rubric scoring/i)
    ).toBeVisible();

    await expect(
      page.getByText(/Dedicated dashboards for Admins, Trainers, and Learners/i)
    ).toBeVisible();
  });

  test('should display descriptions for all three user roles', async ({ page }) => {
    await expect(
      page.getByText(/Manage courses, team members, invitations, analytics/i)
    ).toBeVisible();

    await expect(
      page.getByText(/Upload materials, generate quizzes, grade submissions/i)
    ).toBeVisible();

    await expect(
      page.getByText(/Complete lessons, take quizzes, submit assignments/i)
    ).toBeVisible();
  });

  test('should navigate to login from the Admin portal link', async ({ page }) => {
    await page.getByRole('link', { name: 'Try as Admin' }).click();

    await expect(page).toHaveURL('/login');
  });

  test('should navigate to login from the Trainer portal link', async ({ page }) => {
    await page.getByRole('link', { name: 'Try as Trainer' }).click();

    await expect(page).toHaveURL('/login');
  });

  test('should navigate to login from the Learner portal link', async ({ page }) => {
    await page.getByRole('link', { name: 'Try as Learner' }).click();

    await expect(page).toHaveURL('/login');
  });

  test('should display the platform footer', async ({ page }) => {
    await expect(
      page.getByText('Meridian Learn · Unified AI Learning & Quiz Platform')
    ).toBeVisible();
  });
});
