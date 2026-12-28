/* Gravar a voz e o Falar. */
import { enviarConversa } from "../api/chat.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { ditado } from "../shared/dictation.js";
import { $, guardada } from "./icons.js";

const CONVERSA = ditado({
  onde: () => S.ch, pode: c => !c.enviando, antes: () => VOZ.calar(),  // para não ouvir a si mesmo
  nivel: nv => { const b = $('#ch-pri'); if (b) b.style.setProperty('--nivel', nv.toFixed(2)); },
  ouviu: t => (t ? enviarConversa(t, undefined, false, true) : render()),
});
export const falar = () => CONVERSA.falar();
export function pararFala() { VOZ.calar(); CONVERSA.parar(); }  // Cancelar, sair da conversa ou do app: o que estava ouvindo some

/* ----------: a resposta lida pela voz do próprio aparelho, sem chave e sem custo. No app do Android, que não tem a do navegador, a voz é a do
   celular (window.CorreriaApp). qual: a mensagem que está sendo lida */
export const VOZ = (() => {
  let qual = '', vez = 0, olho = 0;
  const doApp = () => (window.CorreriaApp && typeof window.CorreriaApp.falar === 'function' ? window.CorreriaApp : null), voz = window.speechSynthesis;
  const acabou = v => { if (v === vez && qual) { qual = ''; clearInterval(olho); render(); } };
  // as vozes boas do Edge e do Chrome antes das que vêm com o sistema
  const melhor = () => voz.getVoices().filter(x => /^pt[-_]BR/i.test(x.lang)).sort((a, b) => (/natural|google/i.test(b.name) ? 1 : 0) - (/natural|google/i.test(a.name) ? 1 : 0))[0];
  const calar = () => { vez++; clearInterval(olho); if (qual) { qual = ''; if (doApp()) doApp().calar(); else voz.cancel(); } };
  return {
    tem: () => !!(doApp() || (voz && window.SpeechSynthesisUtterance)), qual: () => qual, calar,
    falar(chave, texto) {
      calar();
      const v = ++vez, frases = paraOuvir(texto);
      if (!frases.length) return;
      qual = chave;
      if (doApp()) {
        doApp().falar(frases.join(' '));
        olho = setInterval(() => { if (!doApp().falando()) acabou(v); }, 700);
      } else {
        voz.cancel();
        // uma frase por vez: o Chrome corta no meio uma fala comprida
        for (const [i, f] of frases.entries()) {
          const u = new SpeechSynthesisUtterance(f), m = melhor();
          u.lang = 'pt-BR';
          if (m) u.voice = m;
          u.onerror = () => acabou(v);
          if (i === frases.length - 1) u.onend = () => acabou(v);
          voz.speak(u);
        }
      }
      render();
    },
  };
})();
/** O texto da resposta em frases para ouvir: sem os sinais, os endereços e os desenhos. */
function paraOuvir(t) {
  return String(t || '').replace(/https?:\/\/\S+/g, '').replace(/[*_`#]/g, '').replace(/[\p{Extended_Pictographic}\u{FE0F}\u{200D}]/gu, '').replace(/\s›\s/g, ', ').replace(/^\s*[-•]\s+/gm, '')
    .split(/\n+|(?<=[.!?…])\s+/).map(x => x.trim()).filter(x => /[\p{L}\p{N}]/u.test(x)).map(x => (/[.!?…:;,]$/.test(x) ? x : x + '.'));
}
export const VOZ_ALTA = 'correria-voz-alta', vozAlta = () => guardada(VOZ_ALTA) !== '0';
export const chaveDaVoz = m => `${m.em || ''}|${String(m.texto || '').slice(0, 40)}`;
