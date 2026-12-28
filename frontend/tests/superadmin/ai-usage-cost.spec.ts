import { test, expect } from '@playwright/test';

test.describe('Super Admin - AI Usage & Cost', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');

    await page.getByLabel('Work email').fill('superadmin@meridian.io');
    await page.locator('#login-password').fill('password123');

    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/platform');

    await page.goto('/platform/usage');

    await expect(
      page.getByRole('heading', { name: 'AI Usage & Cost' })
    ).toBeVisible();
  });

  test('should display the AI Usage & Cost page heading and description', async ({
    page,
  }) => {
    await expect(
      page.getByRole('heading', { name: 'AI Usage & Cost' })
    ).toBeVisible();

    await expect(
      page.getByText(
        'Monitor AI consumption, token usage and estimated costs across all organisations.'
      )
    ).toBeVisible();
  });

  test('should display the simulated data notice', async ({ page }) => {
    await expect(
      page.getByText(
        'All AI usage and cost estimates are simulated for demonstration purposes.'
      )
    ).toBeVisible();
  });

  test('should display all four AI usage overview metrics', async ({
    page,
  }) => {
    const summary = page.getByRole('region', {
      name: 'AI usage summary metrics',
    });

    await expect(summary).toBeVisible();
    await expect(summary.getByText('Total AI Requests')).toBeVisible();
    await expect(summary.getByText('Total Input Tokens')).toBeVisible();
    await expect(summary.getByText('Total Output Tokens')).toBeVisible();
    await expect(summary.getByText('Estimated AI Cost')).toBeVisible();
  });

  test('should display the analytics filters with default selections', async ({
    page,
  }) => {
    const filters = page.getByRole('region', {
      name: 'Analytics filters',
    });

    await expect(filters).toBeVisible();

    await expect(page.locator('#usage-date-preset')).toHaveValue(
      'this_month'
    );

    await expect(page.locator('#usage-org-filter')).toHaveValue('all');
  });

  test('should allow changing the date preset to Today', async ({ page }) => {
    await page.locator('#usage-date-preset').selectOption('today');

    await expect(page.locator('#usage-date-preset')).toHaveValue('today');

    await expect(
      page.getByRole('button', { name: 'Clear Filters' })
    ).toBeVisible();
  });

  test('should allow changing the date preset to Last 7 Days', async ({
    page,
  }) => {
    await page.locator('#usage-date-preset').selectOption('7d');

    await expect(page.locator('#usage-date-preset')).toHaveValue('7d');
  });

  test('should allow changing the date preset to Last 30 Days', async ({
    page,
  }) => {
    await page.locator('#usage-date-preset').selectOption('30d');

    await expect(page.locator('#usage-date-preset')).toHaveValue('30d');
  });

  test('should display custom date inputs when Custom Date Range is selected', async ({
    page,
  }) => {
    await page.locator('#usage-date-preset').selectOption('custom');

    await expect(page.locator('#usage-custom-start')).toBeVisible();
    await expect(page.locator('#usage-custom-end')).toBeVisible();

    await expect(page.getByText('Start Date')).toBeVisible();
    await expect(page.getByText('End Date')).toBeVisible();
  });

  test('should allow filtering AI usage by organisation', async ({ page }) => {
    await page.locator('#usage-org-filter').selectOption('nisum');

    await expect(page.locator('#usage-org-filter')).toHaveValue('nisum');

    await expect(
      page.getByRole('button', { name: 'Clear Filters' })
    ).toBeVisible();
  });

  test('should reset date and organisation filters when Clear Filters is clicked', async ({
    page,
  }) => {
    await page.locator('#usage-date-preset').selectOption('7d');
    await page.locator('#usage-org-filter').selectOption('nisum');

    await page.getByRole('button', { name: 'Clear Filters' }).click();

    await expect(page.locator('#usage-date-preset')).toHaveValue(
      'this_month'
    );

    await expect(page.locator('#usage-org-filter')).toHaveValue('all');
  });

  test('should display the AI request and estimated cost trend charts', async ({
    page,
  }) => {
    await expect(
      page.getByRole('heading', { name: 'AI Request Trends' })
    ).toBeVisible();

    await expect(
      page.getByRole('heading', { name: 'Estimated AI Cost Trends' })
    ).toBeVisible();

    await expect(
      page.getByRole('img', {
        name: /AI Request Trends chart showing/,
      })
    ).toBeVisible();

    await expect(
      page.getByRole('img', {
        name: /Estimated AI Cost Trends chart showing/,
      })
    ).toBeVisible();
  });

  test('should display organisation, feature and model usage breakdowns', async ({
    page,
  }) => {
    await expect(
      page.getByRole('heading', { name: 'Organisation-wise AI Usage' })
    ).toBeVisible();

    await expect(
      page.getByRole('heading', { name: 'AI Usage by Feature' })
    ).toBeVisible();

    await expect(
      page.getByRole('heading', { name: 'AI Usage by Model' })
    ).toBeVisible();
  });

  test('should allow searching organisations in the usage table', async ({
    page,
  }) => {
    const search = page.locator('#org-usage-search');

    await expect(search).toBeVisible();

    await search.fill('Nisum');

    await expect(
      page.getByRole('cell', { name: 'Nisum' }).first()
    ).toBeVisible();

    await expect(
      page.getByRole('cell', { name: 'Meridian AI Academy' })
    ).toHaveCount(0);
  });

  test('should clear the organisation search', async ({ page }) => {
    const search = page.locator('#org-usage-search');

    await search.fill('Nisum');

    await page.getByRole('button', { name: 'Clear search' }).click();

    await expect(search).toHaveValue('');

    await expect(
      page.getByRole('cell', { name: 'Meridian AI Academy' })
    ).toBeVisible();
  });
});

test.describe('AI Usage & Cost access control', () => {
  test('should prevent learners from accessing the platform usage page', async ({
    page,
  }) => {
    await page.goto('/login');

    await page.getByLabel('Work email').fill('asha@nisum.com');
    await page.locator('#login-password').fill('password123');

    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/');

    await page.goto('/platform/usage');

    await expect(page).toHaveURL('/unauthorized');
  });
});