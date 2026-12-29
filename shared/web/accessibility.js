/* O que a tela diz ao leitor de tela, e a linha que se move e se apaga pelo teclado.

   Arquivo igual em todos os apps. Sem exportar nada: num app com módulos, `import "./accessibility.js"`; numa página comum, <script
   src="accessibility.js">, antes do app. Quem liga é o keyboard-keys.js, com as opções que o app já dá a ele (raiz, janelas e grupos).

   - A escolhida: o botão com a classe on ganha o aria-pressed (na barra de baixo, o aria-current), e os outros do mesmo campo também. O que já diz o
     estado dele fica como está.
   - A janela: o papel (role=dialog) e o nome, que é o título dela. Aberta, ela recebe o foco, também no celular (o leitor de tela começa nela; o teclado
     não abre), e de novo se ele se perder com ela aberta (o campo desenhado outra vez, o que o teclado do celular tirou); fechada, ele volta para quem a
     abriu, se ninguém mais o pegou.
   - A linha com a alça (.grip): com o foco em qualquer coisa dela, Alt com as setas leva a linha para cima ou para baixo; quem muda a ordem é o app, que
     ouve o «row-move» na alça ({ step: -1 ou 1 }). O foco vai junto e o leitor de tela diz o lugar novo.
   - A linha com a lixeira fora do Tab: Alt com o Delete toca nela; o foco fica na linha que tomou o lugar.
   - A linha sem mais nada para o Tab parar: a lista ganha uma parada só, na alça ou na lixeira; as setas andam entre as linhas.
   - window.accessibility.say(texto): o leitor de tela lê, sem mexer no foco; spoken é o último texto dito. */
