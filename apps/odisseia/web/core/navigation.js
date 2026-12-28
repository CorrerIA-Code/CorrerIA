/* Abrir uma tela, o Voltar e o histórico do navegador. */
import { COD, fecharCodigo } from "../components/barcode.js";
import { capaUrl } from "../components/header.js";
import { pararFala, pararFalaAdd } from "../components/voice.js";
import { FALTA } from "../screens/home.js";
import { salvarNotas } from "../screens/title-sheet.js";
import { teclado } from "../shared/keep-focus.js";
import { render } from "./render.js";
import { S } from "./state.js";

/* Ouvindo na Conversa ou no Adicionar, o microfone ganha uma entrada no histórico quando começa (no toque); o Voltar que a tira só para o microfone.
   Pôr a entrada depois do Voltar não serve: o Chrome pula a entrada posta sem um toque, e o Voltar seguinte sairia do app. */
let OV_VOLTA = false;
const ovQuer = () => !!(S.folha && ((S.folha.tipo === 'conversa' && S.ch.fala) || (S.folha.tipo === 'falar' && S.add && S.add.fala)));
export function ovSync() {
  if (!S.folha || COD.aberto) return;
  const st = history.state || {}, quer = ovQuer();
  if (quer && !st.ov && st.folha === S.folhas.length) { try { history.pushState({ ...st, ov: 1 }, ''); } catch { /* sem histórico */ } }
  else if (!quer && st.ov && !OV_VOLTA) { OV_VOLTA = true; history.back(); }
}

/* ---------- o histórico (o Voltar do celular fecha a janela ou volta à tela de antes) */
export function ir(tela, sem) {
  if (tela === S.tela && !S.folha) return;
  S.tela = tela;
  S.folha = null;
  S.folhas = [];
  S.conf = '';
  S.sel = null; // o Selecionar acaba ao sair da tela
  S.bq = {};  // A busca rápida é da tela de onde se saiu
  S.vtexto = '';
  if (tela === 'graficos' || tela === 'relatorio') Object.assign(S.gr, { erro: '', cal: null });  // Abrir de novo tenta de novo
  if (tela === 'config') { S.uso = null; S.usoPedido = false; S.memPedida = false; }  // o Uso e a Memória de agora
  FALTA.delete('pessoas'); FALTA.delete('precos');  // Abrir outra tela tenta de novo (os outros, ao desenhar o cartão)
  if (!sem) history.pushState({ t: tela }, '');
  render();
  window.scrollTo(0, 0);
}
// sobre: a janela abre por cima da de agora (uma coleção a partir da busca, um filme a partir da coleção) e o Voltar
// do celular, o X e o Esc voltam para a de baixo; sem sobre, troca a de agora
export function abrirFolha(f, sobre) {
  S.conf = '';
  S.cal = null;
  const est = n => Object.assign({ t: S.tela, folha: n }, S.sel ? { sel: 1 } : {});
  if (S.folhas.length && sobre) { S.folhas.push(f); history.pushState(est(S.folhas.length), ''); }
  else if (S.folhas.length) { S.folhas[S.folhas.length - 1] = f; history.replaceState(est(S.folhas.length), ''); }
  else { S.folhas = [f]; history.pushState(est(1), ''); }
  S.folha = f;
  if (f.orig === undefined) f.orig = fotoGuarda(f);  // O que era, para perguntar antes de fechar sem salvar
  S.sair = false;
  if (!sobre && !S.folhas.slice(0, -1).length && teclado()) S.focarFolha = true;  // No computador, o foco vai para a janela
  render();
}
export function fecharFolha() {
  if (S.folha) S.folha.orig = null;  // Fechar de propósito (salvou ou descartou) não pergunta de novo
  S.sair = false;
  // o X da Conversa com as perguntas prontas abertas fecha as duas (a entrada delas e a da janela)
  const ov = history.state && history.state.ov ? 1 : 0; // a entrada do microfone sai junto
  if (history.state && history.state.painel && history.state.folha) { S.ch.rapidas = false; S.ch.editando = null; history.go(-2 - ov); }
  else if (history.state && history.state.folha) history.go(-1 - ov);
  else { S.folhas = []; S.folha = null; render(); salvarNotas(); }
}
/* A janela com Salvar (a categoria, o Alterar) guarda o que era ao abrir; mudou, o X, o Cancelar, o fundo, o Esc e o Voltar perguntam «Salvar as
   mudanças?», sem entrada no histórico. No Voltar, o app volta para a entrada da janela com o history.forward (PULA_POP); o Voltar de novo, com a
   pergunta aberta, fecha a janela sem salvar. */
