
import { test, expect } from '@playwright/test';

test.describe('Super Admin Platform Console', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');

    await page.getByLabel('Work email').fill('superadmin@meridian.io');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/platform');
    await expect(
      page.getByRole('heading', { name: 'Platform Overview' })
    ).toBeVisible();
  });

  test('should display the platform overview', async ({ page }) => {
    await expect(
      page.getByText(
        'Manage organisations, accounts and learning activity across the entire platform.'
      )
    ).toBeVisible();

    await expect(page.getByText('Total Organisations')).toBeVisible();
    await expect(page.getByText('Total Accounts')).toBeVisible();
    await expect(page.getByText('Total Courses')).toBeVisible();
    await expect(page.getByText('Total Quizzes')).toBeVisible();
  });

  test('should display the organisations table', async ({ page }) => {
    const section = page.locator('#organizations');

    await expect(
      section.getByRole('heading', { name: 'Organisations' })
    ).toBeVisible();

    await expect(
      section.getByRole('columnheader', { name: 'Organisation Name' })
    ).toBeVisible();

    await expect(
      section.getByRole('columnheader', { name: 'Members Count' })
    ).toBeVisible();

    await expect(
      section.getByRole('columnheader', { name: 'Courses Count' })
    ).toBeVisible();

    await expect(
      section.getByRole('columnheader', { name: 'Actions' })
    ).toBeVisible();
  });

  test('should display the platform accounts table', async ({ page }) => {
    const section = page.locator('#accounts');

    await expect(
      section.getByRole('heading', { name: 'Platform Accounts' })
    ).toBeVisible();

    await expect(
      section.getByRole('columnheader', { name: 'User Name' })
    ).toBeVisible();

    await expect(
      section.getByRole('columnheader', { name: 'Email Address' })
    ).toBeVisible();

    await expect(
      section.getByRole('columnheader', {
        name: 'Organisation Memberships',
      })
    ).toBeVisible();

    await expect(
      section.getByRole('columnheader', { name: 'Account Status' })
    ).toBeVisible();

    await expect(
      section.getByRole('columnheader', { name: 'Actions' })
    ).toBeVisible();
  });

  test('should filter organisations using the search field', async ({
    page,
  }) => {
    const section = page.locator('#organizations');
    const search = page.locator('#platform-org-search');

    await search.fill('Nisum');

    await expect(section.locator('tbody tr').first()).toBeVisible();
    await expect(search).toHaveValue('Nisum');
  });

  test('should display an empty state for an unmatched organisation search', async ({
    page,
  }) => {
    await page
      .locator('#platform-org-search')
      .fill('NoSuchOrganisation12345');

    await expect(
      page.getByText(/No organisations match/)
    ).toBeVisible();
  });

  test('should clear the organisation search', async ({ page }) => {
    const section = page.locator('#organizations');
    const search = page.locator('#platform-org-search');

    await search.fill('Nisum');

    await section.getByRole('button', { name: 'Clear search' }).click();

    await expect(search).toHaveValue('');
    await expect(
      section.getByRole('button', { name: 'New Organisation' })
    ).toBeVisible();
  });

  test('should filter platform accounts by name or email', async ({
    page,
  }) => {
    const section = page.locator('#accounts');
    const search = page.locator('#platform-account-search');

    await search.fill('asha@nisum.com');

    await expect(
      section.getByText('asha@nisum.com', { exact: true })
    ).toBeVisible();
  });

  test('should display an empty state for an unmatched account search', async ({
    page,
  }) => {
    await page
      .locator('#platform-account-search')
      .fill('nobody12345@example.com');

    await expect(
      page.getByText(/No accounts match/)
    ).toBeVisible();
  });

  test('should clear the platform account search', async ({ page }) => {
    const section = page.locator('#accounts');
    const search = page.locator('#platform-account-search');

    await search.fill('asha@nisum.com');

    await section
      .getByRole('button', { name: 'Clear account search' })
      .click();

    await expect(search).toHaveValue('');
  });

  test('should open and close the create organisation modal', async ({
    page,
  }) => {
    await page
      .locator('#organizations')
      .getByRole('button', { name: 'New Organisation' })
      .click();

    const dialog = page.getByRole('dialog');

    await expect(dialog).toBeVisible();

    await expect(
      dialog.getByRole('heading', { name: 'Create Organisation' })
    ).toBeVisible();

    await expect(
      dialog.getByLabel('Organisation Name')
    ).toBeVisible();

    await dialog.getByRole('button', { name: 'Cancel' }).click();

    await expect(dialog).toBeHidden({ timeout: 10000 });
  });

  test('should validate an empty organisation name', async ({ page }) => {
    await page
      .locator('#organizations')
      .getByRole('button', { name: 'New Organisation' })
      .click();

    const dialog = page.getByRole('dialog');

    await dialog
      .getByRole('button', { name: 'Create Organisation' })
      .click();

    await expect(dialog.getByRole('alert')).toHaveText(
      'Organisation name is required.'
    );
  });

  test('should create and persist a new organisation', async ({ page }) => {
    const organisationName = 'Playwright Test Organisation';
    const section = page.locator('#organizations');

    await section
      .getByRole('button', { name: 'New Organisation' })
      .click();

    const dialog = page.getByRole('dialog');

    await dialog
      .getByLabel('Organisation Name')
      .fill(organisationName);

    await dialog
      .getByRole('button', { name: 'Create Organisation' })
      .click();

    await expect(dialog).not.toBeVisible();

    await expect(
      page.getByText(`Organisation "${organisationName}" created.`)
    ).toBeVisible();

    await expect
      .poll(
        () =>
          page.evaluate((name) => {
            const raw = localStorage.getItem('meridian_app_data_v1');

            if (!raw) return false;

            const savedData = JSON.parse(raw);

            return (
              savedData.organisations?.some(
                (org: { name: string }) => org.name === name
              ) ?? false
            );
          }, organisationName),
        { timeout: 10000 }
      )
      .toBe(true);

    await page.reload();

    await expect(page).toHaveURL('/platform');

    await expect(
      page.getByRole('heading', { name: 'Platform Overview' })
    ).toBeVisible();

    const search = page.locator('#platform-org-search');

    await search.fill(organisationName);

    await expect(
      page.locator('#organizations').getByText(organisationName, {
        exact: true,
      })
    ).toBeVisible();
  });

  test('should navigate through organisation pagination when available', async ({
    page,
  }) => {
    const section = page.locator('#organizations');
    const nextButton = section.getByRole('button', { name: 'Next' });

    if (await nextButton.count()) {
      await expect(nextButton).toBeEnabled();
      await nextButton.click();

      await expect(section.getByText(/Page 2 of/)).toBeVisible();
    } else {
      await expect(nextButton).toHaveCount(0);
    }
  });

  test('should navigate through account pagination when available', async ({
    page,
  }) => {
    const section = page.locator('#accounts');
    const nextButton = section.getByRole('button', { name: 'Next' });

    if (await nextButton.count()) {
      await expect(nextButton).toBeEnabled();
      await nextButton.click();

      await expect(section.getByText(/Page 2 of/)).toBeVisible();
    } else {
      await expect(nextButton).toHaveCount(0);
    }
  });
});
