// O NVDA de verdade, num Windows do GitHub, nas prévias dos módulos: o título da tela, a janela do Adicionar e o primeiro campo dela. O que ele falou
// fica em spoken/<módulo>.json, para ler com calma. As regras (nome, papel, estado, foco) quem confere em todas as telas é o screen_reader.py.
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { nvdaTest as test } from "@guidepup/playwright";
import { expect } from "@playwright/test";

const HERE = dirname(fileURLToPath(import.meta.url));
const PREVIEWS = {
  resolvia: "apps/resolvia/preview/resolvia-preview.html",
  cronologia: "apps/cronologia/preview/cronologia-preview.html",
  memoria: "apps/memoria/preview/memoria-preview.html",
  gerencia: "apps/gerencia/preview/gerencia-previa.html",
};

for (const [name, file] of Object.entries(PREVIEWS)) {
  test(`${name}: o título, a janela e o campo`, async ({ page, nvda }) => {
    await page.goto(pathToFileURL(resolve(HERE, "../..", file)).href);
    await page.getByRole("heading", { level: 1 }).first().waitFor();
    await nvda.navigateToWebContent();
    for (let i = 0; i < 15 && !/level 1/i.test(await nvda.lastSpokenPhrase()); i++) await nvda.nextHeading();
    const title = await nvda.lastSpokenPhrase();
    await nvda.press("F2"); // o Adicionar
    await page.getByRole("dialog").first().waitFor();
    await page.waitForTimeout(1500); // a fala da janela
    await nvda.press("Tab");
    const spoken = await nvda.spokenPhraseLog();
    mkdirSync(resolve(HERE, "spoken"), { recursive: true });
    writeFileSync(resolve(HERE, "spoken", `${name}.json`), JSON.stringify(spoken, null, 1));
    expect(title).toMatch(/Agora/);
    expect(spoken.join("\n")).toMatch(/dialog/i);
  });
}
