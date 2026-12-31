/* Gravar a voz e o Falar. */
import { sendConversation } from "../api/chat.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { dictation } from "../shared/dictation.js";
import { $, stored } from "./icons.js";

const CONVERSATION = dictation({
  onde: () => S.ch, minutos: () => (S.e || {}).falar_minutos, pode: c => !c.enviando, antes: () => VOICE_PT.calar(),  // para não ouvir a si mesmo
  nivel: nv => { const b = $('#ch-pri'); if (b) b.style.setProperty('--level', nv.toFixed(2)); },
  ouviu: t => (t ? sendConversation(t, undefined, false, true) : render()),
});
export const speak = () => CONVERSATION.falar();
export function stopSpeech() { VOICE_PT.calar(); CONVERSATION.parar(); }  // Cancelar, sair da conversa ou do app: o que estava ouvindo some

/* ----------: a resposta lida pela voz do próprio aparelho, sem chave e sem custo. No app do Android, que não tem a do navegador, a voz é a do
   celular (window.CorreriaApp). qual: a mensagem que está sendo lida */
export const VOICE_PT = (() => {
  let which = '', occasion = 0, eye = 0;
  const doApp = () => (window.CorreriaApp && typeof window.CorreriaApp.falar === 'function' ? window.CorreriaApp : null), speechVoice = window.speechSynthesis;
  const ranOut = v => { if (v === occasion && which) { which = ''; clearInterval(eye); render(); } };
  // as vozes boas do Edge e do Chrome antes das que vêm com o sistema
  const best = () => speechVoice.getVoices().filter(x => /^pt[-_]BR/i.test(x.lang)).sort((a, b) => (/natural|google/i.test(b.name) ? 1 : 0) - (/natural|google/i.test(a.name) ? 1 : 0))[0];
  const silence = () => { occasion++; clearInterval(eye); if (which) { which = ''; if (doApp()) doApp().calar(); else speechVoice.cancel(); } };
  return {
    tem: () => !!(doApp() || (speechVoice && window.SpeechSynthesisUtterance)), qual: () => which, calar: silence,
    falar(key, text) {
      silence();
      const v = ++occasion, sentences = toListen(text);
      if (!sentences.length) return;
      which = key;
      if (doApp()) {
        doApp().falar(sentences.join(' '));
        eye = setInterval(() => { if (!doApp().falando()) ranOut(v); }, 700);
      } else {
        speechVoice.cancel();
        // uma frase por vez: o Chrome corta no meio uma fala comprida
        for (const [i, f] of sentences.entries()) {
          const u = new SpeechSynthesisUtterance(f), m = best();
          u.lang = 'pt-BR';
          if (m) u.voice = m;
          u.onerror = () => ranOut(v);
          if (i === sentences.length - 1) u.onend = () => ranOut(v);
          speechVoice.speak(u);
        }
      }
      render();
    },
  };
})();
/** O texto da resposta em frases para ouvir: sem os sinais, os endereços e os desenhos. */
function toListen(t) {
  return String(t || '').replace(/https?:\/\/\S+/g, '').replace(/[*_`#]/g, '').replace(/[\p{Extended_Pictographic}\u{FE0F}\u{200D}]/gu, '').replace(/\s›\s/g, ', ').replace(/^\s*[-•]\s+/gm, '')
    .split(/\n+|(?<=[.!?…])\s+/).map(x => x.trim()).filter(x => /[\p{L}\p{N}]/u.test(x)).map(x => (/[.!?…:;,]$/.test(x) ? x : x + '.'));
}
export const ALOUD = 'correria-voz-alta', aloud = () => stored(ALOUD) !== '0';
export const voiceKey = m => `${m.em || ''}|${String(m.texto || '').slice(0, 40)}`;
