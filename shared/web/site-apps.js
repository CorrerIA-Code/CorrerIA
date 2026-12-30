/* A lista de apps no site do CorrerIA: o mesmo arquivo em todos os apps da família.

   No site, a página em volta do app diz quais apps a pessoa abre (window.correriaSite, a shell.js do CorrerIA). Aqui:
   - no computador, <apps-do-site> no pé da barra lateral mostra os apps, sempre à vista; com a barra recolhida, um botão;
   - no celular, o nome do app no alto da tela abre a lista (a janela é da página em volta).
   Dentro do Home Assistant, que tem o menu dele, nada disto aparece e o toque no nome continua levando ao começo.

   window.appsDoSite.ligar(raiz): uma vez, com o documento ou a raiz da tela (o shadowRoot dos apps em Lit). Sem dependências.

   window.appsDoSite.casa: o que a casa tem. O site pode guardar tudo nele e não ter o Home Assistant, ou ter só os aparelhos de lá. ha: as pessoas,
   as listas, a IA e a voz de lá; aparelhos: as luzes, os sensores e o medidor. Dentro do Home Assistant, os dois. O que depende do que falta some da
   tela, e a IA e a fala dizem os passos daqui (os mesmos textos em todos os apps). */
(function () {
  if (typeof window === "undefined" || window.appsDoSite) return;

  function site() {
    try {
      return (window.parent !== window && window.parent.correriaSite) || null;
    } catch {
      return null; // outra origem em volta
    }
  }

  const DASH = 'viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"';
  const GRID = `<svg ${DASH}><rect width="7" height="7" x="3" y="3" rx="1"/><rect width="7" height="7" x="14" y="3" rx="1"/><rect width="7" height="7" x="14" y="14" rx="1"/><rect width="7" height="7" x="3" y="14" rx="1"/></svg>`;
  const PERSON = `<svg ${DASH}><circle cx="12" cy="8" r="5"/><path d="M20 21a8 8 0 0 0-16 0"/></svg>`;
  const esc = (t) => String(t).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
  const sheet = (css) => {
    const f = new CSSStyleSheet();
    f.replaceSync(css);
    return f;
  };

  const OF_LIST = `
    :host { display: block; position: sticky; bottom: 0; z-index: 1; margin-top: auto; padding: 14px 0 10px; border-top: 1px solid var(--line, var(--rv-line, currentColor)); background: inherit; container-type: inline-size; --site-color: var(--accent, var(--rv-accent, #ffb547)); }
    :host([hidden]) { display: none; }
    :host::after { content: ""; position: absolute; inset: 100% 0 auto; height: 28px; background: inherit; } /* o vão embaixo da barra, sem a lista do app aparecendo */
    @media (max-height: 700px) { :host { position: static; } :host::after { display: none; } }
    * { box-sizing: border-box; }
    .upper { display: flex; align-items: center; justify-content: space-between; gap: 8px; padding: 0 10px 8px; }
    .upper span { font: 600 17px/1.2 var(--font-d, var(--font-c, var(--font-display, var(--rv-display, system-ui)))); }
    a, button { color: inherit; text-decoration: none; -webkit-tap-highlight-color: transparent; }
    svg { display: block; flex: none; width: 22px; height: 22px; }
    .account { display: grid; place-items: center; width: 32px; height: 32px; margin: -4px -6px -4px 0; border-radius: 10px; }
    .account svg, .only svg { width: 20px; height: 20px; opacity: .75; }
    .apps { display: grid; grid-template-columns: 1fr 1fr; gap: 2px 4px; }
    .app { display: flex; align-items: center; gap: 8px; min-width: 0; min-height: 40px; padding: 6px 8px; border-radius: 10px; font-size: 14px; line-height: 1.2; font-weight: 500; }
    .app[aria-current] { background: var(--card, var(--surface, transparent)); box-shadow: inset 3px 0 0 var(--site-color); font-weight: 600; }
    .only { display: none; width: 100%; min-height: 40px; place-items: center; padding: 0; border: 0; border-radius: 10px; background: none; cursor: pointer; }
    :focus-visible { outline: 2px solid var(--accent-text, var(--site-color)); outline-offset: -2px; }
    @container (max-width: 150px) { .upper, .apps { display: none; } .only { display: grid; } }`;
  // na raiz da tela: a versão embaixo da lista fica logo depois dela, e a seta diz que o nome do app abre a lista
  const FROM_SCREEN = `
    apps-do-site:not([hidden]) { display: block !important; } /* com a barra recolhida, os apps escondem o que não é tela: aqui fica o botão */
    apps-do-site:not([hidden]) ~ .side-foot { position: relative; z-index: 2; margin-top: 0; padding-top: 6px; }
    .with-list::after { content: ""; display: inline-block; flex: none; vertical-align: -2px; width: 16px; height: 16px; margin-left: 3px; background: currentColor; opacity: .7;
      -webkit-mask: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%23000' stroke-width='2.4' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='m6 9 6 6 6-6'/%3E%3C/svg%3E") center / contain no-repeat;
      mask: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%23000' stroke-width='2.4' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='m6 9 6 6 6-6'/%3E%3C/svg%3E") center / contain no-repeat; }`;

  class SiteApps extends HTMLElement {
    connectedCallback() {
      const s = site();
      this.hidden = !s;
      if (!s || this.shadowRoot) return;
      const r = this.attachShadow({ mode: "open" });
      r.adoptedStyleSheets = [sheet(OF_LIST)];
      r.innerHTML = `<div class="upper"><span>Módulos</span><a class="account" href="${esc(s.conta)}" target="_top" aria-label="A sua conta" title="${esc(s.pessoa)}">${PERSON}</a></div>
        <nav class="apps" aria-label="Módulos">${s.apps.map((a) => `<a class="app" href="${esc(a.endereco)}" target="_top" data-app="${esc(a.id)}"${a.id === s.atual ? ' aria-current="page"' : ""}>${a.icone || ""}<span>${esc(a.nome)}</span></a>`).join("")}</nav>
        <button type="button" class="only" aria-label="Módulos" title="Módulos">${GRID}</button>`;
      r.addEventListener("click", (e) => {
        const a = e.target.closest("[data-app]");
        if (a && !e.ctrlKey && !e.metaKey && !e.shiftKey) {
          e.preventDefault();
          s.abrir(a.getAttribute("data-app"));
        } else if (e.target.closest(".only")) s.escolher();
      });
    }
  }
  if (!customElements.get("apps-do-site")) customElements.define("apps-do-site", SiteApps);

  const NAME = ".eyebrow > .brand, .eyebrow > .brand-word"; // o nome do app no alto da tela; o da barra lateral leva ao começo

  function enable(root) {
    root = root || document;
    if (root.__appsDoSite || !site()) return;
    root.__appsDoSite = true;
    root.adoptedStyleSheets = [...root.adoptedStyleSheets, sheet(FROM_SCREEN)];
    root.addEventListener("click", (e) => {
      const target = e.composedPath ? e.composedPath()[0] : e.target;
      if (!(target && target.closest && target.closest(NAME))) return;
      e.preventDefault();
      e.stopImmediatePropagation();
      site().escolher();
    }, true);
    const mark = () => {
      for (const el of root.querySelectorAll(NAME)) {
        if (el.classList.contains("with-list")) continue;
        el.classList.add("with-list");
        el.setAttribute("aria-label", "Módulos");
        el.title = "Módulos";
      }
    };
    mark();
    new MutationObserver(mark).observe(root === document ? document.documentElement : root, { childList: true, subtree: true });
  }

  // o celular que recebe os avisos: o do aplicativo do Home Assistant ou, no site, o aparelho em que a pessoa ligou o Receber avisos
  const HA_PHONE = {
    semCelular: "Nenhum celular ligado a você no Home Assistant.",
    ninguemTem: "Ninguém da casa tem o celular ligado no Home Assistant.",
    comoLigar: "ligue o celular à pessoa no Home Assistant.",
  };
  const NO_HA = {
    semCelular: "Nenhum aparelho seu recebe avisos. Na lista de módulos, toque em A sua conta e ligue.",
    ninguemTem: "Ninguém da casa ligou os avisos. Cada um liga no próprio aparelho, em A sua conta.",
    comoLigar: "cada um liga os avisos no próprio aparelho, em A sua conta.",
    passosIa: [
      "No CorrerIA, abra Mais › Configurações › Integrações e cole a chave do Claude, do Gemini, do ChatGPT ou do OpenRouter.",
      "Em Chaves para os módulos, ligue Dividir com os outros módulos.",
      "Volte aqui, toque em Verificar de novo e escolha essa IA na lista.",
    ],
    passosFala: [
      "No CorrerIA, abra Mais › Configurações › Integrações e cole a chave do Gemini ou do ChatGPT.",
      "Em Chaves para os módulos, ligue Dividir com os outros módulos.",
      "Volte aqui, toque em Verificar de novo e escolha essa IA na lista.",
    ],
  };
  // onde o app roda, no que a tela diz sem conexão, com o disco cheio e em Dados: neste site ou dentro do Home Assistant
  const NO_SITE = {
    onde: "site",
    maquina: "computador do site",
    libere: "Libere espaço nele.",
    noFolder: (app) => `O ${app} não consegue gravar na pasta dos backups. Confira se há espaço livre no computador do site.`,
    backups: () => "A pasta fica no computador do site.",
    dados: (folder) => `No computador do site, na pasta dados/${folder}.`,
  };
  const IN_HA = {
    onde: "Home Assistant",
    maquina: "Home Assistant",
    libere: "Apague backups antigos em Configurações › Sistema › Backups.",
    noFolder: (app) => `O ${app} não consegue gravar na pasta do Home Assistant onde ficam os backups. Confira se há espaço livre e reinicie o ${app} em Configurações › Aplicativos do Home Assistant.`,
    backups: (app) => `Os backups do Home Assistant também incluem o ${app}.`,
    dados: (folder, la) => la,
  };
  // embaixo do título do cartão IA: de onde ela vem. Com o Usar com o CorrerIA desligado, as de lá não aparecem na escolha; sem o Home Assistant,
  // não sobra nenhuma, e a frase diz o que ligar
  const aiSource = (ha, correria) => ha ? `Usa a IA do Home Assistant${correria ? " ou o Claude, o Gemini e o ChatGPT pelo CorrerIA" : ""}.`
    : correria ? "Usa o Claude, o Gemini, o ChatGPT e o OpenRouter pelo CorrerIA."
    : "A IA vem do CorrerIA. Ligue o Usar com o CorrerIA, aqui em Integrações.";
  function home() {
    const s = site();
    const ha = !s || s.base !== "site";
    // quem abre a câmera: o navegador (no site) ou o aplicativo do Home Assistant
    const camera = s ? "Libere a câmera para este site nas permissões do navegador" : "Libere a câmera para o app do Home Assistant nas configurações do celular";
    return { ...NO_HA, ...(ha ? HA_PHONE : {}), ...(s ? NO_SITE : IN_HA), camera, ha, aparelhos: ha || !!s.aparelhos, aiSource: (correria) => aiSource(ha, correria) };
  }

  // para o Relatar problema: o aparelho, o sistema e por onde a tela foi aberta, e como o CorrerIA está instalado
  function device() {
    const ua = navigator.userAgent, find = (list) => (list.find(([sign]) => sign.test(ua)) || ["", ""])[1];
    const ipad = /Macintosh/.test(ua) && navigator.maxTouchPoints > 1; // o iPad diz que é um Mac
    const what = ipad ? "iPad" : find([[/\bTV\b|SmartTV|\bAFT|BRAVIA/, "TV"], [/iPhone/, "iPhone"], [/iPad/, "iPad"],
      [/Android/, Math.min(screen.width, screen.height) < 600 ? "Celular Android" : "Tablet Android"],
      [/Windows/, "Computador com Windows"], [/Macintosh/, "Computador com Mac"], [/Linux|CrOS/, "Computador com Linux"]]);
    const where = find([[/CorrerIA\//, "aplicativo do CorrerIA"], [/Home Assistant\//, "aplicativo do Home Assistant"], [/Edg/, "Edge"], [/Firefox|FxiOS/, "Firefox"],
      [/SamsungBrowser/, "Samsung Internet"], [/OPR/, "Opera"], [/Chrome|CriOS/, "Chrome"], [/Safari/, "Safari"]]);
    return [what, where && `no ${where}`].filter(Boolean).join(", ");
  }
  function place() {
    const { ha, aparelhos: devices } = home();
    return !site() ? "No Home Assistant" : ha || devices ? "No Docker, ligado ao Home Assistant" : "No Docker, sem o Home Assistant";
  }

  window.appsDoSite = { ligar: enable, site, casa: home, device, place };
})();
