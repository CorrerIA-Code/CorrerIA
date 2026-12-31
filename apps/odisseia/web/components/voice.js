/* Gravar a voz e o Falar. */
import { searchTMDB } from "../api/lists.js";
import { openSheet } from "../core/navigation.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { enabled } from "../helpers/format.js";
import { speechTime } from "../screens/add-title.js";
import { sendConversation } from "../screens/chat.js";
import { IA_CENTRAL } from "../shared/ai-usage.js";
import { dictation } from "../shared/dictation.js";
import { toast } from "../shared/toast.js";
import { $, stored } from "./icons.js";

const talkMinutes = () => S.e.ajustes.falar_minutos;
const CONVERSATION = dictation({
  onde: () => S.ch, minutos: talkMinutes, pode: ch => !ch.enviando,
  nivel: nv => { const b = $('#conv-pri'); if (b) b.style.setProperty('--level', nv.toFixed(2)); },
  ouviu: t => (t ? sendConversation(t) : render()),
});
export const speakConversation = () => CONVERSATION.falar(), stopSpeech = () => CONVERSATION.parar();
// O Falar do alto abre o Adicionar ouvindo; o nome falado vira a busca (o ✓ ou o tempo acabando): o Adicionar abre no tipo da tela: o Tipo dos
// Filtros do Buscar ou a aba do Concluídos
export const screenKind = () => {
  const t = S.tela === 'buscar' ? S.busca.tipo : S.tela === 'vistos' ? S.hist : '';
  return enabled().length > 1 && enabled().includes(t) ? t : '';
};
export function openAdder(kind) {
  S.add = { q: '', tipo: kind || screenKind(), res: null, erro: '', buscando: false, lista: stored('odisseia-lista') || 'alta', listas: {}, fala: '' };
  openSheet({ tipo: 'adicionar' });
}
const ADD = dictation({
  onde: () => S.add, minutos: talkMinutes,
  nivel(nv) {
    const b = $('#speech-mic'), tp = $('#speech-time');
    if (b) b.style.setProperty('--level', nv.toFixed(2));
    if (tp && S.add && S.add.fala === 'ouvindo') tp.textContent = speechTime();
  },
  ouviu(text, a) {
    const t = String(text).trim().replace(/[.!?]+$/, '');
    if (!t) { render(); return toast('Não entendi. Toque no microfone e fale de novo.'); }
    if (S.folha && S.folha.tipo === 'falar') S.folha.tipo = 'adicionar';  // a janela Falar vira o Adicionar, com o que se falou
    a.q = t; render(); searchTMDB();
  },
});
export const speakAdd = () => ADD.falar(), stopSpeechAdd = () => ADD.parar();

/* Configurações › Integrações: IA, Memória da IA, Falar e Uso da IA (os textos dos outros apps) */
export const aiName = id => { if (IA_CENTRAL[id]) return IA_CENTRAL[id]; const e = ((S.ia && S.ia.entidades) || []).find(x => x.id === id); return e ? e.nome : id || 'a padrão do Home Assistant'; };
