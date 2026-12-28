/* Gravar a voz e o Falar. */
import { buscarTMDB } from "../api/lists.js";
import { abrirFolha } from "../core/navigation.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { ligados } from "../helpers/format.js";
import { tempoFala } from "../screens/add-title.js";
import { enviarConversa } from "../screens/chat.js";
import { IA_CENTRAL } from "../shared/ai-usage.js";
import { ditado } from "../shared/dictation.js";
import { toast } from "../shared/toast.js";
import { $, guardada } from "./icons.js";

const CONVERSA = ditado({
  onde: () => S.ch, pode: ch => !ch.enviando,
  nivel: nv => { const b = $('#conv-pri'); if (b) b.style.setProperty('--nivel', nv.toFixed(2)); },
  ouviu: t => (t ? enviarConversa(t) : render()),
});
export const falarConversa = () => CONVERSA.falar(), pararFala = () => CONVERSA.parar();
// O Falar do alto abre o Adicionar ouvindo; o nome falado vira a busca (o ✓ ou o tempo acabando): o Adicionar abre no tipo da tela: o Tipo dos
// Filtros do Buscar ou a aba do Concluídos
export const tipoDaTela = () => {
  const t = S.tela === 'buscar' ? S.busca.tipo : S.tela === 'vistos' ? S.hist : '';
  return ligados().length > 1 && ligados().includes(t) ? t : '';
};
export function abrirAdicionar(tipo) {
  S.add = { q: '', tipo: tipo || tipoDaTela(), res: null, erro: '', buscando: false, lista: guardada('odisseia-lista') || 'alta', listas: {}, fala: '' };
  abrirFolha({ tipo: 'adicionar' });
}
const ADICIONAR = ditado({
  onde: () => S.add,
  nivel(nv) {
    const b = $('#voz-mic'), tp = $('#voz-tempo');
    if (b) b.style.setProperty('--nivel', nv.toFixed(2));
    if (tp && S.add && S.add.fala === 'ouvindo') tp.textContent = tempoFala();
  },
  ouviu(texto, a) {
    const t = String(texto).trim().replace(/[.!?]+$/, '');
    if (!t) { render(); return toast('Não entendi. Toque no microfone e fale de novo.'); }
    if (S.folha && S.folha.tipo === 'falar') S.folha.tipo = 'adicionar';  // a janela Falar vira o Adicionar, com o que se falou
    a.q = t; render(); buscarTMDB();
  },
});
export const falarAdicionar = () => ADICIONAR.falar(), pararFalaAdd = () => ADICIONAR.parar();

/* Configurações › Integrações: IA, Memória da IA, Falar e Uso da IA (os textos dos outros apps) */
export const nomeIA = id => { if (IA_CENTRAL[id]) return IA_CENTRAL[id]; const e = ((S.ia && S.ia.entidades) || []).find(x => x.id === id); return e ? e.nome : id || 'a padrão do Home Assistant'; };
