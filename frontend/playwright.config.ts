import { defineConfig } from '@playwright/test';
import { resolve } from 'node:path';

const port = 4173;
const root = resolve(import.meta.dirname, '..');
const materialsDir = resolve(import.meta.dirname, 'e2e/fixtures/materials');

export default defineConfig({
  testDir: './e2e',
  fullyParallel: false,
  workers: 1,
  retries: 0,
  timeout: 90_000,
  expect: { timeout: 7_000 },
  reporter: [['list']],
  use: {
    baseURL: `http://127.0.0.1:${port}`,
    locale: 'ru-RU',
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  webServer: {
    command: `uv run --project backend --frozen backend --host 127.0.0.1 --port ${port}`,
    url: `http://127.0.0.1:${port}/api/health`,
    cwd: root,
    env: { MATERIALS_DIR: materialsDir },
    reuseExistingServer: false,
    timeout: 30_000,
  },
});
