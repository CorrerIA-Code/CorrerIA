/* O tema do Home Assistant nos apps da família: o fundo e o cartão de cada app são os do tema escolhido no Home
   Assistant, para todos os apps terem o mesmo fundo (claro ou escuro, como cada app já escolhe). Arquivo igual em todos
   os apps: ao mudar, copie para os outros.

   Publica no <html> deste app quatro cores, que o CSS de cada app usa no fundo e nos cartões (e mistura com a cor do
   texto para os cinzas: as linhas, os campos):
     --ha-bg-light, --ha-card-light   o fundo e o cartão do tema claro
     --ha-bg-dark,  --ha-card-dark    os do tema escuro
   As do modo em que o Home Assistant está agora vêm dele (--primary-background-color e --card-background-color, como ele
   pinta a tela, inclusive de um tema da pessoa); as do outro modo, e fora do Home Assistant (a prévia, os testes), são
   as do tema padrão dele. Quando o tema ou o modo do Home Assistant muda, as cores mudam junto. As cores saem sem
   transparência: um cartão rgba vira a cor dele pintada sobre o fundo (as janelas não deixam ver a tela de trás).

   window.__haTema: { aplicar(), cores, doHA } (cores: o que está publicado; doHA: o modo lido do Home Assistant, ou
   null). Sem dependências: vai como <script> antes do app (ou importado pelo build dos apps em Lit). */
(function () {
  if (window.__haTema) return;
  var DEFAULT = { light: { bg: "#fafafa", card: "#ffffff" }, dark: { bg: "#111111", card: "#1c1c1c" } };
  var api = { cores: { light: DEFAULT.light, dark: DEFAULT.dark }, doHA: null, aplicar: apply };
  window.__haTema = api;

  /* a janela do Home Assistant: a de cima (o painel do app) ou a do alto (um app dentro de outro, como o CronologIA
     na Tela cheia do CorrerIA); só a da mesma origem, onde está o <home-assistant> */
  function ha() {
    var ws = [];
    try { if (window.parent && window.parent !== window) ws.push(window.parent); } catch { /* outra origem */ }
    try { if (window.top && window.top !== window && ws.indexOf(window.top) < 0) ws.push(window.top); } catch { /* outra origem */ }
    for (var i = 0; i < ws.length; i++) {
      try {
        var d = ws[i].document, el = d && d.querySelector("home-assistant");
        if (el) return { win: ws[i], doc: d, el: el };
      } catch { /* outra origem */ }
    }
    return null;
  }

  // a cor escura? (pela luz da cor, quando o Home Assistant não diz o modo)
  function darkShade(color) {
    var c = document.createElement("canvas").getContext("2d");
    if (!c) return false;
    c.fillStyle = color;  // o que não é uma cor deixa o preto do começo
    var m = /^#([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})/i.exec(c.fillStyle);
    var r = m ? [parseInt(m[1], 16), parseInt(m[2], 16), parseInt(m[3], 16)] : (c.fillStyle.match(/\d+(\.\d+)?/g) || [0, 0, 0]).map(Number);
    return (0.2126 * r[0] + 0.7152 * r[1] + 0.0722 * r[2]) / 255 < 0.5;
  }

  /* a cor sem transparência: num tema "de vidro" o cartão é meio transparente (rgba), e as janelas dos apps, pintadas com ele, deixavam ver o que
     estava atrás. Aqui a cor é a que se vê: ela pintada por cima de embaixo (o fundo, já sem transparência). Uma cor que o navegador não entende
     fica como veio. */
  function opaque(color, underneath) {
    try {
      var cv = document.createElement("canvas");
      cv.width = cv.height = 1;
      var c = cv.getContext("2d");
      if (!c) return color;
      c.fillStyle = "#010203";
      c.fillStyle = color;
      var read = String(c.fillStyle);
      if (read.charAt(0) === "#") return color; // sem transparência: fica como veio
      if (read === "#010203" || !/^rgba?\(/.test(read)) return color; // o navegador não entendeu
      c.fillStyle = underneath;
      c.fillRect(0, 0, 1, 1);
      c.fillStyle = color;
      c.fillRect(0, 0, 1, 1);
      var p = c.getImageData(0, 0, 1, 1).data;
      return "#" + [p[0], p[1], p[2]].map(function (n) { return (n < 16 ? "0" : "") + n.toString(16); }).join("");
    } catch {
      return color;
    }
  }

  function readHA() {
    var h = ha();
    if (!h) return null;
    try {
      var cs = h.win.getComputedStyle(h.doc.documentElement);
      var bg = cs.getPropertyValue("--primary-background-color").trim();
      var card = cs.getPropertyValue("--ha-card-background").trim() || cs.getPropertyValue("--card-background-color").trim();
      if (!bg) return null;
      var t = h.el.hass && h.el.hass.themes;
      var dark = t && typeof t.darkMode === "boolean" ? t.darkMode : darkShade(bg);
      var base = DEFAULT[dark ? "dark" : "light"];
      bg = opaque(bg, base.bg);
      return { modo: dark ? "dark" : "light", bg: bg, card: card ? opaque(card, bg) : base.card };
    } catch {
      return null;
    }
  }

  function apply() {
    var readData = readHA(), s = document.documentElement.style;
    api.doHA = readData ? readData.modo : null;
    ["light", "dark"].forEach(function (m) {
      var v = readData && readData.modo === m ? { bg: readData.bg, card: readData.card } : DEFAULT[m];
      api.cores[m] = v;
      if (s.getPropertyValue("--ha-bg-" + m) !== v.bg) s.setProperty("--ha-bg-" + m, v.bg);
      if (s.getPropertyValue("--ha-card-" + m) !== v.card) s.setProperty("--ha-card-" + m, v.card);
    });
    keepWatch();
  }

  // o Home Assistant pinta o tema no <html> dele: quando muda (outro tema, claro e escuro), lê de novo
  var isWatched = null, pending = 0;
  function after() {
    if (pending) return;
    pending = setTimeout(function () { pending = 0; apply(); }, 60);
  }
  function keepWatch() {
    var h = ha();
    if (!h || isWatched === h.doc.documentElement || typeof MutationObserver !== "function") return;
    try {
      new MutationObserver(after).observe(h.doc.documentElement, { attributes: true, attributeFilter: ["style", "class"] });
      isWatched = h.doc.documentElement;
    } catch { /* sem como vigiar: fica o que foi lido */ }
  }

  apply();
  try {
    var mq = window.matchMedia && matchMedia("(prefers-color-scheme: dark)");
    if (mq && mq.addEventListener) mq.addEventListener("change", after);
  } catch { /* antigo */ }
  document.addEventListener("visibilitychange", function () { if (!document.hidden) after(); });
  // o Home Assistant pode ainda estar montando o tema quando este app abre
  setTimeout(apply, 400);
  setTimeout(apply, 2000);
})();
