/* O que cada botão faz. */
import { addOne, searchTMDB, loadList, itemOf, changeSaga, sagaOf, saveSearch, collectionText } from "../api/lists.js";
import { readCode } from "../components/barcode.js";
import { stashes, statusOnly } from "../components/fields.js";
import { ages, hasAge } from "../components/header.js";
import { $, closedFold, openFilters, stored, stash } from "../components/icons.js";
import { categoryOnly } from "../components/nav.js";
import { brDate, nameOf, sortKey, pageTxt, watchedAt } from "../components/title-row.js";
import { openAdder, speakAdd, speakConversation, stopSpeech } from "../components/voice.js";
import { renderDialogWindow } from "../components/window.js";
import { copy, ep, todayISO, enabled, hasStopped, person, plural } from "../helpers/format.js";
import { openSpeak, readWithAI } from "../screens/add-title.js";
import { KEEP, categories } from "../screens/categories.js";
import { ORDER, REL_ITEMS, yearMonth, calNow, loadGr, focusOn, grFilter, storePer, renderMonth, relItems, saveGr } from "../screens/charts.js";
import { QUESTION_UI, openConversation, openQuestions, loadIA, sendConv, sendConversation, closeQuestions, haAndroid, screenMap, questions } from "../screens/chat.js";
import { togetherOf, togetherRequest, togetherCan, togetherTitles, luckChanged, luckIsValid, pickRandom, drawable } from "../screens/draw-title.js";
import { lookFreeGames, toggledStores } from "../screens/free-games.js";
import { requestAgain } from "../screens/home.js";
import { newsOf, newsNew, byNews } from "../screens/more.js";
import { LIBRARY_STATUS, STORE_NAME, loadLibrary, loadPre, watchStores } from "../screens/prices.js";
import { loadNews, markNewsSeen, watchNews } from "../screens/research.js";
import { WATCHED_ITEMS, streamOn, uniqueOnes } from "../screens/search.js";
import { readSubs, requestGroupSignature, bySignature, searchSignature, refreshTables, titlesN } from "../screens/settings-data.js";
import { watchKindle } from "../screens/settings-integrations.js";
import { eachT } from "../screens/settings-options.js";
import { SEEING, saveNote } from "../screens/title-sheet.js";
import { editAccess } from "../shared/access.js";
import { keyboard } from "../shared/keep-focus.js";
import { noSkip } from "../shared/keep-scroll.js";
import { draw, travar } from "../shared/lit.js";
import { opening } from "../shared/opening.js";
import { refuse } from "../shared/refuse-field.js";
import { foldSide } from "../shared/side-menu.js";
import { toast } from "../shared/toast.js";
import { open, loadAll, checkRev, undo, doChange, newRev, completedExit, takeOffList, replace } from "./changes.js";
import { chooseFile } from "./events.js";
import { openSheet, closeSheet, photoStore, storeClose, goTo, handOf } from "./navigation.js";
import { render, savedInDialog } from "./render.js";
import { DIALOG, S, api, readJSON, ref, statusN } from "./state.js";
import { applyColor, applyTheme, freeColor } from "./theme.js";
import { importFile } from "../api/import-file.js";

