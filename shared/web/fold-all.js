/* Abrir tudo e Fechar tudo.

   Arquivo igual em todos os apps. Sem exportar nada: num app com módulos, `import "./fold-all.js"`; numa página comum, <script
   src="fold-all.js">. Os dois põem window.dobrarTudo, e o app chama uma vez:

   dobrarTudo.observar(raiz) raiz: o document ou o shadowRoot do app

   O app desenha o botão vazio onde quiser (no alto da tela ou da janela, à direita), com os títulos que ele cuida:

   <button type="button" class="fold-all-button" data-cabecas=".panel > .more-head" data-escopo=".page" hidden></button>

   data-cabecas: o seletor dos títulos que fecham e abrem (cada um diz se está aberto pelo aria-expanded, e o toque nele fecha ou abre, como sempre).
   data-escopo (opcional): onde procurar, um seletor a partir da raiz (sem ele, a raiz toda); começando por «^», o mais perto em volta do botão
   (data-escopo="^.sheet": a janela do botão).

   data-todas: antes de tocar, o arquivo avisa o app na raiz com o evento «dobrartudo-todas» (detail.liga true), e o app desenha por um instante os
   cartões de todas as abas; depois (detail.liga false), só a aba de antes. Um app que desenha depois (Lit) põe em detail.espera a promessa de quando
   terminou. Tudo antes de o navegador pintar a tela: ninguém vê as outras abas.

   As janelas: com observar(raiz, {janelas: [{janela: ".sheet", cabeca: ".sheet-head", cabecas: ".field > .flabel"}]}), o arquivo põe sozinho o botão
   no cabeçalho de cada janela aberta, à direita do título, logo antes do X (.fold-all-button.dt-header), que aparece com um campo que fecha ou mais.
   cabeca: o cabeçalho dentro da janela; topo: o cabeçalho ao lado dela, no mesmo pai (observar(document, {janelas: [{janela: ".dlg-b", topo:
   ".dlg-h", cabecas: …}]})). Sem cabeçalho, a linha fina no começo da janela (.fold-all-line.dt-window). Uma janela que já tem o botão dela (no
   cabeçalho, ou a .fold-all-line > .fold-all-button) ou o atributo data-sem-dobrar fica como está. O arquivo põe o ícone e o nome: com algum aberto,
   «Fechar tudo»; com todos fechados, «Abrir tudo» (o data-o-que troca o «tudo» quando a tela já tem outro: «Fechar grupos»). Com um título à vista já aparece; sem nenhum, fica escondido. O data-min pede mais títulos para
   aparecer. O toque toca em cada título que precisa mudar, e o app fecha, abre e guarda no aparelho como faria com o toque da pessoa. O Tab não para
   nele: o arquivo põe tabindex="-1" em todo botão; o mouse e o dedo continuam iguais. */
