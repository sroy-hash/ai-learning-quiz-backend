
import { test, expect } from '@playwright/test';

test.describe('Trainer Quiz Review and Edit', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');
    await page.getByLabel('Work email').fill('rohan@nisum.com');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/');
    await page.goto('/quizzes/q-week3/edit');
  });

  test('display quiz title and Published status', async ({ page }) => {
    await expect(page.getByLabel('Quiz title')).toHaveValue(
      'Week 3 Quiz — AsyncIO & Concurrency'
    );
    await expect(page.getByText('Published', { exact: true })).toBeVisible();
  });

  test('display quiz difficulty, question count and time limit', async ({ page }) => {
    await expect(page.getByText('5 questions · Medium · 20 min')).toBeVisible();
  });

  test('display all five quiz questions', async ({ page }) => {
    await expect(page.getByLabel('Question 1 prompt')).toBeVisible();
    await expect(page.getByLabel('Question 2 prompt')).toBeVisible();
    await expect(page.getByLabel('Question 3 prompt')).toBeVisible();
    await expect(page.getByLabel('Question 4 prompt')).toBeVisible();
    await expect(page.getByLabel('Question 5 prompt')).toBeVisible();
  });

  test('display question topics', async ({ page }) => {
    await expect(page.getByText('TaskGroups & Exception Handling')).toBeVisible();
    await expect(page.getByText('Event Loop & Coroutines').first()).toBeVisible();
    await expect(page.getByText('Blocking I/O & Semaphores').first()).toBeVisible();
  });

  test('display the first question prompt', async ({ page }) => {
    await expect(page.getByLabel('Question 1 prompt')).toHaveValue(
      'What happens in Python 3.11+ when one task inside an asyncio.TaskGroup raises an unhandled ValueError?'
    );
  });

  test('display four answer options for each question', async ({ page }) => {
    for (let question = 1; question <= 5; question++) {
      for (let option = 1; option <= 4; option++) {
        await expect(
          page.getByLabel(`Question ${question} option ${option}`)
        ).toBeVisible();
      }
    }
  });

  test('display the correct answer selection for each question', async ({ page }) => {
    await expect(page.getByLabel('Mark option 1 as correct').first()).toBeChecked();
    await expect(page.getByLabel('Mark option 2 as correct').nth(1)).toBeChecked();
    await expect(page.getByLabel('Mark option 3 as correct').nth(2)).toBeChecked();
  });

  test('display Explanation and Citation for questions', async ({ page }) => {
    await expect(page.getByText('Explanation & Citation').first()).toBeVisible();
    await expect(
      page.getByText('Week_03_AsyncIO_Concurrency.pdf · p. 18')
    ).toBeVisible();
    await expect(
      page.getByText(/asyncio\.TaskGroup implements structured concurrency/)
    ).toBeVisible();
  });

  test('allow Trainer to edit the quiz title', async ({ page }) => {
    const title = page.getByLabel('Quiz title');

    await title.fill('Updated AsyncIO Practice Quiz');
    await page.getByRole('button', { name: 'Save Draft' }).click();

    await expect(title).toHaveValue('Updated AsyncIO Practice Quiz');
  });

  test('allow Trainer to edit a question prompt', async ({ page }) => {
    const prompt = page.getByLabel('Question 1 prompt');

    await prompt.fill('Updated question about Python TaskGroups');

    await expect(prompt).toHaveValue('Updated question about Python TaskGroups');
  });

  test('allow Trainer to edit an answer option', async ({ page }) => {
    const option = page.getByLabel('Question 1 option 1');

    await option.fill('Updated answer option');

    await expect(option).toHaveValue('Updated answer option');
  });

  test('allow Trainer to change the correct answer', async ({ page }) => {
    const correctAnswer = page.getByLabel('Mark option 2 as correct').first();

    await correctAnswer.check();

    await expect(correctAnswer).toBeChecked();
  });

  test('display Regenerate and Delete controls for questions', async ({ page }) => {
    await expect(page.getByRole('button', { name: 'Regenerate' }).first()).toBeVisible();
    await expect(page.getByRole('button', { name: 'Delete question' }).first()).toBeVisible();
  });

  test('display Save Draft and Update Published Quiz buttons', async ({ page }) => {
    await expect(page.getByRole('button', { name: 'Save Draft' })).toBeVisible();
    await expect(
      page.getByRole('button', { name: 'Update Published Quiz' })
    ).toBeVisible();
  });

  test('save quiz title changes successfully', async ({ page }) => {
    const title = page.getByLabel('Quiz title');

    await title.fill('Saved AsyncIO Quiz');
    await page.getByRole('button', { name: 'Save Draft' }).click();

    await expect(page.getByText('Quiz changes saved.')).toBeVisible();
    await expect(title).toHaveValue('Saved AsyncIO Quiz');
  });
});
