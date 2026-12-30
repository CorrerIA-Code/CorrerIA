/* Teclado no computador.

   Arquivo igual em todos os apps. Sem exportar nada: num app com módulos, `import "./keyboard-keys.js"`; numa página comum, <script
   src="keyboard-keys.js">. Os dois põem window.tecladoComputador, que cada app chama uma vez:

   tecladoComputador({ raiz: => document ou o shadowRoot, janelas: ".sheet, .leave-box", grupos: ".chip-row, .seg", adicionar: ".tab.fab" })

   O que faz, só com teclado de verdade (o celular não tem Tab nem setas):
   - Com uma janela aberta, o Tab fica dentro dela (a última aberta, a de cima): vai e volta entre os campos e os botões
   dela, nunca para a tela de trás nem para a barra lateral. Se o foco está fora (na tela de trás), o Tab entra na janela.
   - Os títulos que fecham e abrem (os cartões, os campos, os grupos, Filtros e Agrupar por) ficam fora do Tab: o app põe
   tabindex="-1" neles; aqui o Tab também pula o que tiver data-sem-tab.
   - O ‹ Voltar do alto de uma janela (o Esc faz o mesmo) e o Ver mais de uma lista («Ver mais (13)», «Mais 53») também
   ficam fora do Tab, em todos os apps: aqui eles ganham tabindex="-1" a cada Tab; o mouse e o dedo continuam iguais.
   - Nas escolhas em botões (Onde, Prazo, Quem faz, a cor…), o Tab para uma vez só no campo (na escolhida, ou na
   primeira) e vai para o que vem depois dele, também nas escolhas que são rádios (a cor, a Duração estimada) e fora de uma janela (lá, as outras opções do
   campo ganham tabindex="-1"); as setas andam entre as opções do campo, e o Enter ou o
   Espaço escolhe (num rádio, a seta já escolhe, como no navegador). A tela de trás não se mexe. Para o lado, a opção do lado (no fim da linha, a primeira da linha de
   baixo); para cima e para baixo, a opção
   da linha de cima ou de baixo, a mais perto na mesma coluna; sem linha ali, numa janela, o campo de antes ou o seguinte.
   - Busca com lista de resultados: a lista que o app marca com
   data-results, logo depois de um campo de busca (input type=search ou data-busca). No campo, a seta para baixo vai
   ao primeiro resultado; nos resultados, as setas sobem e descem (para cima no primeiro, volta ao campo), o Home e o
   End vão ao primeiro e ao último, e o Enter escolhe. O Tab pula os resultados: do campo ou de um resultado, vai para o
   que vem depois da lista (com o Shift, de um resultado volta ao campo). Com os resultados em vários cartões (um por
   grupo), o app marca cada um, e a seta passa de um para o outro. Numa linha com mais de um botão, as setas para os lados
   vão aos outros (o círculo de resolver, o lápis); o que abre a linha é o primeiro, ou o que tiver data-abre.
   - Atalhos: o F2 toca no Adicionar do app (a
   opção adicionar: o seletor do botão, ou uma função), com nenhuma janela aberta; o F4 toca no botão verde da janela de
   cima (o Salvar, o Adicionar: a opção principal, conferida pela cor verde) e, sem janela, no botão verde do cartão onde
   está o foco. Passando o mouse, os dois botões dizem a tecla («Salvar (F4)»). O F1 põe o foco no campo de busca da janela de cima ou, sem
   janela, no da tela (o da barra lateral só quando a tela não tem), com o texto já escolhido; sem busca, nada. O F3 toca no Conversar do alto (a opção conversar: o seletor, ou uma
   função), sem janela aberta. O Ctrl+> abre tudo e o Ctrl+< fecha tudo; o F6 faz o que o botão diz: o .fold-all-button da janela de
   cima ou, sem janela, o do cartão onde está o foco, senão o primeiro da tela.
   - A janela e a tela que abrem já com o cursor no campo são do accessibility.js, que recebe daqui as abas (a barra lateral, as abas das
   Configurações, a barra de baixo: a opção abas).
   - O contorno do foco só com o teclado: o jeito da
   última mexida fica no data-focus do <html> e do host do app (no Shadow DOM): «teclado» com o Tab e as teclas que andam
   (as setas, o Home, o End, o PageUp e o PageDown fora de um campo de texto), «ponteiro» com o mouse e o dedo. O CSS
   de cada app só desenha o contorno com data-focus="teclado": o foco que o app põe de volta depois de desenhar a tela
   (o mesmo botão, a linha) não mostra o contorno depois de um clique ou de um toque. */
