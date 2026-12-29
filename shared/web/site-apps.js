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

  const TRACO = 'viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"';
  const GRADE = `<svg ${TRACO}><rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/></svg>`;
  const PESSOA = `<svg ${TRACO}><circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/></svg>`;
  const esc = (t) => String(t).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
  const folha = (css) => {
    const f = new CSSStyleSheet();
    f.replaceSync(css);
    return f;
  };

  const DA_LISTA = `
    :host { display: block; position: sticky; bottom: 0; z-index: 1; margin-top: auto; padding: 14px 0 10px; border-top: 1px solid var(--line, var(--rv-line, currentColor)); background: inherit; container-type: inline-size; --site-cor: var(--accent, var(--rv-accent, #ffb547)); }
    :host([hidden]) { display: none; }
    :host::after { content: ""; position: absolute; inset: 100% 0 auto; height: 28px; background: inherit; } /* o vão embaixo da barra, sem a lista do app aparecendo */
    @media (max-height: 700px) { :host { position: static; } :host::after { display: none; } }
    * { box-sizing: border-box; }
    .alto { display: flex; align-items: center; justify-content: space-between; gap: 8px; padding: 0 10px 8px; }
    .alto span { font: 600 17px/1.2 var(--font-d, var(--font-c, var(--font-display, var(--rv-display, system-ui)))); }
    a, button { color: inherit; text-decoration: none; -webkit-tap-highlight-color: transparent; }
    svg { display: block; flex: none; width: 22px; height: 22px; }
    .conta { display: grid; place-items: center; width: 32px; height: 32px; margin: -4px -6px -4px 0; border-radius: 10px; }
    .conta svg, .so svg { width: 20px; height: 20px; opacity: .75; }
    .apps { display: grid; grid-template-columns: 1fr 1fr; gap: 2px 4px; }
    .app { display: flex; align-items: center; gap: 8px; min-width: 0; min-height: 40px; padding: 6px 8px; border-radius: 10px; font-size: 14px; line-height: 1.2; font-weight: 500; }
    .app[aria-current] { background: var(--card, var(--surface, transparent)); box-shadow: inset 3px 0 0 var(--site-cor); font-weight: 600; }
    .so { display: none; width: 100%; min-height: 40px; place-items: center; padding: 0; border: 0; border-radius: 10px; background: none; cursor: pointer; }
    :focus-visible { outline: 2px solid var(--accent-text, var(--site-cor)); outline-offset: -2px; }
    @container (max-width: 150px) { .alto, .apps { display: none; } .so { display: grid; } }`;
  // na raiz da tela: a versão embaixo da lista fica logo depois dela, e a seta diz que o nome do app abre a lista
  const DA_TELA = `
    apps-do-site:not([hidden]) { display: block !important; } /* com a barra recolhida, os apps escondem o que não é tela: aqui fica o botão */
    apps-do-site:not([hidden]) ~ .side-foot { position: relative; z-index: 2; margin-top: 0; padding-top: 6px; }
    .com-lista::after { content: ""; display: inline-block; flex: none; vertical-align: -2px; width: 16px; height: 16px; margin-left: 3px; background: currentColor; opacity: .7;
      -webkit-mask: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%23000' stroke-width='2.4' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='m6 9 6 6 6-6'/%3E%3C/svg%3E") center / contain no-repeat;
      mask: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%23000' stroke-width='2.4' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='m6 9 6 6 6-6'/%3E%3C/svg%3E") center / contain no-repeat; }`;

  class AppsDoSite extends HTMLElement {
    connectedCallback() {
      const s = site();
      this.hidden = !s;
      if (!s || this.shadowRoot) return;
      const r = this.attachShadow({ mode: "open" });
      r.adoptedStyleSheets = [folha(DA_LISTA)];
      r.innerHTML = `<div class="alto"><span>Módulos</span><a class="conta" href="${esc(s.conta)}" target="_top" aria-label="A sua conta" title="${esc(s.pessoa)}">${PESSOA}</a></div>
        <nav class="apps" aria-label="Módulos">${s.apps.map((a) => `<a class="app" href="${esc(a.endereco)}" target="_top" data-app="${esc(a.id)}"${a.id === s.atual ? ' aria-current="page"' : ""}>${a.icone || ""}<span>${esc(a.nome)}</span></a>`).join("")}</nav>
        <button type="button" class="so" aria-label="Módulos" title="Módulos">${GRADE}</button>`;
      r.addEventListener("click", (e) => {
        const a = e.target.closest("[data-app]");
        if (a && !e.ctrlKey && !e.metaKey && !e.shiftKey) {
          e.preventDefault();
          s.abrir(a.getAttribute("data-app"));
        } else if (e.target.closest(".so")) s.escolher();
      });
    }
  }
  if (!customElements.get("apps-do-site")) customElements.define("apps-do-site", AppsDoSite);

  const NOME = ".eyebrow > .brand, .eyebrow > .brand-word"; // o nome do app no alto da tela; o da barra lateral leva ao começo

  function ligar(raiz) {
    raiz = raiz || document;
    if (raiz.__appsDoSite || !site()) return;
    raiz.__appsDoSite = true;
    raiz.adoptedStyleSheets = [...raiz.adoptedStyleSheets, folha(DA_TELA)];
    raiz.addEventListener("click", (e) => {
      const alvo = e.composedPath ? e.composedPath()[0] : e.target;
      if (!(alvo && alvo.closest && alvo.closest(NOME))) return;
      e.preventDefault();
      e.stopImmediatePropagation();
      site().escolher();
    }, true);
    const marcar = () => {
      for (const el of raiz.querySelectorAll(NOME)) {
        if (el.classList.contains("com-lista")) continue;
        el.classList.add("com-lista");
        el.setAttribute("aria-label", "Módulos");
        el.title = "Módulos";
      }
    };
    marcar();
    new MutationObserver(marcar).observe(raiz === document ? document.documentElement : raiz, { childList: true, subtree: true });
  }

  // o celular que recebe os avisos: o do aplicativo do Home Assistant ou, no site, o aparelho em que a pessoa ligou o Receber avisos
  const CELULAR_HA = {
    semCelular: "Nenhum celular ligado a você no Home Assistant.",
    ninguemTem: "Ninguém da casa tem o celular ligado no Home Assistant.",
    comoLigar: "ligue o celular à pessoa no Home Assistant.",
  };
  const SEM_HA = {
    semCelular: "Nenhum aparelho seu recebe avisos. Na lista de módulos, toque em A sua conta e ligue.",
    ninguemTem: "Ninguém da casa ligou os avisos. Cada um liga no próprio aparelho, em A sua conta.",
    comoLigar: "cada um liga os avisos no próprio aparelho, em A sua conta.",
    ia: "Usa o Claude, o Gemini, o ChatGPT e o OpenRouter pelo CorrerIA.",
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
    semPasta: (app) => `O ${app} não consegue gravar na pasta dos backups. Confira se há espaço livre no computador do site.`,
    backups: () => "A pasta fica no computador do site.",
    dados: (pasta) => `No computador do site, na pasta dados/${pasta}.`,
  };
  const NO_HA = {
    onde: "Home Assistant",
    maquina: "Home Assistant",
    libere: "Apague backups antigos em Configurações › Sistema › Backups.",
    semPasta: (app) => `O ${app} não consegue gravar na pasta do Home Assistant onde ficam os backups. Confira se há espaço livre e reinicie o ${app} em Configurações › Aplicativos do Home Assistant.`,
    backups: (app) => `Os backups do Home Assistant também incluem o ${app}.`,
    dados: (pasta, la) => la,
  };
  function casa() {
    const s = site();
    const ha = !s || s.base !== "site";
    // quem abre a câmera: o navegador (no site) ou o aplicativo do Home Assistant
    const camera = s ? "Libere a câmera para este site nas permissões do navegador" : "Libere a câmera para o app do Home Assistant nas configurações do celular";
    return { ...SEM_HA, ...(ha ? CELULAR_HA : {}), ...(s ? NO_SITE : NO_HA), camera, ha, aparelhos: ha || !!s.aparelhos };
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
    const { ha, aparelhos } = casa();
    return !site() ? "No Home Assistant" : ha || aparelhos ? "No Docker, ligado ao Home Assistant" : "No Docker, sem o Home Assistant";
  }

  window.appsDoSite = { ligar, site, casa, device, place };
})();
