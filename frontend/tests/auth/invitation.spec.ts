
import { test, expect } from '@playwright/test';

test.describe('Invitation Page', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/invite/inv-demo-learner-2026');
  });

  test('should display the invitation details', async ({ page }) => {
    await expect(
      page.getByRole('heading', { name: 'Join Nisum Consulting Pvt Ltd' })
    ).toBeVisible();

    await expect(page.getByText(/priya\.sharma@nisum\.com/)).toBeVisible();
    await expect(page.getByText(/invited by Sana Tiwari/i)).toBeVisible();
    await expect(page.getByText(/as a learner/i)).toBeVisible();

    await expect(page.getByLabel('Full name')).toBeVisible();
    await expect(
      page.getByLabel('Create password (8+ characters)')
    ).toBeVisible();

    await expect(
      page.getByRole('button', { name: 'Accept invitation & enter' })
    ).toBeVisible();
  });

  test('should accept a valid learner invitation', async ({ page }) => {
    await page.getByLabel('Full name').fill('Priya Sharma');
    await page
      .getByLabel('Create password (8+ characters)')
      .fill('priyapass123');

    await page.getByRole('button', { name: 'Accept invitation & enter' }).click();

    await expect(page).toHaveURL('/');
    await expect(
      page.getByRole('button', { name: 'Open profile menu' })
    ).toBeVisible();
  });

  test('should display trainer invitation details', async ({ page }) => {
    await page.goto('/invite/inv-demo-trainer-2026');

    await expect(
      page.getByRole('heading', { name: 'Join Nisum Consulting Pvt Ltd' })
    ).toBeVisible();

    await expect(page.getByText(/arjun\.kapoor@nisum\.com/)).toBeVisible();
    await expect(page.getByText(/as a trainer/i)).toBeVisible();
    await expect(
      page.getByRole('button', { name: 'Accept invitation & enter' })
    ).toBeVisible();
  });

  test('should accept a valid trainer invitation', async ({ page }) => {
    await page.goto('/invite/inv-demo-trainer-2026');

    await page.getByLabel('Full name').fill('Arjun Kapoor');
    await page
      .getByLabel('Create password (8+ characters)')
      .fill('arjunpass123');

    await page.getByRole('button', { name: 'Accept invitation & enter' }).click();

    await expect(page).toHaveURL('/');
    await expect(
      page.getByRole('button', { name: 'Open profile menu' })
    ).toBeVisible();
  });

  test('should reject an invalid invitation token', async ({ page }) => {
    await page.goto('/invite/invalid-token-123');

    await expect(
      page.getByRole('heading', { name: 'Join Nisum Consulting Pvt Ltd' })
    ).toBeVisible();

    await expect(
      page.getByText(/enter your details to join as a demo learner/i)
    ).toBeVisible();

    await page.getByLabel('Full name').fill('Test User');
    await page
      .getByLabel('Create password (8+ characters)')
      .fill('testpass123');

    await page.getByRole('button', { name: 'Accept invitation & enter' }).click();

    await expect(page.getByRole('alert')).toContainText(
      'Invalid or expired invitation token.'
    );

    await expect(page).toHaveURL('/invite/invalid-token-123');
  });

  test('should reject a password shorter than 8 characters', async ({ page }) => {
    await page.getByLabel('Full name').fill('Priya Sharma');
    await page
      .getByLabel('Create password (8+ characters)')
      .fill('12345');

    await page.getByRole('button', { name: 'Accept invitation & enter' }).click();

    await expect(page.getByRole('alert')).toContainText(
      'Password must be at least 8 characters long.'
    );

    await expect(page).toHaveURL('/invite/inv-demo-learner-2026');
  });

  test('should reject an empty full name', async ({ page }) => {
    await page.getByLabel('Full name').fill('');
    await page
      .getByLabel('Create password (8+ characters)')
      .fill('testpass123');

    await page.getByRole('button', { name: 'Accept invitation & enter' }).click();

    await expect(page.getByRole('alert')).toContainText(
      'Please enter your full name.'
    );
  });

  test('should reject a full name shorter than 2 characters', async ({ page }) => {
    await page.getByLabel('Full name').fill('A');
    await page
      .getByLabel('Create password (8+ characters)')
      .fill('testpass123');

    await page.getByRole('button', { name: 'Accept invitation & enter' }).click();

    await expect(page.getByRole('alert')).toContainText(
      'Please enter your full name.'
    );
  });

  test('should keep the password hidden by default', async ({ page }) => {
    await expect(
      page.getByLabel('Create password (8+ characters)')
    ).toHaveAttribute('type', 'password');
  });

  test('should navigate to the login page', async ({ page }) => {
    await page.getByRole('link', { name: 'Log in' }).click();

    await expect(page).toHaveURL(/\/login$/);
    await expect(
      page.getByRole('heading', { name: 'Welcome back' })
    ).toBeVisible();
  });
});
