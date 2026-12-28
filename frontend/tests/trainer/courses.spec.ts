
import { test, expect } from '@playwright/test';

test.describe('Trainer Courses', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');
    await page.getByLabel('Work email').fill('rohan@nisum.com');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/');
    await page.goto('/courses');
    await expect(page.getByRole('heading', { name: 'Courses', level: 1 })).toBeVisible();
  });

  test('display Courses page heading and description', async ({ page }) => {
    await expect(page.getByRole('heading', { name: 'Courses', level: 1 })).toBeVisible();
    await expect(
      page.getByText('Browse, create, and manage AI-enabled courses across your workspace.')
    ).toBeVisible();
  });

  test('display New Course button', async ({ page }) => {
    await expect(page.getByRole('button', { name: 'New Course' })).toBeVisible();
  });

  test('display course search field', async ({ page }) => {
    await expect(page.getByRole('searchbox', { name: 'Search courses' })).toBeVisible();
  });

  test('display available course cards', async ({ page }) => {
    const courseCards = page.locator('a[href^="/courses/"]').filter({
      has: page.locator('h2'),
    });

    await expect(courseCards.first()).toBeVisible();
    expect(await courseCards.count()).toBeGreaterThan(0);
  });

  test('display course titles and descriptions', async ({ page }) => {
    const courseCards = page.locator('a[href^="/courses/"]').filter({
      has: page.locator('h2'),
    });

    const firstCourse = courseCards.first();

    await expect(firstCourse.locator('h2')).toBeVisible();
    await expect(firstCourse.locator('p').first()).toBeVisible();
  });

  test('display course codes', async ({ page }) => {
    const courseCards = page.locator('a[href^="/courses/"]').filter({
      has: page.locator('h2'),
    });

    await expect(courseCards.first()).toBeVisible();
    await expect(courseCards.first().locator('span').nth(1)).toBeVisible();
  });

  test('display course creator and learner information', async ({ page }) => {
    const courseCards = page.locator('a[href^="/courses/"]').filter({
      has: page.locator('h2'),
    });

    const firstCourse = courseCards.first();

    await expect(firstCourse).toContainText('learners');
    await expect(firstCourse).toContainText('avg');
  });

  test('search courses by course title', async ({ page }) => {
    const courseCards = page.locator('a[href^="/courses/"]').filter({
      has: page.locator('h2'),
    });

    const firstTitle = await courseCards.first().locator('h2').innerText();

    await page.getByRole('searchbox', { name: 'Search courses' }).fill(firstTitle);

    await expect(courseCards.first()).toContainText(firstTitle);
    expect(await courseCards.count()).toBeGreaterThan(0);
  });

  test('filter courses when no matching search result exists', async ({ page }) => {
    const courseCards = page.locator('a[href^="/courses/"]').filter({
      has: page.locator('h2'),
    });

    await page.getByRole('searchbox', { name: 'Search courses' }).fill('NoMatchingCourse12345');

    await expect(courseCards).toHaveCount(0);
  });

  test('open the New Course form', async ({ page }) => {
    await page.getByRole('button', { name: 'New Course' }).click();

    await expect(page.getByLabel('Course title')).toBeVisible();
    await expect(page.getByLabel('Description')).toBeVisible();
    await expect(page.getByRole('button', { name: 'Create' })).toBeVisible();
  });

  test('require a course title before creation', async ({ page }) => {
    await page.getByRole('button', { name: 'New Course' }).click();

    await expect(page.getByLabel('Course title')).toHaveAttribute('required', '');
    await expect(page.getByRole('button', { name: 'Create' })).toBeVisible();
  });

  test('create a new course successfully', async ({ page }) => {
    await page.getByRole('button', { name: 'New Course' }).click();

    await page.getByLabel('Course title').fill('Trainer Testing Course');
    await page.getByLabel('Description').fill('Course created during Trainer dashboard testing');

    await page.getByRole('button', { name: 'Create' }).click();

    await expect(page.getByRole('heading', { name: 'Trainer Testing Course' })).toBeVisible();
    await expect(page.getByLabel('Course title')).not.toBeVisible();
  });
});