let PULA_POP = 0;
// o que o Escrever à mão mostra de um título (as séries, com as temporadas do mesmo tamanho)
export const maoDe = t => ({ foto: '', sem_foto: false, capa: t.capa ? capaUrl(t) : '', tipo: t.tipo || '', nome: t.nome || '', ano: t.ano ? String(t.ano) : '', generos: (t.generos || []).join(', '), sinopse: t.sinopse || '', autores: (t.autores || []).join(', '), paginas: t.paginas ? String(t.paginas) : '',
  plataformas: (t.plataformas || []).join(', '), duracao: t.duracao ? String(t.duracao) : '', temporadas: (t.temporadas || []).length ? String(t.temporadas.length) : '', episodios: (t.temporadas || []).length ? String(t.temporadas[0].episodios) : '' });
export const fotoGuarda = f => !f ? null : f.tipo === 'mao' ? JSON.stringify(Object.assign({}, S.mao, { tipo: '' })) : f.tipo === 'categoria' ? JSON.stringify(S.catf || {}) : f.tipo === 'lote' ? JSON.stringify(S.lote || {}) : null;
export const mudouFolha = () => !!(S.folha && S.folha.orig != null && fotoGuarda(S.folha) !== S.folha.orig);
export function guardaFechar() {
  if (mudouFolha()) { S.sair = true; render(); return; }
  fecharFolha();
}
window.addEventListener('popstate', ev => {
  if (PULA_POP) { PULA_POP--; return; }
  if (S.folha && mudouFolha() && !S.sair && ((ev.state && ev.state.folha) || 0) < S.folhas.length && !(window.__selectSheet && window.__selectSheet.isOpen())) {
    S.sair = true;
    PULA_POP++;
    history.forward();
    render();
    return;
  }
  S.sair = false;
  const st = ev.state || { t: 'agora' };
  if (window.__selectSheet && window.__selectSheet.isOpen()) return;
  // Saiu a entrada do microfone (ovSync): só para de ouvir, e a janela fica
  if (OV_VOLTA) { OV_VOLTA = false; return; }
  if (!st.ov && (st.folha || 0) === S.folhas.length && ovQuer()) {
    if (S.folha.tipo === 'conversa') pararFala(); else pararFalaAdd();
    render();
    return;
  }
  S.folhas = S.folhas.slice(0, st.folha || 0);
  S.folha = S.folhas[S.folhas.length - 1] || null;
  if (S.ch.fala && !(S.folha && S.folha.tipo === 'conversa')) pararFala();  // o Voltar fechou a Conversa: o microfone para
  if (S.add && S.add.fala && !(S.folha && S.folha.tipo === 'falar')) pararFalaAdd();  // e o do Adicionar
  S.conf = '';
  if (COD.aberto && !st.cod) fecharCodigo();  // e fecha a câmera do código de barras
  if (S.sel && !st.sel) S.sel = null; // o Voltar do celular sai do Selecionar
  if (!st.painel) { S.ch.rapidas = false; S.ch.editando = null; }  // e fecha as perguntas prontas
  if (st.t && st.t !== S.tela) { S.tela = st.t; window.scrollTo(0, 0); }
  render();
  salvarNotas();
});
