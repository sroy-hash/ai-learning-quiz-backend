
import { test, expect } from '@playwright/test';

test.describe('Learner Dashboard', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');
    await page.getByLabel('Work email').fill('asha@nisum.com');
    await page.locator('#login-password').fill('password123');
    await page.getByRole('button', { name: 'Log in' }).click();

    await expect(page).toHaveURL('/');
    await expect(page.getByText('Welcome back, Asha')).toBeVisible();
  });

  test('should display the learner welcome section', async ({ page }) => {
    await expect(page.getByText('Welcome back, Asha')).toBeVisible();
    await expect(page.getByText('Cohort 2026-Q4 · Applied AI')).toBeVisible();
  });

  test('should display the enrolled courses KPI', async ({ page }) => {
    const coursesCard = page
      .locator('a[href="/courses"]')
      .filter({ hasText: 'Enrolled Courses' });

    await expect(coursesCard).toBeVisible();
    await expect(coursesCard).toContainText('4');
  });

  test('should display the correct enrolled courses', async ({ page }) => {
    await expect(page.getByText('GenAI Engineering Foundations')).toBeVisible();
    await expect(page.getByText('Python Async Programming')).toBeVisible();
    await expect(page.getByText('RAG & Vector Retrieval Systems')).toBeVisible();
    await expect(page.getByText('Prompt Engineering')).toBeVisible();
  });

  test('should navigate to a course when its card is selected', async ({ page }) => {
    await page.locator('a[href="/courses/c1"]').first().click();
    await expect(page).toHaveURL('/courses/c1');
  });

  test('should display the published quizzes section', async ({ page }) => {
    await expect(page.getByText('Available Published Quizzes')).toBeVisible();

    await expect(
      page.getByText('Week 3 Quiz — AsyncIO & Concurrency')
    ).toBeVisible();

    await expect(
      page.getByText('Week 2 Quiz — Structured Outputs & Schemas')
    ).toBeVisible();

    await expect(
      page.getByText('Hybrid Retrieval & Chunking Check')
    ).toBeVisible();
  });

  test('should not display draft quizzes in the published quiz section', async ({ page }) => {
    const quizSection = page.locator('section').filter({
      hasText: 'Available Published Quizzes',
    });

    await expect(quizSection).toBeVisible();
    await expect(
      quizSection.getByText('Week 4 Tool Calling Check')
    ).toHaveCount(0);
  });

  test('should navigate to the next published quiz', async ({ page }) => {
    await page.locator('a[href="/quizzes/q-week3/take"]').first().click();
    await expect(page).toHaveURL('/quizzes/q-week3/take');
  });

  test('should display the quiz average KPI', async ({ page }) => {
    await expect(page.getByText('Quiz Average')).toBeVisible();
    await expect(page.getByText('90%')).toBeVisible();
  });

  test('should display the pending assignments KPI', async ({ page }) => {
    const assignmentsCard = page
      .locator('a[href="/courses/c1/assignments"]')
      .filter({ hasText: 'Pending Assignments' });

    await expect(assignmentsCard).toBeVisible();
    await expect(assignmentsCard).toContainText('1');
    await expect(assignmentsCard).toContainText('3 total open');
  });

  test('should display weak topics for revision', async ({ page }) => {
    await expect(page.getByText('Weak Topics Focus')).toBeVisible();

    await expect(page.getByText('Blocking I/O & Semaphores')).toBeVisible();
    await expect(page.getByText('Hybrid Retrieval & Reranking')).toBeVisible();
    await expect(page.getByText('TaskGroups & ExceptionGroup')).toBeVisible();
  });

  test('should navigate to the learner progress page', async ({ page }) => {
    await page.getByRole('link', { name: 'View All' }).click();
    await expect(page).toHaveURL('/progress');
  });

  test('should provide access to the AI Study Tutor', async ({ page }) => {
    await expect(page.getByText('AI Study Tutor')).toBeVisible();
    await expect(
      page.getByRole('link', { name: 'Open AI Tutor' })
    ).toBeVisible();
  });

  test('should navigate to the AI Tutor', async ({ page }) => {
    await page.getByRole('link', { name: 'Open AI Tutor' }).click();
    await expect(page).toHaveURL('/courses/c1/tutor');
  });

  test('should display the weekly learning goal', async ({ page }) => {
    await expect(page.getByText('Weekly Goal: 3 / 5 sessions')).toBeVisible();
    await expect(
      page.getByText('Complete 2 more sessions to hit your target!')
    ).toBeVisible();
  });

  test('should navigate to courses from the enrolled courses KPI', async ({ page }) => {
    const coursesCard = page
      .locator('a[href="/courses"]')
      .filter({ hasText: 'Enrolled Courses' });

    await coursesCard.click();
    await expect(page).toHaveURL('/courses');
  });

  test('should navigate to assignments from the pending assignments KPI', async ({ page }) => {
    const assignmentsCard = page
      .locator('a[href="/courses/c1/assignments"]')
      .filter({ hasText: 'Pending Assignments' });

    await assignmentsCard.click();
    await expect(page).toHaveURL('/courses/c1/assignments');
  });

  test('should navigate to quizzes from the quiz average KPI', async ({ page }) => {
    const quizCard = page
      .locator('a[href="/quizzes"]')
      .filter({ hasText: 'Quiz Average' });

    await quizCard.click();
    await expect(page).toHaveURL('/quizzes');
  });

  test('should navigate to progress from the weak topics KPI', async ({ page }) => {
    const weakTopicsCard = page
      .locator('a[href="/progress"]')
      .filter({ hasText: 'Weak Topics to Review' });

    await weakTopicsCard.click();
    await expect(page).toHaveURL('/progress');
  });

  test('should navigate to the AI Tutor from the top action button', async ({ page }) => {
    await page.getByRole('link', { name: 'Ask AI Tutor' }).click();
    await expect(page).toHaveURL('/courses/c1/tutor');
  });

  test('should navigate to the next quiz from the top action button', async ({ page }) => {
    await page.getByRole('link', { name: 'Take Next Quiz' }).click();
    await expect(page).toHaveURL('/quizzes/q-week3/take');
  });
});
