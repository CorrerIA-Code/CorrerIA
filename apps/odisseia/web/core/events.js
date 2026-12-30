/* O clique, escrever, escolher e as teclas. */
import { searchTMDB } from "../api/lists.js";
import { readPhoto } from "../components/barcode.js";
import { $, stash } from "../components/icons.js";
import { filterSide, setSIDEQ } from "../components/nav.js";
import { shrink, readPhotoList } from "../components/photos.js";
import { applySearches, bq } from "../components/search.js";
import { nameOf } from "../components/title-row.js";
import { renderDialogWindow } from "../components/window.js";
import { ep, closedList, hasStopped, noAccent } from "../helpers/format.js";
import { readWithAI } from "../screens/add-title.js";
import { loadIA, sendConversation, onCellphone } from "../screens/chat.js";
import { luckChanged, luckIsValid } from "../screens/draw-title.js";
import { readSubs } from "../screens/settings-data.js";
import { eachWrote, eachWrite } from "../screens/settings-options.js";
import { whose, writeNote, saveNote } from "../screens/title-sheet.js";
import { noSkip } from "../shared/keep-scroll.js";
import { toast } from "../shared/toast.js";
import { ACTIONS } from "./actions.js";
import { doChange } from "./changes.js";
import { storeClose } from "./navigation.js";
import { render } from "./render.js";
import { S, api, readJSON } from "./state.js";

