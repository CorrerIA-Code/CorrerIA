// Um teste por vez, com o navegador à vista: o NVDA lê a janela que está na frente.
import { devices } from "@playwright/test";
import { withGuidepup } from "@guidepup/playwright";

export default withGuidepup({
  testDir: ".",
  reportSlowTests: null,
  timeout: 5 * 60 * 1000,
  retries: 1,
  reporter: "list",
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
});
