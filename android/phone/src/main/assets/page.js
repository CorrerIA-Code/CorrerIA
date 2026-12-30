/* Entra em cada página do site dentro do aplicativo, e só nas do endereço que a pessoa escreveu (MainActivity.kt). O correriaCanal leva o pedido. */
(() => {
  const channel = window.correriaCanal;
  if (!channel || window.correriaPagina) return;
  Object.defineProperty(window, "correriaPagina", { value: true });
  const send = (d) => channel.postMessage(JSON.stringify(d));

  // o WebView de fábrica, antes de se atualizar pela loja, não tem o que os apps usam desde 2023
  const addToArray = (name, value) => name in Array.prototype || Object.defineProperty(Array.prototype, name, { value, writable: true, configurable: true });
  addToArray("toSorted", function (f) { return [...this].sort(f); });
  addToArray("toReversed", function () { return [...this].reverse(); });

  // a voz do celular, para a Conversa: o WebView do Android não tem speechSynthesis
  let turn = 0, speaking = 0;
  channel.addEventListener("message", (e) => {
    const d = JSON.parse(e.data);
    if (d.avisa === "calou" && d.vez === speaking) speaking = 0;
  });
  if (window.origin !== "https://appassets.androidplatform.net") window.CorreriaApp = Object.freeze({ // a demonstração tem a fala dela
    falar(text) {
      speaking = ++turn;
      send({ fazer: "falar", texto: String(text), vez: turn });
    },
    calar() {
      speaking = 0;
      send({ fazer: "calar" });
    },
    falando: () => speaking !== 0,
  });
  addEventListener("pagehide", () => speaking && window.CorreriaApp.calar());

  // a etiqueta de encostar (NFC): quem lê e grava é o celular, e a tela diz os passos (shared/web/tag-reader.js)
  const asked = new Map();
  let questions = 0;
  const ask = (make, d = {}) => new Promise((done) => {
    const n = `nfc-${++questions}`;
    asked.set(n, done);
    send({ ...d, n, fazer: make });
  });
  channel.addEventListener("message", (e) => {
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
  const download = (a) => {
    if (!a.href || !a.hasAttribute("download")) return false;
    if (!/^(?:blob|data):/.test(a.href)) return send({ fazer: "nome", url: a.href, nome: a.download }), false;
    const name = a.download;
    fetch(a.href).then((r) => r.blob()).then((b) => {
      const reader = new FileReader();
      reader.onload = () => send({ fazer: "guardar", nome: name, tipo: b.type, dados: reader.result.slice(reader.result.indexOf(",") + 1) });
      reader.readAsDataURL(b);
    });
    return true;
  };
  addEventListener("click", (e) => {
    const a = e.composedPath().find((x) => x instanceof HTMLAnchorElement);
    if (a && download(a)) e.preventDefault();
  }, true);
  const nativeClick = HTMLAnchorElement.prototype.click;
  HTMLAnchorElement.prototype.click = function () {
    if (this.isConnected || !download(this)) nativeClick.call(this); // o link fora da página não passa pelo ouvinte de cima
  };

  // o que o Chrome tem e o WebView não: compartilhar um texto, manter a tela acesa e imprimir
  const addToNavigator = (name, value) => name in navigator || Object.defineProperty(navigator, name, { value, configurable: true });
  addToNavigator("canShare", (d) => !!d && !d.files);
  addToNavigator("share", async (d = {}) => {
    if (d.files) throw new TypeError("sem arquivos");
    send({ fazer: "partilhar", title: String(d.title ?? ""), text: String(d.text ?? ""), url: d.url ? new URL(d.url, location.href).href : "" });
  });
  const locks = new Set();
  addToNavigator("wakeLock", {
    async request() {
      if (document.hidden) throw new DOMException("A página não está na tela.", "NotAllowedError");
      const lock = Object.assign(new EventTarget(), {
        type: "screen", released: false,
        async release() {
          if (lock.released) return;
          lock.released = true;
          locks.delete(lock);
          if (!locks.size) send({ fazer: "acesa", sim: false });
          lock.dispatchEvent(new Event("release"));
        },
      });
      locks.add(lock);
      send({ fazer: "acesa", sim: true });
      return lock;
    },
  });
  document.addEventListener("visibilitychange", () => document.hidden && locks.forEach((lock) => lock.release())); // como no navegador
  addEventListener("pagehide", () => locks.forEach((lock) => lock.release()));
  window.print = () => {
    const page = document.documentElement.cloneNode(true), canvases = document.querySelectorAll("canvas");
    page.querySelectorAll("canvas").forEach((c, i) => {
      const image = new Image();
      image.src = canvases[i].toDataURL();
      image.style.cssText = `width:${canvases[i].clientWidth}px`;
      c.replaceWith(image);
    });
    page.querySelectorAll("script, iframe").forEach((x) => x.remove());
    send({ fazer: "imprimir", titulo: document.title, de: location.href, html: `<!doctype html>${page.outerHTML}` });
  };
})();
