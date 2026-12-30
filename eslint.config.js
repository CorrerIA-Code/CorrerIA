// O JavaScript do CorrerIA (tools/check.py). As telas dos cinco apps em Python são módulos, que o tools/build.py junta num arquivo só.
import globals from "globals";

const traps = {
  "no-dupe-keys": 2, "no-dupe-else-if": 2, "no-duplicate-case": 2, "no-dupe-class-members": 2, "no-unreachable": 2, "no-self-assign": 2, "no-self-compare": 2,
  "no-constant-binary-expression": 2, "no-cond-assign": [2, "except-parens"], "no-unsafe-finally": 2, "no-useless-catch": 2, "no-loss-of-precision": 2,
  "no-func-assign": 2, "no-const-assign": 2, "no-class-assign": 2, "no-import-assign": 2, "no-obj-calls": 2, "no-setter-return": 2, "no-unsafe-negation": 2,
  "no-unsafe-optional-chaining": 2, "no-async-promise-executor": 2, "no-useless-escape": 2, "no-debugger": 2, "use-isnan": 2, "valid-typeof": 2, "getter-return": 2,
};
const names = {
  "no-undef": 2,
  "no-unused-vars": [2, { args: "none", caughtErrors: "all", ignoreRestSiblings: true, varsIgnorePattern: "^_", destructuredArrayIgnorePattern: "^_" }],
};
const everything = { ...globals.browser, ...globals.node, __VERSAO__: "readonly", __NOVIDADES__: "readonly", __APP_VERSION__: "readonly", __MEMORIA_VERSION__: "readonly" };

export default [
  { ignores: ["**/node_modules/**", "**/vendor/**", "**/*.min.js", "apps/*/web/shared/**", "apps/*/preview/**", "apps/*/frontend/dist/**", "apps/*/rootfs/app/www/**", "apps/economia/app/www/**"] },
  { files: ["**/*.js", "**/*.mjs"], languageOptions: { ecmaVersion: "latest", sourceType: "module", globals: everything }, linterOptions: { reportUnusedDisableDirectives: "off" }, rules: { ...traps, ...names } },
  // as partes comuns das telas: o que vem de cada app está no /* global */ do alto
  { files: ["shared/web/parts/**/*.js"], rules: { "no-unused-vars": [2, { args: "none", caughtErrors: "all", ignoreRestSiblings: true }] } },
  // as telas montadas
  { ignores: ["apps/{correria,gerencia,odisseia}/app/www/app.js", "apps/inventaria/app/web/app.js", "apps/economia/page/app.js"] },
];
