/* A demonstração de um app que não tem prévia própria (o OdisseIA e o CorrerIA): responde no navegador o que o servidor respondeu à casa
   inventada (gravado.js, feito pelo record.py). O que a pessoa muda fica só na memória, até recarregar. Nada sai desta página. */
(function () {
  const G = window.GRAVADO, NO = "Na demonstração, isto não é guardado.";
  const backup = (v) => (v === undefined ? v : JSON.parse(JSON.stringify(v)));

  // o relógio começa na hora em que a casa foi gravada: «hoje» e «há 5 minutos» continuam certos
  const Src = Date, missing = G.em - Src.now();
  window.Date = class extends Src {
    constructor(...a) {
      super(...(a.length ? a : [Src.now() + missing]));
    }
    static now() {
      return Src.now() + missing;
    }
  };

  /** O caminho de um pedido, sem a pasta onde a demonstração está: "api/estado". */
  const routeOf = (u) => {
    const url = new URL(u, document.baseURI), base = new URL("./", document.baseURI).pathname;
    return url.origin === location.origin && url.pathname.startsWith(base) ? url.pathname.slice(base.length) + url.search : null;
  };
  const read = (route) => G.respostas[route] || G.respostas[route.split("?")[0]];
  const json = (body, status = 200) => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

  window.DEMONSTRACAO = {
    copia: backup,
    /** O corpo guardado de um GET, para um imitador ler e mudar no lugar. */
    guardado: (route) => (read(route) || {}).corpo,
    /** rota do POST (sem o ?) → (corpo, rota) => a resposta; lançar um Error vira o {erro} do app. */
    grava: {},
    /** rota do GET (sem o ?) → (rota) => a resposta, no lugar da gravada. */
    le: {},
    espera: 120,
  };

  const ofPage = window.fetch.bind(window);
  window.fetch = async (request, op = {}) => {
    const u = typeof request === "string" ? request : request.url || String(request), route = routeOf(u);
    if (route === null) throw new TypeError("A demonstração não usa a internet.");
    if (!route.startsWith("api/")) return ofPage(request, op);
    const name = route.split("?")[0], method = String(op.method || request.method || "GET").toUpperCase(), D = window.DEMONSTRACAO;
    await new Promise((ok) => setTimeout(ok, D.espera));
    if (op.signal && op.signal.aborted) throw new DOMException("Parou.", "AbortError");
    try {
      if (method === "GET" || method === "HEAD") {
        if (D.le[name]) return json(D.le[name](route));
        const r = read(route);
        return r ? json(r.corpo, r.status) : json({ erro: NO }, 404);
      }
      if (!D.grava[name]) return json({ erro: NO }, 400);
      let body = {};
      try {
        body = JSON.parse(op.body || "{}");
      } catch {
        /* um arquivo, e não os dados: o imitador recebe {} */
      }
      return json(backup(await D.grava[name](body, route)));
    } catch (e) {
      return json({ erro: e.message || NO }, 400);
    }
  };
  // nada fica esperando um servidor que não existe
  window.EventSource = class {
    addEventListener() {}
    close() {}
  };
  if (navigator.serviceWorker) navigator.serviceWorker.register = () => Promise.reject(new Error(NO));
})();