// Os Últimos pedidos abertos continuam abertos quando a tela se desenha de novo (como o S.usoAberto do CorrerIA): os Deixados de fora, uma
// lista dentro do cartão, também: a seta, o ícone, o número, e aberto continua aberto. No toque, e não no toggle: a lista que já nasce
// aberta no computador também dispara o toggle, e ficava aberta no celular sem ninguém ter tocado nela
function rememberList(d) {
  const has = c => d.classList.contains(c), opened = !d.open;
  if (has('usage-where')) S.usoOndeAberto = opened;  // A dobra das notas
  else if (has('usage-last')) S.usoAberto = opened;
  else if (has('news-outside')) S.novForaAberto = opened;
}
document.addEventListener('click', ev => {
  const title = ev.target.closest('details > summary');
  if (title) rememberList(title.parentElement);
  const el = ev.target.closest('[data-a]');
  if (el && ACTIONS[el.dataset.a] && !el.disabled) { ev.preventDefault(); ACTIONS[el.dataset.a](el); return; }
  // O toque no número do Outro já o marca (escrever troca, sem apagar antes), depois de o navegador pôr o cursor
  const days = ev.target.dataset && ev.target.dataset.cada;
  if (days) setTimeout(() => { if (!(S.cada[days] || {}).escreveu) ev.target.select(); });
  const field = ev.target.closest('[data-campo]');
  if (field) {
    ev.preventDefault();
    const F = new Set(readJSON('odisseia-campos', [])), k = field.dataset.campo, came = !!(S.folha && S.folha.nov && field.closest('.news-field'));
    if (came) S.folha.nov = false;
    if (F.has(k) && !came) F.delete(k); else F.add(k);
    stash('odisseia-campos', JSON.stringify([...F]));
    noSkip(`[data-campo="${CSS.escape(k)}"]`, render);
    return;
  }
  const fold = ev.target.closest('[data-fold]');
  if (fold) {
    const F = closedList(), k = fold.dataset.fold;
    if (F.has(k)) F.delete(k); else F.add(k);
    stash('odisseia-fechadas', JSON.stringify([...F]));
    noSkip(`[data-fold="${CSS.escape(k)}"]`, render);
  }
});
document.addEventListener('contextmenu', ev => {
  const b = ev.target.closest && ev.target.closest('#app .line-heading .heading[data-a="abrir"]');
  if (!b || S.sel || !b.closest('.list-g').querySelector('[data-a="sel-comecar"]')) return;  // O Selecionar fica na linha de cima, fora dos cartões dos grupos
  ev.preventDefault();
  try { navigator.vibrate && navigator.vibrate(12); } catch { /* sem vibração */ }
  S.sel = new Set([b.dataset.id]);
  history.pushState({ t: S.tela, sel: 1 }, '');
  render();
});
document.addEventListener('keydown', ev => {
  if ((ev.key === 'Enter' || ev.key === ' ') && ev.target.matches('[data-fold]')) { ev.preventDefault(); ev.target.click(); }
  if (ev.key === 'Escape' && S.folha && !(window.__selectSheet && window.__selectSheet.isOpen())) { if (S.sair) { S.sair = false; render(); } else storeClose(); }
  // a Conversa: com teclado de verdade, o Enter envia; no celular, é uma linha nova (o botão envia), como nos outros apps
  if (ev.key === 'Enter' && !ev.shiftKey && ev.target.id === 'conv-text' && !onCellphone() && !ev.isComposing) { ev.preventDefault(); sendConversation(); }
  if (ev.key === 'Enter' && !ev.shiftKey && ev.target.id === 'mem-texto') { ev.preventDefault(); ACTIONS['mem-add'](); }
  if (ev.key === 'Enter' && !ev.shiftKey && ev.target.id === 'perg-nova') { ev.preventDefault(); ACTIONS['perg-add'](); }
  if (ev.key === 'Enter' && !ev.shiftKey && ev.target.classList && ev.target.classList.contains('question-txt')) { ev.preventDefault(); ev.target.blur(); }
  if (ev.key === 'Enter' && ev.target.id === 'f-key') { ev.preventDefault(); ACTIONS['chave-salvar']($('[data-a="chave-salvar"]')); }
  if (ev.key === 'Enter' && ev.target.id === 'f-gb') { ev.preventDefault(); ACTIONS['gb-salvar']($('[data-a="gb-salvar"]')); }
  if (ev.key === 'Enter' && (ev.target.id === 'f-page' || ev.target.id === 'f-pages')) { ev.preventDefault(); ACTIONS.pagina(); }
  if (ev.key === 'Enter' && ev.target.dataset && ev.target.dataset.cada) { ev.preventDefault(); ev.target.blur(); }  // Sair do campo grava
  if (ev.key === 'Enter' && ev.target.id === 'f-igdb-secret') { ev.preventDefault(); ACTIONS['igdb-salvar']($('[data-a="igdb-salvar"]')); }
  if (ev.key === 'Enter' && ev.target.dataset && ev.target.dataset.loja) { ev.preventDefault(); ACTIONS['loja-conectar']($(`[data-a="loja-conectar"][data-v="${ev.target.dataset.loja}"]`)); }
  if (ev.key === 'Enter' && ev.target.id === 'f-itad') { ev.preventDefault(); ACTIONS['itad-salvar']($('[data-a="itad-salvar"]')); }
  // o nome da categoria: um campo de uma linha só, o Enter salva
  if (ev.key === 'Enter' && !ev.shiftKey && ev.target.id === 'cat-nome') { ev.preventDefault(); ACTIONS['cat-salvar']($('[data-a="cat-salvar"]')); }
  // No Escrever à mão também, menos na Sinopse, que tem linhas
  if (ev.key === 'Enter' && !ev.shiftKey && ev.target.dataset && ev.target.dataset.mao && ev.target.id !== 'mao-sinopse') { ev.preventDefault(); ACTIONS['mao-salvar']($('[data-a="mao-salvar"]')); }
});
document.addEventListener('input', ev => {
  const id = ev.target.id;
  if (ev.target.dataset && ev.target.dataset.bqCampo) {  // A busca rápida
    const k = ev.target.dataset.bqCampo, before = !!noAccent(bq(k));
    S.bq = Object.assign({}, S.bq, { [k]: ev.target.value });
    if (k === 'config' && before !== !!noAccent(ev.target.value)) render(); else applySearches();
    return;
  }
  if (ev.target.dataset && ev.target.dataset.cada) { eachWrote(ev.target); return; }  // O Outro do Conferir a cada
  if (id === 'lucky-min') {  // O Outro do Tempo, em minutos
    const o = S.sorte;
    o.txt = ev.target.value.replace(/\D/g, '');
    o.min = luckIsValid(o.txt) ? +o.txt : 0;
    luckChanged();
    return;
  }
  if (id === 'side-q') { setSIDEQ(ev.target.value); filterSide(); }  // O Procurar das Categorias, na barra do lado
  if (id === 'b-text') { S.busca.texto = ev.target.value; render(); }
  if (id === 'v-text') { S.vtexto = ev.target.value; render(); }
  if (id === 'f-notas') { const t = S.folha && S.e.titulos.find(x => x.id === S.folha.id); if (t) writeNote(t, ev.target.value); }
  if (id === 'add-q') { S.add.q = ev.target.value; searchTMDB(); }
  if (id === 'add-colar-txt' && S.add) S.add.colar = ev.target.value;
  if (id === 'ass-texto') S.ass.texto = ev.target.value;
  if (id === 'cat-nome' && S.catf) S.catf.nome = ev.target.value;
  if (ev.target.dataset.mao && S.mao) S.mao[ev.target.dataset.mao] = ev.target.value;
  if (id === 'perg-nova' && S.ch.editando) S.ch.editando.rascunho = ev.target.value;
  if (ev.target.dataset && ev.target.dataset.edI != null && S.ch.editando) S.ch.editando.lista[Number(ev.target.dataset.edI)] = ev.target.value;
  if (id === 'conv-text') {  // o botão troca entre o Falar e o Enviar quando o campo fica vazio ou não
    const before = !S.ch.texto.trim();
    S.ch.texto = ev.target.value;
    if (before !== !S.ch.texto.trim()) renderDialogWindow();
  }
});
// Ao sair do número do Outro. Um instante depois, para o toque numa das prontas vir antes; a tela desenhada de novo com a pessoa escrevendo devolve
// o foco ao campo, e aí ela não saiu
document.addEventListener('focusout', ev => {
  const k = ev.target.dataset && ev.target.dataset.cada;
  if (k) setTimeout(() => { const c = $('#every-' + k); if (S.cada[k] && !(c && c === document.activeElement)) eachWrite(k, true); }, 200);
});
/* A tela desenhada de novo enquanto a pessoa escolhe o arquivo (a lista acabou de abrir, outro aparelho mudou algo) troca o <input>, e o «change» do
   antigo não chegava ao documento: a foto escolhida se perdia. O próprio <input> avisa */
