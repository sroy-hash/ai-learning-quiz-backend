
import { test, expect } from '@playwright/test';

test.describe('Trainer Quizzes', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');
    await page.getByLabel('Work email').fill('rohan@nisum.com');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/');
    await page.goto('/quizzes');
  });

  test('display Trainer Quizzes page heading and description', async ({ page }) => {
    await expect(page.getByRole('heading', { name: 'All Trainer Quizzes' })).toBeVisible();
    await expect(page.getByText('Review AI-generated drafts, publish quizzes to learners, and inspect cohort results.')).toBeVisible();
  });

  test('display Generate Quiz navigation link', async ({ page }) => {
    const generateLink = page.getByRole('link', { name: 'Generate Quiz' });

    await expect(generateLink).toBeVisible();
    await expect(generateLink).toHaveAttribute('href', '/courses/c1/quizzes/new');
  });

  test('display quiz table with all required column headers', async ({ page }) => {
    const headers = ['Quiz', 'Course', 'Difficulty', 'Questions', 'Attempts', 'Avg Score', 'Status', 'Actions'];

    for (const header of headers) {
      await expect(page.getByRole('columnheader', { name: header, exact: true })).toBeVisible();
    }
  });

  test('display existing quiz titles', async ({ page }) => {
    await expect(page.getByText('Week 3 Quiz — AsyncIO & Concurrency')).toBeVisible();
    await expect(page.getByText('Week 2 Quiz — Structured Outputs & Schemas')).toBeVisible();
    await expect(page.getByText('Hybrid Retrieval & Chunking Check')).toBeVisible();
    await expect(page.getByText('Week 4 Tool Calling Check')).toBeVisible();
  });

  test('display course names for the quizzes', async ({ page }) => {
    await expect(
      page.getByRole('cell', { name: 'GenAI Engineering', exact: true }).first()
    ).toBeVisible();

    await expect(
      page.getByRole('cell', { name: 'Python Async', exact: true })
    ).toBeVisible();
  });

  test('display quiz difficulty and question counts', async ({ page }) => {
    const quizRow = page.getByRole('row').filter({
      hasText: 'Week 3 Quiz — AsyncIO & Concurrency',
    });

    await expect(quizRow.getByRole('cell').nth(2)).toHaveText('Medium');
    await expect(quizRow.getByRole('cell').nth(3)).toHaveText('5');
  });

  test('display quiz attempt count and average score', async ({ page }) => {
    const quizRow = page.getByRole('row').filter({
      hasText: 'Week 3 Quiz — AsyncIO & Concurrency',
    });

    await expect(quizRow.getByRole('cell').nth(4)).toHaveText('3');
    await expect(quizRow.getByRole('cell').nth(5)).toHaveText('80%');
  });

  test('display Published and Draft quiz statuses', async ({ page }) => {
    const publishedRow = page.getByRole('row').filter({
      hasText: 'Week 3 Quiz — AsyncIO & Concurrency',
    });

    const draftRow = page.getByRole('row').filter({
      hasText: 'Week 4 Tool Calling Check',
    });

    await expect(publishedRow.getByText('Published')).toBeVisible();
    await expect(draftRow.getByText('Draft')).toBeVisible();
  });

  test('allow Trainer to publish a draft quiz', async ({ page }) => {
    const draftRow = page.getByRole('row').filter({
      hasText: 'Week 4 Tool Calling Check',
    });

    await expect(draftRow.getByText('Draft')).toBeVisible();
    await draftRow.getByRole('button', { name: 'Publish' }).click();
    await expect(draftRow.getByText('Published')).toBeVisible();
  });

  test('provide Edit navigation for an existing quiz', async ({ page }) => {
    const quizRow = page.getByRole('row').filter({
      hasText: 'Week 3 Quiz — AsyncIO & Concurrency',
    });

    await expect(quizRow.getByRole('link', { name: 'Edit' })).toHaveAttribute(
      'href',
      '/quizzes/q-week3/edit'
    );
  });

  test('provide Results navigation for an existing quiz', async ({ page }) => {
    const quizRow = page.getByRole('row').filter({
      hasText: 'Week 3 Quiz — AsyncIO & Concurrency',
    });

    await expect(quizRow.getByRole('link', { name: 'Results' })).toHaveAttribute(
      'href',
      '/quizzes/q-week3/results'
    );
  });

  test('allow Trainer to delete a draft quiz', async ({ page }) => {
    const draftRow = page.getByRole('row').filter({
      hasText: 'Week 4 Tool Calling Check',
    });

    await expect(draftRow).toBeVisible();
    await draftRow.getByRole('button', {
      name: 'Delete Week 4 Tool Calling Check',
    }).click();

    await expect(page.getByText('Week 4 Tool Calling Check')).toHaveCount(0);
  });
});
