
import { test, expect } from '@playwright/test';

test.describe('Trainer Quiz Generation', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');
    await page.getByLabel('Work email').fill('rohan@nisum.com');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/');
    await page.goto('/courses/c1/quizzes/new');
  });

  test('display Generate New Quiz heading', async ({ page }) => {
    await expect(page.getByRole('heading', { name: 'Generate New Quiz' })).toBeVisible();
  });

  test('display AI Quiz Studio information', async ({ page }) => {
    await expect(page.getByText('AI Quiz Studio (Mock Generation)')).toBeVisible();
    await expect(page.getByText(/Draft questions grounded in/)).toBeVisible();
  });

  test('display quiz title field with default value', async ({ page }) => {
    const title = page.getByLabel('Quiz title');

    await expect(title).toBeVisible();
    await expect(title).toHaveValue('GenAI Engineering Practice Quiz');
    await expect(title).toHaveAttribute('required', '');
  });

  test('display focus topic field', async ({ page }) => {
    const topic = page.getByLabel('Focus topic');

    await expect(topic).toBeVisible();
    await expect(topic).toHaveValue('Structured Outputs & Pydantic v2');
  });

  test('allow Trainer to change quiz difficulty', async ({ page }) => {
    const difficulty = page.getByLabel('Difficulty');

    await expect(difficulty).toHaveValue('Medium');
    await difficulty.selectOption('Hard');
    await expect(difficulty).toHaveValue('Hard');
  });

  test('display question count with valid limits', async ({ page }) => {
    const count = page.getByLabel('Questions');

    await expect(count).toHaveValue('4');
    await expect(count).toHaveAttribute('type', 'number');
    await expect(count).toHaveAttribute('min', '2');
    await expect(count).toHaveAttribute('max', '10');
  });

  test('allow Trainer to change question count', async ({ page }) => {
    const count = page.getByLabel('Questions');

    await count.fill('6');
    await expect(count).toHaveValue('6');
  });

  test('display time limit with valid limits', async ({ page }) => {
    const timeLimit = page.getByLabel('Time limit (min)');

    await expect(timeLimit).toHaveValue('20');
    await expect(timeLimit).toHaveAttribute('min', '5');
    await expect(timeLimit).toHaveAttribute('max', '90');
  });

  test('display due date with default value', async ({ page }) => {
    const dueDate = page.getByLabel('Due date');

    await expect(dueDate).toBeVisible();
    await expect(dueDate).toHaveValue('2026-12-30');
  });

  test('allow Trainer to edit quiz title and topic', async ({ page }) => {
    const title = page.getByLabel('Quiz title');
    const topic = page.getByLabel('Focus topic');

    await title.fill('Playwright Practice Quiz');
    await topic.fill('Frontend Testing');

    await expect(title).toHaveValue('Playwright Practice Quiz');
    await expect(topic).toHaveValue('Frontend Testing');
  });

  test('navigate back to course quizzes using Cancel', async ({ page }) => {
    await page.getByRole('button', { name: 'Cancel' }).click();

    await expect(page).toHaveURL('/courses/c1/quizzes');
  });

  test('generate a quiz draft and open the quiz editor', async ({ page }) => {
    await page.getByLabel('Quiz title').fill('Playwright Generated Quiz');
    await page.getByLabel('Focus topic').fill('Frontend Testing');
    await page.getByLabel('Difficulty').selectOption('Easy');
    await page.getByLabel('Questions').fill('3');
    await page.getByLabel('Time limit (min)').fill('15');

    await page.getByRole('button', { name: 'Generate Quiz Draft' }).click();

    await expect(page).toHaveURL(/\/quizzes\/[^/]+\/edit$/, { timeout: 30000 });
  });
});