function vCat(v) {
  S.vcat[S.hist] = v; const ab = WATCHED_ITEMS.find(([k]) => k === S.hist && enabled().includes(k)); if (!ab) S.vcat[(WATCHED_ITEMS.find(([k]) => enabled().includes(k)) || [''])[0]] = v; stash('odisseia-vistos-cat', JSON.stringify(S.vcat)); render();
}
/* O mesmo toque põe e tira de uma lista guardada; o segundo de dois toques seguidos espera o primeiro voltar, para contar com ele */
let turn = Promise.resolve();
const putOrTake = (v, read, write) => (turn = turn.then(() => {
  const list = new Set(read());
  if (list.has(v)) list.delete(v); else list.add(v);
  return write([...list]);
}));
export const ACTIONS = {
  conversa: () => openConversation(),
  'uso-dia': el => { S.usoDia = el.dataset.v; render(); },
  'falar-top': () => openSpeak(),
  'voz-mic': () => speakAdd(),
  'voz-pronto': () => speakAdd(),
  'conv-ideia': el => { const t = el.dataset.v; if (S.ch.rapidas || S.ch.editando) closeQuestions(); sendConversation(t, { ready: true }); },
  'perg-rapidas': () => (S.ch.rapidas || S.ch.editando ? closeQuestions() : openQuestions({ rapidas: true })),
  'perg-editar': () => openQuestions({ editando: { lista: questions().lista.slice(), rascunho: '' } }),
  'perg-dobra': el => { const F = readJSON('odisseia-perguntas-fechadas', {}); F[el.dataset.v] = !F[el.dataset.v]; stash('odisseia-perguntas-fechadas', JSON.stringify(F)); renderDialogWindow(); },
  'perg-por': el => { if (!S.ch.editando.lista.includes(el.dataset.v)) S.ch.editando.lista.push(el.dataset.v); renderDialogWindow(); },
  'perg-tirar': el => { S.ch.editando.lista.splice(Number(el.dataset.v), 1); renderDialogWindow(); },
  'perg-add': () => {
    const ed = S.ch.editando, t = (ed.rascunho || '').trim();
    if (!t) { const x = $('#perg-nova'); if (x) x.focus(); return; }
    ed.lista.push(t); ed.rascunho = ''; renderDialogWindow();
  },
  'perg-padrao': () => { stash(QUESTION_UI, 'null'); S.ch.editando = { lista: questions().pad.slice(), rascunho: '' }; renderDialogWindow(); },
  'perg-pronto': () => {
    // uma pergunta mudada vale como ficou; uma apagada até ficar vazia sai; as do app (as 6 de início) seguem o app
    const ed = S.ch.editando, t = (ed.rascunho || '').trim(), itemList = ed.lista.map(q => String(q || '').trim()).filter(Boolean).concat(t ? [t] : []);
    stash(QUESTION_UI, itemList.join('\n') === questions().pad.join('\n') ? 'null' : JSON.stringify(itemList));
    closeQuestions();
  },
  'conv-enviar': () => sendConversation(),
  'conv-falar': () => speakConversation(),
  'conv-falar-x': () => { stopSpeech(); render(); },
  'conv-foto': () => { const i = $('#conv-photo-file'); i.multiple = !haAndroid(); chooseFile(i); },
  'conv-tirar-foto': el => { S.ch.anexos.splice(+el.dataset.v || 0, 1); render(); },
  'conv-antes': async () => {
    try { const r = await api.get('conversa?ate=' + S.conv.antes); S.conv = Object.assign({}, S.conv, { mensagens: [...r.mensagens, ...S.conv.mensagens], antes: r.antes }); render(); } catch (err) { toast(err.message); }
  },
  'conv-nova': async () => { try { S.conv = await api.post('conversa/nova', {}); S.ch.texto = ''; S.ch.anexos = []; render(); } catch (err) { toast(err.message); } },
  'conv-sim': async el => {
    const v = el.dataset.v;  // lido antes: depois da pintura, o botão tocado pode já ser outro
    try { S.conv = await sendConv('conversa/sim', { sim: v === '1' }, [v, S.conv && S.conv.mensagens.length]); S.ch.rolar = true; render(); } catch (err) { toast(err.message); return; }
    if (v === '1') { try { await checkRev(); } catch { /* depois */ } }
  },
  'ia-verificar': () => { S.ia = null; render(); loadIA(true); },
  'mem-add': async () => {
    const t = ($('#mem-texto') || {}).value || '';
    if (!t.trim()) { const x = $('#mem-texto'); if (x) x.focus(); return; }
    try { S.mem = await api.post('memoria-ia', { acao: 'nova', texto: t }); $('#mem-texto').value = ''; render(); toast('Guardado na Memória da IA'); } catch (err) { toast(err.message); }
  },
  'mem-del': async el => { try { S.mem = await api.post('memoria-ia', { acao: 'apagar', id: el.dataset.v }); render(); } catch (err) { toast(err.message); } },
  ir: el => goTo(el.dataset.v),
  'lado-dobrar': () => foldSide(),
  voltar: () => history.back(),
  // abre nas listas prontas, sem o foco no campo (o teclado não sobe por cima delas): em Mais › Categorias, uma categoria nova
  adicionar: () => {
    if (S.tela === 'categorias') {
      const k = enabled()[0];
      S.catf = { nome: '', cor: freeColor(S.e.categorias[k] || []), k };
      openSheet({ tipo: 'categoria', k, id: '', escolher: !uniqueOnes() && enabled().length > 1 });
      return;
    }
    openAdder(); },
  fechar: () => storeClose(),
  'bq-limpar': el => { const v = el.dataset.v; S.bq = Object.assign({}, S.bq, { [v]: '' }); render(); const i = $('#bq-' + v); if (i) i.focus(); },
  'sair-ficar': () => { S.sair = false; render(); },
  'sair-nada': () => {},
  'sair-descartar': () => { S.sair = false; closeSheet(); },
  'sair-salvar': () => { S.sair = false; const b = $(`#window [data-a="${{ lote: 'lote-aplicar', mao: 'mao-salvar' }[S.folha && S.folha.tipo] || 'cat-salvar'}"]`); if (b) ACTIONS[b.dataset.a](b); else render(); },
  'stream-ver': el => openSheet({ tipo: 'stream', nome: el.dataset.v }),
  abrir: el => openSheet({ tipo: 'titulo', id: el.dataset.id, nov: !!el.closest('#para-ler, #nov-jogos') }, !!S.folha && S.folha.tipo === 'stream'),  // Do Agora e das Pesquisas da IA, direto nas novidades
  'add-tipo': el => { S.add.tipo = el.dataset.v; if (S.add.q.trim().length >= 2) { S.add.res = null; searchTMDB(); } render(); },
  'add-lista': el => { S.add.lista = el.dataset.v; stash('odisseia-lista', S.add.lista); render(); },
  'add-mais': () => loadList(true),
  'add-limpar': () => { Object.assign(S.add, { q: '', res: null, erro: '', falhas: [] }); render(); const i = $('#add-q'); if (i) i.focus(); },
  'add-de-novo': () => {  // A busca ou a lista pronta que não veio (ou veio pela metade)
    const a = S.add;
    Object.assign(a, { erro: '', falhas: [] });
    if (a.q.trim().length >= 2) { a.res = null; searchTMDB(); } else delete a.listas[a.lista + ':' + a.tipo];
    render();
  },
  'col-de-novo': () => { S.col = null; render(); },
  'dados-de-novo': () => { S.dados = null; render(); },
  'add-codigo': () => readCode(),
  'add-foto': () => chooseFile($('#code-photo')),
  'add-colar': () => openSheet({ tipo: 'colar' }, true),
  'add-colar-ler': () => {
    const t = (S.add.colar || '').trim();
    if (!t) { const x = $('#add-colar-txt'); if (x) x.focus(); return toast('Cole a mensagem.'); }
    closeSheet();
    readWithAI({ texto: t }, 'mensagem');
  },
  'add-ler': () => chooseFile($('#add-read-photo')),
  'add-resto': () => readWithAI({ texto: S.add.lidos.resto }, S.add.lidos.de, S.add.lidos),
  'add-lidos-x': () => { S.add.lidos = null; render(); },
  'cod-fechar': () => history.back(),
  'cz-abrir': async el => {
    const r = itemOf(el);
    if (r.tipo === 'colecao' || r.tipo === 'colecao_jogos') { S.col = null; S.colCat = null; openSheet({ tipo: 'colecao', id: ref(r), jogo: r.tipo === 'colecao_jogos' }, true); return; }
    if (r.ja) { openSheet({ tipo: 'titulo', id: r.ja }, true); return; }
    travar(el);
    try {
      const x = await addOne(r, 'quero');
      openSheet({ tipo: 'titulo', id: x.titulo.id }, true);
      if (DIALOG && x.novo) DIALOG.criado = { id: x.titulo.id, nome: x.titulo.nome, n: S.folhas.length };
    } catch (err) { el.disabled = false; toast(err.message); }
  },
  'cz-quero': async el => {
    const r = itemOf(el);
    travar(el);
    // No Quero ver, o marcador fica marcado e o mesmo toque tira da lista, com o Desfazer
    if (r.ja && r.situacao === 'quero') {
      const id = r.ja;
      try {
        const x = await api.post('titulo', { acao: 'apagar_varios', ids: [id] });
        S.e.titulos = S.e.titulos.filter(t => t.id !== id);
        newRev(x.rev);
        r.ja = null; r.situacao = null;
        render();
        toast(`${r.nome}: fora da lista.`, { rotulo: 'Desfazer', fazer: async () => {
          try { const v = await api.post('titulo', { acao: 'restaurar', titulos: x.apagados }); v.titulos.forEach(replace); newRev(v.rev); r.ja = id; r.situacao = 'quero'; render(); toast('Desfeito.'); } catch (err) { toast(err.message); }
        } });
      } catch (err) { el.disabled = false; toast(err.message); }
      return;
    }
    try { const x = await addOne(r, 'quero'); toast(`${x.titulo.nome}: ${statusN(x.titulo.tipo, 'quero')}.`); render(); savedInDialog(x.titulo.nome); } catch (err) { el.disabled = false; toast(err.message); }
  },
  // uma série inteira (até o último episódio que saiu) ou um filme, já como Visto, sem sair da janela
  'cz-visto': async el => {
    const r = itemOf(el);
    travar(el);
    try {
      let t;
      if (r.ja) {
        const x = await api.post('titulo', { acao: 'mudar', id: r.ja, campos: { situacao: 'visto' } });
        replace(x.titulo); newRev(x.rev); t = x.titulo; r.situacao = 'visto';
      } else t = (await addOne(r, 'visto')).titulo;
      toast(`${t.nome}: ${statusN(t.tipo, 'visto')}` + (t.tipo === 'serie' && t.temp ? `, até ${ep(t.temp, t.ep)}.` : '.'));
      render();
      savedInDialog(t.nome);
    } catch (err) { el.disabled = false; toast(err.message); }
  },
  'abrir-colecao': el => { S.col = null; S.colCat = null; openSheet({ tipo: 'colecao', id: +el.dataset.id, jogo: !!el.dataset.j }, true); },
  'cz-colecao': el => { S.col = null; S.colCat = null; openSheet({ tipo: 'colecao', id: +el.dataset.id, jogo: !!el.dataset.j }, true); },
  // a coleção inteira de uma vez, sem abrir: Já vi todos (os que já saíram) ou Quero ver todos
  'cz-col-todos': async el => {
    const r = itemOf(el), status = el.dataset.v;
    travar(el);
    try {
      const x = await api.post('titulo', { acao: 'adicionar_colecao', colecao: ref(r), tipo: r.tipo === 'colecao_jogos' ? 'jogo' : 'filme', situacao: status });
      r.situacao = status;
      toast(collectionText(x, status));
      await loadAll();
      savedInDialog(x.nome);
    } catch (err) { el.disabled = false; toast(err.message); }
  },
  'col-todos': async el => {
    const v = el.dataset.v;
    travar(el);
    try {
      const r = await api.post('titulo', Object.assign({ acao: 'adicionar_colecao', colecao: S.col.id, tipo: S.col.jogo ? 'jogo' : 'filme', situacao: v },
        S.colCat && S.colCat !== KEEP ? { categoria: S.colCat } : {}));
      toast(collectionText(r, v));
      S.col = null;
      await loadAll();
      savedInDialog(r.nome);
    } catch (err) { el.disabled = false; toast(err.message); }
  },
  sit: async el => {  // Também o atalho da linha (com o data-id)
    const v = el.dataset.v, id = el.dataset.id || S.folha.id, t = S.e.titulos.find(x => x.id === id) || {};
    const name = { lendo: 'Lendo', jogando: 'Jogando', acompanhando: 'Acompanhando' }[v] || statusN(t.tipo, v);
    const notice = x => `${x.nome}: ${name}` + (v === 'visto' && x.temp ? `, até ${ep(x.temp, x.ep)}.` : '.');
    const fields = t.tipo === 'jogo' && v !== 'visto' ? { situacao: 'quero', jogando: v === 'jogando', acompanhando: v === 'acompanhando' }
      : t.tipo !== 'livro' || v === 'visto' ? { situacao: v } : { situacao: 'quero', pagina: v === 'lendo' ? Math.max(1, t.pagina || 0) : 0 };  // O Lendo põe a página
    if (el.dataset.id) travar(el);
    if (!await doChange(id, fields, notice)) el.disabled = false;
    else if (S.folha && S.folha.tipo === 'sit-titulo') closeSheet();
  },
  pagina: () => {
    const cp = $('#f-page'), ct = $('#f-pages'), v = cp.value.trim(), tot = ct.value.trim();  // o botão e o Enter ficam ao lado do campo
    const bad = !/^\d{1,5}$/.test(v) ? cp : tot && !/^\d{1,5}$/.test(tot) ? ct : null;
    if (bad) { toast('Escreva a página em números.'); refuse(bad); return; }
    const t = S.e.titulos.find(x => x.id === S.folha.id);
    return doChange(t.id, Object.assign({ pagina: +v }, tot && +tot !== t.paginas ? { paginas: +tot } : {}), x => `${x.nome}: ${x.pagina ? pageTxt(x) : 'ainda não começou'}.`);
  },
  'nota-salvar': el => saveNote(el.dataset.id),
  cat: async el => { await doChange(S.folha.id, { categoria: el.dataset.v }); if (S.folha && S.folha.tipo === 'cat-titulo') closeSheet(); },
  'add-mao': () => {
    const l = enabled();
    S.mao = Object.assign(handOf({}), { tipo: l.includes(S.add.tipo) ? S.add.tipo : l[0] });
    openSheet({ tipo: 'mao' }, true);
    if (S.add.q.trim()) { S.mao.nome = S.add.q.trim(); render(); }  // o que se procurou já é o nome (e conta como escrito)
  },
  'mao-editar': el => { const t = S.e.titulos.find(x => x.id === el.dataset.id); if (t) { S.mao = handOf(t); openSheet({ tipo: 'mao', id: t.id }, true); } },
  'mao-tipo': el => { S.mao.tipo = el.dataset.v; render(); },
  'mao-foto': () => chooseFile($('#mao-foto-arquivo')),
  'mao-sem-foto': () => { Object.assign(S.mao, { foto: '', sem_foto: true }); render(); },
  'mao-salvar': async el => {
    const f = S.folha, m = S.mao;
    if (!m.nome.trim()) { toast('Escreva o nome.'); refuse($('#mao-nome')); return; }
    travar(el);
    try {
      const r = await api.post('titulo', Object.assign({ acao: 'escrever' }, m, f.id ? { id: f.id } : {}));
      if (r.novo) S.e.titulos.unshift(r.titulo); else replace(r.titulo);
      newRev(r.rev);
      f.orig = photoStore(f);
      toast(r.novo ? `${r.titulo.nome}: ${statusN(r.titulo.tipo, 'quero')}.` : 'Salvo.');
      if (f.id) closeSheet(); else openSheet({ tipo: 'titulo', id: r.titulo.id });
    } catch (err) { el.disabled = false; toast(err.message); }
  },
  'sit-rapida': el => openSheet({ tipo: 'sit-titulo', id: el.dataset.id }, true),
  'cat-rapida': el => openSheet({ tipo: 'cat-titulo', id: el.dataset.id }, true),
  'col-cat': el => { S.colCat = el.dataset.v; render(); },
  agrupar: el => { stash('odisseia-agrupar', el.dataset.v); render(); },
  ordenar: el => {
    const k = el.dataset.v;
    stash(sortKey(), k + (el.classList.contains('on') && !(stored(sortKey()) || '').endsWith('-i') ? '-i' : ''));
    render();
  },
  'ordenar-dobra': () => { stash('odisseia-ordenar-fechado', closedFold('odisseia-ordenar-fechado') ? '0' : '1'); noSkip('#sort-l', render); },
  'vercomo-dobra': () => { stash('odisseia-ver-fechado', closedFold('odisseia-ver-fechado') ? '0' : '1'); noSkip('#view-as-l', render); },
  'agrupar-dobra': () => { stash('odisseia-agrupar-fechado', closedFold('odisseia-agrupar-fechado') ? '0' : '1'); noSkip('#grouping-l', render); },
  // Vai só quem entrou ou saiu: duas pessoas marcando ao mesmo tempo, cada uma no seu celular, não se apagam
  'quem-todos': () => { const t = S.e.titulos.find(x => x.id === S.folha.id), ids = S.e.pessoas.map(p => p.id); doChange(t.id, { [ids.every(p => t.quem.includes(p)) ? 'quem_tira' : 'quem_poe']: ids }); },
  'ir-categorias': () => { if (S.folha) { S.folha = null; S.folhas = []; history.replaceState({ t: S.tela }, ''); } goTo('categorias'); },
  plataforma: el => { const t = S.e.titulos.find(x => x.id === S.folha.id), p = el.dataset.v; doChange(t.id, { plataforma: t.plataforma === p ? '' : p }); },
  quem: el => { const t = S.e.titulos.find(x => x.id === S.folha.id), p = el.dataset.v; doChange(t.id, { [t.quem.includes(p) ? 'quem_tira' : 'quem_poe']: [p] }); },
  'cada-p': el => { S.folha.p = el.dataset.v; delete S.tempEsc[S.folha.id]; render(); },
  'cada-um': () => { const t = S.e.titulos.find(x => x.id === S.folha.id); delete S.tempEsc[t.id]; doChange(t.id, { cada: !t.cada }); },
  proximo: async el => {
    const id = el.dataset.id, p = el.dataset.p || S.e.eu;
    if (SEEING.has(id)) return;
    SEEING.add(id);
    el.setAttribute('aria-disabled', 'true');
    try {
      const r = await api.post('titulo', { acao: 'proximo', id, ep: [+el.dataset.t, +el.dataset.e], pessoa: p });
      newRev(r.rev);
      if (completedExit(r)) render();
      else {
        replace(r.titulo);
        delete S.tempEsc[id];
        const x = hasStopped(r.titulo, p);
        if (r.antes) toast(`${r.titulo.nome}: ${ep(x.temp, x.ep)} visto${x !== r.titulo && p !== S.e.eu ? ` por ${nameOf(p)}` : ''}.` + (r.titulo.situacao === 'visto' ? ' A série acabou.' : ''), undo(id, r.antes));
        render();
      }
    } catch (err) { toast(err.message); }
    setTimeout(() => { SEEING.delete(id); document.querySelectorAll(`[data-a="proximo"][data-id="${CSS.escape(id)}"]`).forEach(b => b.removeAttribute('aria-disabled')); }, 800);
  },
  atualizar: async el => {
    travar(el);
    try { const r = await api.post('titulo', { acao: 'atualizar', id: el.dataset.id }); replace(r.titulo); toast(r.titulo.tipo === 'livro' ? 'Atualizado pela Open Library.' : `Atualizado pelo ${r.titulo.tipo === 'jogo' ? 'IGDB' : 'TMDB'}.`); render(); } catch (err) { el.disabled = false; toast(err.message); }
  },
  // A pergunta que abre embaixo da tela rola até aparecer inteira
  conf: el => { S.conf = el.dataset.v; render(); const c = $('#app .confirm-box'); if (c) c.scrollIntoView({ block: 'nearest' }); },
  'conf-nao': () => { S.conf = ''; S.importar = null; render(); },
  apagar: async el => {
    travar(el);
    try {
      await takeOffList(el.dataset.id, stashes() ? 'Apagado.' : 'Saiu da lista.');  // Sem guardar o que foi concluído, terminar é tirar da lista
      closeSheet();
    } catch (err) { el.disabled = false; toast(err.message); }
  },
  filtros: () => { stash('odisseia-filtros', openFilters('odisseia-filtros') ? 'fechado' : 'aberto'); noSkip('#app .filters-h', render); },
  'vistos-filtros': () => { stash('odisseia-vistos-filtros', openFilters('odisseia-vistos-filtros') ? 'fechado' : 'aberto'); noSkip('#watched-filters', render); },
  'b-limpar': () => { S.busca.texto = ''; render(); },
  'b-limpar-filtros': () => { Object.assign(S.busca, { tipo: '', situacao: '', quem: '', categoria: '', agora: '', ate: '' }); saveSearch(); render(); },
  'v-limpar': () => { S.vtexto = ''; render(); },
  'v-limpar-filtros': () => vCat(''),
  'ver-mais': el => { S.abertos.add(el.dataset.v); noSkip('#' + CSS.escape((el.closest('.card') || {}).id || 'app') + ' > .rot', render); },
  sorteio: () => {
    S.sorte = { id: '', ja: [], min: 0, outro: false, txt: '', ate: hasAge() && ages().includes(S.busca.ate) ? S.busca.ate : '', quem: S.e.ajustes.quem ? S.e.pessoas.filter(p => p.em_casa).map(p => p.id) : [] };
    if (!drawable().length) S.sorte.quem = [];  // nada serve a todos os que estão em casa: de qualquer um
    pickRandom();
    openSheet({ tipo: 'sorteio' });
  },
  'sorte-outro': () => { pickRandom(); render(); },
  'sorte-ate': el => { S.sorte.ate = el.dataset.v; luckChanged(); },
  'sorte-quem': el => { const q = S.sorte.quem, v = el.dataset.v; S.sorte.quem = q.includes(v) ? q.filter(x => x !== v) : [...q, v]; luckChanged(); },
  'sorte-tempo': el => {
    const v = el.dataset.v, o = S.sorte;
    o.outro = v === 'outro';
    o.min = !o.outro ? +v : luckIsValid(o.txt) ? +o.txt : 0;
    luckChanged();
    if (o.outro && keyboard()) $('#lucky-min').focus({ preventScroll: true });  // no celular, o teclado só abre com o toque no campo
  },
  // O Escolher juntos. De início, quem está em casa e tem login
  juntos: () => {
    const p = togetherCan(), home = p.filter(i => i === S.e.eu || (S.e.ajustes.quem && S.sorte && S.sorte.quem.length > 1 ? S.sorte.quem.includes(i) : (person(i) || {}).em_casa));
    if (!togetherOf()) S.jq = home.length > 1 || p.length > 2 ? home : p;
    openSheet({ tipo: 'juntos' }, !!S.folha);
  },
  'juntos-quem': el => { const v = el.dataset.v; S.jq = S.jq.includes(v) ? S.jq.filter(x => x !== v) : [...S.jq, v]; render(); },
  'juntos-comecar': () => togetherRequest({ acao: 'comecar', quem: S.jq, ids: togetherTitles() }),
  'juntos-voto': el => { const J = togetherOf(); if (!S.jIndo) J.meus[S.jUlt = el.dataset.id] = el.dataset.v === 'sim'; return togetherRequest({ acao: 'votar', id: el.dataset.id, sim: el.dataset.v === 'sim' }); },
  'juntos-voltar': () => { const m = Object.keys(togetherOf().meus), id = m.includes(S.jUlt) ? S.jUlt : m[m.length - 1]; S.jUlt = ''; return togetherRequest({ acao: 'votar', id, sim: null }); },
  'juntos-fechar': () => togetherRequest({ acao: 'fechar' }),
  'juntos-seguir': () => togetherRequest({ acao: 'seguir' }),
  'juntos-sair': () => togetherRequest({ acao: 'sair' }),
  'abrir-sorteado': el => openSheet({ tipo: 'titulo', id: el.dataset.id }, true),
  'ver-quero': el => statusOnly('quero', el.dataset.v || ''),
  'lado-cat': el => categoryOnly(el.dataset.v),
  'ir-config': el => { if (el.dataset.v) { S.aba = el.dataset.v; stash('odisseia-aba', S.aba); } if (S.folha) { S.folha = null; S.folhas = []; history.replaceState({ t: S.tela }, ''); } goTo('config'); },
  sobre: () => goTo('sobre'),
  'abre-caminho': el => window.abreCaminho.ir(el.dataset.v.split('/').map(decodeURIComponent), screenMap()),
  'versoes-dobra': () => { S.versoesAbertas = !S.versoesAbertas; noSkip('#versions-l', render); },
  'ir-graficos': () => goTo('graficos'),
  // A Ordem dos cartões
  'gr-ordem-abrir': el => openSheet({ tipo: 'gr-ordem', onde: el.dataset.v }),
  'gr-mostrar': el => {
    const k = ORDER[S.folha.onde].ocultos;
    return putOrTake(el.dataset.v, () => S.e.ajustes[k] || [], hidden => saveGr({ [k]: hidden }));
  },
  'gr-ordem-voltar': () => saveGr({ [ORDER[S.folha.onde].ordem]: [] }),
  'gr-de-novo': () => { loadGr(true); render(); },
  'falta-de-novo': el => { requestAgain(el.dataset.v); render(); },
  // As Novidades dos jogos (Pesquisas da IA, a ficha do jogo e Opções)
  'ir-pesquisas': () => { S.nov = null; S.novErro = ''; goTo('pesquisas'); },
  'nov-de-novo': () => { S.novErro = ''; loadNews(true); render(); },
  'nov-buscar': async el => {
    const id = el.dataset.id;
    S.novBusca = id;
    render();
    try { byNews(await api.post('novidades', { acao: 'buscar', id })); const j = newsOf(id); toast(j && j.res && newsNew(j.res) ? plural(newsNew(j.res), 'novidade nova', 'novidades novas') : 'Nada novo.'); } catch (err) { toast(err.message); }
    S.novBusca = null;
    if (S.folha && S.folha.tipo === 'titulo' && S.folha.id === id) markNewsSeen(id);  // Achadas com a ficha aberta: já lidas
    render();
  },
  'filtro-set': el => {
    const k = el.dataset.k, v = el.dataset.v || '';
    if (v === '__criar') { goTo('categorias'); return; }
    // O aparelho lembra de novo (como nas caixas): a categoria dos Concluídos (o vCat) e os filtros do Buscar
    if (k === 'vcat') { vCat(v); return; }
    if (k === 'g-periodo' || k === 'g-tipo') { grFilter(k, v); return; }  // Os dos Gráficos e do Relatório
    S.busca[k] = v;
    if (k === 'tipo' && !uniqueOnes()) S.busca.categoria = '';
    saveSearch();
    render();
  },
  // O De e o Até do Período: o botão abre e fecha o mês; a data escolhida fecha ele, e o Até acompanha o De
  'g-data': el => {
    const g = S.gr, q = el.dataset.v;
    g.cal = g.cal && g.cal.qual === q ? null : { qual: q, mes: g[q].slice(0, 7), meses: false };
    noSkip('#g-' + q, render);
    const c = $('#app .cal');
    if (c) c.scrollIntoView({ block: 'nearest' });
  },
  'cal-mes': el => {
    const c = calNow(), [a, m] = c.mes.split('-').map(Number), hj = todayISO().slice(0, 7), min = c.futuro ? hj : c.qual === 'ate' ? S.gr.de.slice(0, 7) : '', x = yearMonth(a, m - 1 + +el.dataset.v);
    renderMonth({ mes: x > hj && !c.futuro ? hj : x < min ? min : x });
  },
  'cal-meses': () => renderMonth({ meses: !calNow().meses }),
  'cal-ir': el => renderMonth({ mes: el.dataset.v, meses: false }),
  'visto-data': el => {
    const v = el.dataset.v;
    S.cal = S.cal ? null : { v, mes: v.slice(0, 7), meses: false };
    render();
    focusOn('watched-date');
    const c = $('#window .cal');
    if (c) c.scrollIntoView({ block: 'nearest' });
  },
  'terminar-data': el => {  // O dia para terminar o livro ou a série, de hoje em diante
    const v = el.dataset.v;
    S.cal = S.cal ? null : { v, mes: v.slice(0, 7), meses: false, futuro: true };
    render();
    focusOn('finish-date');
    const c = $('#window .cal');
    if (c) c.scrollIntoView({ block: 'nearest' });
  },
  'terminar-tirar': async () => { S.cal = null; await doChange(S.folha.id, { terminar: '' }, x => `${x.nome}: sem dia para terminar.`); focusOn('finish-date'); },
  'cal-dia': async el => {
    if (S.folha) {
      const future = S.cal.futuro;
      S.cal = null;
      if (future) { await doChange(S.folha.id, { terminar: el.dataset.v }, x => `${x.nome}: terminar até ${brDate(x.terminar)}.`); return focusOn('finish-date'); }
      if (S.folha.tipo === 'lote') { S.lote.data = el.dataset.v; render(); } else await doChange(S.folha.id, { visto_em: el.dataset.v }, x => `${x.nome}: ${watchedAt(x)}.`);
      return focusOn('watched-date');
    }
    const g = S.gr, q = g.cal.qual;
    g[q] = el.dataset.v;
    if (g.ate < g.de) g.ate = g.de;
    g.cal = null;
    storePer();
    render();
    focusOn('g-' + q);
  },
  'nov-apagar': async el => {
    try { byNews(await api.post('novidades', { acao: 'apagar', id: el.dataset.id })); toast('Novidades apagadas.'); render(); } catch (err) { toast(err.message); }
  },
  // O Todos (data-todos) confere de novo também os de há pouco; o Os que faltam, os não conferidos há 3 dias
  'nov-conferir': async el => {
    try { byNews(await api.post('novidades', { acao: 'conferir', ...(el && el.dataset.todos ? { todos: true } : {}) })); watchNews(); render(); } catch (err) { toast(err.message); }
  },
  'nov-limpar': async () => {
    try { byNews(await api.post('novidades', { acao: 'limpar' })); S.conf = ''; toast('Novidades apagadas.'); render(); } catch (err) { toast(err.message); }
  },
  'nov-pessoa': async el => {
    const k = (el.dataset.p || 'nov') + '_para';
    await putOrTake(el.dataset.v, () => S.e.ajustes[k], receivers => saveGr({ [k]: receivers }));
  },
  cada: async el => {  // O Conferir a cada
    const k = el.dataset.k, v = el.dataset.v;
    clearTimeout(eachT[k]);
    if (v === 'outro') {
      if (!S.cada[k]) { S.cada[k] = { txt: S.e.ajustes[k] ? String(S.e.ajustes[k]) : '' }; render(); }
      const c = $('#every-' + k);
      if (keyboard()) { c.focus({ preventScroll: true }); c.select(); }  // no celular, o teclado só abre com o toque no campo
      return;
    }
    delete S.cada[k];
    try { if (+v !== S.e.ajustes[k]) S.e.ajustes = (await api.post('ajustes', { [k]: +v })).ajustes; } catch (err) { toast(err.message); }
    render();
  },
  'nov-grandes': async el => {
    try { S.e.ajustes = (await api.post('ajustes', { nov_grandes: el.dataset.v === '1' })).ajustes; render(); } catch (err) { toast(err.message); }
  },
  // As continuações das sagas
  'saga-abrir': el => { const x = sagaOf(el); if (!x) return; S.col = null; S.colCat = null; openSheet({ tipo: 'colecao', id: x.col, jogo: x.tipo === 'jogo' }, !!S.folha); },
  'saga-quero': async el => {
    const x = sagaOf(el);
    if (!x) return;
    travar(el);
    const r = { tipo: x.tipo, [x.tipo === 'jogo' ? 'igdb' : 'tmdb']: x.id, nome: x.nome };
    try {
      const v = await addOne(r, 'quero');
      await loadAll();
      toast(`${v.titulo.nome}: ${statusN(v.titulo.tipo, 'quero')}.`, { rotulo: 'Desfazer', fazer: async () => { try { await api.post('titulo', { acao: 'apagar_varios', ids: [v.titulo.id] }); await loadAll(); toast('Desfeito.'); } catch (err) { toast(err.message); } } });
    } catch (err) { el.disabled = false; toast(err.message); }
  },
  'saga-parar': el => changeSaga('parar', el.dataset.t, +el.dataset.id),
  'saga-voltar': el => changeSaga('voltar', el.dataset.t, +el.dataset.id),
  streaming: async el => {  // Marca ou desmarca um streaming da casa
    const n = el.dataset.v;
    try { S.e.ajustes = (await api.post('ajustes', { servicos: { [n]: !streamOn(n) } })).ajustes; render(); } catch (err) { toast(err.message); }
  },
  'free-store': async el => {
    try { S.e.ajustes = (await api.post('ajustes', { free_stores: toggledStores(el.dataset.v) })).ajustes; render(); lookFreeGames(); } catch (err) { toast(err.message); }
  },
  'nov-testar': async el => {
    travar(el);
    const q = el.dataset.p || 'nov';
    try { await (q === 'sai' || q === 'ser' ? api.post('avisos', { acao: 'testar', qual: q }) : q === 'nov' ? api.post('novidades', { acao: 'testar' }) : api.post('precos', { acao: 'testar', qual: q })); toast('Aviso enviado para o seu celular.'); } catch (err) { toast(err.message); }
    el.disabled = false;
  },
  'ir-relatorio': () => goTo('relatorio'),
  // As lojas, a Biblioteca e os preços
  'ir-biblioteca': () => { S.bib = null; S.bibErro = ''; goTo('biblioteca'); },
  'bib-de-novo': () => { S.bibErro = ''; loadLibrary(true); render(); },
  'loja-conectar': async el => {
    const store = el.dataset.v, fields = {};
    document.querySelectorAll(`input[data-loja="${store}"]`).forEach(x => { fields[x.id.slice(3 + store.length)] = x.value.trim(); });
    travar(el);
    try { S.e.lojas = await api.post('lojas', { acao: 'conectar', loja: store, campos: fields }); S.bib = null; S.pre = null; toast(S.lojaColar === store ? 'Lista salva.' : `${STORE_NAME[store]} conectada.`); S.lojaColar = ''; render(); watchStores(); } catch (err) { el.disabled = false; toast(err.message); }
  },
  'loja-entrar': async el => {  // A página da loja numa aba nova (a senha fica no site da loja)
    const w = window.open('', '_blank');
    try { const r = await api.post('lojas', { acao: 'entrar', loja: el.dataset.v }); w.location = r.url; } catch (err) { w.close(); toast(err.message); }
  },
  'loja-colar': el => { S.lojaColar = el.dataset.v; render(); },  // A Battle.net
  'loja-sair': async el => {
    const store = el.dataset.v; try { S.e.lojas = await api.post('lojas', { acao: 'desconectar', loja: store }); S.bib = null; S.pre = null; toast(`${STORE_NAME[store]} desconectada.`); render(); } catch (err) { toast(err.message); }
  },
  'loja-atualizar': async el => {
    try { S.e.lojas = await api.post('lojas', { acao: 'atualizar', loja: el.dataset.v }); render(); watchStores(); } catch (err) { toast(err.message); }
  },
  // O Kindle de quem está usando (a senha fica no site da Amazon)
  'ki-pais': el => { S.kiPais = el.dataset.v; render(); },
  'ki-entrar': async () => {
    const w = window.open('', '_blank');
    try { const r = await api.post('kindle', { acao: 'entrar', pais: S.kiPais || S.kindle.pais }); w.location = r.url; } catch (err) { w.close(); toast(err.message); }
  },
  'ki-conectar': async el => {
    const address = $('#f-kindle').value.trim();
    if (!address) { toast('Cole o endereço da Amazon.'); return; }
    travar(el);
    try { S.kindle = await api.post('kindle', { acao: 'conectar', endereco: address }); toast('Kindle conectado.'); render(); watchKindle(); } catch (err) { el.disabled = false; toast(err.message); }
  },
  'ki-sair': async () => {
    try { S.kindle = await api.post('kindle', { acao: 'sair' }); toast(S.kindle.na_amazon ? 'Kindle desconectado.' : 'Kindle desconectado. Tire o OdisseIA também dos aparelhos da sua conta, no site da Amazon.'); render(); } catch (err) { toast(err.message); }
  },
  'ki-ler': async () => {
    try { S.kindle = await api.post('kindle', { acao: 'atualizar' }); render(); watchKindle(); } catch (err) { toast(err.message); }
  },
  'itad-salvar': async el => {
    const key = $('#f-itad').value.trim();
    if (!key) { toast('Cole a chave do IsThereAnyDeal.'); return; }
    travar(el);
    try { S.e.lojas.itad = (await api.post('lojas', { acao: 'itad', chave: key })).itad; S.trocarITAD = false; S.pre = null; toast('Chave do IsThereAnyDeal guardada.'); render(); } catch (err) { el.disabled = false; toast(err.message); }
  },
  'itad-trocar': () => { S.trocarITAD = true; render(); },
  'itad-cancelar': () => { S.trocarITAD = false; render(); },
  'itad-apagar': async () => { try { S.e.lojas.itad = (await api.post('lojas', { acao: 'itad', chave: '' })).itad; S.pre = null; render(); } catch (err) { toast(err.message); } },
  'pre-conferir': async () => { try { S.pre = await api.post('precos', { acao: 'conferir' }); render(); watchStores(); } catch (err) { toast(err.message); } },
  'bib-loja': el => { S.bibLoja = el.dataset.v; render(); },
  'bib-abrir': el => openSheet({ tipo: 'bib', id: el.dataset.v }),
  'bib-mover': async el => {
    const { k, v } = el.dataset;
    S.bibMovendo = true;
    render();
    try { await api.post('biblioteca', { acao: 'mover', k, para: v }); S.bib = await api.get('biblioteca'); S.pre = null; await loadAll(); toast(`Em ${LIBRARY_STATUS[v]}.`); } catch (err) { toast(err.message); }
    S.bibMovendo = false;
    render();
  },
  'rel-itens': () => { stash(REL_ITEMS, relItems() ? '0' : '1'); render(); },  // O Mostrar itens do Relatório
  hist: el => { S.hist = el.dataset.v; stash('odisseia-vistos', S.hist); S.sel = null; if (history.state && history.state.sel) history.replaceState({ t: S.tela }, ''); render(); },
  modo: el => { stash('odisseia-modo', el.dataset.v); render(); },
  'sel-comecar': () => { S.sel = new Set(); history.pushState({ t: S.tela, sel: 1 }, ''); render(); },
  'sel-fim': () => { if (history.state && history.state.sel) history.back(); else { S.sel = null; render(); } },
  'sel-marcar': el => { const id = el.dataset.id; if (S.sel.has(id)) S.sel.delete(id); else S.sel.add(id); render(); },
  'sel-todos': () => { const allItems = S.podem.length && S.podem.every(id => S.sel.has(id)); S.sel = new Set(allItems ? [] : S.podem); render(); },
  'sel-alterar': () => { S.lote = { cat: KEEP, quem: null, sit: KEEP, data: '' }; openSheet({ tipo: 'lote' }); },
  'sel-apagar': async el => {
    const ids = [...S.sel];
    if (!ids.length) return;
    travar(el);
    try {
      const r = await api.post('titulo', { acao: 'apagar_varios', ids });
      S.e.titulos = S.e.titulos.filter(t => !ids.includes(t.id));
      newRev(r.rev);
      if (history.state && history.state.sel) history.back(); else { S.sel = null; render(); }
      toast(plural(r.apagados.length, 'título apagado', 'títulos apagados'), { rotulo: 'Desfazer', fazer: async () => {
        try { const v = await api.post('titulo', { acao: 'restaurar', titulos: r.apagados }); v.titulos.forEach(replace); newRev(v.rev); render(); toast('Desfeito.'); } catch (err) { toast(err.message); }
      } });
    } catch (err) { el.disabled = false; toast(err.message); }
  },
  'lote-sit': el => { S.lote.sit = el.dataset.v; S.cal = null; render(); },
  'lote-cat': el => { S.lote.cat = el.dataset.v; render(); },
  'lote-quem': el => {
    const v = el.dataset.v, L = S.lote, allItems = S.e.pessoas.map(p => p.id);
    if (v === KEEP) L.quem = null;
    else if (v === '__ninguem__') L.quem = [];
    else if (v === '__todos__') L.quem = L.quem && allItems.every(p => L.quem.includes(p)) ? [] : allItems;
    else { const q = L.quem || []; L.quem = q.includes(v) ? q.filter(x => x !== v) : [...q, v]; }
    render();
  },
  'lote-aplicar': async el => {
    const L = S.lote, items = [], before = [];
    for (const t of S.e.titulos.filter(x => S.sel.has(x.id))) {
      const c = {}, b = {};
      if (L.cat !== KEEP && L.cat !== (t.categoria || '')) { c.categoria = L.cat; b.categoria = t.categoria || ''; }
      if (L.quem && (L.quem.length !== t.quem.length || L.quem.some(p => !t.quem.includes(p)))) { c.quem = L.quem; b.quem = t.quem; }
      if (L.sit !== KEEP && L.sit !== t.situacao) c.situacao = L.sit;
      if (L.sit === 'visto' && L.data && L.data !== t.visto_em) c.visto_em = L.data;
      if (Object.keys(c).length) { items.push({ id: t.id, campos: c }); before.push({ id: t.id, campos: b }); }
    }
    if (!items.length) { closeSheet(); toast('Nada mudou.'); return; }
    travar(el);
    try {
      const r = await api.post('titulo', { acao: 'lote', itens: items });
      r.titulos.forEach(replace);
      newRev(r.rev);
      S.sel = new Set();
      closeSheet();
      toast(plural(r.titulos.length, 'título alterado', 'títulos alterados'), { rotulo: 'Desfazer', fazer: async () => {
        try { const v = await api.post('titulo', { acao: 'lote', itens: before.map(x => r.antes[x.id] ? Object.assign(x, { antes: r.antes[x.id] }) : x) }); v.titulos.forEach(replace); newRev(v.rev); render(); toast('Desfeito.'); } catch (err) { toast(err.message); }
      } });
    } catch (err) { el.disabled = false; toast(err.message); }
  },
  aba: el => { S.aba = el.dataset.v; S.conf = ''; stash('odisseia-aba', S.aba); render(); },
  tema: el => { S.tema = el.dataset.v; stash('odisseia-tema', S.tema); applyTheme(); render(); },
  cor: async el => { try { S.e.ajustes = (await api.post('ajustes', { cor: el.dataset.v })).ajustes; applyColor(); render(); } catch (err) { toast(err.message); } },
  aj: async el => {
    const k = el.dataset.k;
    try {
      S.e.ajustes = (await api.post('ajustes', { [k]: !S.e.ajustes[k] })).ajustes;
      if (k === 'correria') { S.e.correria.ligado = S.e.ajustes.correria; if (S.e.ajustes.ia) loadIA(); }  // O Claude e o Gemini do CorrerIA vêm e vão nas caixas das IAs
      if (k === 'ia') { if (!S.e.ajustes.ia && S.folha && S.folha.tipo === 'conversa') { stopSpeech(); closeSheet(); } loadIA(); }
      if (k === 'historico') await loadAll();  // O que foi concluído some (ou volta) da lista
      if (k === 'novidades' || k === 'historico') S.nov = null;  // A lista das novidades de novo
      if (k === 'free_games') lookFreeGames();
      if (k === 'sagas') {  // O servidor lê as coleções na hora; o que ele achou chega sem esperar a próxima conferida
        await loadAll();
        if (S.e.ajustes.sagas) for (const ms of [1500, 6000]) setTimeout(() => checkRev().catch(() => {}), ms);
      }
      if (/^(loja_|precos$|gratis$)/.test(k)) {  // A loja ligada lê de novo; o Grátis na Epic olha já
        S.bib = null; S.pre = null;
        S.e.lojas = await api.get('lojas');
        watchStores();
        if (k === 'gratis' && S.e.ajustes.gratis) setTimeout(() => loadPre(true), 1500);
      }
      applyColor();
      render();
    } catch (err) { toast(err.message); }
  },
  'aj-tipo': async el => {
    try { S.e.ajustes = (await api.post('ajustes', { tipos: { [el.dataset.k]: !S.e.ajustes.tipos[el.dataset.k] } })).ajustes; S.add.listas = {}; await loadAll(); } catch (err) { toast(err.message); }
  },
  'acesso-todos': el => { const v = !!el.dataset.v; if (S.acesso.todos !== v) editAccess({ todos: v }, v ? 'Todos da casa abrem o OdisseIA' : 'Só quem você escolher abre o OdisseIA'); },
  'acesso-quem': el => {
    const u = S.acesso.logins.find(x => x.id === el.dataset.v);
    if (u && !u.admin) editAccess({ quem: S.acesso.logins.filter(x => (x === u ? !x.pode : x.pode) && !x.admin).map(x => x.id) }, u.pode ? `${u.nome} não abre mais o OdisseIA` : `${u.nome} abre o OdisseIA`);
  },
  'aj-cat': async () => {
    try { S.e.ajustes = (await api.post('ajustes', { cat_unicas: !S.e.ajustes.cat_unicas })).ajustes; await loadAll(); toast(S.e.ajustes.cat_unicas ? 'Uma lista só de categorias.' : 'Cada tipo com as suas categorias.'); } catch (err) { toast(err.message); }
  },
  'cat-abrir': el => {
    const k = el.dataset.k, c = el.dataset.id && (S.e.categorias[k] || []).find(x => x.id === el.dataset.id);
    S.catf = { nome: c ? c.nome : '', cor: c ? c.cor : freeColor(S.e.categorias[k] || []) };
    openSheet({ tipo: 'categoria', k, id: c ? c.id : '' });
  },
  'cat-cor': el => { S.catf.cor = el.dataset.v; render(); },
  'cat-tipo': el => { S.catf.k = el.dataset.v; render(); },
  // O Adicionar e abrir outro da Nova categoria grava e deixa a janela aberta, limpa, no mesmo tipo, com a próxima cor livre
  'cat-outro': el => ACTIONS['cat-salvar'](el, true),
  'cat-salvar': async (el, other = false) => {
    const f = S.folha, name = (S.catf.nome || '').trim();
    if (!name) { toast('Escreva o nome da categoria.'); refuse($('#cat-nome')); return; }
    travar(el);
    if (await categories(f.id ? { acao: 'editar', id: f.id, nome: name, cor: S.catf.cor } : { acao: 'nova', tipo: S.catf.k || f.k, nome: name, cor: S.catf.cor })) {
      if (other && !f.id) {
        const k = S.catf.k || f.k;
        S.catf = { nome: '', cor: freeColor(S.e.categorias[k] || []), k };
        f.orig = photoStore(f);  // a janela limpa é o novo começo: fechar sem mexer não pergunta
        render(); toast('Adicionado. Pode adicionar o próximo.'); return;
      }
      toast(f.id ? 'Categoria salva.' : 'Categoria criada.'); closeSheet();
    } else el.disabled = false;
  },
  'cat-apagar': async el => { if (await categories({ acao: 'apagar', id: el.dataset.id })) { toast('Categoria apagada.'); closeSheet(); } },
  'chave-salvar': async el => {
    const v = ($('#f-key') || {}).value || '';
    if (!v.trim()) { toast('Cole a chave do TMDB.'); return; }
    travar(el);
    try { S.e.tmdb = (await api.post('tmdb', { chave: v })).tmdb; S.trocarChave = false; toast('Chave do TMDB funcionando.'); render(); } catch (err) { el.disabled = false; toast(err.message); }
  },
  'igdb-salvar': async el => {
    const cid = (($('#f-igdb-id') || {}).value || '').trim(), sec = (($('#f-igdb-secret') || {}).value || '').trim();
    if (!cid || !sec) { toast('Cole o Client ID e o Client Secret.'); return; }
    travar(el);
    try { S.e.igdb = (await api.post('igdb', { cliente: cid, segredo: sec })).igdb; S.trocarIGDB = false; S.add.listas = {}; toast('Conta do IGDB funcionando.'); render(); } catch (err) { el.disabled = false; toast(err.message); }
  },
  'igdb-trocar': () => { S.trocarIGDB = true; render(); },
  'igdb-cancelar': () => { S.trocarIGDB = false; render(); },
  'igdb-apagar': async () => { try { S.e.igdb = (await api.post('igdb', {})).igdb; S.add.listas = {}; render(); } catch (err) { toast(err.message); } },
  'chave-trocar': () => { S.trocarChave = true; render(); },
  'chave-cancelar': () => { S.trocarChave = false; render(); },
  'saidas-salvar': async el => {
    const v = $('#f-outflows').value;
    if (!v.trim()) { toast('Cole a chave do Movie of the Night.'); return; }
    travar(el);
    try { S.e.saidas = (await api.post('saidas', { chave: v })).saidas; S.trocarSaidas = false; toast('Chave do Movie of the Night funcionando.'); render(); [1500, 5000, 12000].forEach(ms => setTimeout(() => checkRev().catch(() => {}), ms)); } catch (err) { el.disabled = false; toast(err.message); }
  },
  'saidas-trocar': () => { S.trocarSaidas = true; render(); },
  'saidas-cancelar': () => { S.trocarSaidas = false; render(); },
  'saidas-apagar': async () => { try { S.e.saidas = (await api.post('saidas', { chave: '' })).saidas; S.e.saem = {}; render(); } catch (err) { toast(err.message); } },
  'omdb-save': async el => {
    const v = $('#f-omdb').value;
    if (!v.trim()) { toast('Cole a chave da OMDb.'); return; }
    travar(el);
    try { S.e.omdb = (await api.post('omdb', { chave: v })).omdb; S.changeOmdb = false; S.ratings = {}; toast('Chave da OMDb funcionando.'); render(); } catch (err) { el.disabled = false; toast(err.message); }
  },
  'omdb-change': () => { S.changeOmdb = true; render(); },
  'omdb-cancel': () => { S.changeOmdb = false; render(); },
  'omdb-delete': async () => { try { S.e.omdb = (await api.post('omdb', { chave: '' })).omdb; S.ratings = {}; render(); } catch (err) { toast(err.message); } },
  'gb-salvar': async el => {
    const v = $('#f-gb').value;  // o Salvar e testar só aparece com o campo
    if (!v.trim()) { toast('Cole a chave do Google Books.'); return; }
    travar(el);
    try { S.e.gb = (await api.post('googlebooks', { chave: v })).gb; S.trocarGB = false; toast('Chave do Google Books funcionando.'); render(); } catch (err) { el.disabled = false; toast(err.message); }
  },
  'tables-refresh': refreshTables,
  'gb-trocar': () => { S.trocarGB = true; render(); },
  'gb-cancelar': () => { S.trocarGB = false; render(); },
  'gb-apagar': async () => { try { S.e.gb = (await api.post('googlebooks', { chave: '' })).gb; render(); } catch (err) { toast(err.message); } },
  'chave-apagar': async () => { try { S.e.tmdb = (await api.post('tmdb', { chave: '' })).tmdb; render(); } catch (err) { toast(err.message); } },
  backup: async el => { travar(el); try { const r = await api.post('dados/backup'); S.dados.backups = r.backups; toast('Backup criado'); render(); } catch (err) { el.disabled = false; toast(err.message); } },
  'ver-zips': el => { S.dados = null; openSheet({ tipo: el.dataset.v }); },
  // O aviso de que o app voltou sozinho a uma versão anterior sai, para a casa toda
  entendi: async () => { try { await api.post('dados/entendi'); S.e.voltou = ''; render(); } catch (err) { toast(err.message); } },
  'abrir-de-novo': () => { draw('', $('#app')); opening(true); open(); },
  restaurar: async el => {
    try {
      const v = el.dataset.origem === 'versao';
      await api.post('dados/restaurar', { origem: el.dataset.origem, nome: el.dataset.nome });
      S.conf = ''; S.dados = null;
      if (S.folha) closeSheet();
      toast(v ? 'Versão restaurada' : 'Backup restaurado'); await loadAll();
    } catch (err) { toast(err.message); }
  },
  escolher: () => chooseFile($('#data-file')),
  importar: async () => {
    const it = S.importar, megabytes = n => Math.ceil(n / 1048576).toLocaleString('pt-BR');
    if (it.sending) return; // já está indo
    try {
      await importFile(it.file, (sent, total) => { it.sending = sent < total ? `Enviando ${megabytes(sent)} de ${megabytes(total)} MB…` : 'Importando…'; render(); });
      S.importar = null; S.dados = null; toast('Importado.'); await loadAll();
    } catch (err) { it.sending = ''; render(); toast(err.message); }
  },
  // Importar o que já vi
  'ass-abrir': el => {
    const p = searchSignature();
    Object.assign(S.ass, { fonte: el.dataset.v, erro: '', pergunta: null, colunas: null }, p || S.ass.fonte === el.dataset.v ? {} : { texto: '' }, p ? {} : { quem: S.e.ajustes.quem && S.e.eu ? [S.e.eu] : [] });
    openSheet({ tipo: 'assistidos' });
  },
  'ass-quem': el => { const q = S.ass.quem, v = el.dataset.v; S.ass.quem = q.includes(v) ? q.filter(x => x !== v) : [...q, v]; render(); },
  'ass-programa': async () => {
    try {
      const r = await fetch('already-seen.js', { cache: 'no-cache' });
      if (!r.ok) throw new Error(r.status);
      await copy(await r.text());
      toast('Programa copiado. Cole no Console do site.');
    } catch { toast('Não consegui copiar o programa. Tente de novo.'); }
  },
  'copy-shortcut': () => copy(S.e.atalho).then(() => toast('Caminho copiado'), () => toast('Não consegui copiar. Copie o caminho à mão.')),
  'ass-arquivo': () => chooseFile($('#watched-file')),
  'ass-ler': () => { if (!S.ass.texto.trim()) { refuse($('#ass-texto')); return toast('Cole o histórico ou escolha o arquivo.'); } return readSubs({ texto: S.ass.texto }); },
  'ass-ordem': el => readSubs(Object.assign({}, S.ass.pergunta.corpo, { ordem: el.dataset.v })),
  'ass-colunas': () => readSubs(Object.assign({}, S.ass.colunas.corpo, { colunas: S.ass.colunas.escolha })),
  'ass-colunas-nao': () => { S.ass.colunas = null; render(); },
  'ass-ir': async el => {
    S.conf = '';
    try { bySignature(await api.post('assistidos', { acao: el.dataset.v, id: S.ass.id })); } catch (err) { toast(err.message); }
    render();
  },
  'ass-aba': el => { S.ass.aba = el.dataset.v; render(); },
  'ass-mais': el => { requestGroupSignature(el.dataset.v); render(); },
  'ass-marcar': el => { const k = el.dataset.k, M = S.ass.marcas; if (M[k] != null) delete M[k]; else M[k] = S.ass.certos ? -1 : 0; render(); },
  'ass-opcao': el => { const k = el.dataset.k, i = +el.dataset.i, M = S.ass.marcas; if (M[k] === i) delete M[k]; else M[k] = i; render(); },
  // as marcas das Dúvidas ficam: o botão é dos Certos
  'ass-todos': () => { const A = S.ass, d = new Set(((A.g.duvida || {}).itens || []).map(x => String(x.k))); A.certos = !A.certos; A.marcas = Object.fromEntries(Object.entries(A.marcas).filter(([k]) => d.has(k))); render(); },
  'ass-gravar': async () => {
    try { bySignature(await api.post('assistidos', { acao: 'gravar', id: S.ass.id, certos: S.ass.certos, escolhas: S.ass.marcas })); } catch (err) { toast(err.message); }
    render();
  },
  'ass-desfazer': async () => {
    S.conf = '';
    try {
      const r = await api.post('assistidos', { acao: 'desfazer', id: S.ass.r.ultima.id });
      bySignature(r);
      toast(`Importação desfeita.${r.ficaram ? ` ${titlesN(r.ficaram)} que a casa mudou depois ${r.ficaram === 1 ? 'ficou como está' : 'ficaram como estão'}.` : ''}`);
      await loadAll();
    } catch (err) { toast(err.message); }
    render();
  },
  zerar: async () => { try { await api.post('dados/zerar', { confirmar: true }); S.conf = ''; S.dados = null; S.conv = null; toast('Tudo apagado. Uma cópia ficou em Versões anteriores.'); await loadAll(); } catch (err) { toast(err.message); } },
};
