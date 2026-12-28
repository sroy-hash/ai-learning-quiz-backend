import { test, expect } from '@playwright/test';

test.describe('Trainer Material Upload', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');
    await page.getByLabel('Work email').fill('rohan@nisum.com');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/');
    await page.goto('/courses/c1/material');
  });

  test('display Upload Course Material section', async ({ page }) => {
    await expect(
      page.getByRole('heading', { name: 'Upload Course Material' })
    ).toBeVisible();

    await expect(
      page.getByText(/Simulate uploading PDF, DOCX, Markdown, or VTT transcripts/)
    ).toBeVisible();
  });

  test('display File name field and placeholder', async ({ page }) => {
    await expect(page.getByLabel('File name')).toBeVisible();
    await expect(page.getByLabel('File name')).toHaveAttribute(
      'placeholder',
      'e.g., Week_04_Agentic_Workflows.pdf'
    );
  });

  test('display all supported material formats', async ({ page }) => {
    const format = page.getByLabel('Format');

    await expect(format).toBeVisible();
    await expect(format.locator('option')).toHaveCount(5);

    await expect(format.locator('option')).toHaveText([
      'PDF',
      'MD',
      'DOCX',
      'VTT',
      'IPYNB',
    ]);
  });

  test('display Upload and Index button', async ({ page }) => {
    await expect(
      page.getByRole('button', { name: 'Upload & Index' })
    ).toBeVisible();
  });

  test('display Indexed Documents section with document count', async ({ page }) => {
    await expect(
      page.getByRole('heading', { name: 'Indexed Documents (4)' })
    ).toBeVisible();
  });

  test('display all required document table columns', async ({ page }) => {
    const table = page.locator('table');

    await expect(table.getByRole('columnheader', { name: 'Document' })).toBeVisible();
    await expect(table.getByRole('columnheader', { name: 'Type' })).toBeVisible();
    await expect(table.getByRole('columnheader', { name: 'Size' })).toBeVisible();
    await expect(table.getByRole('columnheader', { name: 'Chunks' })).toBeVisible();
    await expect(table.getByRole('columnheader', { name: 'Status' })).toBeVisible();
    await expect(table.getByRole('columnheader', { name: 'Actions' })).toBeVisible();
  });

  test('display existing course material names', async ({ page }) => {
    await expect(page.getByText('Week_03_AsyncIO_Concurrency.pdf')).toBeVisible();
    await expect(page.getByText('RAG_Evaluation_Playbook.pdf')).toBeVisible();
    await expect(page.getByText('pydantic_v2_recording.vtt')).toBeVisible();
    await expect(page.getByText('tool_calling_patterns.md')).toBeVisible();
  });

  test('display material file types and sizes', async ({ page }) => {
    const table = page.locator('table');

    await expect(table.getByRole('cell', { name: 'PDF', exact: true }).first()).toBeVisible();
    await expect(table.getByRole('cell', { name: 'VTT', exact: true })).toBeVisible();
    await expect(table.getByRole('cell', { name: 'MD', exact: true })).toBeVisible();
    await expect(table.getByText('4.2 MB')).toBeVisible();
    await expect(table.getByText('3.1 MB')).toBeVisible();
    await expect(table.getByText('620 KB')).toBeVisible();
  });

  test('display Ready, Failed and Processing material statuses', async ({ page }) => {
    await expect(page.getByText('Ready', { exact: true }).first()).toBeVisible();
    await expect(page.getByText('Failed', { exact: true })).toBeVisible();
    await expect(page.getByText('Processing', { exact: true })).toBeVisible();
  });

  test('display material upload information and chunk counts', async ({ page }) => {
    await expect(page.getByText('Uploaded by Rohan Mehta').first()).toBeVisible();
    await expect(page.getByText('Uploaded by Maya Lin')).toBeVisible();
    await expect(page.getByText('64', { exact: true })).toBeVisible();
    await expect(page.getByText('42', { exact: true })).toBeVisible();
  });

  test('display the error message for failed material', async ({ page }) => {
    await expect(
      page.getByText('Parsing timed out during transcript chunking. Click Retry to re-index.')
    ).toBeVisible();
  });

  test('allow Trainer to select a different material format', async ({ page }) => {
    const format = page.getByLabel('Format');

    await format.selectOption('DOCX');
    await expect(format).toHaveValue('DOCX');

    await format.selectOption('VTT');
    await expect(format).toHaveValue('VTT');
  });

  test('require a file name before uploading material', async ({ page }) => {
    await page.getByRole('button', { name: 'Upload & Index' }).click();

    await expect(page.getByLabel('File name')).toHaveAttribute('required', '');
    await expect(page.getByRole('heading', { name: 'Indexed Documents (4)' })).toBeVisible();
  });

  test('upload and index a new course material successfully', async ({ page }) => {
    await page.getByLabel('File name').fill('Week_04_Agentic_Workflows.pdf');

    await page.getByRole('button', { name: 'Upload & Index' }).click();

    await expect(
      page.getByText('Week_04_Agentic_Workflows.pdf', { exact: true })
    ).toBeVisible();

    await expect(
      page.getByRole('heading', { name: 'Indexed Documents (5)' })
    ).toBeVisible();

    await expect(page.getByText('Ready', { exact: true }).last()).toBeVisible();
    await expect(page.getByLabel('File name')).toHaveValue('');
  });

  test('allow Trainer to retry a failed material', async ({ page }) => {
    const failedRow = page.locator('tr').filter({
      hasText: 'pydantic_v2_recording.vtt',
    });

    await failedRow.getByRole('button', { name: 'Retry' }).click();

    await expect(failedRow.getByText('Ready', { exact: true })).toBeVisible();
    await expect(failedRow.getByRole('button', { name: 'Retry' })).toHaveCount(0);
  });

  test('allow Trainer to delete an existing material', async ({ page }) => {
    const materialRow = page.locator('tr').filter({
      hasText: 'RAG_Evaluation_Playbook.pdf',
    });

    await materialRow.getByRole('button', { name: 'Delete' }).click();

    await expect(
      page.getByText('RAG_Evaluation_Playbook.pdf')
    ).toHaveCount(0);

    await expect(
      page.getByRole('heading', { name: 'Indexed Documents (3)' })
    ).toBeVisible();
  });
});