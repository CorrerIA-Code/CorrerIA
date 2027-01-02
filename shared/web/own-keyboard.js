/* O módulo aberto dentro de outra página (o Home Assistant) ouve o teclado assim que aparece, sem um clique nele antes: o Ctrl+>, o F6 e os outros atalhos.
   Com alguém escrevendo na página de fora, não tira o cursor de lá. */
(() => {
  "use strict";
  if (window.top === window) return;

  // a página de fora está com o cursor num campo? De outro endereço, não dá para saber
  function isSomeoneTyping() {
    try {
      const a = window.parent.document.activeElement;
      return !!a && a !== window.frameElement && (a.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName));
    } catch { return false; }
  }

  function takeKeyboard() {
    if (document.hidden || !window.innerWidth || document.hasFocus() || isSomeoneTyping()) return;
    window.focus();
  }

  window.addEventListener("load", takeKeyboard);
  window.addEventListener("pageshow", takeKeyboard);
  document.addEventListener("visibilitychange", takeKeyboard);
  window.ownKeyboard = { take: takeKeyboard };
})();
