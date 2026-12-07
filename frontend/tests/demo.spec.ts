import AxeBuilder from '@axe-core/playwright';
import { expect, test } from '@playwright/test';
import type { Page } from '@playwright/test';

async function scenario(page: Page, name: string) {
  await page.getByRole('button', { name: 'Demo scenarios', exact: true }).last().click();
  const dialog = page.getByRole('dialog', { name: 'Demo scenarios' });
  await expect(dialog).toBeVisible();
  await dialog.getByRole('button', { name: new RegExp(name) }).click();
  await expect(dialog).toBeHidden();
}

test('dashboard, private image failure, Bicep proposal, and successful revalidation', async ({ page }) => {
  const errors: string[] = [];
  page.on('pageerror', reason => errors.push(reason.message));
  page.on('response', response => { if (response.status() >= 400) errors.push(response.url()); });
  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'Deployment overview' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Recent deployment requests' })).toBeVisible();
  await scenario(page, 'Missing ACR pull authorization');
  await page.getByRole('button', { name: 'Run readiness checks' }).click();
  await expect(page.getByRole('heading', { name: 'Deployment blocked' })).toBeVisible();
  const failing = page.locator('details').filter({ has: page.getByText('ACR-002', { exact: true }) });
  await expect(failing.getByText('Failed', { exact: true })).toBeVisible();
  await expect(failing.getByText('id-policy-dev', { exact: true })).toBeVisible();
  await failing.getByRole('button', { name: 'Review proposed Bicep change' }).click();
  const remediation = page.getByRole('dialog', { name: 'Registry pull remediation' });
  await expect(remediation).toContainText('AcrPull');
  await expect(remediation).toContainText('Central Cloud Engineering');
  await expect(remediation).toContainText('./modules/registry-pull.bicep');
  await remediation.getByRole('button', { name: 'Apply simulated change' }).click();
  await expect(page.getByRole('heading', { name: 'Simulated change applied' })).toBeVisible();
  await page.getByRole('button', { name: 'Run readiness checks' }).click();
  await expect(page.getByRole('heading', { name: 'Configuration ready' })).toBeVisible();
  await expect(failing.getByText('Passed', { exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'View deployment' }).click();
  await page.getByRole('button', { name: 'Simulate deployment' }).click();
  await expect(page.getByText('Deployment completed', { exact: true })).toBeVisible();
  expect(errors).toEqual([]);
});

test('save and inspect a deployment request then export infrastructure parameters', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('button', { name: 'New request' }).click();
  await page.getByLabel('Display name').fill('Local Request Smoke Test');
  await page.getByLabel('Azure application name').fill('local-smoke');
  await page.getByRole('button', { name: 'Save request' }).click();
  await expect(page.getByRole('heading', { name: 'Local Request Smoke Test' })).toBeVisible();
  await page.getByRole('button', { name: 'Edit request' }).click();
  await page.getByLabel('Business owner').fill('Local Engineering');
  await page.getByRole('button', { name: 'Save request' }).click();
  await expect(page.getByText('Local Engineering', { exact: true })).toBeVisible();
  await page.getByRole('link', { name: 'Infrastructure' }).click();
  await page.getByRole('button', { name: 'Generate parameters' }).click();
  await expect(page.locator('pre')).toContainText('local-smoke');
  const event = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Download JSON' }).click();
  expect((await event).suggestedFilename()).toBe('local-smoke.parameters.json');
});

test('ABAC selects a repository-scoped reader', async ({ page }) => {
  await page.goto('/');
  await scenario(page, 'ABAC repository authorization');
  await page.getByRole('button', { name: 'Run readiness checks' }).click();
  await page.getByRole('button', { name: 'Review proposed Bicep change' }).click();
  await expect(page.getByRole('dialog')).toContainText('Container Registry Repository Reader · healthcare/policy-assistant');
  await page.keyboard.press('Escape');
  await expect(page.getByRole('dialog')).toBeHidden();
});

test('production review and failed revision rollback are audited', async ({ page }) => {
  await page.goto('/');
  await scenario(page, 'Production approval pending');
  await page.getByRole('button', { name: 'Run readiness checks' }).click();
  await expect(page.getByRole('heading', { name: 'Cloud Engineering review required' })).toBeVisible();
  await page.getByRole('button', { name: 'View deployment' }).click();
  await page.getByRole('button', { name: 'Record demo approval' }).click();
  await expect(page.getByText('Simulated Cloud Engineering approval', { exact: true })).toBeVisible();
  await scenario(page, 'Failed application revision');
  await page.getByRole('button', { name: 'Simulate rollback' }).click();
  await expect(page.getByText('Rolled back', { exact: true })).toBeVisible();
  await expect(page.getByText('100%', { exact: true })).toBeVisible();
  await page.getByRole('link', { name: 'Activity' }).click();
  await expect(page.getByText('Simulated rollback completed', { exact: true })).toBeVisible();
});

test('mobile navigation and scenario dialog fit the viewport', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/');
  await page.getByRole('button', { name: 'Open navigation' }).click();
  await page.getByRole('link', { name: 'Governance' }).click();
  await expect(page.getByRole('heading', { name: 'Governance' })).toBeVisible();
  await page.getByRole('button', { name: 'Open navigation' }).click();
  await page.getByRole('link', { name: 'Overview' }).click();
  await page.getByRole('button', { name: 'Explore scenarios' }).click();
  await expect(page.getByRole('dialog')).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(390);
});

test('overview and scenario dialog meet automated accessibility checks', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'Deployment overview' })).toBeVisible();
  const audit = () => new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']).analyze();
  expect((await audit()).violations).toEqual([]);
  await page.getByRole('button', { name: 'Explore scenarios' }).click();
  await expect(page.getByRole('dialog')).toBeVisible();
  expect((await audit()).violations).toEqual([]);
});
