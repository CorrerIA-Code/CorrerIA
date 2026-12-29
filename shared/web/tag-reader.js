/* A etiqueta de encostar (NFC) numa tela: os passos do Ler agora, com as mesmas frases em todos os apps. Quem lê e grava é o aplicativo do Android
   (window.CorreriaNfc, do android/phone/src/main/assets/pagina.js); um navegador não alcança o NFC. window.tagReader:

     available()               a tela está no aplicativo que lê etiquetas
     needsApp()                a frase para quem não está
     start({known, change})    começa a ler. known: os códigos que a tela já usa, que ficam como estão. change(): o passo mudou. Devolve
                               {step, press(), cancel(), done}. step: {hint, button}, a frase e o botão do passo (sem botão, é só esperar).
                               done: o código; "" com nenhuma etiqueta em 1 minuto; null quando a pessoa desistiu; falha com a frase do que houve. */
(function () {
  if (typeof window === "undefined" || window.tagReader) return;

  const STEPS = {
    touch: { hint: "Encoste o celular na etiqueta e segure um instante." },
    taken: { hint: "Esta etiqueta já tem outra coisa gravada. Gravar por cima apaga o que está nela.", button: "Gravar por cima" },
    again: { hint: "Encoste o celular de novo na mesma etiqueta." },
    off: { hint: "O NFC deste celular está desligado.", button: "Ligar o NFC" },
  };
  const NO_NFC = "Este celular não tem NFC.";

  const available = () => !!window.CorreriaNfc;
  const needsApp = () => (window.CorreriaApp ? "Atualize o aplicativo CorrerIA deste celular para usar." : "Para usar, abra no aplicativo CorrerIA do Android.");

  function start({ known = [], change = () => {} } = {}) {
    const nfc = window.CorreriaNfc;
    let over = false, finish, fail;
    const reading = { step: STEPS.touch, done: new Promise((ok, no) => { finish = ok; fail = no; }) };
    const goTo = (step) => {
      reading.step = step;
      change();
    };
    const end = (how, value) => {
      over = true;
      document.removeEventListener("visibilitychange", back);
      how(value);
    };
    async function ask(replace) {
      const r = await nfc.read({ known, replace });
      if (over) return;
      if (r.estado === "outra") goTo(STEPS.taken);
      else if (r.estado === "desligado") goTo(STEPS.off);
      else if (r.erro || r.estado) end(fail, new Error(r.erro || NO_NFC));
      else end(finish, r.codigo || "");
    }
    /** De volta do ajuste do Android: se a pessoa ligou o NFC, já pode encostar. */
    function back() {
      if (document.hidden || reading.step !== STEPS.off) return;
      goTo(STEPS.touch);
      ask(false);
    }
    reading.press = () => {
      if (reading.step === STEPS.off) return nfc.openSettings();
      goTo(STEPS.again);
      return ask(true);
    };
    reading.cancel = () => {
      if (over) return;
      nfc.cancel();
      end(finish, null);
    };
    document.addEventListener("visibilitychange", back);
    ask(false);
    return reading;
  }

  window.tagReader = { available, needsApp, start };
})();
