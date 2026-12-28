import { test, expect } from '@playwright/test';

test.describe('Learner Take Quiz', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');
    await page.getByLabel('Work email').fill('asha@nisum.com');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/');

    await page.goto('/quizzes/q-rag-1/take');

    await expect(
      page.getByRole('heading', {
        name: 'Hybrid Retrieval & Chunking Check',
      })
    ).toBeVisible();
  });

  test('should display the quiz title and course name', async ({ page }) => {
    await expect(
      page.getByRole('heading', {
        name: 'Hybrid Retrieval & Chunking Check',
      })
    ).toBeVisible();

    await expect(
      page.getByText('RAG & Vector Retrieval Systems')
    ).toBeVisible();
  });

  test('should display the first question and its topic', async ({ page }) => {
    await expect(
      page.getByText('Question 1 of 2')
    ).toBeVisible();

    await expect(
      page.getByText(
        'Why does combining BM25 with dense vector retrieval outperform dense search alone on technical documentation?'
      )
    ).toBeVisible();

    await expect(
      page.getByText('Hybrid Retrieval & Reranking')
    ).toBeVisible();
  });

  test('should display all answer options for the first question', async ({ page }) => {
    await expect(
      page.getByRole('button', {
        name: /BM25 preserves exact matches for identifiers/,
      })
    ).toBeVisible();

    await expect(
      page.getByRole('button', {
        name: /BM25 uses GPUs for every query/,
      })
    ).toBeVisible();

    await expect(
      page.getByRole('button', {
        name: /Dense search cannot handle English sentences/,
      })
    ).toBeVisible();

    await expect(
      page.getByRole('button', {
        name: /Hybrid search skips document indexing/,
      })
    ).toBeVisible();
  });

  test('should initially show zero answered questions', async ({ page }) => {
    await expect(
      page.getByText('0 / 2 answered')
    ).toBeVisible();
  });

  test('should update the answered count after selecting an option', async ({ page }) => {
    await page.getByRole('button', {
      name: /BM25 preserves exact matches for identifiers/,
    }).click();

    await expect(
      page.getByText('1 / 2 answered')
    ).toBeVisible();
  });

  test('should navigate to the next question', async ({ page }) => {
    await page.getByRole('button', { name: 'Next' }).click();

    await expect(
      page.getByText('Question 2 of 2')
    ).toBeVisible();

    await expect(
      page.getByText(
        'Why should technical docs be split along headings and code-block boundaries rather than arbitrary character counts?'
      )
    ).toBeVisible();
  });

  test('should navigate back to the previous question', async ({ page }) => {
    await page.getByRole('button', { name: 'Next' }).click();

    await page.getByRole('button', { name: 'Previous' }).click();

    await expect(
      page.getByText('Question 1 of 2')
    ).toBeVisible();
  });

  test('should allow navigation using question number buttons', async ({ page }) => {
    await page.getByRole('button', {
      name: '2',
      exact: true,
    }).click();

    await expect(
      page.getByText('Question 2 of 2')
    ).toBeVisible();

    await page.getByRole('button', {
      name: '1',
      exact: true,
    }).click();

    await expect(
      page.getByText('Question 1 of 2')
    ).toBeVisible();
  });

  test('should preserve selected answers when navigating between questions', async ({ page }) => {
    await page.getByRole('button', {
      name: /BM25 preserves exact matches for identifiers/,
    }).click();

    await page.getByRole('button', { name: 'Next' }).click();

    await page.getByRole('button', {
      name: /It keeps semantic units and code snippets intact/,
    }).click();

    await expect(
      page.getByText('2 / 2 answered')
    ).toBeVisible();

    await page.getByRole('button', { name: 'Previous' }).click();

    await expect(
      page.getByRole('button', {
        name: /BM25 preserves exact matches for identifiers/,
      })
    ).toBeVisible();
  });

  test('should disable Previous on the first question', async ({ page }) => {
    await expect(
      page.getByRole('button', { name: 'Previous' })
    ).toBeDisabled();
  });

  test('should display Submit Quiz on the final question', async ({ page }) => {
    await page.getByRole('button', { name: 'Next' }).click();

    await expect(
      page.getByRole('button', { name: 'Submit Quiz' })
    ).toBeVisible();
  });

  test('should submit the quiz and navigate to the result page', async ({ page }) => {
    await page.getByRole('button', {
      name: /BM25 preserves exact matches for identifiers/,
    }).click();

    await page.getByRole('button', { name: 'Next' }).click();

    await page.getByRole('button', {
      name: /It keeps semantic units and code snippets intact/,
    }).click();

    await page.getByRole('button', { name: 'Submit Quiz' }).click();

    await expect(page).toHaveURL(/\/attempts\/.+/);
  });

  test('should show a not found message for an invalid quiz', async ({ page }) => {
    await page.goto('/quizzes/invalid-quiz/take');

    await expect(
      page.getByRole('heading', {
        name: 'Quiz not found in this organisation',
      })
    ).toBeVisible();

    await expect(
      page.getByRole('link', { name: 'Back to Quizzes' })
    ).toBeVisible();
  });
});