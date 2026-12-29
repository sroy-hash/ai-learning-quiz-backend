import { expect, test, type Browser, type Locator, type Page } from '@playwright/test';

/**
 * The whole story on the real website, API, worker and database. Start it with scripts/run_journey.sh.
 * Only accounts from scripts/demo_data.py are used. Every step makes its own data, so it can run again.
 */
const PASSWORD = 'Demo-Password-1';
const NEW_PASSWORD = 'Journey-Password-1';
const AI_WAIT = Number(process.env.AI_WAIT_MS ?? 60_000);
const run = process.env.JOURNEY_RUN ?? ''; // set in playwright.live.config.ts
const newcomer = { email: `journey-${run}@example.com`, name: `Journey Learner ${run}` };
const course = `Journey ${run}`;
const NOTES = `# Watering plants

Most house plants need water when the top layer of the soil feels dry to the finger.
Roots that stand in water for several days begin to rot because they receive no oxygen.
Plants near a sunny window lose moisture faster than plants in a shaded corner.
A pot with a drainage hole lets surplus water escape into the saucer below.
During winter most plants grow slowly and therefore need noticeably less water.
`;

async function signIn(browser: Browser, email: string, password = PASSWORD): Promise<Page> {
  const page = await (await browser.newContext()).newPage();
  await page.goto('/login');
  await page.getByLabel('Work email').fill(email);
  await page.locator('#login-password').fill(password);
  await page.getByRole('button', { name: 'Log in' }).click();
  await expect(page).toHaveURL(/\/$/);
  return page;
}

async function openCourse(page: Page, title: string, tab?: string) {
  await page.goto('/courses');
  await page.getByRole('link', { name: title }).first().click();
  await expect(page).toHaveURL(/\/courses\/[0-9a-f-]{36}$/);
  if (tab) {
    const base = page.url();
    await page.goto(`${base}/${tab}`);
  }
}

/** Pictures of the main screens, only when JOURNEY_SHOTS names a folder. */
async function shot(page: Page, name: string) {
  const folder = process.env.JOURNEY_SHOTS;
  if (folder) await page.screenshot({ path: `${folder}/${name}.png`, fullPage: true });
}

/** Wait for the AI, but stop at once when the page says that it failed. */
async function aiDone(page: Page, done: Locator) {
  const failed = page.getByText('The AI could not finish this');
  await expect(done.or(failed).first()).toBeVisible({ timeout: 3 * AI_WAIT });
  await expect(failed, 'the AI job failed, see worker.log').toHaveCount(0);
}

test.setTimeout(4 * AI_WAIT);

test('an admin invites a learner, who sets a password and gets in', async ({ browser }) => {
  const admin = await signIn(browser, 'admin@example.com');
  await admin.goto('/settings/team?tab=invitations');
  await admin.getByLabel('Work email').fill(newcomer.email);
  await admin.getByRole('button', { name: 'Send Invite' }).click();
  const link = await admin.getByLabel('Link').inputValue();

  const page = await (await browser.newContext()).newPage();
  await page.goto(new URL(link).pathname);
  await page.getByLabel('Full name').fill(newcomer.name);
  await page.getByLabel(/Create password/).fill(NEW_PASSWORD);
  await shot(page, '01-invitation');
  await page.getByRole('button', { name: /Accept invitation/ }).click();
  await expect(page.getByRole('heading', { name: /Welcome back/ })).toBeVisible();
});

test('a trainer builds a course, and the AI reads the material', async ({ browser }) => {
  const page = await signIn(browser, 'trainer@example.com');
  await page.goto('/courses');
  await page.getByRole('button', { name: 'New Course' }).click();
  await page.getByLabel('Course title').fill(course);
  await page.getByRole('button', { name: 'Create', exact: true }).click();
  await openCourse(page, course, 'topics');
  await page.locator('#topic-title').fill('Watering');
  await page.getByRole('button', { name: 'Add topic' }).click();
  await expect(page.getByRole('list', { name: 'Topics in order' })).toContainText('Watering');

  await openCourse(page, course, 'learners');
  const row = page.getByText(newcomer.name).locator('xpath=ancestor::*[.//button][1]');
  await row.getByRole('button', { name: 'Enroll' }).click();
  await expect(page.getByRole('table')).toContainText(newcomer.name);

  await openCourse(page, course, 'material');
  await page.getByLabel('Files').setInputFiles({ name: 'plants.md', mimeType: 'text/markdown', buffer: Buffer.from(NOTES) });
  await page.getByLabel(/^Topic/).selectOption({ label: 'Watering' });
  await page.getByRole('button', { name: 'Upload', exact: true }).click();
  await expect(page.getByRole('row', { name: /plants\.md/ })).toContainText('Ready', { timeout: AI_WAIT });
  await shot(page, '02-material-ready');
});

