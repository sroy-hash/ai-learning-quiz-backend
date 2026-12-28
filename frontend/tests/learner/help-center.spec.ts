import { test, expect } from '@playwright/test';

test.describe('Learner Help Center', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');
    await page.getByLabel('Work email').fill('asha@nisum.com');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();
    await expect(page).toHaveURL('/');

    await page.goto('/help');
  });

  test('should display the Help Center page', async ({ page }) => {
    await expect(
      page.getByRole('heading', { name: 'Help Center' })
    ).toBeVisible();

    await expect(
      page.getByText('Quick answers for navigating Meridian Learn.')
    ).toBeVisible();
  });

  test('should display all three FAQ questions', async ({ page }) => {
    await expect(
      page.getByRole('heading', {
        name: 'How do quiz attempts and trainer results stay in sync?',
      })
    ).toBeVisible();

    await expect(
      page.getByRole('heading', {
        name: 'Do I need a Gemini API key to use the AI Tutor or Quiz Studio?',
      })
    ).toBeVisible();

    await expect(
      page.getByRole('heading', {
        name: 'How do I test all four access experiences?',
      })
    ).toBeVisible();
  });

  test('should display the quiz and trainer synchronization answer', async ({ page }) => {
    await expect(
      page.getByText(/All demo data is stored locally in your browser/)
    ).toBeVisible();

    await expect(
      page.getByText(/switching from Trainer to Learner/)
    ).toBeVisible();
  });

  test('should explain that an API key is not required', async ({ page }) => {
    await expect(
      page.getByText(/No\. This unified frontend runs completely offline/)
    ).toBeVisible();

    await expect(
      page.getByText(/deterministic mock AI services/)
    ).toBeVisible();
  });

  test('should explain how to test all four access experiences', async ({ page }) => {
    await expect(
      page.getByText(/Log out from the profile menu/)
    ).toBeVisible();

    await expect(
      page.getByText(/Admin \(Sana Tiwari\), Trainer \(Rohan Mehta\)/)
    ).toBeVisible();

    await expect(
      page.getByText(/Learner \(Asha Kulkarni\), or Super Admin/)
    ).toBeVisible();
  });

  test('should display the AI Tutor help section', async ({ page }) => {
    await expect(
      page.getByText('Need help with course content? Ask your AI Tutor directly.')
    ).toBeVisible();
  });

  test('should display the Open AI Tutor link', async ({ page }) => {
    const tutorLink = page.getByRole('link', {
      name: 'Open AI Tutor',
    });

    await expect(tutorLink).toBeVisible();
    await expect(tutorLink).toHaveAttribute(
      'href',
      /^\/courses\/.+\/tutor$/
    );
  });

  test('should navigate to the AI Tutor when the link is clicked', async ({ page }) => {
    await page.getByRole('link', {
      name: 'Open AI Tutor',
    }).click();

    await expect(page).toHaveURL(/\/courses\/.+\/tutor$/);

    await expect(
      page.getByRole('link', {
        name: 'AI Tutor',
        exact: true,
      })
    ).toBeVisible();
  });

  test('should display all FAQ sections on mobile', async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });

    await expect(
      page.getByRole('heading', { name: 'Help Center' })
    ).toBeVisible();

    await expect(
      page.getByRole('heading', {
        name: 'How do quiz attempts and trainer results stay in sync?',
      })
    ).toBeVisible();

    await expect(
      page.getByRole('heading', {
        name: 'Do I need a Gemini API key to use the AI Tutor or Quiz Studio?',
      })
    ).toBeVisible();

    await expect(
      page.getByRole('heading', {
        name: 'How do I test all four access experiences?',
      })
    ).toBeVisible();

    await expect(
      page.getByRole('link', { name: 'Open AI Tutor' })
    ).toBeVisible();
  });
});
