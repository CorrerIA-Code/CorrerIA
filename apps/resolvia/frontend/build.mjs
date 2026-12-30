// Build: python3 tools/build.py resolvia (na raiz, onde está o esbuild)
// Outputs:
//   rootfs/app/www/resolvia.js   UI served by the app
//   preview/resolvia-preview.html         self-contained preview with fake data
import { build } from "esbuild";
import { readFileSync, writeFileSync, mkdirSync, rmSync, copyFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { read } from "../rootfs/app/shared/release-notes.js";

const here = dirname(fileURLToPath(import.meta.url));
const root = resolve(here, "..");
// The version is written in one place only, config.yaml (version:): the build takes it to the server
// (rootfs/app/helpers/version.js) and to the screen (__APP_VERSION__). tests/version.test.mjs checks them.
const VERSION = /^version:\s*"([^"]+)"/m.exec(readFileSync(resolve(root, "config.yaml"), "utf8"))[1];
mkdirSync(resolve(root, "rootfs/app/helpers"), { recursive: true });
writeFileSync(
  resolve(root, "rootfs/app/helpers/version.js"),
  `// Gerado por frontend/build.mjs a partir de config.yaml (version:). Não edite: suba a versão lá e rode o build.\nexport const VERSION = ${JSON.stringify(VERSION)};\n`,
);
const common = {
  bundle: true,
  minify: true,
  legalComments: "none",
  loader: { ".woff2": "dataurl" },
  target: ["chrome100", "safari15", "firefox100"],
  logLevel: "warning",
  format: "iife",
  define: { __APP_VERSION__: JSON.stringify(VERSION) },
  // Lit prints a "loaded from a bundle" notice unless this is set first.
  banner: {
    js: "/* ResolvIA · Lit (BSD-3), Lucide icons (ISC), Barlow & Barlow Condensed (OFL) */\nwindow.litDisableBundleWarning=true;",
  },
};

// The app serves the font files itself (www/fonts/), so they are cached and
// work offline.
rmSync(resolve(root, "rootfs/app/www/fonts"), { recursive: true, force: true });
await build({
  ...common,
  entryPoints: [resolve(here, "src/app-main.js")],
  outfile: resolve(root, "rootfs/app/www/resolvia.js"),
  loader: { ".woff2": "file" },
  assetNames: "fonts/[name]",
  publicPath: "./",
});

// The boxes of the pages made by the server (the Relatório).
copyFileSync(resolve(here, "src/shared/select-sheet.js"), resolve(root, "rootfs/app/www/select-sheet.js"));
// the background and the cards of the Home Assistant theme, for the report page too
copyFileSync(resolve(here, "src/shared/ha-theme.js"), resolve(root, "rootfs/app/www/ha-theme.js"));

// The preview is a single file, so fonts are inlined there (and what is new in the version, that the server reads).
const out = await build({ ...common, define: { ...common.define, __NOVIDADES__: JSON.stringify(read()) }, entryPoints: [resolve(here, "preview/preview.js")], write: false });
const js = out.outputFiles[0].text.replace(/<\/script/gi, "<\\/script");
const shell = readFileSync(resolve(here, "preview/preview.template.html"), "utf8");
// the logo of the opening, as in the page of the app (tools/join_web.py)
const logo = /<style data-opening>[\s\S]*?<\/div>/.exec(readFileSync(resolve(root, "rootfs/app/www/index.html"), "utf8"))[0];
mkdirSync(resolve(root, "preview"), { recursive: true });
writeFileSync(resolve(root, "preview/resolvia-preview.html"), shell.replace("<!--OPENING-->", () => logo).replace("/*BUNDLE*/", () => js));
console.log(`built ${VERSION}`);
