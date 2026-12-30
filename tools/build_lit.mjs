// A tela em Lit dos três apps em Node, com o esbuild: node tools/build_lit.mjs <app>   (o tools/build.py chama sozinho, depois de pôr as cópias no lugar)
// Sai rootfs/app/www/<app>.js, com as letras em www/fonts/, e preview/<app>-preview.html, a prévia num arquivo só, com dados de mentira.
import { build } from "esbuild";
import { copyFileSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

// version: o nome da versão na tela; built: o que a tela do app já leva escrito (a prévia leva os dois; no app, o resto vem do servidor); server: o build também escreve a
// versão no rootfs/app/helpers/version.js; report: a página do relatório leva as caixas de escolha e o tema
const APPS = {
  resolvia: { name: "ResolvIA", fonts: "Barlow & Barlow Condensed", entry: "app-main.js", version: "__APP_VERSION__", built: ["__APP_VERSION__"], server: true, report: true },
  cronologia: { name: "CronologIA", fonts: "Barlow & Barlow Condensed", entry: "main.js", version: "__APP_VERSION__", built: [] },
  memoria: { name: "MemorIA", fonts: "Barlow, Barlow Condensed & Caveat", entry: "main.js", version: "__MEMORIA_VERSION__", built: ["__MEMORIA_VERSION__", "__NOVIDADES__"], server: true, report: true },
};
const id = process.argv[2], app = APPS[id];
if (!app) throw new Error(`tools/build_lit.mjs: não conheço ${id}. Os apps: ${Object.keys(APPS).join(", ")}.`);

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..", "apps", id);
const at = (...parts) => resolve(root, ...parts);
const www = "rootfs/app/www";
// a versão é escrita num lugar só, o config.yaml
const VERSION = /^version:\s*"([^"]+)"/m.exec(readFileSync(at("config.yaml"), "utf8"))[1];
if (app.server) {
  mkdirSync(at("rootfs/app/helpers"), { recursive: true });
  writeFileSync(at("rootfs/app/helpers/version.js"), `// Gerado por tools/build_lit.mjs a partir do config.yaml (version:). Não edite: suba a versão lá.\nexport const VERSION = ${JSON.stringify(VERSION)};\n`);
}
const { read } = await import(pathToFileURL(at("rootfs/app/shared/release-notes.js")));
const written = { [app.version]: JSON.stringify(VERSION), __NOVIDADES__: JSON.stringify(read()) };
const common = {
  bundle: true,
  minify: true,
  legalComments: "none",
  loader: { ".woff2": "dataurl" },
  target: ["chrome100", "safari15", "firefox100"],
  logLevel: "warning",
  format: "iife",
  // sem isto antes, o Lit avisa no console que veio num arquivo só
  banner: { js: `/* ${app.name} · Lit (BSD-3), Lucide icons (ISC), ${app.fonts} (OFL) */\nwindow.litDisableBundleWarning=true;` },
};

// o app serve as letras num arquivo cada uma: ficam guardadas e funcionam sem internet
rmSync(at(www, "fonts"), { recursive: true, force: true });
await build({
  ...common,
  define: Object.fromEntries(app.built.map((n) => [n, written[n]])),
  entryPoints: [at("frontend/src", app.entry)],
  outfile: at(www, `${id}.js`),
  loader: { ".woff2": "file" },
  assetNames: "fonts/[name]",
  publicPath: "./",
});
if (app.report) for (const file of ["select-sheet.js", "ha-theme.js"]) copyFileSync(at("frontend/src/shared", file), at(www, file));

const out = await build({ ...common, define: written, entryPoints: [at("frontend/preview/preview.js")], write: false });
const js = out.outputFiles[0].text.replace(/<\/script/gi, "<\\/script");
// a logo da abertura, como na página do app (tools/join_web.py)
const logo = /<style data-opening>[\s\S]*?<\/div>/.exec(readFileSync(at(www, "index.html"), "utf8"))[0];
mkdirSync(at("preview"), { recursive: true });
writeFileSync(at(`preview/${id}-preview.html`), readFileSync(at("frontend/preview/preview.template.html"), "utf8").replace("<!--OPENING-->", () => logo).replace("/*BUNDLE*/", () => js));
console.log(`${id} montado: ${VERSION}`);
