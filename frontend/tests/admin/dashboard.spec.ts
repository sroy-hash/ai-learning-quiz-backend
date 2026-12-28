import { test, expect } from '@playwright/test';

test.describe('Admin Dashboard', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');
    await page.getByLabel('Work email').fill('sana@meridian.io');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();
    await expect(page).toHaveURL('/');
  });

  test('should display the Admin welcome message', async ({ page }) => {
    await expect(page.getByRole('heading', { name: /Welcome back,/ })).toBeVisible();
    await expect(page.getByText(/Organisation overview across courses/)).toBeVisible();
  });

  test('should display all four dashboard summary cards', async ({ page }) => {
    await expect(page.getByText('Active Courses')).toBeVisible();
    await expect(page.getByText('Total Learners')).toBeVisible();
    await expect(page.getByText('Published Quizzes')).toBeVisible();
    await expect(page.getByText('Average Quiz Score')).toBeVisible();
  });

  test('should display the Courses Overview table', async ({ page }) => {
    await expect(page.getByRole('heading', { name: 'Courses Overview' })).toBeVisible();
    await expect(page.getByRole('columnheader', { name: 'Course' })).toBeVisible();
    await expect(page.getByRole('columnheader', { name: 'Instructor' })).toBeVisible();
    await expect(page.getByRole('columnheader', { name: 'Learners' })).toBeVisible();
    await expect(page.getByRole('columnheader', { name: 'Avg Score' })).toBeVisible();
    await expect(page.getByRole('columnheader', { name: 'Status' })).toBeVisible();
  });

  test('should display the Pending Invitations section', async ({ page }) => {
    await expect(page.getByRole('heading', { name: 'Pending Invitations' })).toBeVisible();
    await expect(page.getByRole('link', { name: 'Manage Invitations' })).toBeVisible();
  });

  test('should display the Recent Workspace Activity section', async ({ page }) => {
    await expect(page.getByRole('heading', { name: 'Recent Workspace Activity' })).toBeVisible();
  });

  test('should navigate to the team invitations page', async ({ page }) => {
    await page.getByRole('link', { name: 'Invite Member' }).click();
    await expect(page).toHaveURL(/\/settings\/team\?tab=invitations$/);
  });

  test('should navigate to the courses page', async ({ page }) => {
    await page.getByRole('link', { name: 'Manage Courses' }).click();
    await expect(page).toHaveURL('/courses');
  });
});