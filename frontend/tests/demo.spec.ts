import AxeBuilder from '@axe-core/playwright';
import { expect, test } from '@playwright/test';
import type { Page } from '@playwright/test';
import { readFile } from 'node:fs/promises';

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

test('guided demo changes the targeted link and preserves its audit on reset', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('button', { name: 'Guided Demo' }).click();
  const guide = page.getByRole('region', { name: 'Guided Demo' });
  await expect(guide.locator('[aria-current="step"]')).toContainText('Validate');
  const graph = page.getByRole('region', { name: 'Infrastructure topology' });
  await expect(graph.getByRole('button', { name: 'Pull authorization Unknown' })).toBeVisible();

  await page.getByRole('button', { name: 'Run readiness checks' }).click();
  await expect(graph.getByRole('button', { name: 'Pull authorization Failed' })).toHaveClass(/failed/);
  await expect(graph.getByRole('button', { name: 'Identity binding Passed' })).toBeVisible();
  await guide.getByRole('button', { name: 'Inspect failed connection' }).click();
  const inspector = graph.getByRole('region', { name: 'Pull authorization evidence' });
  await expect(inspector).toContainText('ACR-002');
  await expect(inspector).toContainText('id-policy-dev');
  await inspector.getByRole('button', { name: 'Review Bicep', exact: true }).click();
  const proposal = page.getByRole('dialog', { name: 'Registry pull remediation' });
  await expect(proposal).toContainText('AcrPull');
  await proposal.getByRole('button', { name: 'Apply simulated change' }).click();
  await expect(graph.getByRole('button', { name: 'Pull authorization Unknown' })).toBeVisible();
  await page.getByRole('button', { name: 'Run readiness checks' }).click();
  await expect(graph.getByRole('button', { name: 'Pull authorization Passed' })).toHaveClass(/passed/);

  await page.getByRole('button', { name: 'View deployment' }).click();
  await page.getByRole('button', { name: 'Simulate deployment' }).click();
  await guide.getByRole('button', { name: 'View demo audit history' }).click();
  await expect(page.getByRole('heading', { name: 'Guided demo audit history' })).toBeVisible();
  await expect(page.getByText('Simulated deployment completed', { exact: true })).toBeVisible();
  await expect(page.getByText('Simulated role assignment', { exact: true })).toBeVisible();
  await guide.getByRole('button', { name: 'Reset demo' }).click();
  await expect(graph.getByRole('button', { name: 'Pull authorization Unknown' })).toBeVisible();
  await page.getByRole('button', { name: 'Run readiness checks' }).click();
  await expect(graph.getByRole('button', { name: 'Pull authorization Failed' })).toBeVisible();
});

test('drift snapshot export and import update evidence and invalidate prior checks', async ({ page }) => {
  await page.goto('/');
  await scenario(page, 'Configuration drift');
  await page.getByRole('button', { name: 'Run readiness checks' }).click();
  await expect(page.getByRole('heading', { name: 'Deployment blocked' })).toBeVisible();
  await page.getByRole('link', { name: 'Infrastructure' }).click();
  const ownerRow = page.getByRole('row').filter({ has: page.getByRole('rowheader', { name: 'Owner tag' }) });
  await expect(ownerRow).toContainText('Missing');
  await expect(ownerRow).toContainText('Drift');
  const download = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Export snapshot' }).click();
  const exported = await download;
  expect(exported.suggestedFilename()).toBe('policy-assistant.snapshot.json');
  const snapshot = JSON.parse(await readFile((await exported.path())!, 'utf8'));
  expect(snapshot.evidence.target.region).toBe('centralus');
  const importInput = page.getByLabel('Synthetic snapshot JSON');
  await importInput.setInputFiles({ name: 'invalid.json', mimeType: 'application/json', buffer: Buffer.from('{') });
  await expect(page.getByRole('alert')).toContainText('valid JSON');
  snapshot.evidence.tags.owner = 'Clinical Platforms';
  snapshot.evidence.target.region = 'eastus2';
  snapshot.evidence.registry_diagnostics.data_dns_resolves = true;
  await importInput.setInputFiles({ name: 'fixed.json', mimeType: 'application/json', buffer: Buffer.from(JSON.stringify(snapshot)) });
  await expect(page.getByRole('status')).toContainText('Synthetic snapshot imported');
  await expect(ownerRow).toContainText('Matches');
  await page.getByRole('link', { name: 'Readiness Checks' }).click();
  await expect(page.getByRole('heading', { name: 'Ready to validate' })).toBeVisible();
  await page.getByRole('button', { name: 'Run readiness checks' }).click();
  await expect(page.getByRole('heading', { name: 'Configuration ready' })).toBeVisible();
});

test('mobile topology exposes the failed relationship without horizontal overflow', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/');
  await page.getByRole('button', { name: 'Guided Demo' }).click();
  await page.getByRole('button', { name: 'Run readiness checks' }).click();
  await page.getByRole('button', { name: 'Pull authorization Failed' }).click();
  await expect(page.getByRole('region', { name: 'Pull authorization evidence' })).toContainText('ACR-002');
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(390);
  const audit = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']).analyze();
  expect(audit.violations).toEqual([]);
});
