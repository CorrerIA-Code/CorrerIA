// O JavaScript dos 8 apps (tools/check.py). As telas dos cinco apps em JavaScript puro são muitos arquivos que o tools/join_web.py junta num só:
// cada um sozinho não sabe o que os outros têm, então os nomes se conferem no arquivo junto (app/www/app.js).
import globals from "globals";

const armadilhas = {
  "no-dupe-keys": 2, "no-dupe-else-if": 2, "no-duplicate-case": 2, "no-dupe-class-members": 2, "no-unreachable": 2, "no-self-assign": 2, "no-self-compare": 2,
  "no-constant-binary-expression": 2, "no-cond-assign": [2, "except-parens"], "no-unsafe-finally": 2, "no-useless-catch": 2, "no-loss-of-precision": 2,
  "no-func-assign": 2, "no-const-assign": 2, "no-class-assign": 2, "no-import-assign": 2, "no-obj-calls": 2, "no-setter-return": 2, "no-unsafe-negation": 2,
  "no-unsafe-optional-chaining": 2, "no-async-promise-executor": 2, "no-useless-escape": 2, "no-debugger": 2, "use-isnan": 2, "valid-typeof": 2, "getter-return": 2,
};
const nomes = {
  "no-undef": 2,
  "no-unused-vars": [2, { args: "none", caughtErrors: "all", ignoreRestSiblings: true, varsIgnorePattern: "^_", destructuredArrayIgnorePattern: "^_" }],
};
const tudo = { ...globals.browser, ...globals.node, __VERSAO__: "readonly", __NOVIDADES__: "readonly" };

export default [
  { ignores: ["**/node_modules/**", "**/vendor/**", "**/*.min.js", "apps/*/web/shared/**", "apps/*/preview/**", "apps/*/frontend/dist/**", "apps/*/rootfs/app/www/**", "apps/economia/app/www/**"] },
  { files: ["**/*.js", "**/*.mjs"], languageOptions: { ecmaVersion: "latest", sourceType: "module", globals: tudo }, linterOptions: { reportUnusedDisableDirectives: "off" }, rules: { ...armadilhas, ...nomes } },
  // os pedaços das telas, antes de juntar
  { files: ["apps/{correria,gerencia,inventario,economia,odisseia}/web/**/*.js", "shared/web/**/*.js", "apps/economia/page/**/*.js"], languageOptions: { sourceType: "script", parserOptions: { ecmaFeatures: { globalReturn: true } } }, rules: { "no-undef": 0, "no-unused-vars": 0 } },
  // e as telas juntas (os nomes de fora: de um pedaço de shared/web que nem todo app usa inteiro, ou lidos só pelos testes)
  { files: ["apps/{correria,gerencia,odisseia}/app/www/app.js", "apps/inventario/app/web/app.js"], languageOptions: { sourceType: "script" }, rules: { "no-undef": 0, "no-unused-vars": [2, { args: "none", caughtErrors: "all", ignoreRestSiblings: true, varsIgnorePattern: "^(moverEm|usdPedido|vestirLado|corpoUso|enT|enPedido)$" }] } },
];