export const chooseFile = i => { if (!i) return; i.onchange = () => { if (!i.isConnected) fieldChanged({ target: i }); }; i.click(); };
document.addEventListener('change', fieldChanged);
function fieldChanged(ev) {
  const id = ev.target.id, t = S.folha && S.e.titulos.find(x => x.id === S.folha.id);
  if (ev.target.dataset.assCol) {  // A coluna de cada coisa, na planilha que ninguém reconheceu
    const e = S.ass.colunas.escolha, k = ev.target.dataset.assCol, v = ev.target.value;
    if (v === '') delete e[k]; else e[k] = +v;
    render();
    return;
  }
  if (id === 'code-photo' && ev.target.files && ev.target.files[0]) { readPhoto(ev.target.files[0]); ev.target.value = ''; return; }
  if ((id === 'add-read-photo' || id === 'mao-foto-arquivo') && ev.target.files && ev.target.files[0]) {  // A foto diminuída, como na Conversa
    const file = ev.target.files[0], url = URL.createObjectURL(file), img = new Image();
    ev.target.value = '';
    img.onload = () => {
      const b = shrink(img, id === 'mao-foto-arquivo' ? 720 : 1600, 0.85).split(',')[1];
      URL.revokeObjectURL(url);
      if (id !== 'mao-foto-arquivo') return readWithAI({ anexos: [{ tipo: 'image/jpeg', b64: b }] }, 'foto');
      if (S.mao) { Object.assign(S.mao, { foto: b, sem_foto: false }); render(); }  // A da capa do Escrever à mão
    };
    img.onerror = () => { URL.revokeObjectURL(url); toast('Não consegui abrir a foto.'); };
    img.src = url;
    return;
  }
  if (id === 'f-temp' && t) {
    const n = +ev.target.value;
    if (!n) { delete S.tempEsc[t.id]; doChange(t.id, { temp: 0, ep: 0, pessoa: whose(t) }, x => `${x.nome}: nenhum episódio visto.`).then(wasDone => { if (!wasDone) render(); }); return; }
    S.tempEsc[t.id] = n;
    render();
  }
  if (id === 'f-ep' && t && ev.target.value) {
    const src = whose(t), temp = S.tempEsc[t.id] != null ? S.tempEsc[t.id] : hasStopped(t, src).temp;
    delete S.tempEsc[t.id];
    doChange(t.id, { temp, ep: +ev.target.value, pessoa: src }, x => `${x.nome}: ${src && src !== S.e.eu ? nameOf(src) + ' ' : ''}parou em ${ep(hasStopped(x, src).temp, hasStopped(x, src).ep)}.`).then(wasDone => { if (!wasDone) render(); });  // não gravou: a caixa volta ao que está guardado
  }
  if (id === 'f-notas' && t) saveNote(t.id);
  if (id === 'nov-hora' || id === 'pre-hora' || id === 'sai-hora' || id === 'ser-hora') {  // O Horário das Novidades dos jogos; O dos preços
    api.post('ajustes', { [id.replace('-', '_')]: ev.target.value }).then(r => { S.e.ajustes = r.ajustes; render(); }).catch(err => toast(err.message));
    return;
  }
  const k = ev.target.dataset && ev.target.dataset.ajSel;  // A IA de cada uso
  if (k) {
    api.post('ajustes', { [k]: ev.target.value }).then(r => {
      S.e.ajustes = r.ajustes;
      if (k !== 'fala') S.ia = Object.assign({}, S.ia, { [k.slice(3)]: ev.target.value });
      // o Falar diz com qual vai transcrever; Se a IA está pronta (e o que saiu) depende da escolhida (o CorrerIA)
      if (k !== 'ia_pesquisa') loadIA();
      render();
    }).catch(err => toast(err.message));
  }
  if (id === 'conv-photo-file' && ev.target.files[0]) { readPhotoList(Array.from(ev.target.files)); ev.target.value = ''; }
  if (id === 'watched-file' && ev.target.files[0]) {
    const r = new FileReader();
    r.onload = () => readSubs({ arquivo: String(r.result).split(',')[1] || '' });
    r.onerror = () => toast('Não consegui ler o arquivo.');
    r.readAsDataURL(ev.target.files[0]);
    ev.target.value = '';
  }
  if (id === 'data-file' && ev.target.files[0]) {
    const f = ev.target.files[0], r = new FileReader();
    r.onload = () => { S.importar = { nome: f.name, b64: String(r.result).split(',')[1] || '' }; render(); };
    r.readAsDataURL(f);
    ev.target.value = '';
  }
}