(function () {
  if (typeof window === "undefined" || window.tecladoComputador) return;
  const FOCUSABLE = 'a[href], button:not([disabled]), input:not([disabled]):not([type="hidden"]), select:not([disabled]), textarea:not([disabled]), [tabindex]';
  const ARROWS = { ArrowLeft: -1, ArrowUp: -1, ArrowRight: 1, ArrowDown: 1, Home: -Infinity, End: Infinity };
  // o botão da ação principal (o Salvar, o Adicionar): o verde de todos os apps
  const MAIN = ".btn.primary, .btn.pri, .leave-save, [data-principal]";
  const GREEN = "rgb(26, 127, 55)";
  const CARD_ITEM = "form, section, .panel, .card, .sec, [role=dialog]";
  // o Conversar do alto (o balão), em todos os apps
  const TALK = 'button[aria-label^="Conversar"], [data-conversar]';
  // as abas: as linhas da barra lateral (data-caminho), as abas das Configurações e das telas, a barra de baixo
  const TABS = "[data-caminho], [role=tab], .tabs > button, .tabbar > button, #nav button";
  // a barra lateral: a busca dela não é a da tela
  const LATERAL = "nav, aside, .side, #side, #sidebar";
  // fora do Tab: o Ver mais de uma lista (o texto do botão) e, numa janela, o ‹ Voltar do alto dela
  const SEE_MORE = /^\s*(?:(?:ver|mostrar) (?:mais|menos)\b|mais \d+\s*$)/i;
  const GO_BACK = '[aria-label="Voltar"], [data-voltar]';
  // a opção escolhida de um campo de escolhas
  const chosen = (x) => x.checked === true || x.classList.contains("on") || x.getAttribute("aria-checked") === "true" || x.getAttribute("aria-pressed") === "true" || x.getAttribute("aria-selected") === "true";
  // o campo de um rádio sem um campo de escolhas em volta: o menor que tem todos os rádios de mesmo nome
  function radioHome(el) {
    if (!el.name) return null;
    const r = el.getRootNode();
    const siblings = [...r.querySelectorAll('input[type="radio"]')].filter((x) => x.name === el.name && x.form === el.form);
    let g = el.parentElement;
    while (g && !siblings.every((x) => g.contains(x))) g = g.parentElement;
    return g;
  }

  // o elemento com o foco, também dentro do Shadow DOM
  function active() {
    let a = document.activeElement;
    while (a && a.shadowRoot && a.shadowRoot.activeElement) a = a.shadowRoot.activeElement;
    return a;
  }
  const visible = (el) => !!el && el.getClientRects().length > 0 && getComputedStyle(el).visibility !== "hidden";
  function focusables(box) {
    return [...box.querySelectorAll(FOCUSABLE)].filter((el) => el.tabIndex >= 0 && !el.hasAttribute("data-sem-tab") && !el.closest("[inert]") && visible(el));
  }
  // a janela de cima: a última visível na ordem da página
  function topDialog(root, sel) {
    if (!root || !sel) return null;
    const itemList = [...root.querySelectorAll(sel)].filter(visible);
    return itemList.length ? itemList[itemList.length - 1] : null;
  }
  const inside = (box, el) => {
    for (let n = el; n; n = n.parentNode || n.host) if (n === box) return true;
    return false;
  };
  // uma caixa de seleção do select-sheet.js aberta cuida das teclas dela
  const openSelection = () => !!document.querySelector(".ss-wrap");
  // um campo onde as setas andam no texto (não mudam o jeito de mexer)
  const isWriting = (el) => !!el && !!el.matches && el.matches('textarea, [contenteditable]:not([contenteditable="false"]), input:not([type="checkbox"]):not([type="radio"]):not([type="button"]):not([type="submit"]):not([type="reset"]):not([type="range"]):not([type="color"]):not([type="file"])');

  let focusRoot = null;
  const markFocus = (mode) => {
    const r = focusRoot ? focusRoot() : null;
    for (const el of [document.documentElement, r && r.host]) if (el && el.getAttribute("data-focus") !== mode) el.setAttribute("data-focus", mode);
  };

  window.tecladoComputador = function (op) {
    const o = Object.assign({ raiz: () => document, janelas: "", grupos: ".chip-row, .seg, [role=radiogroup], [role=group]", adicionar: "", principal: MAIN, resultados: "[data-results]", conversar: TALK, abas: TABS }, op || {});
    focusRoot = o.raiz;
    const offs = [];
    // o que a tela diz ao leitor de tela e a linha que se move pelo teclado (accessibility.js); antes das teclas daqui
    const stopAccessibility = window.accessibility ? window.accessibility.start(o) : null;
    if (stopAccessibility) offs.push(stopAccessibility);
    const on = (target, ev, fn, cap = true) => {
      if (!target || !target.addEventListener) return;
      target.addEventListener(ev, fn, cap);
      offs.push(() => target.removeEventListener(ev, fn, cap));
    };
    // o jeito da última mexida (o contorno do foco só com o teclado): no <html> e no host do app (uma única inscrição por página)
    if (!window.__teclasFoco) {
      window.__teclasFoco = true;
      window.addEventListener("pointerdown", () => markFocus("ponteiro"), true);
    }
    on(
      window,
      "keydown",
      (e) => {
        if (e.key === "Tab" || (/^(Arrow|Page)|^(Home|End)$/.test(e.key) && !isWriting(active()))) markFocus("teclado");
      },
      true,
    );
    // a busca e a lista de resultados dela, na mesma janela (ou na tela): a busca de uma lista é a última antes dela
    const isFind = (el) => !!el && !!el.matches && el.matches('input[type="search"], input[data-busca], [data-busca] input');
    const homeOf = (el) => (o.janelas && el.closest && el.closest(o.janelas)) || o.raiz();
    // (a da barra lateral só serve às listas da barra)
    const searchOf = (itemList) => {
      const home = homeOf(itemList);
      const side = itemList.closest(LATERAL);
      const cs = home ? [...home.querySelectorAll('input[type="search"], input[data-busca], [data-busca] input')].filter((c) => visible(c) && c.closest(LATERAL) === side && c.compareDocumentPosition(itemList) & Node.DOCUMENT_POSITION_FOLLOWING) : [];
      return cs.length ? cs[cs.length - 1] : null;
    };
    // as linhas da lista (li, [role=option], tr ou o que o app marca com data-resultado); o resto dela (o Selecionar, o
    // Agrupar por, os títulos dos grupos) fica como está
    const ROW = "li, [role=listitem], [role=option], tr, [data-resultado]";
    const inRows = (itemList) => [...itemList.querySelectorAll(FOCUSABLE)].filter((el) => !!el.closest(ROW) && inside(itemList, el.closest(ROW)) && !el.matches("input, select, textarea"));
    // os botões e links das linhas que as setas alcançam; o que já era tabindex=-1 (um título que fecha) fica de fora
    const reaches = (itemList) => inRows(itemList).filter((el) => !el.disabled && visible(el) && (el.tabIndex >= 0 || el.hasAttribute("data-res")));
    // um resultado por linha (o data-abre, ou o primeiro botão ou link dela), na ordem da tela
    const itemsOf = (itemList) => {
      const rows = new Map();
      for (const el of reaches(itemList)) {
        const row = el.closest(ROW);
        if (!rows.has(row) || (el.hasAttribute("data-abre") && !rows.get(row).hasAttribute("data-abre"))) rows.set(row, el);
      }
      return [...rows.values()];
    };
    // os resultados de um campo: os das listas marcadas que têm nele a busca mais perto (um cartão por grupo), senão os da
    // primeira lista depois dele
    const resultsOf = (field) => {
      const home = homeOf(field);
      const allLists = home ? [...home.querySelectorAll(o.resultados)].filter((l) => field.compareDocumentPosition(l) & Node.DOCUMENT_POSITION_FOLLOWING) : [];
      const L = [...new Set(allLists.filter((l) => searchOf(l) === field).flatMap(itemsOf))];
      if (L.length) return L;
      const another = allLists.find((l) => itemsOf(l).length);
      return another ? itemsOf(another) : [];
    };
    // fora do Tab: os resultados ganham tabindex=-1 (as setas ainda os alcançam; o data-res guarda o de antes); também o
    // Ver mais e o ‹ Voltar de uma janela. Sem a busca à vista (uma lista de um item só), a lista é uma lista comum
    const removeFromTab = () => {
      const root = o.raiz();
      if (!root) return;
      for (const l of root.querySelectorAll(o.resultados)) {
        const search = searchOf(l);
        for (const el of inRows(l)) {
          if (search && el.tabIndex >= 0) {
            el.setAttribute("data-res", el.getAttribute("tabindex") || "");
            el.tabIndex = -1;
          } else if (!search && el.hasAttribute("data-res")) {
            const before = el.getAttribute("data-res");
            if (before) el.setAttribute("tabindex", before);
            else el.removeAttribute("tabindex");
            el.removeAttribute("data-res");
          }
        }
      }
      for (const el of root.querySelectorAll("button, a[href], [role=button]")) {
        if (el.tabIndex < 0) continue;
        if (SEE_MORE.test(el.textContent || "") || (o.janelas && el.matches(GO_BACK) && el.closest(o.janelas))) el.tabIndex = -1;
      }
    };
    // o campo de escolhas de um botão ou de um rádio
    const group = (el) => {
      if (el.matches('input[type="radio"]')) return el.closest(o.grupos) || radioHome(el);
      return el.matches("button, [role=radio]") ? el.closest(o.grupos) : null;
    };
    // as opções do campo: os rádios de mesmo nome, ou os botões do campo
    const members = (g, a) => (a && a.matches && a.matches('input[type="radio"]')
      ? [...g.querySelectorAll('input[type="radio"]')].filter((x) => !x.disabled && x.name === a.name && visible(x))
      : [...g.querySelectorAll("button:not([disabled]), [role=radio], [role=tab]")].filter((x) => visible(x) && x.closest(o.grupos) === g));
    // fora de uma janela, o Tab é o do navegador: em cada campo de escolhas fica uma parada só (a do foco, a escolhida ou a
    // primeira) e as outras ganham tabindex=-1 (data-rod guarda o de antes); os rádios o navegador já agrupa
    const rotation = (a) => {
      const root = o.raiz();
      if (!root) return;
      for (const g of root.querySelectorAll(o.grupos)) {
        const bts = [...g.querySelectorAll("button, [role=radio]")].filter((x) => x.closest(o.grupos) === g && !x.disabled && (x.tabIndex >= 0 || x.hasAttribute("data-rod")));
        if (bts.length < 2) continue;
        const stays = bts.includes(a) ? a : bts.find(chosen) || bts[0];
        for (const x of bts) {
          if (x === stays) {
            if (!x.hasAttribute("data-rod")) continue;
            const before = x.getAttribute("data-rod");
            if (before) x.setAttribute("tabindex", before);
            else x.removeAttribute("tabindex");
            x.removeAttribute("data-rod");
          } else if (!x.hasAttribute("data-rod")) {
            x.setAttribute("data-rod", x.getAttribute("tabindex") || "");
            x.tabIndex = -1;
          }
        }
      }
    };
    // o F2: o botão do Adicionar (o que está à vista; senão, o da barra escondida no computador)
    const addButton = () => {
      if (!o.adicionar || typeof o.adicionar !== "string") return null;
      const root = o.raiz();
      const allItems = root ? [...root.querySelectorAll(o.adicionar)].filter((b) => !b.disabled) : [];
      return allItems.find(visible) || allItems[0] || null;
    };
    // o F4: o botão verde da janela de cima ou, sem janela, o do cartão onde está o foco
    const mainButton = () => {
      const root = o.raiz();
      let where = topDialog(root, o.janelas);
      if (!where) {
        const a = active();
        where = a && a.closest && a !== document.body ? a.closest(CARD_ITEM) : null;
        if (!where || !inside(root, where)) return null;
      }
      const bts = [...where.querySelectorAll(o.principal)].filter((b) => !b.disabled && b.getAttribute("aria-disabled") !== "true" && !b.closest("[inert]") && visible(b));
      const greens = bts.filter((b) => getComputedStyle(b).backgroundColor === GREEN);
      return greens[greens.length - 1] || (where.matches(o.janelas || ":not(*)") ? bts[bts.length - 1] : null) || null;
    };
    // o F1: o campo de busca da janela de cima ou, sem janela, o da tela à vista (antes o da tela que o da barra lateral)
    const SEARCHES = 'input[type="search"], input[data-busca], [data-busca] input';
    const searchesIn = (where) => (where ? [...where.querySelectorAll(SEARCHES)].filter((c) => !c.disabled && !c.closest("[inert]") && visible(c)) : []);
    const searchField = () => {
      const root = o.raiz();
      const cs = searchesIn(topDialog(root, o.janelas) || root);
      return cs.find((c) => !c.closest(LATERAL)) || cs[0] || null;
    };
    // o F3: o Conversar à vista (o da barra escondida também serve)
    const talkButton = () => {
      if (!o.conversar || typeof o.conversar !== "string") return null;
      const root = o.raiz();
      const allItems = root ? [...root.querySelectorAll(o.conversar)].filter((b) => !b.disabled && !b.closest("[inert]")) : [];
      return allItems.find(visible) || null;
    };
    // o Ctrl+>, o Ctrl+< e o F6: o Abrir tudo e Fechar tudo da janela de cima ou, sem janela, o do cartão do foco ou o
    // primeiro da tela (o da barra lateral por último)
    const foldButton = () => {
      const root = o.raiz();
      const box = topDialog(root, o.janelas);
      const where = box || root;
      const bs = where ? [...where.querySelectorAll(".fold-all-button")].filter((b) => !b.hidden && !b.disabled && !b.closest("[inert]") && visible(b)) : [];
      if (!bs.length) return null;
      const a = active();
      const card = !box && a && a.closest && a !== document.body ? a.closest(CARD_ITEM) : null;
      return (card && bs.find((b) => inside(card, b))) || bs.find((b) => !b.closest(LATERAL)) || bs[0];
    };
    const hint = (b, keyName) => {
      const name = (b.getAttribute("aria-label") || b.textContent || "").replace(/\s+/g, " ").trim();
      const t = name ? `${name} (${keyName})` : keyName;
      if (b.title !== t) b.title = t;
    };
    on(
      window,
      "pointerover",
      (e) => {
        if (e.pointerType && e.pointerType !== "mouse") return;
        const field = (e.composedPath ? e.composedPath() : [e.target]).find((x) => x instanceof Element && x.matches("input") && isFind(x));
        if (field) return field === searchField() && hint(field, "F1");
        const b = (e.composedPath ? e.composedPath() : [e.target]).find((x) => x instanceof Element && x.matches("button, a[href], [role=button]"));
        if (!b) return;
        if (b === addButton()) hint(b, "F2");
        else if (b === mainButton()) hint(b, "F4");
        else if (b === talkButton()) hint(b, "F3");
        else if (b.matches(".fold-all-button") && b === foldButton()) hint(b, b.getAttribute("data-estado") === "fechar" ? "F6 ou Ctrl+<" : "F6 ou Ctrl+>");
      },
      true,
    );
    on(
      window,
      "keydown",
      (e) => {
        if (e.defaultPrevented || e.altKey || openSelection()) return;
        // o Ctrl+> e o Ctrl+< (o ponto e a vírgula, com ou sem o Shift)
        if (e.ctrlKey || e.metaKey) {
          const wants = e.key === ">" || e.code === "Period" ? "abrir" : e.key === "<" || e.code === "Comma" ? "fechar" : "";
          if (!wants || e.repeat) return;
          const b = foldButton();
          if (!b || !window.dobrarTudo) return;
          e.preventDefault();
          e.stopPropagation();
          window.dobrarTudo.alternar(b, wants);
          return;
        }
        const root = o.raiz();
        const box = topDialog(root, o.janelas);
        const a = active();
        if (e.key === "F6") {
          const b = e.shiftKey || e.repeat ? null : foldButton();
          if (!b) return;
          e.preventDefault();
          e.stopPropagation();
          b.click();
          return;
        }
        if (e.key === "F3") {
          if (e.shiftKey || e.repeat || box || !o.conversar) return;
          const b = typeof o.conversar === "function" ? null : talkButton();
          if (typeof o.conversar !== "function" && !b) return;
          e.preventDefault();
          e.stopPropagation();
          if (b) b.click();
          else o.conversar();
          return;
        }
        if (e.key === "F1") {
          const c = e.shiftKey || e.repeat ? null : searchField();
          if (!c) return;
          e.preventDefault();
          e.stopPropagation();
          markFocus("teclado");
          c.focus();
          c.select?.();
          return;
        }
        if (e.key === "F2" || e.key === "F4") {
          if (e.shiftKey || e.repeat) return;
          if (e.key === "F2") {
            if (box || !o.adicionar) return;
            e.preventDefault();
            if (typeof o.adicionar === "function") o.adicionar();
            else { const b = addButton(); if (b) b.click(); }
            return;
          }
          const b = mainButton();
          if (!b) return;
          e.preventDefault();
          e.stopPropagation();
          // o campo com o foco entrega o que foi escrito (o change) antes do toque
          if (a && a !== b && a.matches && a.matches("input, textarea, select, [contenteditable]")) a.blur();
          setTimeout(() => { const c = mainButton() || b; if (c.isConnected) c.click(); }, 0);
          return;
        }
        // uma parada por campo de escolhas (a escolhida, ou a primeira); dentro dele, as setas
        // a próxima parada do Tab na janela (para trás com volta), o mesmo que o Tab; sem a ronda (as setas), não passa
        // do fim para o começo
        const stopAt = (back, round = true, src = a) => {
          const seenItems = new Set();
          const L = [];
          for (const el of focusables(box)) {
            const g = group(el);
            if (!g) { L.push(el); continue; }
            if (seenItems.has(g)) continue;
            seenItems.add(g);
            const bts = focusables(g).filter((x) => group(x) === g);
            L.push(bts.find(chosen) || bts[0] || el);
          }
          if (!L.length) return null;
          const ga = inside(box, src) ? group(src) : null;
          let i = ga ? L.findIndex((x) => group(x) === ga) : L.indexOf(src);
          if (i < 0 && !inside(box, src)) i = back ? 0 : -1;
          if (!round && (back ? i <= 0 : i >= L.length - 1)) return null;
          return back ? L[(i <= 0 ? L.length : i) - 1] : L[(i + 1) % L.length];
        };
        // o resultado onde está o foco, e a lista dele
        const inList = a && a.closest && a.closest(ROW) ? a.closest(o.resultados) : null;
        if (e.key === "Tab") {
          removeFromTab();
          if (inList) {
            // de um resultado: com o Shift, o campo de busca; sem, o que vem depois da lista (o mesmo que o Tab do campo)
            const field = searchOf(inList);
            if (e.shiftKey && field) { e.preventDefault(); field.focus(); return; }
            if (!box) return;
            const nxt = stopAt(false, true, field || a);
            if (!nxt) return;
            e.preventDefault();
            nxt.focus();
            return;
          }
          if (!box) { rotation(a); return; }
          const nxt = stopAt(e.shiftKey);
          if (!nxt) return;
          e.preventDefault();
          nxt.focus();
          return;
        }
        if (!(e.key in ARROWS) || !a || !a.closest) return;
        // a busca e os resultados: para baixo no campo, o primeiro; nos resultados, para cima e para baixo
        if (e.key === "ArrowDown" && isFind(a)) {
          const L = resultsOf(a);
          if (!L.length) return;
          removeFromTab();
          e.preventDefault();
          e.stopPropagation();
          markFocus("teclado"); // do campo de busca à lista: agora é o teclado que anda
          L[0].focus();
          return;
        }
        if (inList && (e.key === "ArrowUp" || e.key === "ArrowDown" || e.key === "Home" || e.key === "End")) {
          const row = a.closest(ROW);
          const ofRow = (x) => x.closest(ROW) === row;
          const field = searchOf(inList);
          const allItems = field ? resultsOf(field) : [];
          const L = allItems.some(ofRow) ? allItems : itemsOf(inList);
          const i = L.findIndex(ofRow);
          if (i < 0) return;
          e.preventDefault();
          e.stopPropagation();
          if (e.key === "Home") L[0].focus();
          else if (e.key === "End") L[L.length - 1].focus();
          else if (e.key === "ArrowDown") L[Math.min(L.length - 1, i + 1)].focus();
          else if (i > 0) L[i - 1].focus();
          else if (field) field.focus();
          return;
        }
        if (a.matches('input:not([type="checkbox"]):not([type="radio"]), textarea, select, [contenteditable]')) return;
        const g = group(a) || a.closest(o.grupos);
        // para os lados, os outros botões da mesma linha (o Tab passa por fora da lista)
        if (inList && !g) {
          const B = reaches(inList).filter((x) => x.closest(ROW) === a.closest(ROW));
          const goes = B.includes(a) && B[B.indexOf(a) + ARROWS[e.key]];
          if (!goes) return;
          e.preventDefault();
          e.stopPropagation();
          goes.focus();
          return;
        }
        if (!g || (box && !inside(box, g))) return;
        const L = members(g, a);
        const i = L.indexOf(a);
        if (i < 0 || L.length < 2) return;
        // num rádio, a seta já escolhe (como no navegador)
        const goTo = (x) => { x.focus(); if (x.matches('input[type="radio"]') && !x.checked) x.click(); };
        if (e.key === "ArrowUp" || e.key === "ArrowDown") {
          // a linha de cima ou de baixo: a opção mais perto na mesma coluna
          const low = e.key === "ArrowDown";
          const r = a.getBoundingClientRect();
          const cy = r.top + r.height / 2;
          const cx = r.left + r.width / 2;
          const middle = (x) => { const q = x.getBoundingClientRect(); return [q.left + q.width / 2, q.top + q.height / 2]; };
          const otherOnes = L.filter((x) => x !== a).map((x) => [x, ...middle(x)]).filter(([, , y]) => (low ? y > cy + r.height / 2 : y < cy - r.height / 2));
          if (otherOnes.length) {
            const targetY = low ? Math.min(...otherOnes.map((v) => v[2])) : Math.max(...otherOnes.map((v) => v[2]));
            const row = otherOnes.filter((v) => Math.abs(v[2] - targetY) < r.height / 2);
            row.sort((u, v) => Math.abs(u[1] - cx) - Math.abs(v[1] - cx));
            e.preventDefault();
            e.stopPropagation();
            goTo(row[0][0]);
            return;
          }
          // sem linha ali: numa janela, o campo de antes ou o seguinte; fora dela, a página rola como sempre
          if (!box) return;
          const nxt = stopAt(!low, false);
          e.preventDefault();
          e.stopPropagation();
          if (nxt) nxt.focus();
          return;
        }
        e.preventDefault();
        e.stopPropagation();
        const d = ARROWS[e.key];
        const j = d === -Infinity ? 0 : d === Infinity ? L.length - 1 : Math.max(0, Math.min(L.length - 1, i + d));
        goTo(L[j]);
      },
      true,
    );

    // Fora da tela, as animações param: o CSS de cada app usa o data-offscreen que o content-visibility: auto avisa
    const bindRoot = (ev, fn, cap = true) => {
      on(window, ev, fn, cap);
      const r = o.raiz();
      if (r && r !== document) on(r, ev, fn, cap);
    };
    bindRoot("contentvisibilityautostatechange", (e) => {
      const t = e.target;
      if (t && t.setAttribute) t.setAttribute("data-offscreen", e.skipped ? "true" : "false");
    }, true);

    // O termo procurado fica marcado na lista (sem mexer no texto). Espera 150 ms sem tecla. Enquanto há um termo, a tela que
    // se desenha de novo (um dado que chega, a leitura de cada minuto) é marcada outra vez no mesmo quadro; o campo que
    // esvazia (o X, o Limpar) ou some (a janela que fecha) tira a marca. Nos apps em Lit (realce: false), quem marca é o
    // app, depois de desenhar a lista.
    let highlightT = 0;
    let boardHighlight = 0;
    let fieldHighlight = null;
    let highlightQ = "";
    const highlightObs = o.realce !== false && typeof MutationObserver === "function" && typeof requestAnimationFrame === "function"
      ? new MutationObserver(() => { if (!highlightT && !boardHighlight) boardHighlight = requestAnimationFrame(() => redoHighlight()); })
      : null;
    const redoHighlight = (onlyIfChanged) => {
      highlightT = boardHighlight = 0;
      const root = o.raiz();
      // a tela desenhada de novo traz outro campo no lugar do que a pessoa usou: o do mesmo id ou, sem ele, o da tela
      if (fieldHighlight && !fieldHighlight.isConnected) fieldHighlight = (fieldHighlight.id && root && [...root.querySelectorAll(SEARCHES)].find((c) => c.id === fieldHighlight.id)) || searchField();
      const q = fieldHighlight && visible(fieldHighlight) ? fieldHighlight.value || "" : "";
      if (onlyIfChanged && q === highlightQ) return;
      highlightQ = q;
      highlightSearch(root, q);
      if (!highlightObs) return;
      highlightObs.disconnect();
      if (q.trim() && root) highlightObs.observe(root, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ["hidden"] });
    };
    const refreshSearch = (e) => {
      if (o.realce === false || !isFind(e.target)) return;
      fieldHighlight = e.target;
      clearTimeout(highlightT);
      highlightT = setTimeout(() => redoHighlight(true), 150);
    };
    bindRoot("input", refreshSearch, true);
    bindRoot("search", refreshSearch, true);

    // closedby="any" onde o navegador ainda não tem: o toque fora da janela passa pelo cancel, e a pergunta de salvar vale
    let wentDown = null; // onde o toque começou: selecionar um texto e soltar fora da janela não a fecha
    bindRoot("pointerdown", (e) => { wentDown = e.target; }, true);
    bindRoot("click", (e) => {
      if (e.defaultPrevented || (typeof HTMLDialogElement !== "undefined" && "closedBy" in HTMLDialogElement.prototype)) return;
      const dlg = e.target;
      if (!dlg || dlg.localName !== "dialog" || !dlg.open || dlg.getAttribute("closedby") !== "any" || (wentDown && wentDown !== dlg)) return;
      const rect = dlg.getBoundingClientRect();
      const inside = rect.top <= e.clientY && e.clientY <= rect.top + rect.height && rect.left <= e.clientX && e.clientX <= rect.left + rect.width;
      if (!inside) {
        const cancelEv = typeof CustomEvent === "function" ? new CustomEvent("cancel", { cancelable: true }) : null;
        if (!cancelEv || dlg.dispatchEvent?.(cancelEv) !== false) dlg.close?.();
      }
    }, false);

    const stopScrolling = watchScroll(o.raiz());
    return () => {
      if (focusRoot === o.raiz) focusRoot = null;
      for (const off of offs) off();
      offs.length = 0;
      clearTimeout(highlightT);
      highlightObs?.disconnect();
      stopScrolling?.();
    };
  };

  // O «Ir para o começo» e a barra fina do quanto a tela já rolou: nos apps em Lit, dentro do <main> do Shadow DOM;
  // nas páginas comuns, no <body>. O botão aparece depois de rolar, tem 44 px e some com uma janela aberta; o toque leva ao começo e põe o foco no
  // título da tela. Na Conversa com a IA: com a lista das mensagens à vista na mesma rolagem (o app marca com data-rolagem="fim"), o botão é o «Ir
  // para o fim»: a seta para baixo, aparece quando a pessoa sobe (mais de LONGE px do fim) e leva à última mensagem; fica no meio da lista, logo
  // acima da caixa de escrever (data-rolagem-pe). Nos apps em Lit, o <main> chega depois (o ResolvIA não desenha nada antes de ligar ao Home
  // Assistant) ou é trocado (o «Abrindo…» da CronologIA e do MemorIA vira outro <main>): o botão e a barra vão sempre para o <main> de agora.
  function watchScroll(root) {
    if (!(root && root.host)) return startScrollUI(root);
    let main = null;
    let stop = null;
    const view = () => {
      const m = root.querySelector?.("main") || null;
      if (m === main) return;
      stop?.();
      stop = null;
      main = m;
      if (m) stop = startScrollUI(root);
    };
    const mo = typeof MutationObserver === "function" ? new MutationObserver(view) : null;
    mo?.observe(root, { childList: true, subtree: true });
    view();
    return () => {
      mo?.disconnect?.();
      stop?.();
    };
  }
  const ARROW_UP = "M12 19V5M5 12l7-7 7 7";
  const ARROW_DOWN = "M12 5v14M19 12l-7 7-7-7";
  const FAR = 160;
  function startScrollUI(root) {
    const isShadow = !!(root && root.host);
    const scroller = isShadow ? root.querySelector?.("main") : null;
    if (isShadow && !scroller) return () => {};
    const styleParent = isShadow ? root : document.head;
    const hostParent = isShadow ? scroller : document.body;
    if (!hostParent || !styleParent || (isShadow ? root.querySelector?.("#mwg-scroll-css") : document.getElementById?.("mwg-scroll-css"))) return () => {};
    const st = document.createElement("style");
    st.id = "mwg-scroll-css";
    const mkSvg = (t) => (document.createElementNS ? document.createElementNS("http://www.w3.org/2000/svg", t) : document.createElement(t));
    const button = (background, text) => `.mwg-top{position:fixed;right:16px;bottom:var(--mwg-bottom,calc(16px + env(safe-area-inset-bottom,0px)));z-index:25;width:44px;height:44px;border-radius:50%;border:1px solid color-mix(in srgb,currentColor 16%,${background});background:${background};color:${text};box-shadow:0 4px 16px rgba(0,0,0,.16);display:grid;place-items:center;cursor:pointer;visibility:hidden;opacity:0;pointer-events:none;translate:0 12px;transition:visibility .22s,opacity .22s ease,translate .22s ease}`;
    const common = [
      ".mwg-top svg{width:20px;height:20px;fill:none;stroke:currentColor;stroke-width:2.2;stroke-linecap:round;stroke-linejoin:round}",
      "@media (min-width:900px){.mwg-top{bottom:var(--mwg-bottom,24px);right:24px}}",
      "@media (prefers-reduced-motion:reduce){.mwg-top{transition:none}}",
    ];
    // na Conversa: o lugar (no meio da lista, acima da caixa de escrever) e só longe do fim
    const end = (e) => [
      `${e}[data-scroll-mode='fim'] .mwg-top{left:calc(var(--mwg-end-x,50%) - 22px);right:auto;bottom:var(--mwg-end-y,24px)}`,
      `${e}[data-scroll-mode='fim']:not([data-far='1']) .mwg-top{visibility:hidden;opacity:0;pointer-events:none;translate:0 12px}`,
      `${e}[data-scroll-mode='fim'][data-far='1'] .mwg-top{visibility:visible;opacity:1;pointer-events:auto;translate:0 0}`,
    ];
    st.textContent = isShadow
      ? [
          ".mwg-progress{position:sticky;left:0;top:0;width:100%;height:2.5px;margin-bottom:-2.5px;pointer-events:none;z-index:20;transform-origin:0 50%;transform:scaleX(0);background:var(--rv-accent,#1a7f37)}",
          "@media (prefers-reduced-motion:no-preference){@supports (animation-timeline:scroll()){@keyframes mwg-grow{from{transform:scaleX(0)}to{transform:scaleX(1)}}.mwg-progress{animation:mwg-grow auto linear both;animation-timeline:scroll(nearest block)}}}",
          ".mwg-sentinel{height:0;width:0;visibility:hidden;pointer-events:none}",
          button("var(--rv-surface,#fff)", "var(--rv-text,#111)"),
          ...common,
          ".mwg-top:focus-visible{outline:2px solid var(--rv-accent,#1a7f37);outline-offset:2px}",
          "main[data-scrolled='1'] .mwg-top{visibility:visible;opacity:1;pointer-events:auto;translate:0 0}",
          ...end("main"),
          ".root:has(.sheet,.leave-box,dialog[open]) .mwg-top{visibility:hidden!important;opacity:0!important;pointer-events:none!important}",
        ].join("\n")
      : [
          ".mwg-progress{position:fixed;left:0;top:0;width:100%;height:2.5px;pointer-events:none;z-index:28;transform-origin:0 50%;transform:scaleX(0);background:var(--a,var(--accent,var(--green,#1a7f37)))}",
          "@media (prefers-reduced-motion:no-preference){@supports (animation-timeline:scroll()){@keyframes mwg-grow{from{transform:scaleX(0)}to{transform:scaleX(1)}}.mwg-progress{animation:mwg-grow auto linear both;animation-timeline:scroll(root block)}}}",
          "html{container-type:scroll-state}",
          ".mwg-sentinel{position:absolute;top:0;left:0;width:0;height:0;visibility:hidden;pointer-events:none}",
          button("var(--surface,var(--card,#fff))", "var(--ink,var(--text,#111))"),
          ...common,
          ".mwg-top:focus-visible{outline:2px solid var(--a,var(--accent,#1a7f37));outline-offset:2px}",
          "html[data-scrolled='1'] .mwg-top{visibility:visible;opacity:1;pointer-events:auto;translate:0 0}",
          "@supports (container-type:scroll-state){@container scroll-state(scrollable:top){.mwg-top{visibility:visible;opacity:1;pointer-events:auto;translate:0 0}}}",
          ...end("html"),
          "body:has(dialog[open],.veil,.page-sheet.on,.chat.on,.window:not([hidden]),.window-backdrop:not([hidden]),.leave-backdrop:not([hidden])) .mwg-top{visibility:hidden!important;opacity:0!important;pointer-events:none!important}",
        ].join("\n");
    styleParent.appendChild(st);
    const prog = document.createElement("div");
    prog.className = "mwg-progress";
    prog.setAttribute("aria-hidden", "true");
    const sent = document.createElement("div");
    sent.className = "mwg-sentinel";
    sent.setAttribute("aria-hidden", "true");
    hostParent.insertBefore(sent, hostParent.firstChild || null);
    hostParent.insertBefore(prog, sent);
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "mwg-top";
    btn.setAttribute("aria-label", "Ir para o começo");
    btn.setAttribute("title", "Ir para o começo");
    const svg = mkSvg("svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("aria-hidden", "true");
    const path = mkSvg("path");
    path.setAttribute("d", ARROW_UP);
    svg.appendChild(path);
    btn.appendChild(svg);
    const scrollTarget = isShadow ? scroller : window;
    const targetState = isShadow ? scroller : document.documentElement;
    const base = isShadow ? scroller : document;
    // a Conversa à vista (a lista das mensagens), ou null
    let conversation = null;
    // para onde vai o foco: o título da tela (na Conversa, a lista); sem ele, o <main>
    const destination = () => conversation || base.querySelector?.('h1, [role="heading"][aria-level="1"]') || (isShadow ? scroller : document.querySelector?.('main, [role="main"], #view')) || null;
    const focusOn = (dest) => {
      if (!dest) return;
      if (!dest.hasAttribute?.("tabindex")) dest.setAttribute("tabindex", "-1");
      dest.focus?.({ preventScroll: true });
    };
    // quanto falta para o fim da rolagem; a lista da Conversa que rola dentro dela (a Conversa do CorrerIA no computador)
    // é a rolagem dela
    const scrollsAlone = (l) => !!l && (l.scrollHeight || 0) > (l.clientHeight || 0) + 1 && /auto|scroll/.test(String(getComputedStyle(l).overflowY));
    const scrolling = () => (isShadow ? scroller : document.scrollingElement || document.documentElement);
    const missing = () => {
      if (scrollsAlone(conversation)) return conversation.scrollHeight - (conversation.scrollTop || 0) - conversation.clientHeight;
      const el = scrolling();
      const top = isShadow ? el.scrollTop || 0 : window.scrollY || 0;
      return (el.scrollHeight || 0) - top - ((isShadow ? el.clientHeight : window.innerHeight) || 0);
    };
    // o lugar embaixo: logo acima da barra de baixo do app (nos apps em Lit, a barra vem depois do <main> que rola: o que sobra embaixo dele; nos
    // outros, o elemento fixo que encosta no fim da tela, no meio dela), e acima da barra presa no fim da lista (a do Selecionar: a seta cobria o
    // Alterar); sem barra, 0, e o botão fica no fim da tela; a conta que dá erro (uma página que troca o elementFromPoint ou o getComputedStyle),
    // null: o botão fica onde estava
    const bottomBar = () => {
      try {
        return overStuck(measureBar());
      } catch {
        return null;
      }
    };
    const measureBar = () => {
      const h = window.innerHeight || 0;
      const w = window.innerWidth || 0;
      if (!h || !w) return 0;
      if (isShadow) {
        const r = scroller.getBoundingClientRect?.();
        return r && r.height ? Math.max(0, Math.round(h - r.bottom)) : 0;
      }
      if (typeof getComputedStyle !== "function") return 0;
      for (let n = document.elementFromPoint?.(Math.round(w / 2), h - 2); n && n.nodeType === 1 && n !== document.body && n !== document.documentElement; n = n.parentElement) {
        if (!/fixed|sticky/.test(String(getComputedStyle(n).position))) continue;
        const r = n.getBoundingClientRect();
        if (r.height > 0 && r.height < h * 0.4 && r.bottom >= h - 4) return Math.max(0, Math.round(h - r.top));
      }
      return 0;
    };
    // o elemento preso no fim (sticky, com o bottom) que passa por baixo da seta, em três alturas dela: a seta vai para
    // cima dele. Só o sticky: a mensagem que aparece e some (fixed) não mexe a seta
    const stuckOn = (x, y, h) => {
      for (const e of (isShadow ? root : document).elementsFromPoint?.(x, y) || []) {
        if (e === btn || btn.contains?.(e)) continue;
        for (let n = e; n && n.nodeType === 1 && n !== scroller && n !== document.body; n = n.parentElement) {
          const s = getComputedStyle(n);
          if (s.position !== "sticky" || !s.bottom || s.bottom === "auto") continue;
          const r = n.getBoundingClientRect();
          if (r.height > 0 && r.height < h * 0.4) return r.top;
        }
      }
      return null;
    };
    const overStuck = (low) => {
      const h = window.innerHeight || 0;
      const w = window.innerWidth || 0;
      if (!h || !w || typeof getComputedStyle !== "function") return low;
      const side = w >= 900 ? 24 : 16;
      for (let i = 0; i < 2; i++) {
        const foot = h - (low ? low + 12 : side);
        const top = [2, 22, 42].map((d) => stuckOn(w - side - 22, foot - d, h)).filter((t) => t !== null);
        if (!top.length) return low;
        low = Math.max(low, Math.round(h - Math.min(...top)));
      }
      return low;
    };
    let lowBefore = null;
    const lookAt = () => {
      const low = bottomBar();
      if (low !== null && low !== lowBefore) {
        lowBefore = low;
        if (low > 0) btn.style.setProperty("--mwg-bottom", low + 12 + "px");
        else btn.style.removeProperty("--mwg-bottom");
      }
      // o Lit, ao trocar a tela, limpa o <main> depois da marca dele: o que foi posto aqui volta para o começo do <main>
      if (hostParent.isConnected !== false && !(btn.parentNode && sent.parentNode && prog.parentNode)) {
        hostParent.insertBefore(btn, hostParent.firstChild || null);
        hostParent.insertBefore(sent, btn);
        hostParent.insertBefore(prog, sent);
        io?.observe?.(sent);
      }
      const l = base.querySelector?.('[data-rolagem="fim"]');
      const now = l && l.getClientRects().length ? l : null;
      if (now !== conversation) {
        conversation = now;
        const text = now ? "Ir para o fim" : "Ir para o começo";
        btn.setAttribute("aria-label", text);
        btn.setAttribute("title", text);
        path.setAttribute("d", now ? ARROW_DOWN : ARROW_UP);
        if (now) targetState.setAttribute("data-scroll-mode", "fim");
        else targetState.removeAttribute("data-scroll-mode");
      }
      if (!conversation) return targetState.removeAttribute("data-far");
      targetState.setAttribute("data-far", missing() > FAR ? "1" : "0");
      const r = conversation.getBoundingClientRect();
      const foot = base.querySelector?.("[data-rolagem-pe]");
      const rp = foot && foot.getClientRects().length ? foot.getBoundingClientRect() : null;
      btn.style.setProperty("--mwg-end-x", Math.round(r.left + r.width / 2) + "px");
      btn.style.setProperty("--mwg-end-y", (rp ? Math.max(0, Math.round((window.innerHeight || 0) - rp.top)) + 12 : 24) + "px");
    };
    let board = false;
    const schedule = () => {
      if (board) return;
      board = true;
      const goes = () => {
        board = false;
        lookAt();
      };
      if (typeof requestAnimationFrame === "function") requestAnimationFrame(goes);
      else goes();
    };
    btn.addEventListener("click", () => {
      const red = typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;
      const behavior = red ? "auto" : "smooth";
      if (conversation) {
        if (scrollsAlone(conversation)) conversation.scrollTo?.({ top: conversation.scrollHeight, behavior: behavior });
        else scrollTarget.scrollTo?.({ top: scrolling().scrollHeight || 0, behavior: behavior });
        return focusOn(conversation);
      }
      scrollTarget.scrollTo?.({ top: 0, behavior: behavior });
      focusOn(destination());
    });
    // o botão some no começo da tela: o foco que ficou nele não se perde
    btn.addEventListener("focusout", (e) => {
      if (!e.relatedTarget) focusOn(destination() || document.body);
    });
    // no começo do <main> (fixo na tela, o lugar no DOM não aparece): o Lit não mexe no que vem antes da marca dele
    hostParent.insertBefore(btn, sent.nextSibling || null);
    let io = null;
    if ((isShadow || !(typeof CSS !== "undefined" && CSS.supports?.("container-type", "scroll-state"))) && typeof IntersectionObserver === "function") {
      io = new IntersectionObserver((entries) => {
        for (const en of entries) targetState?.setAttribute("data-scrolled", en.isIntersecting ? "0" : "1");
      }, isShadow ? { root: scroller } : undefined);
      io.observe(sent);
    }
    // a Conversa aparece e some com a tela; a rolagem e a largura mudam o lugar e o longe do fim
    const mo = typeof MutationObserver === "function" ? new MutationObserver(schedule) : null;
    mo?.observe(isShadow ? root : document.body, { childList: true, subtree: true });
    const scrollable = isShadow ? scroller : window;
    scrollable.addEventListener?.("scroll", schedule, { passive: true });
    // a rolagem de dentro de um elemento (a lista da Conversa) não sobe: a captura pega
    const capture = isShadow ? root : document;
    capture.addEventListener?.("scroll", schedule, { passive: true, capture: true });
    window.addEventListener?.("resize", schedule);
    schedule();
    return () => {
      io?.disconnect?.();
      mo?.disconnect?.();
      scrollable.removeEventListener?.("scroll", schedule, { passive: true });
      capture.removeEventListener?.("scroll", schedule, { passive: true, capture: true });
      window.removeEventListener?.("resize", schedule);
      targetState.removeAttribute?.("data-scroll-mode");
      targetState.removeAttribute?.("data-far");
      for (const el of [st, prog, sent, btn]) if (el.parentNode) el.parentNode.removeChild(el);
    };
  }

  // Marca o termo procurado na área da raiz, sem acento nem maiúscula (o CSS Custom Highlight, sem mexer no texto). Fica de
  // fora o que não é resultado: os campos, a barra lateral e o alto da tela.
  const OUT_MARK = "script, style, input, textarea, .search-quick, .search, .search-box, [data-search-outside], nav, aside, .side, #side, .brand-head, .top-acts, #tabbar";
  const planData = (t) => t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  function highlightSearch(root, searchTerm, name = "search-quick") {
    if (typeof CSS === "undefined" || !CSS.highlights || typeof Highlight === "undefined" || typeof Range === "undefined") return 0;
    CSS.highlights.delete(name);
    const q = planData(String(searchTerm || "")).replace(/\s+/g, " ").trim();
    if (!q || !root || !document.createTreeWalker) return 0;
    const walker = document.createTreeWalker(root, 4);
    const ranges = [];
    for (let n = walker.nextNode(); n; n = walker.nextNode()) {
      const raw = n.nodeValue || "";
      // o texto inteiro de uma vez primeiro: quase todos não têm o termo e param aqui
      if (raw.length < q.length || !planData(raw).includes(q)) continue;
      const parent = n.parentElement;
      if (!parent || parent.closest(OUT_MARK)) continue;
      const norm = [], idx = [];
      for (let i = 0; i < raw.length; i++) {
        const ch = planData(raw[i]);
        for (let k = 0; k < ch.length; k++) { norm.push(ch[k]); idx.push(i); }
      }
      const hay = norm.join("");
      let pos = hay.indexOf(q);
      while (pos !== -1) {
        const r = new Range();
        r.setStart(n, idx[pos]);
        r.setEnd(n, idx[pos + q.length - 1] + 1);
        ranges.push(r);
        pos = hay.indexOf(q, pos + q.length);
      }
    }
    if (ranges.length) CSS.highlights.set(name, new Highlight(...ranges));
    return ranges.length;
  }

  window.realcarBusca = highlightSearch;
})();
