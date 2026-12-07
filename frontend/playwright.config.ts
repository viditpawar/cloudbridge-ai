import { defineConfig } from '@playwright/test';

const port = Number(process.env.CLOUDBRIDGE_TEST_PORT || 8010);
const url = 'http://127.0.0.1:' + port;

export default defineConfig({
  testDir: './tests',
  globalSetup: './tests/start-server.ts',
  timeout: 30_000,
  workers: 1,
  use: {
    baseURL: url,
    channel: process.env.PLAYWRIGHT_CHANNEL || undefined,
    viewport: { width: 1440, height: 980 },
  },
});