(function () {
  if (typeof window === "undefined" || window.accessibility) return;
  const STATES = ["aria-pressed", "aria-checked", "aria-selected", "aria-current", "aria-expanded"];
  const AUTO_STATE = "data-auto-state";
  const AUTO_STOP = "data-auto-stop";
  const FOCUSABLE = 'a[href], button, input:not([type="hidden"]), select, textarea, [tabindex]';
  const BAR = "nav, #nav, .tabs, .tabbar";
  const TRASH = /^(Apagar|Tirar|Remover|Excluir)\b/;
  const ROW = "li, tr, [data-ordem], [data-cartao], [data-resultado], [data-row]";
  const WAIT = 60;
  const TRIES = 40;
  let root = () => document;
  let windows = "";
  let groups = "";

  const isVisible = (e) => !!e && e.getClientRects().length > 0 && getComputedStyle(e).visibility !== "hidden";
  function focused() {
    let a = document.activeElement;
    while (a && a.shadowRoot && a.shadowRoot.activeElement) a = a.shadowRoot.activeElement;
    return a === document.body ? null : a;
  }
  const all = (selector, scope = root()) => (scope && selector ? [...scope.querySelectorAll(selector)] : []);
  const topWindow = () => all(windows).filter(isVisible).pop() || null;

  // ------------------------------------------------------------ o que se lê

  const QUIET = 120; // o silêncio da tela antes de falar: a que se desenha de novo levaria a frase embora
  const LATEST = 1000;
  let region = null;
  let pending = null; // { text, until }
  let timer = 0;
  function say(text) {
    pending = { text, until: Date.now() + LATEST };
    waitQuiet();
  }
  function waitQuiet() {
    clearTimeout(timer);
    timer = setTimeout(speak, Math.max(0, Math.min(QUIET, pending.until - Date.now())));
  }
  // dentro da janela aberta: o que está fora dela o leitor de tela pode não ler
  function speak() {
    const { text } = pending;
    const home = topWindow() || document.body;
    pending = null;
    if (region) region.remove();
    region = document.createElement("div");
    region.setAttribute("aria-live", "polite");
    region.setAttribute("data-say", "");
    region.style.cssText = "position:fixed;left:0;top:0;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap";
    home.appendChild(region);
    const here = region;
    // a região entra vazia, e o texto depois: é a mudança que o leitor de tela lê
    timer = setTimeout(() => {
      here.textContent = text;
      window.accessibility.spoken = text;
    }, 80);
  }

  const hasState = (e) => !e.hasAttribute(AUTO_STATE) && STATES.some((a) => e.hasAttribute(a));
  // a classe do papel do botão: a primeira que não é o estado nem a medida (o no-clipping.js)
  const kindOf = (e) => String(e.getAttribute("class") || "").split(/\s+/).find((c) => c !== "on" && !c.startsWith("sc-")) || "";
  function markChoices() {
    for (const b of all("button.on, a.on, [role=button].on")) {
      if (b.hasAttribute(AUTO_STATE) || hasState(b)) continue;
      const attribute = b.closest(BAR) || b.localName === "a" ? "aria-current" : "aria-pressed";
      const box = (groups && b.closest(groups)) || b.parentElement;
      for (const x of box ? all("button, a, [role=button]", box) : [b]) if (x === b || (x.localName === b.localName && !hasState(x) && kindOf(x) === kindOf(b))) x.setAttribute(AUTO_STATE, attribute);
    }
    for (const x of all(`[${AUTO_STATE}]`)) {
      const attribute = x.getAttribute(AUTO_STATE);
      const on = x.classList.contains("on");
      const value = attribute === "aria-current" ? (on ? "page" : "false") : String(on);
      if (x.getAttribute(attribute) !== value) x.setAttribute(attribute, value);
    }
  }

  let titles = 0;
  function nameWindows() {
    for (const w of all(windows)) {
      const holder = w.closest("dialog, [role=dialog], [role=alertdialog]") || w;
      if (holder === w && w.localName !== "dialog" && !w.hasAttribute("role")) {
        w.setAttribute("role", "dialog");
        w.setAttribute("aria-modal", "true");
      }
      const named = holder.getAttribute("aria-labelledby");
      if (holder.getAttribute("aria-label") || (named && all("[id]", holder).some((x) => x.id === named))) continue;
      const title = all("h1, h2, h3, [role=heading]", holder).find((h) => h.textContent.trim());
      if (!title) continue;
      if (!title.id) title.id = `window-title-${++titles}`;
      holder.setAttribute("aria-labelledby", title.id);
    }
  }

  const isInside = (el, box) => { for (let n = el; n; n = n.parentNode || n.host) if (n === box) return true; return false; };
  let current = null; // a janela de cima
  let opener = null;
  let last = null; // o último botão ou campo mexido fora de uma janela
  let frame = 0;
  let moving = false;
  let erasing = false; // a linha que se apaga: quem põe o foco é ela
  const isChoosing = () => !!window.__selectSheet && window.__selectSheet.isOpen(); // a folha das caixas de seleção, por cima
  function followWindow() {
    frame = 0;
    if (!root()) return;
    const top = topWindow();
    const now = focused();
    const isLost = !now || now === root().host;
    if (top && !isInside(now, top) && (top !== current || (isLost && !moving && !erasing && !isChoosing()))) {
      if (!top.hasAttribute("tabindex")) top.tabIndex = -1;
      top.focus({ preventScroll: true });
    }
    if (top && !current) opener = last;
    if (!top && current && isLost && isVisible(opener)) opener.focus({ preventScroll: true });
    current = top;
  }
  function followSoon() {
    if (!frame) frame = requestAnimationFrame(followWindow);
  }
  function onTouch(e) {
    const el = e.composedPath()[0];
    const button = el && el.closest && el.closest(FOCUSABLE);
    if (button && !(windows && button.closest(windows))) last = button;
  }

  // ------------------------------------------------------------ as linhas

  const gripsIn = (box) => all(".grip", box).filter(isVisible);
  // a linha de uma alça: o maior pedaço em volta dela sem outra alça; null com uma linha só
  function rowOfGrip(grip) {
    let row = grip;
    while (row.parentElement && gripsIn(row.parentElement).length < 2) row = row.parentElement;
    return row.parentElement ? row : null;
  }
  const isTrash = (b) => b.matches(`button[tabindex="-1"], button[${AUTO_STOP}]`) && !b.matches(".grip") && TRASH.test(b.getAttribute("aria-label") || "") && isVisible(b);
  const rowOfTrash = (b) => b.closest(ROW) || b.parentElement;
  function toolsOf(row) {
    return all("button", row).filter((b) => (b.matches(".grip") && isVisible(b)) || (isTrash(b) && rowOfTrash(b) === row));
  }
  const stopsIn = (row) => all(FOCUSABLE, row).filter((e) => e.tabIndex >= 0 && !e.disabled && !e.hasAttribute(AUTO_STOP) && isVisible(e));
  // onde o foco está: a linha, a alça e a lixeira dela
  function rowAt(el) {
    for (let p = el; p && p !== root(); p = p.parentElement) {
      if (windows && p.matches(windows)) return null;
      const grip = gripsIn(p);
      if (grip.length > 1) return null;
      if (grip.length) return { row: rowOfGrip(grip[0]), grip: grip[0], trash: all("button", rowOfGrip(grip[0]) || p).find(isTrash) || null };
      const trash = all("button", p).filter(isTrash);
      if (trash.length > 1) return null;
      if (trash.length && rowOfTrash(trash[0]).contains(el) && !gripsIn(p.parentElement || p).length) return { row: rowOfTrash(trash[0]), grip: null, trash: trash[0] };
    }
    return null;
  }

  // a lista em que as linhas não têm outra parada: uma parada só, na alça ou na lixeira onde o foco estava ou na primeira
  function giveStops() {
    const lists = new Map();
    for (const b of all("button.grip, button[aria-label]")) {
      const row = b.matches(".grip") ? isVisible(b) && rowOfGrip(b) : isTrash(b) && rowOfTrash(b);
      if (!row || !row.parentElement) continue;
      if (stopsIn(row).length) { dropStop(b); continue; }
      const list = lists.get(row.parentElement) || [];
      list.push(b);
      lists.set(row.parentElement, list);
    }
    const now = focused();
    for (const list of lists.values()) {
      const stay = list.includes(now) ? now : list.find((b) => b.tabIndex === 0) || list[0];
      for (const b of list) {
        b.setAttribute(AUTO_STOP, "");
        const value = b === stay ? 0 : -1;
        if (b.tabIndex !== value) b.tabIndex = value;
      }
    }
  }
  function dropStop(b) {
    if (!b.hasAttribute(AUTO_STOP)) return;
    b.removeAttribute(AUTO_STOP);
    b.tabIndex = -1;
  }

  const wait = (ready, done, tries = TRIES) => {
    if (ready()) done(true);
    else if (tries > 0) setTimeout(() => wait(ready, done, tries - 1), WAIT);
    else done(false);
  };
  const nameOf = (grip) => (grip.getAttribute("aria-label") || "").replace(/^Arrastar\s+/, "");
  // as alças das linhas irmãs, também depois de a tela ser desenhada de novo
  function siblings(grip, label) {
    const here = grip.isConnected ? grip : all(".grip").find((g) => isVisible(g) && g.getAttribute("aria-label") === label);
    const row = here && rowOfGrip(here);
    return row ? gripsIn(row.parentElement).filter((g) => { const r = rowOfGrip(g); return r && r.parentElement === row.parentElement; }) : [];
  }

  function moveRow({ row, grip }, step, from) {
    const label = grip.getAttribute("aria-label");
    const list = siblings(grip, label);
    const to = list.indexOf(grip) + step;
    if (!list[to]) return say(step < 0 ? "Já é a primeira" : "Já é a última");
    const which = all(FOCUSABLE, row).indexOf(from);
    moving = true;
    grip.dispatchEvent(new CustomEvent("row-move", { bubbles: true, composed: true, detail: { step } }));
    const arrived = () => { const g = siblings(grip, label)[to]; return g && g.getAttribute("aria-label") === label ? g : null; };
    return wait(arrived, (ok) => {
      moving = false;
      const g = ok && arrived();
      if (!g) return;
      const target = all(FOCUSABLE, rowOfGrip(g))[which] || g;
      if (target !== focused()) target.focus({ preventScroll: true });
      target.scrollIntoView({ block: "nearest" });
      say(`${nameOf(g)}: ${to + 1} de ${list.length}`);
    });
  }

  function pressTrash({ row, trash }, from) {
    const list = row.parentElement;
    const at = [...list.children].indexOf(row);
    const which = all(FOCUSABLE, row).indexOf(from);
    const before = topWindow();
    erasing = true;
    trash.click();
    const lost = () => { const a = focused(); return !a || a === (root().host || null) || !a.isConnected; };
    wait(lost, (ok) => {
      erasing = false;
      if (!ok || topWindow() !== before) return; // a pergunta que se abriu ou o app que já pôs o foco
      const next = list.isConnected ? list.children[at] || list.children[at - 1] : null;
      const target = (next && (all(FOCUSABLE, next).filter(isVisible)[which] || all(FOCUSABLE, next).find(isVisible))) || (before && (before.matches("[tabindex]") ? before : stopsIn(before)[0]));
      if (target) target.focus({ preventScroll: true });
    }, 20);
  }

  // as setas numa lista de uma parada só
  function walkTools(e, el) {
    const row = el.matches(".grip") ? rowOfGrip(el) : rowOfTrash(el);
    if (!row) return false;
    const tools = toolsOf(row);
    let next = null;
    if (e.key === "ArrowLeft" || e.key === "ArrowRight") next = tools[tools.indexOf(el) + (e.key === "ArrowLeft" ? -1 : 1)];
    else {
      const rows = [...row.parentElement.children].filter((r) => toolsOf(r).length);
      const other = rows[rows.indexOf(row) + (e.key === "ArrowUp" ? -1 : 1)];
      next = other && (toolsOf(other)[tools.indexOf(el)] || toolsOf(other)[0]);
    }
    if (next) next.focus();
    return true;
  }

  let hinted = false;
  function onKey(e) {
    if (e.key === "Tab") return giveStops(); // antes do keyboard-keys.js, que conta as paradas
    const el = focused();
    if (e.defaultPrevented || !el || !el.closest || e.ctrlKey || e.metaKey || e.shiftKey) return;
    const arrow = /^Arrow(Up|Down|Left|Right)$/.test(e.key);
    if (!e.altKey) {
      if (arrow && el.hasAttribute(AUTO_STOP) && walkTools(e, el)) stop(e);
      return;
    }
    const vertical = e.key === "ArrowUp" || e.key === "ArrowDown";
    if (!(vertical && !el.matches("select")) && e.key !== "Delete") return;
    const at = rowAt(el);
    if (!at || (vertical ? !at.grip || !at.row : !at.trash)) return;
    stop(e);
    if (moving || e.repeat) return;
    if (vertical) moveRow(at, e.key === "ArrowUp" ? -1 : 1, el);
    else pressTrash(at, el);
  }
  const stop = (e) => { e.preventDefault(); e.stopImmediatePropagation(); };

  // uma vez, na primeira linha com a alça a que o teclado chega: como se muda a ordem
  function onFocus(e) {
    if (hinted || document.documentElement.getAttribute("data-foco") !== "teclado") return;
    const at = rowAt(e.composedPath()[0]);
    if (!at || !at.grip || !at.row) return;
    hinted = true;
    say("Para mudar a ordem, Alt com as setas");
  }
  // passando o mouse, a alça e a lixeira dizem a tecla, como o Salvar (F4)
  function onHover(e) {
    const b = (e.pointerType || "mouse") === "mouse" && e.composedPath().find((x) => x.localName === "button");
    if (!b) return;
    const key = b.matches(".grip") ? "Alt com as setas" : isTrash(b) ? "Alt+Delete" : "";
    const text = b.title || b.getAttribute("aria-label") || "";
    if (key && !text.endsWith(`(${key})`)) b.title = `${text} (${key})`;
  }

  function refresh() {
    if (!root()) return;
    markChoices();
    nameWindows();
    followSoon();
    if (pending) waitQuiet();
  }

  function start(o) {
    root = o.raiz;
    windows = o.janelas || "";
    groups = o.grupos || "";
    current = opener = last = null;
    frame = 0;
    moving = erasing = hinted = false;
    const listeners = [["keydown", onKey], ["focusin", onFocus], ["focusin", onTouch], ["focusout", followSoon], ["pointerdown", onTouch], ["pointerover", onHover]];
    for (const [name, fn] of listeners) window.addEventListener(name, fn, true);
    const observer = typeof MutationObserver === "function" ? new MutationObserver(refresh) : null;
    const watched = root() === document ? document.documentElement : root();
    if (observer && watched) observer.observe(watched, { childList: true, subtree: true, attributes: true, attributeFilter: ["class", "hidden", "open"] });
    refresh();
    return () => {
      for (const [name, fn] of listeners) window.removeEventListener(name, fn, true);
      if (observer) observer.disconnect();
      clearTimeout(timer);
      pending = null;
    };
  }

  window.accessibility = { start, say, refresh, rowAt, spoken: "" };
})();
