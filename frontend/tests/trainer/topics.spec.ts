
import { test, expect } from '@playwright/test';

test.describe('Trainer Topics', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');
    await page.getByLabel('Work email').fill('rohan@nisum.com');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/');
    await page.goto('/courses/c1/topics');
    await expect(page.getByRole('heading', { name: 'Add Course Topic' })).toBeVisible();
  });

  test('display Add Course Topic section', async ({ page }) => {
    await expect(page.getByRole('heading', { name: 'Add Course Topic' })).toBeVisible();
    await expect(page.getByLabel('Topic name')).toBeVisible();
    await expect(page.getByLabel('Description')).toBeVisible();
    await expect(page.getByRole('button', { name: 'Add' })).toBeVisible();
  });

  test('display topic name and description placeholders', async ({ page }) => {
    await expect(page.getByLabel('Topic name')).toHaveAttribute(
      'placeholder',
      'e.g., Reranking & Cross-Encoders'
    );
    await expect(page.getByLabel('Description')).toHaveAttribute(
      'placeholder',
      'Brief summary of learning outcomes'
    );
  });

  test('display existing course topics', async ({ page }) => {
    await expect(page.getByRole('heading', { name: 'Structured Outputs & Pydantic v2' })).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Prompt Evaluation & Guardrails' })).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Tool Calling & Agent Loops' })).toBeVisible();
  });

  test('display topic order labels', async ({ page }) => {
    await expect(page.getByText('Topic 1')).toBeVisible();
    await expect(page.getByText('Topic 2')).toBeVisible();
    await expect(page.getByText('Topic 3')).toBeVisible();
  });

  test('display topic descriptions', async ({ page }) => {
    await expect(
      page.getByText('Enforcing deterministic JSON schemas, validators, and resilient tool-calling contracts.')
    ).toBeVisible();
    await expect(
      page.getByText('Golden datasets, faithfulness scoring, hallucination mitigation, and regression gates.')
    ).toBeVisible();
  });

  test('display document and question counts for topics', async ({ page }) => {
    await expect(page.getByText('3 docs · 12 questions')).toBeVisible();
    await expect(page.getByText('2 docs · 9 questions')).toBeVisible();
    await expect(page.getByText('2 docs · 8 questions')).toBeVisible();
  });

  test('display Generate Quiz links for existing topics', async ({ page }) => {
    const quizLinks = page.getByRole('link', { name: 'Generate Quiz' });

    await expect(quizLinks).toHaveCount(3);
    await expect(quizLinks.first()).toHaveAttribute('href', '/courses/c1/quizzes/new');
  });

  test('require a topic name before adding', async ({ page }) => {
    await expect(page.getByLabel('Topic name')).toHaveAttribute('required', '');
  });

  test('allow Trainer to enter a topic name and description', async ({ page }) => {
    await page.getByLabel('Topic name').fill('Retrieval Augmented Generation');
    await page.getByLabel('Description').fill('Understanding retrieval and context assembly.');

    await expect(page.getByLabel('Topic name')).toHaveValue('Retrieval Augmented Generation');
    await expect(page.getByLabel('Description')).toHaveValue(
      'Understanding retrieval and context assembly.'
    );
  });

  test('add a new course topic successfully', async ({ page }) => {
    await page.getByLabel('Topic name').fill('Retrieval Augmented Generation');
    await page.getByLabel('Description').fill('Understanding retrieval and context assembly.');

    await page.getByRole('button', { name: 'Add' }).click();

    await expect(
      page.getByRole('heading', { name: 'Retrieval Augmented Generation' })
    ).toBeVisible();

    await expect(
      page.getByText('Understanding retrieval and context assembly.')
    ).toBeVisible();

    await expect(page.getByLabel('Topic name')).toHaveValue('');
    await expect(page.getByLabel('Description')).toHaveValue('');
  });

  test('use the default description when adding a topic without one', async ({ page }) => {
    await page.getByLabel('Topic name').fill('New Topic Without Description');
    await page.getByRole('button', { name: 'Add' }).click();

    await expect(
      page.getByRole('heading', { name: 'New Topic Without Description' })
    ).toBeVisible();

    await expect(
      page.getByText('Key concepts extracted from course documents.')
    ).toBeVisible();
  });

  test('remove an existing course topic', async ({ page }) => {
    await expect(
      page.getByRole('heading', { name: 'Tool Calling & Agent Loops' })
    ).toBeVisible();

    const topicCard = page.locator('article').filter({
      has: page.getByRole('heading', { name: 'Tool Calling & Agent Loops' }),
    });

    await topicCard.getByRole('button', { name: 'Remove' }).click();

    await expect(
      page.getByRole('heading', { name: 'Tool Calling & Agent Loops' })
    ).not.toBeVisible();
  });
});
