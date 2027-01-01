/* A página de verdade (o page/app.js montado) rodando no Node, sem navegador: o que está dentro dela, pelo nome, para um teste chamar. A tela em si é de
   mentira: o que só desenha não faz nada. */
import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";

const PAGE = path.join(import.meta.dirname, "..", "page");
const START = "(() => {\n";

// Responde a tudo com outro igual: serve para o document, as classes do navegador e o que a página pede a eles
const anything = () => new Proxy(function () {}, {
  get: (_, k) => (k === Symbol.toPrimitive ? () => "" : k === Symbol.iterator ? function* () {} : k === "length" ? 0 : k === "then" ? undefined : anything()),
  set: () => true, has: () => true, apply: () => anything(), construct: () => anything(),
});

/** Devolve inside(expression), que lê ou roda qualquer coisa de dentro da página. `needs`: os nomes que precisam estar prontos. */
export function openPage(needs) {
  const code = fs.readFileSync(path.join(PAGE, "app.js"), "utf8"), at = code.indexOf(START);
  const example = /<script[^>]*id="dados"[^>]*>([\s\S]*?)<\/script>/.exec(fs.readFileSync(path.join(PAGE, "painel.html"), "utf8"))[1];
  const empty = { getItem: () => null, setItem() {}, removeItem() {} }, never = () => 0;
  const document = new Proxy({}, { get: (_, k) => (k === "getElementById" ? (id) => (id === "dados" ? { textContent: example } : anything()) : anything()), set: () => true });
  const scope = { console, structuredClone, Intl, URL, URLSearchParams, Blob, TextEncoder, TextDecoder, crypto, document, localStorage: empty, sessionStorage: empty, navigator: anything(),
    location: { hash: "", href: "http://economia.local/", pathname: "/", search: "", protocol: "http:" }, HTMLElement: class {}, fetch: () => new Promise(() => {}), addEventListener: never,
    setTimeout: never, setInterval: never, clearTimeout: never, clearInterval: never, requestAnimationFrame: never, matchMedia: () => anything() };
  for (const k of ["customElements", "MutationObserver", "ResizeObserver", "IntersectionObserver", "CSSStyleSheet", "Event", "CustomEvent", "AbortController", "history", "getComputedStyle"]) scope[k] = anything();
  scope.self = scope.window = new Proxy(scope, { get: (at, k) => (k in at ? at[k] : anything()) });  // o que os outros programas da página penduram na janela
  vm.createContext(scope);
  let stopped = null;
  try {
    vm.runInContext(code.slice(0, at + START.length) + "window.inside = (x) => eval(x);\n" + code.slice(at + START.length), scope, { timeout: 20000 });
  } catch (e) { stopped = e; }  // o começo da tela pode parar no que só o navegador tem: o que o teste usa já está pronto, e é conferido aqui
  for (const name of needs) if (scope.inside(name) === undefined) throw new Error(`a página parou antes de «${name}»`, { cause: stopped });
  return scope.inside;
}
