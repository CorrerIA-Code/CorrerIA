// A tela em Lit dos apps em Python: junta apps/<app>/web/main.js, com o Lit, no arquivo que o app serve (o esbuild).
//   node tools/build_web.mjs <app> <saída>      o tools/build.py chama sozinho
//
// As partes comuns (shared/web/parts) dizem no «global» do alto o que esperam de cada app: aqui cada nome vira um import do arquivo da web/ que o
// oferece. Se o app precisa entregar outra coisa a elas, o core/for-shared.js dele vale antes.
import { parse } from "acorn";
import { build } from "esbuild";
import { existsSync, readFileSync, readdirSync } from "node:fs";
import { dirname, join, relative, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const [app, out] = process.argv.slice(2);
const web = join(root, "apps", app, "web"), needs = join(web, "core", "for-shared.js");

// o nome → o arquivo da web/ que o oferece
const owners = new Map();
const files = (d) => readdirSync(d, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? (e.name === "vendor" ? [] : files(join(d, e.name))) : e.name.endsWith(".js") ? [join(d, e.name)] : []));
const bound = (p) => (p.type === "Identifier" ? [p.name] : p.type === "ObjectPattern" ? p.properties.flatMap((q) => bound(q.value || q.argument)) : p.type === "ArrayPattern" ? p.elements.filter(Boolean).flatMap(bound) : bound(p.left || p.argument));
const names = (text) => parse(text, { ecmaVersion: "latest", sourceType: "module" }).body.filter((x) => x.type === "ExportNamedDeclaration")
  .flatMap((x) => (x.declaration ? (x.declaration.declarations ? x.declaration.declarations.flatMap((d) => bound(d.id)) : [x.declaration.id.name]) : x.specifiers.map((q) => q.exported.name)));
for (const f of files(web)) for (const n of names(readFileSync(f, "utf8"))) if (!owners.has(n)) owners.set(n, f);
if (existsSync(needs)) for (const n of names(readFileSync(needs, "utf8"))) owners.set(n, needs);

/* O main.js que traz todas as partes (web/, menos a vendor) manda na ordem em que elas rodam, mesmo com umas importando as outras em círculo: cada uma
   ganha, antes dos import dela, o da que vem antes na lista. O esbuild chega primeiro ao fim dessa corrente, e a primeira da lista é a primeira a rodar. */
const main = join(web, "main.js"), listed = parse(readFileSync(main, "utf8"), { ecmaVersion: "latest", sourceType: "module" }).body.filter((x) => x.type === "ImportDeclaration").map((x) => join(web, x.source.value));
const missing = files(web).filter((f) => f !== main && !listed.includes(f)), exact = !missing.length;
if (!exact && listed.length > missing.length) throw new Error(`apps/${app}/web/main.js traz as partes na ordem em que rodam, e falta: ${missing.map((f) => relative(web, f).replaceAll("\\", "/")).join(", ")}`);
const before = new Map(exact ? [...listed, main].map((f, i, l) => [f, l[i - 1]]) : []);
const chained = (path, text) => (before.get(path) ? `import ${JSON.stringify(before.get(path))}; ${text}` : text);  // na mesma linha: as linhas ficam as do arquivo

const shared = {
  name: "shared-parts",
  setup(b) {
    if (exact) b.onLoad({ filter: /[\\/]web[\\/](main\.js$|(api|components|core|helpers|screens)[\\/])/ }, ({ path }) => ({ contents: chained(path, readFileSync(path, "utf8")), loader: "js" }));
    b.onLoad({ filter: /[\\/]web[\\/]shared[\\/][^\\/]+\.js$/ }, ({ path }) => {
      const text = readFileSync(path, "utf8"), asked = /^\/\* global ([^*]*?) --/m.exec(text)?.[1].split(",").map((n) => n.trim()) || [];
      const lines = asked.map((n) => {
        if (!owners.has(n)) throw new Error(`${relative(root, path)} pede ${n}, e nada em apps/${app}/web oferece (ponha no core/for-shared.js)`);
        const from = relative(dirname(path), owners.get(n)).replaceAll("\\", "/");
        return `import { ${n} } from "${from.startsWith(".") ? from : `./${from}`}";`;
      });
      return { contents: chained(path, `${text}\n${lines.join("\n")}\n`), loader: "js" };  // no fim, para as linhas ficarem as do arquivo
    });
    // O Lit vem reduzido, com nomes de uma letra: numa função só dele, o S e o D do app continuam S e D (os testes os pedem pelo nome). O render do Lit
    // vira lit_render, para o do app continuar render; os outros ficam (os testes do InventarIA pedem o html).
    b.onLoad({ filter: /[\\/]web[\\/]vendor[\\/]lit-all\.min\.js$/ }, ({ path }) => {
      const text = readFileSync(path, "utf8"), end = /export\{([^}]*)\};/.exec(text), inside = new Map(end[1].split(",").map((x) => x.split(" as ").reverse()));
      const used = /import \{([^}]*)\} from "\.\.\/vendor\/lit-all\.min\.js"/.exec(readFileSync(join(web, "shared", "lit.js"), "utf8"))[1].split(",").map((x) => x.trim());
      const own = (n) => (n === "render" ? "lit_render" : n);
      return { contents: `const lit = (() => {\n${text.slice(0, end.index)}\nreturn { ${used.map((n) => `${n}: ${inside.get(n)}`).join(", ")} };\n})();\n${used.map((n) => `const ${own(n)} = lit.${n};`).join("\n")}\nexport { ${used.map((n) => `${own(n)} as ${n}`).join(", ")} };\n`, loader: "js" };
    });
  },
};

await build({
  entryPoints: [join(web, "main.js")],
  outfile: join(root, "apps", app, out),
  bundle: true,
  format: "iife",
  charset: "utf8",
  target: ["chrome100", "safari15", "firefox100"],
  legalComments: "none",
  logLevel: "warning",
  logOverride: { "direct-eval": "silent" },  // o do GerencIA, só nos testes: pede uma função da tela pelo nome
  plugins: [shared],
  // O Lit avisa no console que veio num arquivo só, a não ser que isto venha antes.
  banner: { js: `/* Feito por tools/build_web.mjs com apps/${app}/web (a entrada é o main.js), mais o Lit (BSD-3). Não edite aqui. */\n"use strict";\nwindow.litDisableBundleWarning = true;` },
});
