/* Abrir uma tela, o Voltar e o histórico do navegador. */
import { CODE_ID, closeCode } from "../components/barcode.js";
import { capaUrl } from "../components/header.js";
import { stopSpeech, stopSpeechAdd } from "../components/voice.js";
import { MISSING } from "../screens/home.js";
import { saveNotes } from "../screens/title-sheet.js";
import { keyboard } from "../shared/keep-focus.js";
import { render } from "./render.js";
import { S } from "./state.js";

/* Ouvindo na Conversa ou no Adicionar, o microfone ganha uma entrada no histórico quando começa (no toque); o Voltar que a tira só para o microfone.
   Pôr a entrada depois do Voltar não serve: o Chrome pula a entrada posta sem um toque, e o Voltar seguinte sairia do app. */
let OV_BACK = false;
const ovWants = () => !!(S.folha && ((S.folha.tipo === 'conversa' && S.ch.fala) || (S.folha.tipo === 'falar' && S.add && S.add.fala)));
export function ovSync() {
  if (!S.folha || CODE_ID.aberto) return;
  const st = history.state || {}, wants = ovWants();
  if (wants && !st.ov && st.folha === S.folhas.length) { try { history.pushState({ ...st, ov: 1 }, ''); } catch { /* sem histórico */ } }
  else if (!wants && st.ov && !OV_BACK) { OV_BACK = true; history.back(); }
}

/* ---------- o histórico (o Voltar do celular fecha a janela ou volta à tela de antes) */
export function goTo(screen, without) {
  if (screen === S.tela && !S.folha) return;
  S.tela = screen;
  S.folha = null;
  S.folhas = [];
  S.conf = '';
  S.sel = null; // o Selecionar acaba ao sair da tela
  S.bq = {};  // A busca rápida é da tela de onde se saiu
  S.vtexto = '';
  if (screen === 'graficos' || screen === 'relatorio') Object.assign(S.gr, { erro: '', cal: null });  // Abrir de novo tenta de novo
  if (screen === 'config') { S.uso = null; S.usoPedido = false; S.memPedida = false; }  // o Uso e a Memória de agora
  MISSING.delete('pessoas'); MISSING.delete('precos');  // Abrir outra tela tenta de novo (os outros, ao desenhar o cartão)
  if (!without) history.pushState({ t: screen }, '');
  render();
  window.scrollTo(0, 0);
}
// sobre: a janela abre por cima da de agora (uma coleção a partir da busca, um filme a partir da coleção) e o Voltar
// do celular, o X e o Esc voltam para a de baixo; sem sobre, troca a de agora
export function openSheet(f, about) {
  S.conf = '';
  S.cal = null;
  const est = n => Object.assign({ t: S.tela, folha: n }, S.sel ? { sel: 1 } : {});
  if (S.folhas.length && about) { S.folhas.push(f); history.pushState(est(S.folhas.length), ''); }
  else if (S.folhas.length) { S.folhas[S.folhas.length - 1] = f; history.replaceState(est(S.folhas.length), ''); }
  else { S.folhas = [f]; history.pushState(est(1), ''); }
  S.folha = f;
  if (f.orig === undefined) f.orig = photoStore(f);  // O que era, para perguntar antes de fechar sem salvar
  S.sair = false;
  if (!about && !S.folhas.slice(0, -1).length && keyboard()) S.focarFolha = true;  // No computador, o foco vai para a janela
  render();
}
export function closeSheet() {
  if (S.folha) S.folha.orig = null;  // Fechar de propósito (salvou ou descartou) não pergunta de novo
  S.sair = false;
  // o X da Conversa com as perguntas prontas abertas fecha as duas (a entrada delas e a da janela)
  const ov = history.state && history.state.ov ? 1 : 0; // a entrada do microfone sai junto
  if (history.state && history.state.painel && history.state.folha) { S.ch.rapidas = false; S.ch.editando = null; history.go(-2 - ov); }
  else if (history.state && history.state.folha) history.go(-1 - ov);
  else { S.folhas = []; S.folha = null; render(); saveNotes(); }
}
/* A janela com Salvar (a categoria, o Alterar) guarda o que era ao abrir; mudou, o X, o Cancelar, o fundo, o Esc e o Voltar perguntam «Salvar as
   mudanças?», sem entrada no histórico. No Voltar, o app volta para a entrada da janela com o history.forward (SKIPS_POP); o Voltar de novo, com a
   pergunta aberta, fecha a janela sem salvar. */
let SKIPS_POP = 0;
// o que o Escrever à mão mostra de um título (as séries, com as temporadas do mesmo tamanho)
export const handOf = t => ({ foto: '', sem_foto: false, capa: t.capa ? capaUrl(t) : '', tipo: t.tipo || '', nome: t.nome || '', ano: t.ano ? String(t.ano) : '', generos: (t.generos || []).join(', '), sinopse: t.sinopse || '', autores: (t.autores || []).join(', '), paginas: t.paginas ? String(t.paginas) : '',
  plataformas: (t.plataformas || []).join(', '), duracao: t.duracao ? String(t.duracao) : '', temporadas: (t.temporadas || []).length ? String(t.temporadas.length) : '', episodios: (t.temporadas || []).length ? String(t.temporadas[0].episodios) : '' });
export const photoStore = f => !f ? null : f.tipo === 'mao' ? JSON.stringify(Object.assign({}, S.mao, { tipo: '' })) : f.tipo === 'categoria' ? JSON.stringify(S.catf || {}) : f.tipo === 'lote' ? JSON.stringify(S.lote || {}) : null;
export const sheetChanged = () => !!(S.folha && S.folha.orig != null && photoStore(S.folha) !== S.folha.orig);
export function storeClose() {
  if (sheetChanged()) { S.sair = true; render(); return; }
  closeSheet();
}
window.addEventListener('popstate', ev => {
  if (SKIPS_POP) { SKIPS_POP--; return; }
  if (S.folha && sheetChanged() && !S.sair && ((ev.state && ev.state.folha) || 0) < S.folhas.length && !(window.__selectSheet && window.__selectSheet.isOpen())) {
    S.sair = true;
    SKIPS_POP++;
    history.forward();
    render();
    return;
  }
  S.sair = false;
  const st = ev.state || { t: 'agora' };
  if (window.__selectSheet && window.__selectSheet.isOpen()) return;
  // Saiu a entrada do microfone (ovSync): só para de ouvir, e a janela fica
  if (OV_BACK) { OV_BACK = false; return; }
  if (!st.ov && (st.folha || 0) === S.folhas.length && ovWants()) {
    if (S.folha.tipo === 'conversa') stopSpeech(); else stopSpeechAdd();
    render();
    return;
  }
  S.folhas = S.folhas.slice(0, st.folha || 0);
  S.folha = S.folhas[S.folhas.length - 1] || null;
  if (S.ch.fala && !(S.folha && S.folha.tipo === 'conversa')) stopSpeech();  // o Voltar fechou a Conversa: o microfone para
  if (S.add && S.add.fala && !(S.folha && S.folha.tipo === 'falar')) stopSpeechAdd();  // e o do Adicionar
  S.conf = '';
  if (CODE_ID.aberto && !st.cod) closeCode();  // e fecha a câmera do código de barras
  if (S.sel && !st.sel) S.sel = null; // o Voltar do celular sai do Selecionar
  if (!st.painel) { S.ch.rapidas = false; S.ch.editando = null; }  // e fecha as perguntas prontas
  if (st.t && st.t !== S.tela) { S.tela = st.t; window.scrollTo(0, 0); }
  render();
  saveNotes();
});