(function () {
  if (typeof window === "undefined" || window.dobrarTudo) return;
  const SVG = (d) => `<svg class="dt-ic" viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`;
  const CLOSE = SVG('<path d="m7 20 5-5 5 5"/><path d="m7 4 5 5 5-5"/>');
  const OPEN = SVG('<path d="m7 15 5 5 5-5"/><path d="m7 9 5-5 5 5"/>');
  const visible = (el) => el.getClientRects().length > 0;
  const isOpen = (h) => h.getAttribute("aria-expanded") !== "false";
  const rootOf = (b) => b.getRootNode();
  // «^»: a janela do botão, em volta dele ou, com o botão no cabeçalho ao lado dela, no primeiro pai que a tem
  function dialogOf(b, sel) {
    for (let e = b.parentElement; e; e = e.parentElement) {
      if (e.matches(sel)) return e;
      const m = e.querySelector(":scope > " + sel);
      if (m) return m;
    }
    return null;
  }
  function heads(b, root = rootOf(b), near = null) {
    const sel = b.getAttribute("data-escopo");
    const where = sel && sel[0] === "^" ? near || dialogOf(b, sel.slice(1)) : (sel && root.querySelector && root.querySelector(sel)) || root;
    if (!where || !where.querySelectorAll) return [];
    return [...where.querySelectorAll(b.getAttribute("data-cabecas") || "[aria-expanded]")].filter((h) => h !== b && h.hasAttribute("aria-expanded") && visible(h));
  }
  // o cabeçalho da janela: dentro dela (cabeca) ou ao lado, no mesmo pai (topo)
  function topOf(j, r) {
    if (r.cabeca) return j.querySelector(r.cabeca);
    if (!r.topo || !j.parentElement) return null;
    return [...j.parentElement.children].find((e) => e !== j && e.matches(r.topo)) || null;
  }
  function button(r) {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "fold-all-button";
    b.tabIndex = -1;
    b.hidden = true;
    b.setAttribute("data-cabecas", r.cabecas);
    b.setAttribute("data-escopo", "^" + r.janela);
    return b;
  }
  // as janelas: o botão no cabeçalho, antes do X (o último botão dele); posto de novo quando o app desenha a janela outra vez
  function dialogs(root) {
    for (const r of (ruleList.get(root) || [])) {
      for (const j of root.querySelectorAll(r.janela)) {
        if (j.hasAttribute("data-sem-dobrar")) continue;
        const has = j.querySelector(".fold-all-line > .fold-all-button");
        if (has && !has.parentElement.classList.contains("dt-window")) continue;
        const hdr = topOf(j, r);
        if (hdr) {
          if (has) has.parentElement.remove(); // a linha de antes
          for (const v of j.querySelectorAll(".fold-all-button.dt-header")) if (v.parentElement !== hdr) v.remove(); // fora do lugar
          if (hdr.querySelector(":scope > .fold-all-button")) continue; // o daqui, ou o que o app pôs
          const b = button(r);
          b.classList.add("dt-header");
          const x = hdr.children[hdr.children.length - 1];
          if (x && x.tagName === "BUTTON") hdr.insertBefore(b, x);
          else hdr.appendChild(b);
          continue;
        }
        if (has) {
          if (has.parentElement.parentElement === j) continue;
          has.parentElement.remove();
        }
        const row = document.createElement("div");
        row.className = "fold-all-line dt-window";
        row.appendChild(button(r));
        j.prepend(row);
      }
    }
  }
  const ruleList = new WeakMap();
  function addLabels(root) {
    if (!root || !root.querySelectorAll) return;
    dialogs(root);
    for (const b of root.querySelectorAll(".fold-all-button")) {
      const hs = heads(b, root);
      const close = hs.some(isOpen);
      const what = b.getAttribute("data-o-que") || "tudo", name = `${close ? "Fechar" : "Abrir"} ${what}`;
      const hide = hs.length < (Number(b.getAttribute("data-min")) || 1);
      if (b.hidden !== hide) b.hidden = hide;
      if (b.getAttribute("tabindex") !== "-1") b.setAttribute("tabindex", "-1");
      if (b.getAttribute("data-estado") !== (close ? "fechar" : "abrir")) {
        b.setAttribute("data-estado", close ? "fechar" : "abrir");
        b.innerHTML = `${close ? CLOSE : OPEN}<span class="dt-l">${name}</span>`;
      }
      if (b.title !== name) b.title = name;
      // no cabeçalho de uma janela ou no título de um cartão (dt-rot), numa tela estreita, só o ícone: o nome vai para o leitor
      // de tela
      if ((b.classList.contains("dt-header") || b.classList.contains("dt-rot")) && b.getAttribute("aria-label") !== name) b.setAttribute("aria-label", name);
    }
  }
  // toca em cada título que precisa mudar; procura de novo a cada toque (um app que desenha a tela de novo troca os títulos).
  // quer: «abrir» ou «fechar» (o Ctrl+> e o Ctrl+< do keyboard-keys.js); sem ele, o que o botão diz
  async function toggle(b, wants) {
    const root = rootOf(b);
    // «^»: a janela do botão; um app que desenha a janela de novo a cada toque tira o botão dela, e a janela é achada de novo
    // pela posição entre as iguais
    const sel = b.getAttribute("data-escopo") || "";
    const at = sel[0] === "^" ? sel.slice(1) : "";
    const pos = at ? [...root.querySelectorAll(at)].indexOf(dialogOf(b, at)) : -1;
    const near = () => (!at ? null : b.isConnected ? dialogOf(b, at) : root.querySelectorAll(at)[pos] || null);
    const close = wants === "fechar" || wants === "abrir" ? wants === "fechar" : heads(b, root).some(isOpen);
    const everyOne = b.hasAttribute("data-todas");
    if (everyOne) await notify(root, true);
    const played = new Set();
    for (let n = 0; n < 400; n++) {
      const where = near();
      if (at && !where) break;
      const h = heads(b, root, where).find((x) => isOpen(x) === close && !played.has(x));
      if (!h) break;
      played.add(h);
      h.click();
    }
    if (everyOne) await notify(root, false);
    addLabels(root);
    setTimeout(() => addLabels(root), 80);
  }
  // data-todas: o app desenha as outras abas (liga) e volta (desliga); detail.espera, a promessa de quando terminou
  async function notify(root, turnsOn) {
    const ev = new CustomEvent("dobrartudo-todas", { detail: { liga: turnsOn, espera: null } });
    root.dispatchEvent(ev);
    if (ev.detail.espera) await ev.detail.espera;
  }
  const sights = new WeakSet();
  function watch(root, options = {}) {
    if (!root) return;
    if (options.janelas) ruleList.set(root, [...(ruleList.get(root) || []), ...options.janelas]);
    if (sights.has(root)) return addLabels(root);
    sights.add(root);
    let scheduled = false;
    const after = () => {
      if (scheduled) return;
      scheduled = true;
      requestAnimationFrame(() => {
        scheduled = false;
        addLabels(root);
      });
    };
    new MutationObserver(after).observe(root, { subtree: true, childList: true, attributes: true, attributeFilter: ["aria-expanded", "hidden"] });
    root.addEventListener("click", (e) => {
      const b = e.target && e.target.closest && e.target.closest(".fold-all-button");
      if (!b) return;
      e.preventDefault();
      toggle(b);
    });
    // hidden="until-found": ao usar Ctrl+F dentro de seção fechada, abre automaticamente sincronizando o estado
    root.addEventListener("beforematch", (e) => {
      const h = e.target && e.target.closest && e.target.closest(".folded")?.querySelector('[aria-expanded="false"]');
      if (h) h.click();
    });
    after();
  }
  window.dobrarTudo = { observar: watch, rotular: addLabels, alternar: toggle };
})();
