// O teclado do celular: ao abrir uma janela, o campo recebe o foco enquanto ela ainda sobe, e o navegador rola as páginas
// em volta do app (a do Home Assistant) para "mostrar" o campo: a barra de cima some e a janela fica fora do lugar, até
// um toque. Aqui, quando um campo de texto recebe o foco (e quando o teclado muda a altura da tela), as páginas em volta
// voltam para o começo. A página do próprio app não é tocada. O mesmo código em todos os apps da família.
export function calmKeyboard(win = window) {
  if (!win || win.__tecladoCalmo) return;
  win.__tecladoCalmo = true;
  // Nada abre o teclado sozinho: no celular, o foco num campo de texto só vem do toque da pessoa nele. O foco que o app põe (ao abrir uma janela, a
  // Conversa, um formulário) só vale se a pessoa já estava escrevendo: um campo com o foco agora ou há menos de 1 s.
  const thin = win.matchMedia && win.matchMedia("(hover: none) and (pointer: coarse)");
  const P = win.HTMLElement && win.HTMLElement.prototype;
  if (thin && thin.matches && P && P.focus) {
    let isWriting = null, hasLeft = 0, tap = null, tapOn = 0;
    const text = (t) => {
      if (!t || !t.tagName || t.disabled || t.readOnly) return false;
      if (t.isContentEditable || t.tagName === "TEXTAREA") return true;
      return t.tagName === "INPUT" && /^(text|search|email|number|tel|url|password|)$/.test((t.getAttribute("type") || "").toLowerCase());
    };
    const target = (e) => (e.composedPath && e.composedPath()[0]) || e.target;
    const can = () => !!isWriting || Date.now() - hasLeft < 1000;
    // o toque foi no campo, no rótulo dele ou numa área de escrever (data-escrever: a folha do MemorIA, que põe o cursor ali)
    const didPlay = (t) => {
      if (!tap || Date.now() - tapOn > 1500) return false;
      if (tap === t || (t.contains && t.contains(tap))) return true;
      const r = tap.closest && tap.closest("label");
      return !!(r && (r.contains(t) || (r.htmlFor && r.htmlFor === t.id))) || !!(tap.closest && tap.closest("[data-escrever]"));
    };
    const withFocus = () => {
      let a = win.document && win.document.activeElement;
      while (a && a.shadowRoot && a.shadowRoot.activeElement) a = a.shadowRoot.activeElement;
      return a;
    };
    // dentro da tela do app (o Shadow DOM), o foco que passa de uma coisa para outra não chega aqui em cima: do cartão da janela para o campo, do campo
    // para o Adicionar. O que a pessoa escreve e o toque seguinte dizem que ela estava num campo
    win.addEventListener("pointerdown", (e) => {
      tap = target(e);
      tapOn = Date.now();
      if (text(withFocus())) hasLeft = tapOn;
    }, true);
    win.addEventListener("input", (e) => { const t = target(e); if (text(t) && t === withFocus()) isWriting = t; }, true);
    win.addEventListener("focusin", (e) => {
      const t = target(e);
      if (!text(t)) { isWriting = null; return; }
      // o foco que o navegador põe sozinho (a primeira caixa de uma janela que abre) também sai
      if (!can() && !didPlay(t)) { t.blur(); return; }
      isWriting = t;
    }, true);
    // só a saída do campo em que a pessoa escrevia abre o prazo de 1 s: o foco que o navegador pôs e saiu (acima) não abre
    win.addEventListener("focusout", (e) => { const t = target(e); if (text(t)) { if (t === isWriting) hasLeft = Date.now(); isWriting = null; } }, true);
    const focusOn = P.focus;
    P.focus = function () {
      if (text(this) && !can() && !text(withFocus()) && !didPlay(this)) return;
      return focusOn.apply(this, arguments);
    };
  }
  const goBack = () => {
    for (const w of [win.parent, win.top]) {
      try {
        if (!w || w === win) continue;
        const el = w.document && w.document.scrollingElement;
        if (w.scrollY || (el && el.scrollTop)) w.scrollTo(0, 0);
      } catch {
        // outra origem: não dá para mexer
      }
    }
  };
  let until = 0;
  const cycle = () => {
    goBack();
    if (Date.now() < until) win.setTimeout(cycle, 60);
  };
  win.addEventListener(
    "focusin",
    (e) => {
      const t = (e.composedPath && e.composedPath()[0]) || e.target;
      if (!t || !/^(INPUT|TEXTAREA)$/.test(t.tagName || "")) return;
      const stopped = Date.now() >= until;
      until = Date.now() + 900; // a janela sobe em 0,3 s e o teclado, logo depois
      if (stopped) cycle();
    },
    true,
  );
  if (win.visualViewport) win.visualViewport.addEventListener("resize", goBack);
}

// O campo obrigatório que o Salvar recusou vazio: no computador (o mouse), o foco nele, já à vista; no celular, nunca o foco: só a rolagem até ele,
// quando está fora da tela. A borda vermelha (o aria-invalid) fica com o app. Devolve o que fez: "foco", "rolou" ou "".
export function rejectedField(el, win = window) {
  if (!el) return "";
  if (win.matchMedia && win.matchMedia("(hover: hover) and (pointer: fine)").matches) {
    el.focus({ preventScroll: true });
    el.scrollIntoView({ block: "center" });
    return "foco";
  }
  const r = el.getBoundingClientRect();
  if (r.top < 0 || r.bottom > (win.innerHeight || 0)) {
    el.scrollIntoView({ block: "center" });
    return "rolou";
  }
  return "";
}
