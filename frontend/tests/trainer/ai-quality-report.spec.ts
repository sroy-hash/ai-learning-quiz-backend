
import { test, expect } from '@playwright/test';

test.describe('Trainer AI Quality Report', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');
    await page.getByLabel('Work email').fill('rohan@nisum.com');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/');
    await page.goto('/courses/c1/evaluation');

    await expect(
      page.getByRole('heading', { name: 'AI Quality Report' })
    ).toBeVisible();
  });

  test('display AI Quality Report heading and description', async ({ page }) => {
    await expect(
      page.getByText('Grounding & Quiz Generation Benchmark')
    ).toBeVisible();

    await expect(
      page.getByText(
        'Track faithfulness, distractor quality, hallucination rate, and response latency across evaluation runs.'
      )
    ).toBeVisible();
  });

  test('display Run Evaluation Suite button', async ({ page }) => {
    await expect(
      page.getByRole('button', { name: 'Run Evaluation Suite' })
    ).toBeVisible();
  });

  test('display Composite Score metric', async ({ page }) => {
    await expect(page.getByText('Composite Score', { exact: true })).toBeVisible();
    await expect(
      page.locator('p').filter({ hasText: /^91\.6%$/ })
    ).toBeVisible();
  });

  test('display Faithfulness metric', async ({ page }) => {
    await expect(
      page.locator('span').getByText('Faithfulness', { exact: true })
    ).toBeVisible();

    await expect(
      page.locator('p').filter({ hasText: /^94\.2%$/ })
    ).toBeVisible();
  });

  test('display Hallucination Rate metric', async ({ page }) => {
    await expect(
      page.getByText('Hallucination Rate', { exact: true })
    ).toBeVisible();

    await expect(
      page.locator('p').filter({ hasText: /^1\.9%$/ })
    ).toBeVisible();
  });

  test('display P95 Latency metric', async ({ page }) => {
    await expect(page.getByText('P95 Latency', { exact: true })).toBeVisible();
    await expect(page.getByText('2.18s', { exact: true })).toBeVisible();
  });

  test('display Evaluation History section', async ({ page }) => {
    await expect(
      page.getByRole('heading', { name: 'Evaluation History' })
    ).toBeVisible();
  });

  test('display all required evaluation history columns', async ({ page }) => {
    const table = page.getByRole('table');

    await expect(table.getByRole('columnheader', { name: 'Run' })).toBeVisible();
    await expect(table.getByRole('columnheader', { name: 'Date' })).toBeVisible();
    await expect(table.getByRole('columnheader', { name: 'Prompts' })).toBeVisible();
    await expect(table.getByRole('columnheader', { name: 'Faithfulness' })).toBeVisible();
    await expect(table.getByRole('columnheader', { name: 'Distractor Quality' })).toBeVisible();
    await expect(table.getByRole('columnheader', { name: 'Hallucination' })).toBeVisible();
    await expect(table.getByRole('columnheader', { name: 'Mean / P95' })).toBeVisible();
    await expect(table.getByRole('columnheader', { name: 'Composite' })).toBeVisible();
  });

  test('display all four existing evaluation runs', async ({ page }) => {
    const table = page.getByRole('table');

    await expect(table.getByText('#1')).toBeVisible();
    await expect(table.getByText('#2')).toBeVisible();
    await expect(table.getByText('#3')).toBeVisible();
    await expect(table.getByText('#4')).toBeVisible();

    await expect(table.getByText('Nov 24, 2026')).toBeVisible();
    await expect(table.getByText('Dec 02, 2026')).toBeVisible();
    await expect(table.getByText('Dec 09, 2026')).toBeVisible();
    await expect(table.getByText('Dec 15, 2026')).toBeVisible();
  });

  test('display evaluation prompts and quality scores', async ({ page }) => {
    const table = page.getByRole('table');

    await expect(table.getByText('40', { exact: true })).toBeVisible();
    await expect(table.getByText('45', { exact: true })).toBeVisible();
    await expect(table.getByText('50', { exact: true }).first()).toBeVisible();

    await expect(table.getByText('94.2%', { exact: true })).toBeVisible();
    await expect(table.getByText('88.7%', { exact: true })).toBeVisible();
    await expect(table.getByText('1.9%', { exact: true })).toBeVisible();
    await expect(table.getByText('91.6%', { exact: true })).toBeVisible();
  });

  test('display mean and P95 latency values', async ({ page }) => {
    const table = page.getByRole('table');

    await expect(table.getByText('1.41s / 2.18s')).toBeVisible();
    await expect(table.getByText('1.54s / 2.41s')).toBeVisible();
    await expect(table.getByText('1.71s / 2.84s')).toBeVisible();
    await expect(table.getByText('1.92s / 3.15s')).toBeVisible();
  });

  test('run evaluation suite and add a new history entry', async ({ page }) => {
    await page.getByRole('button', { name: 'Run Evaluation Suite' }).click();

    await expect(
      page.getByText(/Evaluation Run #5 completed/)
    ).toBeVisible();

    const table = page.getByRole('table');

    await expect(table.getByText('#5')).toBeVisible();
    await expect(table.getByText('50', { exact: true }).first()).toBeVisible();
  });
});
