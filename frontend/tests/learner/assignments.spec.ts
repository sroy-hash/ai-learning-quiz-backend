import { test, expect } from '@playwright/test';

test.describe('Learner Assignments', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');
    await page.getByLabel('Work email').fill('asha@nisum.com');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/');

    await page.goto('/courses/c1/assignments');

    await expect(
      page.getByRole('heading', { name: 'Learner Assignments' })
    ).toBeVisible();
  });

  test('should display the learner assignments heading and description', async ({ page }) => {
    await expect(
      page.getByRole('heading', { name: 'Learner Assignments' })
    ).toBeVisible();

    await expect(
      page.getByText(
        'View open assignments, submit your work, and inspect published trainer grades and feedback.'
      )
    ).toBeVisible();
  });

  test('should display published assignments for the selected course', async ({ page }) => {
    await expect(
      page.getByText('Async HTTP Rate-Limited Fetcher')
    ).toBeVisible();

    await expect(
      page.getByText('Prompt Evaluation Harness')
    ).toBeVisible();
  });

  test('should not display draft or other course assignments', async ({ page }) => {
    await expect(
      page.getByText('Bounded Async Worker Pool')
    ).toHaveCount(0);

    await expect(
      page.getByText('RAG Chunking Benchmark')
    ).toHaveCount(0);
  });

  test('should display assignment details and marks', async ({ page }) => {
    const assignment = page.locator('article').filter({
      hasText: 'Async HTTP Rate-Limited Fetcher',
    });

    await expect(assignment).toContainText('Assignment 01');
    await expect(assignment).toContainText('GenAI Engineering Foundations');
    await expect(assignment).toContainText('Due Dec 22, 2026');
    await expect(assignment).toContainText('100 pts');
  });

  test('should show the not submitted status and submission button', async ({ page }) => {
    const assignment = page.locator('article').filter({
      hasText: 'Async HTTP Rate-Limited Fetcher',
    });

    await expect(assignment.getByText('Not Submitted')).toBeVisible();

    await expect(
      assignment.getByRole('button', { name: 'Submit Assignment' })
    ).toBeVisible();
  });

  test('should open the submission form', async ({ page }) => {
    const assignment = page.locator('article').filter({
      hasText: 'Async HTTP Rate-Limited Fetcher',
    });

    await assignment.getByRole('button', { name: 'Submit Assignment' }).click();

    await expect(
      page.getByLabel('Artifact file name for Async HTTP Rate-Limited Fetcher')
    ).toBeVisible();

    await expect(
      page.getByLabel('Summary notes for Async HTTP Rate-Limited Fetcher')
    ).toBeVisible();

    await expect(
      page.getByLabel('Submission content for Async HTTP Rate-Limited Fetcher')
    ).toBeVisible();

    await expect(
      assignment.getByRole('button', { name: 'Submit for Grading' })
    ).toBeVisible();
  });

  test('should close the submission form', async ({ page }) => {
    const assignment = page.locator('article').filter({
      hasText: 'Async HTTP Rate-Limited Fetcher',
    });

    await assignment.getByRole('button', { name: 'Submit Assignment' }).click();

    await assignment.getByRole('button', {
      name: 'Close Submission Form',
    }).click();

    await expect(
      page.getByLabel('Artifact file name for Async HTTP Rate-Limited Fetcher')
    ).toHaveCount(0);
  });

  test('should submit an assignment successfully', async ({ page }) => {
    const assignment = page.locator('article').filter({
      hasText: 'Async HTTP Rate-Limited Fetcher',
    });

    await assignment.getByRole('button', { name: 'Submit Assignment' }).click();

    await page.getByLabel(
      'Artifact file name for Async HTTP Rate-Limited Fetcher'
    ).fill('async_fetcher_solution.py');

    await page.getByLabel(
      'Summary notes for Async HTTP Rate-Limited Fetcher'
    ).fill('Implemented rate limiting and retry handling.');

    await page.getByLabel(
      'Submission content for Async HTTP Rate-Limited Fetcher'
    ).fill('async def fetch_data(): return True');

    await assignment.getByRole('button', {
      name: 'Submit for Grading',
    }).click();

    await expect(
      assignment.getByText('Submitted (Awaiting Grade)')
    ).toBeVisible();

    await expect(
      assignment.getByRole('button', { name: 'Update Submission' })
    ).toBeVisible();

    await expect(
      page.getByLabel('Artifact file name for Async HTTP Rate-Limited Fetcher')
    ).toHaveCount(0);
  });

  test('should display submitted status for an existing submission in another course', async ({ page }) => {
    await page.goto('/courses/c3/assignments');

    const assignment = page.locator('article').filter({
      hasText: 'RAG Chunking Benchmark',
    });

    await expect(assignment).toBeVisible();
    await expect(
      assignment.getByText('Submitted (Awaiting Grade)')
    ).toBeVisible();

    await expect(
      assignment.getByRole('button', { name: 'Update Submission' })
    ).toBeVisible();
  });

  test('should display published trainer grades and feedback', async ({ page }) => {
    const assignment = page.locator('article').filter({
      hasText: 'Prompt Evaluation Harness',
    });

    await expect(assignment).toContainText('Graded: 94/100');

    await expect(
      assignment.getByText('Published Trainer Feedback (94/100)')
    ).toBeVisible();

    await expect(
      assignment.getByText(
        'Excellent work, Asha! Your golden dataset covers tricky edge cases and the Markdown diff makes prompt regressions immediately obvious.'
      )
    ).toBeVisible();

    await expect(
      assignment.getByRole('button', { name: 'Submit Assignment' })
    ).toHaveCount(0);
  });

  test('should display an empty state when a course has no published assignments', async ({ page }) => {
    await page.goto('/courses/c2/assignments');

    await expect(
      page.getByText('No published assignments available right now.')
    ).toBeVisible();

    await expect(page.locator('article')).toHaveCount(0);
  });
});
