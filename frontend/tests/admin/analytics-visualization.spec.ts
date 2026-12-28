
import { test, expect } from '@playwright/test';

test.describe('Admin Analytics Visualization', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');
    await page.getByLabel('Work email').fill('sana@meridian.io');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/');
    await page.goto('/analytics');
  });

  test('should display score information for all six courses', async ({ page }) => {
    const expectedCourses = [
      { name: 'GenAI Engineering Foundations', score: '80%' },
      { name: 'Python Async Programming', score: '100%' },
      { name: 'RAG & Vector Retrieval Systems', score: '81%' },
      { name: 'Prompt Engineering', score: '88%' },
      { name: 'FastAPI Development', score: '83%' },
      { name: 'AI Evaluation & Testing', score: '90%' },
    ];

    for (const course of expectedCourses) {
      const courseRow = page
        .getByText(course.name, { exact: true })
        .locator('..');

      await expect(courseRow).toBeVisible();
      await expect(
        courseRow.getByText(course.score, { exact: true })
      ).toBeVisible();
    }
  });

  test('should display progress bars with the correct score widths', async ({ page }) => {
    const expectedCourses = [
      { name: 'GenAI Engineering Foundations', width: '80%' },
      { name: 'Python Async Programming', width: '100%' },
      { name: 'RAG & Vector Retrieval Systems', width: '81%' },
      { name: 'Prompt Engineering', width: '88%' },
      { name: 'FastAPI Development', width: '83%' },
      { name: 'AI Evaluation & Testing', width: '90%' },
    ];

    for (const course of expectedCourses) {
      const courseContainer = page
        .getByText(course.name, { exact: true })
        .locator('../..');

      const progressBar = courseContainer.locator('.ml-progress-fill');

      await expect(progressBar).toBeVisible();
      await expect(progressBar).toHaveAttribute(
        'style',
        `width: ${course.width};`
      );
    }
  });

  test('should display exactly six course score progress bars', async ({ page }) => {
    await expect(
      page.locator('.ml-progress-fill')
    ).toHaveCount(6);
  });
});
