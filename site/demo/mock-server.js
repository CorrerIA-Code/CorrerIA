/* A demonstração de um app que não tem prévia própria (o OdisseIA e o CorrerIA): responde no navegador o que o servidor respondeu à casa
   inventada (gravado.js, feito pelo record.py). O que a pessoa muda fica só na memória, até recarregar. Nada sai desta página. */
(function () {
  const G = window.GRAVADO, NAO = "Na demonstração, isto não é guardado.";
  const copia = (v) => (v === undefined ? v : JSON.parse(JSON.stringify(v)));

  // o relógio começa na hora em que a casa foi gravada: «hoje» e «há 5 minutos» continuam certos
  const De = Date, falta = G.em - De.now();
  window.Date = class extends De {
    constructor(...a) {
      super(...(a.length ? a : [De.now() + falta]));
    }
    static now() {
      return De.now() + falta;
    }
  };

  /** O caminho de um pedido, sem a pasta onde a demonstração está: "api/estado". */
  const rotaDe = (u) => {
    const url = new URL(u, document.baseURI), base = new URL("./", document.baseURI).pathname;
    return url.origin === location.origin && url.pathname.startsWith(base) ? url.pathname.slice(base.length) + url.search : null;
  };
  const ler = (rota) => G.respostas[rota] || G.respostas[rota.split("?")[0]];
  const json = (corpo, status = 200) => new Response(JSON.stringify(corpo), { status, headers: { "Content-Type": "application/json" } });

  window.DEMONSTRACAO = {
    copia,
    /** O corpo guardado de um GET, para um imitador ler e mudar no lugar. */
    guardado: (rota) => (ler(rota) || {}).corpo,
    /** rota do POST (sem o ?) → (corpo, rota) => a resposta; lançar um Error vira o {erro} do app. */
    grava: {},
    /** rota do GET (sem o ?) → (rota) => a resposta, no lugar da gravada. */
    le: {},
    espera: 120,
  };

  const daPagina = window.fetch.bind(window);
  window.fetch = async (pedido, op = {}) => {
    const u = typeof pedido === "string" ? pedido : pedido.url || String(pedido), rota = rotaDe(u);
    if (rota === null) throw new TypeError("A demonstração não usa a internet.");
    if (!rota.startsWith("api/")) return daPagina(pedido, op);
    const nome = rota.split("?")[0], metodo = String(op.method || pedido.method || "GET").toUpperCase(), D = window.DEMONSTRACAO;
    await new Promise((ok) => setTimeout(ok, D.espera));
    if (op.signal && op.signal.aborted) throw new DOMException("Parou.", "AbortError");
    try {
      if (metodo === "GET" || metodo === "HEAD") {
        if (D.le[nome]) return json(D.le[nome](rota));
        const r = ler(rota);
        return r ? json(r.corpo, r.status) : json({ erro: NAO }, 404);
      }
      if (!D.grava[nome]) return json({ erro: NAO }, 400);
      let corpo = {};
      try {
        corpo = JSON.parse(op.body || "{}");
      } catch {
        /* um arquivo, e não os dados: o imitador recebe {} */
      }
      return json(copia(await D.grava[nome](corpo, rota)));
    } catch (e) {
      return json({ erro: e.message || NAO }, 400);
    }
  };
  // nada fica esperando um servidor que não existe
  window.EventSource = class {
    addEventListener() {}
    close() {}
  };
  if (navigator.serviceWorker) navigator.serviceWorker.register = () => Promise.reject(new Error(NAO));
})();
