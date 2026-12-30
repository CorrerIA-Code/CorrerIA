// Build: python3 tools/build.py memoria (na raiz, onde está o esbuild)
// Outputs:
//   rootfs/app/www/memoria.js   UI served by the app (+ www/fonts/, www/select-sheet.js for the report)
//   preview/memoria-preview.html        self-contained preview with sample notebooks
import { build } from "esbuild";
import { readFileSync, writeFileSync, mkdirSync, rmSync, copyFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { read } from "../rootfs/app/shared/release-notes.js";

const here = dirname(fileURLToPath(import.meta.url));
const root = resolve(here, "..");

// The version lives in one place, config.yaml: the build writes it for the server (helpers/version.js) and the preview.
const VERSION = /^version:\s*"?([\d.]+)"?/m.exec(readFileSync(resolve(root, "config.yaml"), "utf8"))[1];
writeFileSync(
  resolve(root, "rootfs/app/helpers/version.js"),
  `// Written by frontend/build.mjs from config.yaml (the only place to change the version).\nexport const VERSION = "${VERSION}";\n`,
);
const common = {
  bundle: true,
  minify: true,
  legalComments: "none",
  loader: { ".woff2": "dataurl" },
  target: ["chrome100", "safari15", "firefox100"],
  logLevel: "warning",
  format: "iife",
  define: { __MEMORIA_VERSION__: JSON.stringify(VERSION), __NOVIDADES__: JSON.stringify(read()) },
  // Lit prints a "loaded from a bundle" notice unless this is set first.
  banner: {
    js: "/* MemorIA · Lit (BSD-3), Lucide icons (ISC), Barlow, Barlow Condensed & Caveat (OFL) */\nwindow.litDisableBundleWarning=true;",
  },
};

// The app serves the font files itself (www/fonts/), so they are cached and
// work offline.
rmSync(resolve(root, "rootfs/app/www/fonts"), { recursive: true, force: true });
await build({
  ...common,
  entryPoints: [resolve(here, "src/main.js")],
  outfile: resolve(root, "rootfs/app/www/memoria.js"),
  loader: { ".woff2": "file" },
  assetNames: "fonts/[name]",
  publicPath: "./",
});

// The report page (Mais › Relatório, made by the server) has the boxes of choice in the look of the app too.
copyFileSync(resolve(here, "src/shared/select-sheet.js"), resolve(root, "rootfs/app/www/select-sheet.js"));
// the background and the cards of the Home Assistant theme, for the report page too
copyFileSync(resolve(here, "src/shared/ha-theme.js"), resolve(root, "rootfs/app/www/ha-theme.js"));

// The preview is a single file, so fonts are inlined there.
const out = await build({ ...common, entryPoints: [resolve(here, "preview/preview.js")], write: false });
const js = out.outputFiles[0].text.replace(/<\/script/gi, "<\\/script");
const shell = readFileSync(resolve(here, "preview/preview.template.html"), "utf8");
// the logo of the opening, as in the page of the app (tools/join_web.py)
const logo = /<style data-opening>[\s\S]*?<\/div>/.exec(readFileSync(resolve(root, "rootfs/app/www/index.html"), "utf8"))[0];
mkdirSync(resolve(root, "preview"), { recursive: true });
writeFileSync(resolve(root, "preview/memoria-preview.html"), shell.replace("<!--OPENING-->", () => logo).replace("/*BUNDLE*/", () => js));
console.log("built");
