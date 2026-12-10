// Tests de bout en bout du formulaire de devis (Playwright).
// Démarre un serveur SMTP de test + l'application sur une base SQLite jetable.
const path = require('path');
const { defineConfig, devices } = require('playwright/test');

const ROOT = path.resolve(__dirname, '..');
const PYTHON = process.env.PYTHON || 'python3';
const APP_PORT = Number(process.env.E2E_APP_PORT || 8010);
const SMTP_PORT = Number(process.env.E2E_SMTP_PORT || 2525);
const SINK_API_PORT = Number(process.env.E2E_SINK_API_PORT || 2526);

process.env.E2E_SINK_API = `http://127.0.0.1:${SINK_API_PORT}`;

module.exports = defineConfig({
  testDir: './tests',
  // Une seule boîte SMTP partagée : exécution séquentielle.
  fullyParallel: false,
  workers: 1,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  reporter: [['list'], ['html', { outputFolder: 'playwright-report', open: 'never' }]],
  outputDir: 'test-results',
  use: {
    baseURL: `http://127.0.0.1:${APP_PORT}`,
    trace: 'off',
    screenshot: 'only-on-failure',
    actionTimeout: 10000,
    navigationTimeout: 30000,
  },
  expect: { timeout: 10000 },
  projects: [
    // Les tests tagués @mobile ne concernent que l'affichage sur téléphone.
    { name: 'chromium', use: { ...devices['Desktop Chrome'] }, grepInvert: /@mobile/ },
    { name: 'mobile-chrome', use: { ...devices['Pixel 5'] } },
  ],
  webServer: [
    {
      command: `${PYTHON} e2e/smtp_sink.py --smtp-port ${SMTP_PORT} --api-port ${SINK_API_PORT}`,
      cwd: ROOT,
      url: `http://127.0.0.1:${SINK_API_PORT}/health`,
      reuseExistingServer: false,
      timeout: 30000,
    },
    {
      // Base jetable recréée à chaque lancement (jamais la base de développement).
      command: `rm -f e2e/.tmp/e2e.db e2e/.tmp/e2e.db-wal e2e/.tmp/e2e.db-shm && mkdir -p e2e/.tmp && ` +
               `${PYTHON} -m uvicorn backend.app.main:app --host 127.0.0.1 --port ${APP_PORT}`,
      cwd: ROOT,
      url: `http://127.0.0.1:${APP_PORT}/api/health`,
      reuseExistingServer: false,
      timeout: 120000,
      env: {
        ONEE_DB_FILE: path.join(__dirname, '.tmp', 'e2e.db'),
        SMTP_HOST: '127.0.0.1',
        SMTP_PORT: String(SMTP_PORT),
        SMTP_STARTTLS: 'false',
        SMTP_TIMEOUT_SECONDS: '5',
        DEVIS_FROM: 'devis-noreply@onee.local',
        DEVIS_TO: 'devis@onee.local',
        DEVIS_ACCUSE_RECEPTION: 'true',
        DEVIS_RATE_LIMIT: '1000',
      },
    },
  ],
});
