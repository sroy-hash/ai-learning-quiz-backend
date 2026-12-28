
import { test, expect } from '@playwright/test';

test.describe('Trainer Learners', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');
    await page.getByLabel('Work email').fill('rohan@nisum.com');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/');
    await page.goto('/courses/c1/learners');
    await expect(
      page.getByRole('heading', { name: 'Enrolled Learners' })
    ).toBeVisible();
  });

  test('display Enrolled Learners section and table headers', async ({ page }) => {
    await expect(
      page.getByRole('heading', { name: 'Enrolled Learners' })
    ).toBeVisible();

    const table = page.getByRole('table');

    await expect(table.getByRole('columnheader', { name: 'Learner' })).toBeVisible();
    await expect(table.getByRole('columnheader', { name: 'Attempts' })).toBeVisible();
    await expect(table.getByRole('columnheader', { name: 'Avg Score' })).toBeVisible();
    await expect(table.getByRole('columnheader', { name: 'Action' })).toBeVisible();
  });

  test('display enrolled learner names and email addresses', async ({ page }) => {
    const table = page.getByRole('table');

    await expect(table.getByText('Asha Kulkarni')).toBeVisible();
    await expect(table.getByText('asha@nisum.com')).toBeVisible();
    await expect(table.getByText('Vikram Rao')).toBeVisible();
    await expect(table.getByText('vikram@nisum.com')).toBeVisible();
    await expect(table.getByText('Elena Gomez')).toBeVisible();
    await expect(table.getByText('elena@nisum.com')).toBeVisible();
    await expect(table.getByText('Neha Verma')).toBeVisible();
    await expect(table.getByText('Siddharth Rao')).toBeVisible();
    await expect(table.getByText('Meera Nair')).toBeVisible();
  });

  test('display enrolled and eligible learner counts', async ({ page }) => {
    await expect(
      page.getByText(/6 enrolled · \d+ eligible to add/)
    ).toBeVisible();
  });

  test('display Enroll Learners section', async ({ page }) => {
    await expect(
      page.getByRole('heading', { name: 'Enroll Learners' })
    ).toBeVisible();
  });

  test('display search field for enrolled learners', async ({ page }) => {
    await expect(
      page.getByRole('searchbox', { name: 'Search enrolled learners' })
    ).toBeVisible();
  });

  test('search enrolled learners by name', async ({ page }) => {
    const search = page.getByRole('searchbox', {
      name: 'Search enrolled learners',
    });

    const table = page.getByRole('table');

    await search.fill('Asha');

    await expect(table.getByText('Asha Kulkarni')).toBeVisible();
    await expect(table.getByText('Vikram Rao')).toHaveCount(0);
  });

  test('search enrolled learners by email', async ({ page }) => {
    const search = page.getByRole('searchbox', {
      name: 'Search enrolled learners',
    });

    const table = page.getByRole('table');

    await search.fill('meera@nisum.com');

    await expect(table.getByText('Meera Nair')).toBeVisible();
    await expect(table.getByText('Asha Kulkarni')).toHaveCount(0);
  });

  test('display learner attempt counts and average scores', async ({ page }) => {
    const table = page.getByRole('table');

    await expect(table.getByText('Asha Kulkarni')).toBeVisible();
    await expect(table.getByRole('columnheader', { name: 'Attempts' })).toBeVisible();
    await expect(table.getByRole('columnheader', { name: 'Avg Score' })).toBeVisible();
  });

  test('display Enroll action for eligible learners', async ({ page }) => {
    const enrollSection = page.locator('aside');

    await expect(
      enrollSection.getByRole('heading', { name: 'Enroll Learners' })
    ).toBeVisible();

    await expect(
      enrollSection.getByRole('button', { name: 'Enroll' }).first()
    ).toBeVisible();
  });

  test('allow Trainer to enroll an eligible learner', async ({ page }) => {
    const enrollSection = page.locator('aside');

    const eligibleLearner = enrollSection.locator('li').first();
    const learnerName = await eligibleLearner.locator('p').first().innerText();

    await eligibleLearner.getByRole('button', { name: 'Enroll' }).click();

    await expect(
      page.getByRole('table').getByText(learnerName, { exact: true })
    ).toBeVisible();

    await expect(
      page.getByText(/7 enrolled · \d+ eligible to add/)
    ).toBeVisible();
  });

  test('allow Trainer to remove an enrolled learner', async ({ page }) => {
    const table = page.getByRole('table');
    const learnerRow = table.getByRole('row').filter({
      hasText: 'Asha Kulkarni',
    });

    await expect(learnerRow).toBeVisible();
    await learnerRow.getByRole('button', { name: 'Remove' }).click();

    await expect(table.getByText('Asha Kulkarni')).toHaveCount(0);

    await expect(
      page.getByText(/5 enrolled · \d+ eligible to add/)
    ).toBeVisible();
  });

  test('filter enrolled learners when no search result matches', async ({ page }) => {
    const search = page.getByRole('searchbox', {
      name: 'Search enrolled learners',
    });

    const table = page.getByRole('table');

    await search.fill('Unknown Learner');

    await expect(table.getByRole('row')).toHaveCount(1);
    await expect(table.getByText('Asha Kulkarni')).toHaveCount(0);
  });
});