test('the AI drafts a quiz; the trainer publishes it; the learner takes it once', async ({ browser }) => {
  const trainer = await signIn(browser, 'trainer@example.com');
  await openCourse(trainer, course, 'quizzes/new');
  await trainer.getByLabel('Watering').check();
  await trainer.getByLabel('Multiple-choice questions').fill('2');
  await trainer.getByLabel('Fill-in-the-blank questions').fill('1');
  await trainer.getByRole('button', { name: 'Generate Quiz Draft' }).click();
  await aiDone(trainer, trainer.getByRole('button', { name: /Publish to Learn/ }));
  await expect(trainer.getByRole('article')).toHaveCount(3);
  await shot(trainer, '03-ai-quiz-draft');
  await trainer.getByRole('button', { name: /Publish to Learn/ }).click();
  await expect(trainer.getByText('Published').first()).toBeVisible();

  const learner = await signIn(browser, newcomer.email, NEW_PASSWORD);
  await learner.goto('/quizzes');
  await learner.getByRole('link', { name: /Take Quiz/ }).click();
  learner.on('dialog', (d) => d.accept());
  await learner.getByRole('button', { name: /Start/ }).click();
  for (let i = 1; i <= 3; i += 1) {
    await learner.getByRole('button', { name: new RegExp(`^Question ${i}`) }).click();
    const choices = learner.getByRole('radio');
    if (await choices.count()) await choices.first().click();
    else await learner.getByRole('textbox').fill('water');
    await expect(learner.getByRole('button', { name: `Question ${i}, answered` })).toBeVisible();
    if (i === 2) {
      await expect(learner.getByText('Saved', { exact: true })).toBeVisible();
      // The answers are on the server, so closing the page loses nothing.
      await learner.reload();
      await expect(learner.getByRole('button', { name: 'Question 1, answered' })).toBeVisible();
      await expect(learner.getByRole('button', { name: 'Question 2, answered' })).toBeVisible();
    }
  }
  await learner.getByRole('button', { name: /Submit/ }).click();
  await expect(learner).toHaveURL(/\/attempts\//);
  await expect(learner.getByRole('heading', { name: 'Question-by-Question Review' })).toBeVisible();
  await shot(learner, '04-quiz-result');
  await learner.goto('/quizzes');
  await expect(learner.getByRole('link', { name: /Last Score/ })).toBeVisible();
  await expect(learner.getByRole('link', { name: /Take Quiz|Retake/ })).toHaveCount(0);

  await trainer.getByRole('link', { name: 'Results' }).click();
  // The page was open before the learner finished, and brings itself up to date.
  await expect(trainer.getByRole('table')).toContainText(newcomer.name, { timeout: 40_000 });

  await openCourse(trainer, course, 'learners');
  await trainer.getByRole('button', { name: 'Progress' }).click();
  await expect(trainer.getByRole('region', { name: `Progress of ${newcomer.name}` })).toContainText('Watering');
});

test('the learner asks the tutor and opens the source', async ({ browser }) => {
  const page = await signIn(browser, newcomer.email, NEW_PASSWORD);
  await openCourse(page, course, 'tutor');
  await page.getByLabel('Ask AI Tutor a question').fill('Why do roots that stand in water rot?');
  await page.getByRole('button', { name: 'Send' }).click();
  await page.getByRole('button', { name: /plants\.md/ }).click({ timeout: 3 * AI_WAIT });
  await expect(page.getByRole('region', { name: 'Source passage' })).toContainText(/oxygen/);
  await shot(page, '05-tutor-with-source');
});

test('an assignment goes from AI draft to a published grade', async ({ browser }) => {
  const trainer = await signIn(browser, 'trainer@example.com');
  await openCourse(trainer, course, 'assignments');
  await trainer.getByRole('button', { name: 'New Assignment' }).click();
  await trainer.getByLabel('Watering').check();
  await trainer.getByLabel(/What should learners show/).fill('Explain Python decorators and closures');
  await trainer.getByRole('button', { name: 'Draft with AI' }).click();
  await expect(trainer.getByText(/material of the chosen topics does not cover/)).toBeVisible({ timeout: AI_WAIT });
  await trainer.getByLabel(/What should learners show/).fill('Explain why roots rot in standing water');
  await trainer.getByRole('button', { name: 'Draft with AI' }).click();
  await aiDone(trainer, trainer.getByRole('button', { name: 'Publish' }));
  await trainer.getByRole('button', { name: 'Publish' }).click();
  await expect(trainer.getByRole('link', { name: 'Grade' })).toBeVisible();

  const learner = await signIn(browser, newcomer.email, NEW_PASSWORD);
  learner.on('dialog', (d) => d.accept());
  await openCourse(learner, course, 'assignments');
  await learner.getByRole('button', { name: 'Open', exact: true }).click();
  await learner.getByLabel(/Your answer/).fill('Roots need oxygen.\nStanding water keeps the oxygen away, so they rot.');
  await expect(learner.getByText('Model answer')).toHaveCount(0); // the assignment is on the screen by now
  await learner.getByRole('button', { name: 'Hand in' }).click();
  await expect(learner.getByText('Submitted, waiting for the grade')).toBeVisible();

  await trainer.getByRole('link', { name: 'Grade' }).click();
  await expect(trainer.getByText(/AI suggestion/)).toBeVisible({ timeout: 3 * AI_WAIT });
  await shot(trainer, '06-ai-grading-suggestion');
  await learner.reload();
  await expect(learner.getByText('Submitted, waiting for the grade')).toBeVisible(); // no AI marks for learners

  for (const box of await trainer.getByLabel(/^Marks for/).all()) await box.fill('1'); // the AI decides how many marks each criterion has
  await trainer.getByLabel(/^Feedback/).fill('Correct and short.');
  await trainer.getByRole('button', { name: 'Publish Grade' }).click();
  await expect(trainer.getByRole('button', { name: 'Update Published Grade' })).toBeVisible();

  await learner.reload();
  await expect(learner.getByText(/Graded: \d+\/\d+/)).toBeVisible();
  await learner.getByRole('button', { name: 'View' }).click();
  await expect(learner.getByText('Correct and short.')).toBeVisible();
  await shot(learner, '07-learner-grade');
});

test('each role sees only its own pages, and a reload keeps the session', async ({ browser }) => {
  const learner = await signIn(browser, newcomer.email, NEW_PASSWORD);
  // The old website trusted these browser values. They must have no effect now.
  await learner.evaluate(() => {
    localStorage.setItem('meridian_app_data_v1', JSON.stringify({ role: 'superadmin' }));
    sessionStorage.setItem('meridian_role', 'superadmin');
  });
  for (const path of ['/settings/team', '/usage', '/platform', '/analytics']) {
    await learner.goto(path);
    await expect(learner).toHaveURL('/unauthorized');
  }

  // A super admin uses the admin pages, but must not be labelled as an admin.
  for (const [email, label] of [['superadmin@example.com', 'Super Admin'], ['admin@example.com', 'Admin']]) {
    const page = await signIn(browser, email);
    await expect(page.getByText(`${label} Workspace`, { exact: true }).first()).toBeVisible();
    const menu = page.getByRole('button', { name: 'Open profile menu' });
    await expect(menu.getByText(label, { exact: true })).toBeVisible();
    await menu.click();
    await expect(page.getByText(`${label} Account`, { exact: true })).toBeVisible();
    if (label === 'Super Admin') await shot(page, '11-super-admin');
    await page.context().close();
  }

  const admin = await signIn(browser, 'admin@example.com');
  await admin.goto('/usage');
  await expect(admin.getByRole('heading', { name: 'AI Usage & Cost' })).toBeVisible();
  await expect(admin.getByText('AI requests')).toBeVisible();
  await shot(admin, '08-usage');
  await openCourse(admin, course, 'material');
  await expect(admin.getByRole('row', { name: /plants\.md/ })).toBeVisible();
});

test('an admin runs the AI quality check', async ({ browser }) => {
  const page = await signIn(browser, 'admin@example.com');
  await openCourse(page, course, 'evaluation');
  await page.getByLabel('Question', { exact: true }).fill('Why do roots that stand in water rot?');
  await page.getByLabel('Correct answer').fill('They receive no oxygen.');
  await page.getByRole('button', { name: 'Add', exact: true }).click();
  await expect(page.getByText('Test questions (1)')).toBeVisible();
  await page.getByRole('button', { name: 'Run Evaluation' }).click();
  await aiDone(page, page.getByText(/1 questions · grounded/));
  await expect(page.getByText('Faithfulness', { exact: true })).toBeVisible();
  await shot(page, '09-ai-quality');
});

test('a failing API shows an error with a way to try again, never sample data', async ({ browser }) => {
  const page = await signIn(browser, 'trainer@example.com');
  await page.route('**/api/v1/workspace', (route) => route.abort());
  await page.reload();
  await expect(page.getByRole('button', { name: /Try again/i })).toBeVisible();
  await shot(page, '10-api-down');
  await page.unroute('**/api/v1/workspace');
  await page.getByRole('button', { name: /Try again/i }).click();
  await expect(page.getByRole('heading', { name: /Welcome back/ })).toBeVisible();
});
