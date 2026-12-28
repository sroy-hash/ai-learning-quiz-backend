
import { test, expect } from '@playwright/test';

test.describe('Trainer Profile & Settings', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');
    await page.getByLabel('Work email').fill('rohan@nisum.com');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();
    await expect(page).toHaveURL('/');
    await page.goto('/profile');
  });

  test('display Trainer profile name and email', async ({ page }) => {
    await expect(page.getByRole('heading', { name: 'Rohan Mehta' })).toBeVisible();
    await expect(page.getByText('rohan@nisum.com')).toBeVisible();
  });

  test('display Trainer initials', async ({ page }) => {
    await expect(page.getByRole('main').getByText('RM', { exact: true })).toBeVisible();
  });

  test('display Full Name field with existing name', async ({ page }) => {
    await expect(page.getByLabel('Full Name')).toHaveValue('Rohan Mehta');
  });

  test('display Designation field with existing designation', async ({ page }) => {
    await expect(page.getByLabel('Designation')).toHaveValue('Lead AI Curriculum Trainer');
  });

  test('display Phone field with existing phone number', async ({ page }) => {
    await expect(page.getByLabel('Phone')).toHaveValue('+91 98204 11420');
  });

  test('display Notification Preferences section', async ({ page }) => {
    await expect(page.getByRole('heading', { name: 'Notification Preferences' })).toBeVisible();
  });

  test('display all four notification preference options', async ({ page }) => {
    await expect(page.getByLabel('Material indexing completion & timeout alerts')).toBeVisible();
    await expect(page.getByLabel('Learner quiz completions')).toBeVisible();
    await expect(page.getByLabel('New assignment submissions ready to grade')).toBeVisible();
    await expect(page.getByLabel('AI Quality evaluation summaries')).toBeVisible();
  });

  test('allow Trainer to change personal details', async ({ page }) => {
    await page.getByLabel('Full Name').fill('Rohan Mehta Updated');
    await page.getByLabel('Designation').fill('Senior AI Trainer');
    await page.getByLabel('Phone').fill('+91 98765 43210');

    await expect(page.getByLabel('Full Name')).toHaveValue('Rohan Mehta Updated');
    await expect(page.getByLabel('Designation')).toHaveValue('Senior AI Trainer');
    await expect(page.getByLabel('Phone')).toHaveValue('+91 98765 43210');
  });

  test('allow Trainer to change notification preferences', async ({ page }) => {
    const preference = page.getByLabel('Learner quiz completions');

    await expect(preference).toBeChecked();
    await preference.uncheck();
    await expect(preference).not.toBeChecked();
  });

  test('allow Trainer to save updated profile details', async ({ page }) => {
    await page.getByLabel('Full Name').fill('Rohan Mehta Updated');
    await page.getByLabel('Designation').fill('Senior AI Trainer');
    await page.getByLabel('Phone').fill('+91 98765 43210');

    await page.getByRole('button', { name: 'Save profile & preferences' }).click();

    await expect(page.getByText('Profile updated.')).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Rohan Mehta Updated' })).toBeVisible();
  });

  test('update Trainer initials after changing the name', async ({ page }) => {
    await page.getByLabel('Full Name').fill('Anusha Sathia');
    await page.getByRole('button', { name: 'Save profile & preferences' }).click();

    await expect(page.getByRole('main').getByText('AS', { exact: true })).toBeVisible();
  });

  test('save updated notification preferences successfully', async ({ page }) => {
    await page.getByLabel('AI Quality evaluation summaries').uncheck();
    await page.getByRole('button', { name: 'Save profile & preferences' }).click();

    await expect(page.getByText('Profile updated.')).toBeVisible();
  });
});
