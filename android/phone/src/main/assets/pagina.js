/* Entra em cada página do site dentro do aplicativo, e só nas do endereço que a pessoa escreveu (Principal.kt). O correriaCanal leva o pedido. */
(() => {
  const canal = window.correriaCanal;
  if (!canal || window.correriaPagina) return;
  Object.defineProperty(window, "correriaPagina", { value: true });
  const pedir = (d) => canal.postMessage(JSON.stringify(d));

  // o WebView de fábrica, antes de se atualizar pela loja, não tem o que os apps usam desde 2023
  const lista = (nome, value) => nome in Array.prototype || Object.defineProperty(Array.prototype, nome, { value, writable: true, configurable: true });
  lista("toSorted", function (f) { return [...this].sort(f); });
  lista("toReversed", function () { return [...this].reverse(); });

  // a voz do celular, para a Conversa: o WebView do Android não tem speechSynthesis
  let vez = 0, falando = 0;
  canal.addEventListener("message", (e) => {
    const d = JSON.parse(e.data);
    if (d.avisa === "calou" && d.vez === falando) falando = 0;
  });
  if (window.origin !== "https://appassets.androidplatform.net") window.CorreriaApp = Object.freeze({ // a demonstração tem a fala dela
    falar(texto) {
      falando = ++vez;
      pedir({ fazer: "falar", texto: String(texto), vez });
    },
    calar() {
      falando = 0;
      pedir({ fazer: "calar" });
    },
    falando: () => falando !== 0,
  });
  addEventListener("pagehide", () => falando && window.CorreriaApp.calar());

  // a etiqueta de encostar (NFC): quem lê e grava é o celular, e a tela diz os passos (shared/web/tag-reader.js)
  const asked = new Map();
  let questions = 0;
  const ask = (fazer, d = {}) => new Promise((done) => {
    const n = `nfc-${++questions}`;
    asked.set(n, done);
    pedir({ ...d, n, fazer });
  });
  canal.addEventListener("message", (e) => {
    const d = JSON.parse(e.data), done = asked.get(d.n);
    asked.delete(d.n);
    if (done) done(d);
  });
  if (window.CorreriaApp) window.CorreriaNfc = Object.freeze({
    read: ({ known = [], replace = false } = {}) => ask("ler-etiqueta", { conhece: known, trocar: replace }),
    cancel: () => ask("parar-etiqueta"),
    openSettings: () => ask("ajuste-nfc"),
  });
  addEventListener("pagehide", () => asked.size && window.CorreriaNfc.cancel());

  // baixar: o aplicativo precisa do nome que está no link, e o arquivo montado na própria página (blob) só ela sabe ler
  const baixar = (a) => {
    if (!a.href || !a.hasAttribute("download")) return false;
    if (!/^(?:blob|data):/.test(a.href)) return pedir({ fazer: "nome", url: a.href, nome: a.download }), false;
    const nome = a.download;
    fetch(a.href).then((r) => r.blob()).then((b) => {
      const l = new FileReader();
      l.onload = () => pedir({ fazer: "guardar", nome, tipo: b.type, dados: l.result.slice(l.result.indexOf(",") + 1) });
      l.readAsDataURL(b);
    });
    return true;
  };
  addEventListener("click", (e) => {
    const a = e.composedPath().find((x) => x instanceof HTMLAnchorElement);
    if (a && baixar(a)) e.preventDefault();
  }, true);
  const clicar = HTMLAnchorElement.prototype.click;
  HTMLAnchorElement.prototype.click = function () {
    if (this.isConnected || !baixar(this)) clicar.call(this); // o link fora da página não passa pelo ouvinte de cima
  };

  // o que o Chrome tem e o WebView não: compartilhar um texto, manter a tela acesa e imprimir
  const por = (nome, value) => nome in navigator || Object.defineProperty(navigator, nome, { value, configurable: true });
  por("canShare", (d) => !!d && !d.files);
  por("share", async (d = {}) => {
    if (d.files) throw new TypeError("sem arquivos");
    pedir({ fazer: "partilhar", title: String(d.title ?? ""), text: String(d.text ?? ""), url: d.url ? new URL(d.url, location.href).href : "" });
  });
  const travas = new Set();
  por("wakeLock", {
    async request() {
      if (document.hidden) throw new DOMException("A página não está na tela.", "NotAllowedError");
      const t = Object.assign(new EventTarget(), {
        type: "screen", released: false,
        async release() {
          if (t.released) return;
          t.released = true;
          travas.delete(t);
          if (!travas.size) pedir({ fazer: "acesa", sim: false });
          t.dispatchEvent(new Event("release"));
        },
      });
      travas.add(t);
      pedir({ fazer: "acesa", sim: true });
      return t;
    },
  });
  document.addEventListener("visibilitychange", () => document.hidden && travas.forEach((t) => t.release())); // como no navegador
  addEventListener("pagehide", () => travas.forEach((t) => t.release()));
  window.print = () => {
    const folha = document.documentElement.cloneNode(true), telas = document.querySelectorAll("canvas");
    folha.querySelectorAll("canvas").forEach((c, i) => {
      const f = new Image();
      f.src = telas[i].toDataURL();
      f.style.cssText = `width:${telas[i].clientWidth}px`;
      c.replaceWith(f);
    });
    folha.querySelectorAll("script, iframe").forEach((x) => x.remove());
    pedir({ fazer: "imprimir", titulo: document.title, de: location.href, html: `<!doctype html>${folha.outerHTML}` });
  };
})();
