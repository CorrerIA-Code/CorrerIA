/* O que cada botão faz. */
import { adicionarUm, buscarTMDB, carregarLista, itemDe, mudarSaga, sagaDe, salvarBusca, textoColecao } from "../api/lists.js";
import { lerCodigo } from "../components/barcode.js";
import { guarda, soSituacao } from "../components/fields.js";
import { ages, temIdade } from "../components/header.js";
import { $, dobraFechada, filtrosAbertos, guardada, guardar } from "../components/icons.js";
import { soCategoria } from "../components/nav.js";
import { dataBR, nomeDe, ordChave, paginaTxt, vistoEm } from "../components/title-row.js";
import { abrirAdicionar, falarAdicionar, falarConversa, pararFala } from "../components/voice.js";
import { pintarJanela } from "../components/window.js";
import { copiar, ep, hojeISO, ligados, parou, pessoa, plural } from "../helpers/format.js";
import { abrirFalar, lerComIA } from "../screens/add-title.js";
import { MANTER, categorias } from "../screens/categories.js";
import { ORDEM, REL_ITENS, anoMes, calAgora, carregarGr, focar, grFiltro, guardarPer, pintarMes, relItens, salvarGr } from "../screens/charts.js";
import { PERG, abrirConversa, abrirPerguntas, carregarIA, convMandar, enviarConversa, fecharPerguntas, haAndroid, mapaTelas, perguntas } from "../screens/chat.js";
import { juntosDe, juntosPede, juntosPodem, juntosTitulos, sorteMudou, sorteVale, sortear, sorteaveis } from "../screens/draw-title.js";
import { lookFreeGames, toggledStores } from "../screens/free-games.js";
import { pedirDeNovo } from "../screens/home.js";
import { novDe, novNovas, porNov } from "../screens/more.js";
import { BIB_SIT, NOME_LOJA, carregarBib, carregarPre, vigiarLojas } from "../screens/prices.js";
import { carregarNov, novVisto, vigiarNov } from "../screens/research.js";
import { VISTOS, streamOn, unicas } from "../screens/search.js";
import { lerAss, pedirGrupoAss, porAss, procuraAss, refreshTables, titulosN } from "../screens/settings-data.js";
import { vigiarKindle } from "../screens/settings-integrations.js";
import { cadaT } from "../screens/settings-options.js";
import { VENDO, salvarNota } from "../screens/title-sheet.js";
import { mudarAcesso } from "../shared/access.js";
import { teclado } from "../shared/keep-focus.js";
import { semPular } from "../shared/keep-scroll.js";
import { desenhar, travar } from "../shared/lit.js";
import { opening } from "../shared/opening.js";
import { recusar } from "../shared/refuse-field.js";
import { dobrarLado } from "../shared/side-menu.js";
import { toast } from "../shared/toast.js";
import { abrir, carregar, conferirRev, desfazer, mudar, novaRev, saiuConcluido, tirarDaLista, trocar } from "./changes.js";
import { escolherArquivo } from "./events.js";
import { abrirFolha, fecharFolha, fotoGuarda, guardaFechar, ir, maoDe } from "./navigation.js";
import { render, salvoNaJanela } from "./render.js";
import { JANELA, S, api, lerJSON, ref, sitN } from "./state.js";
import { aplicarCor, aplicarTema, corLivre } from "./theme.js";

function vCat(v) {
  S.vcat[S.hist] = v; const ab = VISTOS.find(([k]) => k === S.hist && ligados().includes(k)); if (!ab) S.vcat[(VISTOS.find(([k]) => ligados().includes(k)) || [''])[0]] = v; guardar('odisseia-vistos-cat', JSON.stringify(S.vcat)); render();
}
export const ACOES = {
  conversa: () => abrirConversa(),
  'uso-dia': el => { S.usoDia = el.dataset.v; render(); },
  'falar-top': () => abrirFalar(),
  'voz-mic': () => falarAdicionar(),
  'voz-pronto': () => falarAdicionar(),
  'conv-ideia': el => { const t = el.dataset.v; if (S.ch.rapidas || S.ch.editando) fecharPerguntas(); enviarConversa(t); },
  'perg-rapidas': () => (S.ch.rapidas || S.ch.editando ? fecharPerguntas() : abrirPerguntas({ rapidas: true })),
  'perg-editar': () => abrirPerguntas({ editando: { lista: perguntas().lista.slice(), rascunho: '' } }),
  'perg-dobra': el => { const F = lerJSON('odisseia-perguntas-fechadas', {}); F[el.dataset.v] = !F[el.dataset.v]; guardar('odisseia-perguntas-fechadas', JSON.stringify(F)); pintarJanela(); },
  'perg-por': el => { if (!S.ch.editando.lista.includes(el.dataset.v)) S.ch.editando.lista.push(el.dataset.v); pintarJanela(); },
  'perg-tirar': el => { S.ch.editando.lista.splice(Number(el.dataset.v), 1); pintarJanela(); },
  'perg-add': () => {
    const ed = S.ch.editando, t = (ed.rascunho || '').trim();
    if (!t) { const x = $('#perg-nova'); if (x) x.focus(); return; }
    ed.lista.push(t); ed.rascunho = ''; pintarJanela();
  },
  'perg-padrao': () => { guardar(PERG, 'null'); S.ch.editando = { lista: perguntas().pad.slice(), rascunho: '' }; pintarJanela(); },
  'perg-pronto': () => {
    // uma pergunta mudada vale como ficou; uma apagada até ficar vazia sai; as do app (as 6 de início) seguem o app
    const ed = S.ch.editando, t = (ed.rascunho || '').trim(), lista = ed.lista.map(q => String(q || '').trim()).filter(Boolean).concat(t ? [t] : []);
    guardar(PERG, lista.join('\n') === perguntas().pad.join('\n') ? 'null' : JSON.stringify(lista));
    fecharPerguntas();
  },
  'conv-enviar': () => enviarConversa(),
  'conv-falar': () => falarConversa(),
  'conv-falar-x': () => { pararFala(); render(); },
  'conv-foto': () => { const i = $('#conv-foto-arquivo'); i.multiple = !haAndroid(); escolherArquivo(i); },
  'conv-tirar-foto': el => { S.ch.anexos.splice(+el.dataset.v || 0, 1); render(); },
  'conv-nova': async () => { try { S.conv = await api.post('conversa/nova', {}); S.ch.texto = ''; S.ch.anexos = []; render(); } catch (err) { toast(err.message); } },
  'conv-sim': async el => {
    const v = el.dataset.v;  // lido antes: depois da pintura, o botão tocado pode já ser outro
    try { S.conv = await convMandar('conversa/sim', { sim: v === '1' }, [v, S.conv && S.conv.mensagens.length]); S.ch.rolar = true; render(); } catch (err) { toast(err.message); return; }
    if (v === '1') { try { await conferirRev(); } catch { /* depois */ } }
  },
  'ia-verificar': () => { S.ia = null; render(); carregarIA(true); },
  'mem-add': async () => {
    const t = ($('#mem-texto') || {}).value || '';
    if (!t.trim()) { const x = $('#mem-texto'); if (x) x.focus(); return; }
    try { S.mem = await api.post('memoria-ia', { acao: 'nova', texto: t }); $('#mem-texto').value = ''; render(); toast('Guardado na Memória da IA'); } catch (err) { toast(err.message); }
  },
  'mem-del': async el => { try { S.mem = await api.post('memoria-ia', { acao: 'apagar', id: el.dataset.v }); render(); } catch (err) { toast(err.message); } },
  ir: el => ir(el.dataset.v),
  'lado-dobrar': () => dobrarLado(),
  voltar: () => history.back(),
  // abre nas listas prontas, sem o foco no campo (o teclado não sobe por cima delas): em Mais › Categorias, uma categoria nova
  adicionar: () => {
    if (S.tela === 'categorias') {
      const k = ligados()[0];
      S.catf = { nome: '', cor: corLivre(S.e.categorias[k] || []), k };
      abrirFolha({ tipo: 'categoria', k, id: '', escolher: !unicas() && ligados().length > 1 });
      return;
    }
    abrirAdicionar(); },
  fechar: () => guardaFechar(),
  'bq-limpar': el => { const v = el.dataset.v; S.bq = Object.assign({}, S.bq, { [v]: '' }); render(); const i = $('#bq-' + v); if (i) i.focus(); },
  'sair-ficar': () => { S.sair = false; render(); },
  'sair-nada': () => {},
  'sair-descartar': () => { S.sair = false; fecharFolha(); },
  'sair-salvar': () => { S.sair = false; const b = $(`#janela [data-a="${{ lote: 'lote-aplicar', mao: 'mao-salvar' }[S.folha && S.folha.tipo] || 'cat-salvar'}"]`); if (b) ACOES[b.dataset.a](b); else render(); },
  'stream-ver': el => abrirFolha({ tipo: 'stream', nome: el.dataset.v }),
  abrir: el => abrirFolha({ tipo: 'titulo', id: el.dataset.id, nov: !!el.closest('#para-ler, #nov-jogos') }, !!S.folha && S.folha.tipo === 'stream'),  // Do Agora e das Pesquisas da IA, direto nas novidades
  'add-tipo': el => { S.add.tipo = el.dataset.v; if (S.add.q.trim().length >= 2) { S.add.res = null; buscarTMDB(); } render(); },
  'add-lista': el => { S.add.lista = el.dataset.v; guardar('odisseia-lista', S.add.lista); render(); },
  'add-mais': () => carregarLista(true),
  'add-limpar': () => { Object.assign(S.add, { q: '', res: null, erro: '', falhas: [] }); render(); const i = $('#add-q'); if (i) i.focus(); },
  'add-de-novo': () => {  // A busca ou a lista pronta que não veio (ou veio pela metade)
    const a = S.add;
    Object.assign(a, { erro: '', falhas: [] });
    if (a.q.trim().length >= 2) { a.res = null; buscarTMDB(); } else delete a.listas[a.lista + ':' + a.tipo];
    render();
  },
  'col-de-novo': () => { S.col = null; render(); },
  'dados-de-novo': () => { S.dados = null; render(); },
  'add-codigo': () => lerCodigo(),
  'add-foto': () => escolherArquivo($('#cod-foto')),
  'add-colar': () => abrirFolha({ tipo: 'colar' }, true),
  'add-colar-ler': () => {
    const t = (S.add.colar || '').trim();
    if (!t) { const x = $('#add-colar-txt'); if (x) x.focus(); return toast('Cole a mensagem.'); }
    fecharFolha();
    lerComIA({ texto: t }, 'mensagem');
  },
  'add-ler': () => escolherArquivo($('#add-ler-foto')),
  'add-lidos-x': () => { S.add.lidos = null; render(); },
  'cod-fechar': () => history.back(),
  'cz-abrir': async el => {
    const r = itemDe(el);
    if (r.tipo === 'colecao' || r.tipo === 'colecao_jogos') { S.col = null; S.colCat = null; abrirFolha({ tipo: 'colecao', id: ref(r), jogo: r.tipo === 'colecao_jogos' }, true); return; }
    if (r.ja) { abrirFolha({ tipo: 'titulo', id: r.ja }, true); return; }
    travar(el);
    try {
      const x = await adicionarUm(r, 'quero');
      abrirFolha({ tipo: 'titulo', id: x.titulo.id }, true);
      if (JANELA && x.novo) JANELA.criado = { id: x.titulo.id, nome: x.titulo.nome, n: S.folhas.length };
    } catch (err) { el.disabled = false; toast(err.message); }
  },
  'cz-quero': async el => {
    const r = itemDe(el);
    travar(el);
    // No Quero ver, o marcador fica marcado e o mesmo toque tira da lista, com o Desfazer
    if (r.ja && r.situacao === 'quero') {
      const id = r.ja;
      try {
        const x = await api.post('titulo', { acao: 'apagar_varios', ids: [id] });
        S.e.titulos = S.e.titulos.filter(t => t.id !== id);
        novaRev(x.rev);
        r.ja = null; r.situacao = null;
        render();
        toast(`${r.nome}: fora da lista.`, { rotulo: 'Desfazer', fazer: async () => {
          try { const v = await api.post('titulo', { acao: 'restaurar', titulos: x.apagados }); v.titulos.forEach(trocar); novaRev(v.rev); r.ja = id; r.situacao = 'quero'; render(); toast('Desfeito.'); } catch (err) { toast(err.message); }
        } });
      } catch (err) { el.disabled = false; toast(err.message); }
      return;
    }
    try { const x = await adicionarUm(r, 'quero'); toast(`${x.titulo.nome}: ${sitN(x.titulo.tipo, 'quero')}.`); render(); salvoNaJanela(x.titulo.nome); } catch (err) { el.disabled = false; toast(err.message); }
  },
  // uma série inteira (até o último episódio que saiu) ou um filme, já como Visto, sem sair da janela
  'cz-visto': async el => {
    const r = itemDe(el);
    travar(el);
    try {
      let t;
      if (r.ja) {
        const x = await api.post('titulo', { acao: 'mudar', id: r.ja, campos: { situacao: 'visto' } });
        trocar(x.titulo); novaRev(x.rev); t = x.titulo; r.situacao = 'visto';
      } else t = (await adicionarUm(r, 'visto')).titulo;
      toast(`${t.nome}: ${sitN(t.tipo, 'visto')}` + (t.tipo === 'serie' && t.temp ? `, até ${ep(t.temp, t.ep)}.` : '.'));
      render();
      salvoNaJanela(t.nome);
    } catch (err) { el.disabled = false; toast(err.message); }
  },
  'abrir-colecao': el => { S.col = null; S.colCat = null; abrirFolha({ tipo: 'colecao', id: +el.dataset.id, jogo: !!el.dataset.j }, true); },
  'cz-colecao': el => { S.col = null; S.colCat = null; abrirFolha({ tipo: 'colecao', id: +el.dataset.id, jogo: !!el.dataset.j }, true); },
  // a coleção inteira de uma vez, sem abrir: Já vi todos (os que já saíram) ou Quero ver todos
  'cz-col-todos': async el => {
    const r = itemDe(el), sit = el.dataset.v;
    travar(el);
    try {
      const x = await api.post('titulo', { acao: 'adicionar_colecao', colecao: ref(r), tipo: r.tipo === 'colecao_jogos' ? 'jogo' : 'filme', situacao: sit });
      r.situacao = sit;
      toast(textoColecao(x, sit));
      await carregar();
      salvoNaJanela(x.nome);
    } catch (err) { el.disabled = false; toast(err.message); }
  },
  'col-todos': async el => {
    const v = el.dataset.v;
    travar(el);
    try {
      const r = await api.post('titulo', Object.assign({ acao: 'adicionar_colecao', colecao: S.col.id, tipo: S.col.jogo ? 'jogo' : 'filme', situacao: v },
        S.colCat && S.colCat !== MANTER ? { categoria: S.colCat } : {}));
      toast(textoColecao(r, v));
      S.col = null;
      await carregar();
      salvoNaJanela(r.nome);
    } catch (err) { el.disabled = false; toast(err.message); }
  },
  sit: async el => {  // Também o atalho da linha (com o data-id)
    const v = el.dataset.v, id = el.dataset.id || S.folha.id, t = S.e.titulos.find(x => x.id === id) || {};
    const nome = { lendo: 'Lendo', jogando: 'Jogando', acompanhando: 'Acompanhando' }[v] || sitN(t.tipo, v);
    const aviso = x => `${x.nome}: ${nome}` + (v === 'visto' && x.temp ? `, até ${ep(x.temp, x.ep)}.` : '.');
    const campos = t.tipo === 'jogo' && v !== 'visto' ? { situacao: 'quero', jogando: v === 'jogando', acompanhando: v === 'acompanhando' }
      : t.tipo !== 'livro' || v === 'visto' ? { situacao: v } : { situacao: 'quero', pagina: v === 'lendo' ? Math.max(1, t.pagina || 0) : 0 };  // O Lendo põe a página
    if (el.dataset.id) travar(el);
    if (!await mudar(id, campos, aviso)) el.disabled = false;
    else if (S.folha && S.folha.tipo === 'sit-titulo') fecharFolha();
  },
  pagina: () => {
    const cp = $('#f-pagina'), ct = $('#f-paginas'), v = cp.value.trim(), tot = ct.value.trim();  // o botão e o Enter ficam ao lado do campo
    const ruim = !/^\d{1,5}$/.test(v) ? cp : tot && !/^\d{1,5}$/.test(tot) ? ct : null;
    if (ruim) { toast('Escreva a página em números.'); recusar(ruim); return; }
    const t = S.e.titulos.find(x => x.id === S.folha.id);
    return mudar(t.id, Object.assign({ pagina: +v }, tot && +tot !== t.paginas ? { paginas: +tot } : {}), x => `${x.nome}: ${x.pagina ? paginaTxt(x) : 'ainda não começou'}.`);
  },
  'nota-salvar': el => salvarNota(el.dataset.id),
  cat: async el => { await mudar(S.folha.id, { categoria: el.dataset.v }); if (S.folha && S.folha.tipo === 'cat-titulo') fecharFolha(); },
  'add-mao': () => {
    const l = ligados();
    S.mao = Object.assign(maoDe({}), { tipo: l.includes(S.add.tipo) ? S.add.tipo : l[0] });
    abrirFolha({ tipo: 'mao' }, true);
    if (S.add.q.trim()) { S.mao.nome = S.add.q.trim(); render(); }  // o que se procurou já é o nome (e conta como escrito)
  },
  'mao-editar': el => { const t = S.e.titulos.find(x => x.id === el.dataset.id); if (t) { S.mao = maoDe(t); abrirFolha({ tipo: 'mao', id: t.id }, true); } },
  'mao-tipo': el => { S.mao.tipo = el.dataset.v; render(); },
  'mao-foto': () => escolherArquivo($('#mao-foto-arquivo')),
  'mao-sem-foto': () => { Object.assign(S.mao, { foto: '', sem_foto: true }); render(); },
  'mao-salvar': async el => {
    const f = S.folha, m = S.mao;
    if (!m.nome.trim()) { toast('Escreva o nome.'); recusar($('#mao-nome')); return; }
    travar(el);
    try {
      const r = await api.post('titulo', Object.assign({ acao: 'escrever' }, m, f.id ? { id: f.id } : {}));
      if (r.novo) S.e.titulos.unshift(r.titulo); else trocar(r.titulo);
      novaRev(r.rev);
      f.orig = fotoGuarda(f);
      toast(r.novo ? `${r.titulo.nome}: ${sitN(r.titulo.tipo, 'quero')}.` : 'Salvo.');
      if (f.id) fecharFolha(); else abrirFolha({ tipo: 'titulo', id: r.titulo.id });
    } catch (err) { el.disabled = false; toast(err.message); }
  },
  'sit-rapida': el => abrirFolha({ tipo: 'sit-titulo', id: el.dataset.id }, true),
  'cat-rapida': el => abrirFolha({ tipo: 'cat-titulo', id: el.dataset.id }, true),
  'col-cat': el => { S.colCat = el.dataset.v; render(); },
  agrupar: el => { guardar('odisseia-agrupar', el.dataset.v); render(); },
  ordenar: el => {
    const k = el.dataset.v;
    guardar(ordChave(), k + (el.classList.contains('on') && !(guardada(ordChave()) || '').endsWith('-i') ? '-i' : ''));
    render();
  },
  'ordenar-dobra': () => { guardar('odisseia-ordenar-fechado', dobraFechada('odisseia-ordenar-fechado') ? '0' : '1'); semPular('#ordenar-l', render); },
  'vercomo-dobra': () => { guardar('odisseia-ver-fechado', dobraFechada('odisseia-ver-fechado') ? '0' : '1'); semPular('#vercomo-l', render); },
  'agrupar-dobra': () => { guardar('odisseia-agrupar-fechado', dobraFechada('odisseia-agrupar-fechado') ? '0' : '1'); semPular('#agrupar-l', render); },
  // Vai só quem entrou ou saiu: duas pessoas marcando ao mesmo tempo, cada uma no seu celular, não se apagam
  'quem-todos': () => { const t = S.e.titulos.find(x => x.id === S.folha.id), ids = S.e.pessoas.map(p => p.id); mudar(t.id, { [ids.every(p => t.quem.includes(p)) ? 'quem_tira' : 'quem_poe']: ids }); },
  'ir-categorias': () => { if (S.folha) { S.folha = null; S.folhas = []; history.replaceState({ t: S.tela }, ''); } ir('categorias'); },
  plataforma: el => { const t = S.e.titulos.find(x => x.id === S.folha.id), p = el.dataset.v; mudar(t.id, { plataforma: t.plataforma === p ? '' : p }); },
  quem: el => { const t = S.e.titulos.find(x => x.id === S.folha.id), p = el.dataset.v; mudar(t.id, { [t.quem.includes(p) ? 'quem_tira' : 'quem_poe']: [p] }); },
  'cada-p': el => { S.folha.p = el.dataset.v; delete S.tempEsc[S.folha.id]; render(); },
  'cada-um': () => { const t = S.e.titulos.find(x => x.id === S.folha.id); delete S.tempEsc[t.id]; mudar(t.id, { cada: !t.cada }); },
  proximo: async el => {
    const id = el.dataset.id, p = el.dataset.p || S.e.eu;
    if (VENDO.has(id)) return;
    VENDO.add(id);
    el.setAttribute('aria-disabled', 'true');
    try {
      const r = await api.post('titulo', { acao: 'proximo', id, ep: [+el.dataset.t, +el.dataset.e], pessoa: p });
      novaRev(r.rev);
      if (saiuConcluido(r)) render();
      else {
        trocar(r.titulo);
        delete S.tempEsc[id];
        const x = parou(r.titulo, p);
        if (r.antes) toast(`${r.titulo.nome}: ${ep(x.temp, x.ep)} visto${x !== r.titulo && p !== S.e.eu ? ` por ${nomeDe(p)}` : ''}.` + (r.titulo.situacao === 'visto' ? ' A série acabou.' : ''), desfazer(id, r.antes));
        render();
      }
    } catch (err) { toast(err.message); }
    setTimeout(() => { VENDO.delete(id); document.querySelectorAll(`[data-a="proximo"][data-id="${CSS.escape(id)}"]`).forEach(b => b.removeAttribute('aria-disabled')); }, 800);
  },
  atualizar: async el => {
    travar(el);
    try { const r = await api.post('titulo', { acao: 'atualizar', id: el.dataset.id }); trocar(r.titulo); toast(r.titulo.tipo === 'livro' ? 'Atualizado pela Open Library.' : `Atualizado pelo ${r.titulo.tipo === 'jogo' ? 'IGDB' : 'TMDB'}.`); render(); } catch (err) { el.disabled = false; toast(err.message); }
  },
  // A pergunta que abre embaixo da tela rola até aparecer inteira
  conf: el => { S.conf = el.dataset.v; render(); const c = $('#app .conf-box'); if (c) c.scrollIntoView({ block: 'nearest' }); },
  'conf-nao': () => { S.conf = ''; S.importar = null; render(); },
  apagar: async el => {
    try {
      await tirarDaLista(el.dataset.id, guarda() ? 'Apagado.' : 'Saiu da lista.');  // Sem guardar o que foi concluído, terminar é tirar da lista
      fecharFolha();
    } catch (err) { toast(err.message); }
  },
  filtros: () => { guardar('odisseia-filtros', filtrosAbertos('odisseia-filtros') ? 'fechado' : 'aberto'); semPular('#app .filtros-h', render); },
  'vistos-filtros': () => { guardar('odisseia-vistos-filtros', filtrosAbertos('odisseia-vistos-filtros') ? 'fechado' : 'aberto'); semPular('#vistos-filtros', render); },
  'b-limpar': () => { S.busca.texto = ''; render(); },
  'b-limpar-filtros': () => { Object.assign(S.busca, { tipo: '', situacao: '', quem: '', categoria: '', agora: '', ate: '' }); salvarBusca(); render(); },
  'v-limpar': () => { S.vtexto = ''; render(); },
  'v-limpar-filtros': () => vCat(''),
  'ver-mais': el => { S.abertos.add(el.dataset.v); semPular('#' + CSS.escape((el.closest('.card') || {}).id || 'app') + ' > .rot', render); },
  sorteio: () => {
    S.sorte = { id: '', ja: [], min: 0, outro: false, txt: '', ate: temIdade() && ages().includes(S.busca.ate) ? S.busca.ate : '', quem: S.e.ajustes.quem ? S.e.pessoas.filter(p => p.em_casa).map(p => p.id) : [] };
    if (!sorteaveis().length) S.sorte.quem = [];  // nada serve a todos os que estão em casa: de qualquer um
    sortear();
    abrirFolha({ tipo: 'sorteio' });
  },
  'sorte-outro': () => { sortear(); render(); },
  'sorte-ate': el => { S.sorte.ate = el.dataset.v; sorteMudou(); },
  'sorte-quem': el => { const q = S.sorte.quem, v = el.dataset.v; S.sorte.quem = q.includes(v) ? q.filter(x => x !== v) : [...q, v]; sorteMudou(); },
  'sorte-tempo': el => {
    const v = el.dataset.v, o = S.sorte;
    o.outro = v === 'outro';
    o.min = !o.outro ? +v : sorteVale(o.txt) ? +o.txt : 0;
    sorteMudou();
    if (o.outro && teclado()) $('#sorte-min').focus({ preventScroll: true });  // no celular, o teclado só abre com o toque no campo
  },
  // O Escolher juntos. De início, quem está em casa e tem login
  juntos: () => {
    const p = juntosPodem(), casa = p.filter(i => i === S.e.eu || (S.e.ajustes.quem && S.sorte && S.sorte.quem.length > 1 ? S.sorte.quem.includes(i) : (pessoa(i) || {}).em_casa));
    if (!juntosDe()) S.jq = casa.length > 1 || p.length > 2 ? casa : p;
    abrirFolha({ tipo: 'juntos' }, !!S.folha);
  },
  'juntos-quem': el => { const v = el.dataset.v; S.jq = S.jq.includes(v) ? S.jq.filter(x => x !== v) : [...S.jq, v]; render(); },
  'juntos-comecar': () => juntosPede({ acao: 'comecar', quem: S.jq, ids: juntosTitulos() }),
  'juntos-voto': el => { const J = juntosDe(); if (!S.jIndo) J.meus[S.jUlt = el.dataset.id] = el.dataset.v === 'sim'; return juntosPede({ acao: 'votar', id: el.dataset.id, sim: el.dataset.v === 'sim' }); },
  'juntos-voltar': () => { const m = Object.keys(juntosDe().meus), id = m.includes(S.jUlt) ? S.jUlt : m[m.length - 1]; S.jUlt = ''; return juntosPede({ acao: 'votar', id, sim: null }); },
  'juntos-fechar': () => juntosPede({ acao: 'fechar' }),
  'juntos-seguir': () => juntosPede({ acao: 'seguir' }),
  'juntos-sair': () => juntosPede({ acao: 'sair' }),
  'abrir-sorteado': el => abrirFolha({ tipo: 'titulo', id: el.dataset.id }, true),
  'ver-quero': el => soSituacao('quero', el.dataset.v || ''),
  'lado-cat': el => soCategoria(el.dataset.v),
  'ir-config': el => { if (el.dataset.v) { S.aba = el.dataset.v; guardar('odisseia-aba', S.aba); } if (S.folha) { S.folha = null; S.folhas = []; history.replaceState({ t: S.tela }, ''); } ir('config'); },
  sobre: () => ir('sobre'),
  'abre-caminho': el => window.abreCaminho.ir(el.dataset.v.split('/').map(decodeURIComponent), mapaTelas()),
  'versoes-dobra': () => { S.versoesAbertas = !S.versoesAbertas; semPular('#versoes-l', render); },
  'ir-graficos': () => ir('graficos'),
  // A Ordem dos cartões
  'gr-ordem-abrir': el => abrirFolha({ tipo: 'gr-ordem', onde: el.dataset.v }),
  'gr-mostrar': el => {
    const id = el.dataset.v, k = ORDEM[S.folha.onde].ocultos, oc = new Set(S.e.ajustes[k] || []);
    if (oc.has(id)) oc.delete(id); else oc.add(id);
    return salvarGr({ [k]: [...oc] });
  },
  'gr-ordem-voltar': () => salvarGr({ [ORDEM[S.folha.onde].ordem]: [] }),
  'gr-de-novo': () => { carregarGr(true); render(); },
  'falta-de-novo': el => { pedirDeNovo(el.dataset.v); render(); },
  // As Novidades dos jogos (Pesquisas da IA, a ficha do jogo e Opções)
  'ir-pesquisas': () => { S.nov = null; S.novErro = ''; ir('pesquisas'); },
  'nov-de-novo': () => { S.novErro = ''; carregarNov(true); render(); },
  'nov-buscar': async el => {
    const id = el.dataset.id;
    S.novBusca = id;
    render();
    try { porNov(await api.post('novidades', { acao: 'buscar', id })); const j = novDe(id); toast(j && j.res && novNovas(j.res) ? plural(novNovas(j.res), 'novidade nova', 'novidades novas') : 'Nada novo.'); } catch (err) { toast(err.message); }
    S.novBusca = null;
    if (S.folha && S.folha.tipo === 'titulo' && S.folha.id === id) novVisto(id);  // Achadas com a ficha aberta: já lidas
    render();
  },
  'filtro-set': el => {
    const k = el.dataset.k, v = el.dataset.v || '';
    if (v === '__criar') { ir('categorias'); return; }
    // O aparelho lembra de novo (como nas caixas): a categoria dos Concluídos (o vCat) e os filtros do Buscar
    if (k === 'vcat') { vCat(v); return; }
    if (k === 'g-periodo' || k === 'g-tipo') { grFiltro(k, v); return; }  // Os dos Gráficos e do Relatório
    S.busca[k] = v;
    if (k === 'tipo' && !unicas()) S.busca.categoria = '';
    salvarBusca();
    render();
  },
  // O De e o Até do Período: o botão abre e fecha o mês; a data escolhida fecha ele, e o Até acompanha o De
  'g-data': el => {
    const g = S.gr, q = el.dataset.v;
    g.cal = g.cal && g.cal.qual === q ? null : { qual: q, mes: g[q].slice(0, 7), meses: false };
    semPular('#g-' + q, render);
    const c = $('#app .cal');
    if (c) c.scrollIntoView({ block: 'nearest' });
  },
  'cal-mes': el => {
    const c = calAgora(), [a, m] = c.mes.split('-').map(Number), hj = hojeISO().slice(0, 7), min = c.futuro ? hj : c.qual === 'ate' ? S.gr.de.slice(0, 7) : '', x = anoMes(a, m - 1 + +el.dataset.v);
    pintarMes({ mes: x > hj && !c.futuro ? hj : x < min ? min : x });
  },
  'cal-meses': () => pintarMes({ meses: !calAgora().meses }),
  'cal-ir': el => pintarMes({ mes: el.dataset.v, meses: false }),
  'visto-data': el => {
    const v = el.dataset.v;
    S.cal = S.cal ? null : { v, mes: v.slice(0, 7), meses: false };
    render();
    focar('visto-data');
    const c = $('#janela .cal');
    if (c) c.scrollIntoView({ block: 'nearest' });
  },
  'terminar-data': el => {  // O dia para terminar o livro ou a série, de hoje em diante
    const v = el.dataset.v;
    S.cal = S.cal ? null : { v, mes: v.slice(0, 7), meses: false, futuro: true };
    render();
    focar('terminar-data');
    const c = $('#janela .cal');
    if (c) c.scrollIntoView({ block: 'nearest' });
  },
  'terminar-tirar': async () => { S.cal = null; await mudar(S.folha.id, { terminar: '' }, x => `${x.nome}: sem dia para terminar.`); focar('terminar-data'); },
  'cal-dia': async el => {
    if (S.folha) {
      const futuro = S.cal.futuro;
      S.cal = null;
      if (futuro) { await mudar(S.folha.id, { terminar: el.dataset.v }, x => `${x.nome}: terminar até ${dataBR(x.terminar)}.`); return focar('terminar-data'); }
      if (S.folha.tipo === 'lote') { S.lote.data = el.dataset.v; render(); } else await mudar(S.folha.id, { visto_em: el.dataset.v }, x => `${x.nome}: ${vistoEm(x)}.`);
      return focar('visto-data');
    }
    const g = S.gr, q = g.cal.qual;
    g[q] = el.dataset.v;
    if (g.ate < g.de) g.ate = g.de;
    g.cal = null;
    guardarPer();
    render();
    focar('g-' + q);
  },
  'nov-apagar': async el => {
    try { porNov(await api.post('novidades', { acao: 'apagar', id: el.dataset.id })); toast('Novidades apagadas.'); render(); } catch (err) { toast(err.message); }
  },
  // O Todos (data-todos) confere de novo também os de há pouco; o Os que faltam, os não conferidos há 3 dias
  'nov-conferir': async el => {
    try { porNov(await api.post('novidades', { acao: 'conferir', ...(el && el.dataset.todos ? { todos: true } : {}) })); vigiarNov(); render(); } catch (err) { toast(err.message); }
  },
  'nov-limpar': async () => {
    try { porNov(await api.post('novidades', { acao: 'limpar' })); S.conf = ''; toast('Novidades apagadas.'); render(); } catch (err) { toast(err.message); }
  },
  'nov-pessoa': async el => {
    const q = el.dataset.p || 'nov', para = new Set(S.e.ajustes[q + '_para']), v = el.dataset.v;
    if (para.has(v)) para.delete(v); else para.add(v);
    try { S.e.ajustes = (await api.post('ajustes', { [q + '_para']: [...para] })).ajustes; render(); } catch (err) { toast(err.message); }
  },
  cada: async el => {  // O Conferir a cada
    const k = el.dataset.k, v = el.dataset.v;
    clearTimeout(cadaT[k]);
    if (v === 'outro') {
      if (!S.cada[k]) { S.cada[k] = { txt: S.e.ajustes[k] ? String(S.e.ajustes[k]) : '' }; render(); }
      const c = $('#cada-' + k);
      if (teclado()) { c.focus({ preventScroll: true }); c.select(); }  // no celular, o teclado só abre com o toque no campo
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
  'saga-abrir': el => { const x = sagaDe(el); if (!x) return; S.col = null; S.colCat = null; abrirFolha({ tipo: 'colecao', id: x.col, jogo: x.tipo === 'jogo' }, !!S.folha); },
  'saga-quero': async el => {
    const x = sagaDe(el);
    if (!x) return;
    travar(el);
    const r = { tipo: x.tipo, [x.tipo === 'jogo' ? 'igdb' : 'tmdb']: x.id, nome: x.nome };
    try {
      const v = await adicionarUm(r, 'quero');
      await carregar();
      toast(`${v.titulo.nome}: ${sitN(v.titulo.tipo, 'quero')}.`, { rotulo: 'Desfazer', fazer: async () => { try { await api.post('titulo', { acao: 'apagar_varios', ids: [v.titulo.id] }); await carregar(); toast('Desfeito.'); } catch (err) { toast(err.message); } } });
    } catch (err) { el.disabled = false; toast(err.message); }
  },
  'saga-parar': el => mudarSaga('parar', el.dataset.t, +el.dataset.id),
  'saga-voltar': el => mudarSaga('voltar', el.dataset.t, +el.dataset.id),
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
  'ir-relatorio': () => ir('relatorio'),
  // As lojas, a Biblioteca e os preços
  'ir-biblioteca': () => { S.bib = null; S.bibErro = ''; ir('biblioteca'); },
  'bib-de-novo': () => { S.bibErro = ''; carregarBib(true); render(); },
  'loja-conectar': async el => {
    const loja = el.dataset.v, campos = {};
    document.querySelectorAll(`input[data-loja="${loja}"]`).forEach(x => { campos[x.id.slice(3 + loja.length)] = x.value.trim(); });
    travar(el);
    try { S.e.lojas = await api.post('lojas', { acao: 'conectar', loja, campos }); S.bib = null; S.pre = null; toast(S.lojaColar === loja ? 'Lista salva.' : `${NOME_LOJA[loja]} conectada.`); S.lojaColar = ''; render(); vigiarLojas(); } catch (err) { el.disabled = false; toast(err.message); }
  },
  'loja-entrar': async el => {  // A página da loja numa aba nova (a senha fica no site da loja)
    const w = window.open('', '_blank');
    try { const r = await api.post('lojas', { acao: 'entrar', loja: el.dataset.v }); w.location = r.url; } catch (err) { w.close(); toast(err.message); }
  },
  'loja-colar': el => { S.lojaColar = el.dataset.v; render(); },  // A Battle.net
  'loja-sair': async el => {
    const loja = el.dataset.v; try { S.e.lojas = await api.post('lojas', { acao: 'desconectar', loja }); S.bib = null; S.pre = null; toast(`${NOME_LOJA[loja]} desconectada.`); render(); } catch (err) { toast(err.message); }
  },
  'loja-atualizar': async el => {
    try { S.e.lojas = await api.post('lojas', { acao: 'atualizar', loja: el.dataset.v }); render(); vigiarLojas(); } catch (err) { toast(err.message); }
  },
  // O Kindle de quem está usando (a senha fica no site da Amazon)
  'ki-pais': el => { S.kiPais = el.dataset.v; render(); },
  'ki-entrar': async () => {
    const w = window.open('', '_blank');
    try { const r = await api.post('kindle', { acao: 'entrar', pais: S.kiPais || S.kindle.pais }); w.location = r.url; } catch (err) { w.close(); toast(err.message); }
  },
  'ki-conectar': async el => {
    const endereco = $('#f-kindle').value.trim();
    if (!endereco) { toast('Cole o endereço da Amazon.'); return; }
    travar(el);
    try { S.kindle = await api.post('kindle', { acao: 'conectar', endereco }); toast('Kindle conectado.'); render(); vigiarKindle(); } catch (err) { el.disabled = false; toast(err.message); }
  },
  'ki-sair': async () => {
    try { S.kindle = await api.post('kindle', { acao: 'sair' }); toast(S.kindle.na_amazon ? 'Kindle desconectado.' : 'Kindle desconectado. Tire o OdisseIA também dos aparelhos da sua conta, no site da Amazon.'); render(); } catch (err) { toast(err.message); }
  },
  'ki-ler': async () => {
    try { S.kindle = await api.post('kindle', { acao: 'atualizar' }); render(); vigiarKindle(); } catch (err) { toast(err.message); }
  },
  'itad-salvar': async el => {
    const chave = $('#f-itad').value.trim();
    if (!chave) { toast('Cole a chave do IsThereAnyDeal.'); return; }
    travar(el);
    try { S.e.lojas.itad = (await api.post('lojas', { acao: 'itad', chave })).itad; S.trocarITAD = false; S.pre = null; toast('Chave do IsThereAnyDeal guardada.'); render(); } catch (err) { el.disabled = false; toast(err.message); }
  },
  'itad-trocar': () => { S.trocarITAD = true; render(); },
  'itad-cancelar': () => { S.trocarITAD = false; render(); },
  'itad-apagar': async () => { try { S.e.lojas.itad = (await api.post('lojas', { acao: 'itad', chave: '' })).itad; S.pre = null; render(); } catch (err) { toast(err.message); } },
  'pre-conferir': async () => { try { S.pre = await api.post('precos', { acao: 'conferir' }); render(); vigiarLojas(); } catch (err) { toast(err.message); } },
  'bib-loja': el => { S.bibLoja = el.dataset.v; render(); },
  'bib-abrir': el => abrirFolha({ tipo: 'bib', id: el.dataset.v }),
  'bib-mover': async el => {
    const { k, v } = el.dataset;
    S.bibMovendo = true;
    render();
    try { await api.post('biblioteca', { acao: 'mover', k, para: v }); S.bib = await api.get('biblioteca'); S.pre = null; await carregar(); toast(`Em ${BIB_SIT[v]}.`); } catch (err) { toast(err.message); }
    S.bibMovendo = false;
    render();
  },
  'rel-itens': () => { guardar(REL_ITENS, relItens() ? '0' : '1'); render(); },  // O Mostrar itens do Relatório
  hist: el => { S.hist = el.dataset.v; guardar('odisseia-vistos', S.hist); S.sel = null; if (history.state && history.state.sel) history.replaceState({ t: S.tela }, ''); render(); },
  modo: el => { guardar('odisseia-modo', el.dataset.v); render(); },
  'sel-comecar': () => { S.sel = new Set(); history.pushState({ t: S.tela, sel: 1 }, ''); render(); },
  'sel-fim': () => { if (history.state && history.state.sel) history.back(); else { S.sel = null; render(); } },
  'sel-marcar': el => { const id = el.dataset.id; if (S.sel.has(id)) S.sel.delete(id); else S.sel.add(id); render(); },
  'sel-todos': () => { const todos = S.podem.length && S.podem.every(id => S.sel.has(id)); S.sel = new Set(todos ? [] : S.podem); render(); },
  'sel-alterar': () => { S.lote = { cat: MANTER, quem: null, sit: MANTER, data: '' }; abrirFolha({ tipo: 'lote' }); },
  'sel-apagar': async el => {
    const ids = [...S.sel];
    if (!ids.length) return;
    travar(el);
    try {
      const r = await api.post('titulo', { acao: 'apagar_varios', ids });
      S.e.titulos = S.e.titulos.filter(t => !ids.includes(t.id));
      novaRev(r.rev);
      if (history.state && history.state.sel) history.back(); else { S.sel = null; render(); }
      toast(plural(r.apagados.length, 'título apagado', 'títulos apagados'), { rotulo: 'Desfazer', fazer: async () => {
        try { const v = await api.post('titulo', { acao: 'restaurar', titulos: r.apagados }); v.titulos.forEach(trocar); novaRev(v.rev); render(); toast('Desfeito.'); } catch (err) { toast(err.message); }
      } });
    } catch (err) { el.disabled = false; toast(err.message); }
  },
  'lote-sit': el => { S.lote.sit = el.dataset.v; S.cal = null; render(); },
  'lote-cat': el => { S.lote.cat = el.dataset.v; render(); },
  'lote-quem': el => {
    const v = el.dataset.v, L = S.lote, todos = S.e.pessoas.map(p => p.id);
    if (v === MANTER) L.quem = null;
    else if (v === '__ninguem__') L.quem = [];
    else if (v === '__todos__') L.quem = L.quem && todos.every(p => L.quem.includes(p)) ? [] : todos;
    else { const q = L.quem || []; L.quem = q.includes(v) ? q.filter(x => x !== v) : [...q, v]; }
    render();
  },
  'lote-aplicar': async el => {
    const L = S.lote, itens = [], antes = [];
    for (const t of S.e.titulos.filter(x => S.sel.has(x.id))) {
      const c = {}, b = {};
      if (L.cat !== MANTER && L.cat !== (t.categoria || '')) { c.categoria = L.cat; b.categoria = t.categoria || ''; }
      if (L.quem && (L.quem.length !== t.quem.length || L.quem.some(p => !t.quem.includes(p)))) { c.quem = L.quem; b.quem = t.quem; }
      if (L.sit !== MANTER && L.sit !== t.situacao) c.situacao = L.sit;
      if (L.sit === 'visto' && L.data && L.data !== t.visto_em) c.visto_em = L.data;
      if (Object.keys(c).length) { itens.push({ id: t.id, campos: c }); antes.push({ id: t.id, campos: b }); }
    }
    if (!itens.length) { fecharFolha(); toast('Nada mudou.'); return; }
    travar(el);
    try {
      const r = await api.post('titulo', { acao: 'lote', itens });
      r.titulos.forEach(trocar);
      novaRev(r.rev);
      S.sel = new Set();
      fecharFolha();
      toast(plural(r.titulos.length, 'título alterado', 'títulos alterados'), { rotulo: 'Desfazer', fazer: async () => {
        try { const v = await api.post('titulo', { acao: 'lote', itens: antes.map(x => r.antes[x.id] ? Object.assign(x, { antes: r.antes[x.id] }) : x) }); v.titulos.forEach(trocar); novaRev(v.rev); render(); toast('Desfeito.'); } catch (err) { toast(err.message); }
      } });
    } catch (err) { el.disabled = false; toast(err.message); }
  },
  aba: el => { S.aba = el.dataset.v; S.conf = ''; guardar('odisseia-aba', S.aba); render(); },
  tema: el => { S.tema = el.dataset.v; guardar('odisseia-tema', S.tema); aplicarTema(); render(); },
  cor: async el => { try { S.e.ajustes = (await api.post('ajustes', { cor: el.dataset.v })).ajustes; aplicarCor(); render(); } catch (err) { toast(err.message); } },
  aj: async el => {
    const k = el.dataset.k;
    try {
      S.e.ajustes = (await api.post('ajustes', { [k]: !S.e.ajustes[k] })).ajustes;
      if (k === 'correria') { S.e.correria.ligado = S.e.ajustes.correria; if (S.e.ajustes.ia) carregarIA(); }  // O Claude e o Gemini do CorrerIA vêm e vão nas caixas das IAs
      if (k === 'ia') { if (!S.e.ajustes.ia && S.folha && S.folha.tipo === 'conversa') { pararFala(); fecharFolha(); } carregarIA(); }
      if (k === 'historico') await carregar();  // O que foi concluído some (ou volta) da lista
      if (k === 'novidades' || k === 'historico') S.nov = null;  // A lista das novidades de novo
      if (k === 'free_games') lookFreeGames();
      if (k === 'sagas') {  // O servidor lê as coleções na hora; o que ele achou chega sem esperar a próxima conferida
        await carregar();
        if (S.e.ajustes.sagas) for (const ms of [1500, 6000]) setTimeout(() => conferirRev().catch(() => {}), ms);
      }
      if (/^(loja_|precos$|gratis$)/.test(k)) {  // A loja ligada lê de novo; o Grátis na Epic olha já
        S.bib = null; S.pre = null;
        S.e.lojas = await api.get('lojas');
        vigiarLojas();
        if (k === 'gratis' && S.e.ajustes.gratis) setTimeout(() => carregarPre(true), 1500);
      }
      aplicarCor();
      render();
    } catch (err) { toast(err.message); }
  },
  'aj-tipo': async el => {
    try { S.e.ajustes = (await api.post('ajustes', { tipos: { [el.dataset.k]: !S.e.ajustes.tipos[el.dataset.k] } })).ajustes; S.add.listas = {}; await carregar(); } catch (err) { toast(err.message); }
  },
  'acesso-todos': el => { const v = !!el.dataset.v; if (S.acesso.todos !== v) mudarAcesso({ todos: v }, v ? 'Todos da casa abrem o OdisseIA' : 'Só quem você escolher abre o OdisseIA'); },
  'acesso-quem': el => {
    const u = S.acesso.logins.find(x => x.id === el.dataset.v);
    if (u && !u.admin) mudarAcesso({ quem: S.acesso.logins.filter(x => (x === u ? !x.pode : x.pode) && !x.admin).map(x => x.id) }, u.pode ? `${u.nome} não abre mais o OdisseIA` : `${u.nome} abre o OdisseIA`);
  },
  'aj-cat': async () => {
    try { S.e.ajustes = (await api.post('ajustes', { cat_unicas: !S.e.ajustes.cat_unicas })).ajustes; await carregar(); toast(S.e.ajustes.cat_unicas ? 'Uma lista só de categorias.' : 'Cada tipo com as suas categorias.'); } catch (err) { toast(err.message); }
  },
  'cat-abrir': el => {
    const k = el.dataset.k, c = el.dataset.id && (S.e.categorias[k] || []).find(x => x.id === el.dataset.id);
    S.catf = { nome: c ? c.nome : '', cor: c ? c.cor : corLivre(S.e.categorias[k] || []) };
    abrirFolha({ tipo: 'categoria', k, id: c ? c.id : '' });
  },
  'cat-cor': el => { S.catf.cor = el.dataset.v; render(); },
  'cat-tipo': el => { S.catf.k = el.dataset.v; render(); },
  // O Adicionar e abrir outro da Nova categoria grava e deixa a janela aberta, limpa, no mesmo tipo, com a próxima cor livre
  'cat-outro': el => ACOES['cat-salvar'](el, true),
  'cat-salvar': async (el, outro = false) => {
    const f = S.folha, nome = (S.catf.nome || '').trim();
    if (!nome) { toast('Escreva o nome da categoria.'); recusar($('#cat-nome')); return; }
    travar(el);
    if (await categorias(f.id ? { acao: 'editar', id: f.id, nome, cor: S.catf.cor } : { acao: 'nova', tipo: S.catf.k || f.k, nome, cor: S.catf.cor })) {
      if (outro && !f.id) {
        const k = S.catf.k || f.k;
        S.catf = { nome: '', cor: corLivre(S.e.categorias[k] || []), k };
        f.orig = fotoGuarda(f);  // a janela limpa é o novo começo: fechar sem mexer não pergunta
        render(); toast('Adicionado. Pode adicionar o próximo.'); return;
      }
      toast(f.id ? 'Categoria salva.' : 'Categoria criada.'); fecharFolha();
    } else el.disabled = false;
  },
  'cat-apagar': async el => { if (await categorias({ acao: 'apagar', id: el.dataset.id })) { toast('Categoria apagada.'); fecharFolha(); } },
  'chave-salvar': async el => {
    const v = ($('#f-chave') || {}).value || '';
    if (!v.trim()) { toast('Cole a chave do TMDB.'); return; }
    travar(el);
    try { S.e.tmdb = (await api.post('tmdb', { chave: v })).tmdb; S.trocarChave = false; toast('Chave do TMDB funcionando.'); render(); } catch (err) { el.disabled = false; toast(err.message); }
  },
  'igdb-salvar': async el => {
    const cid = (($('#f-igdb-id') || {}).value || '').trim(), seg = (($('#f-igdb-segredo') || {}).value || '').trim();
    if (!cid || !seg) { toast('Cole o Client ID e o Client Secret.'); return; }
    travar(el);
    try { S.e.igdb = (await api.post('igdb', { cliente: cid, segredo: seg })).igdb; S.trocarIGDB = false; S.add.listas = {}; toast('Conta do IGDB funcionando.'); render(); } catch (err) { el.disabled = false; toast(err.message); }
  },
  'igdb-trocar': () => { S.trocarIGDB = true; render(); },
  'igdb-cancelar': () => { S.trocarIGDB = false; render(); },
  'igdb-apagar': async () => { try { S.e.igdb = (await api.post('igdb', {})).igdb; S.add.listas = {}; render(); } catch (err) { toast(err.message); } },
  'chave-trocar': () => { S.trocarChave = true; render(); },
  'chave-cancelar': () => { S.trocarChave = false; render(); },
  'saidas-salvar': async el => {
    const v = $('#f-saidas').value;
    if (!v.trim()) { toast('Cole a chave do Movie of the Night.'); return; }
    travar(el);
    try { S.e.saidas = (await api.post('saidas', { chave: v })).saidas; S.trocarSaidas = false; toast('Chave do Movie of the Night funcionando.'); render(); [1500, 5000, 12000].forEach(ms => setTimeout(() => conferirRev().catch(() => {}), ms)); } catch (err) { el.disabled = false; toast(err.message); }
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
  'ver-zips': el => { S.dados = null; abrirFolha({ tipo: el.dataset.v }); },
  // O aviso de que o app voltou sozinho a uma versão anterior sai, para a casa toda
  entendi: async () => { try { await api.post('dados/entendi'); S.e.voltou = ''; render(); } catch (err) { toast(err.message); } },
  'abrir-de-novo': () => { desenhar('', $('#app')); opening(true); abrir(); },
  restaurar: async el => {
    try {
      const v = el.dataset.origem === 'versao';
      await api.post('dados/restaurar', { origem: el.dataset.origem, nome: el.dataset.nome });
      S.conf = ''; S.dados = null;
      if (S.folha) fecharFolha();
      toast(v ? 'Versão restaurada' : 'Backup restaurado'); await carregar();
    } catch (err) { toast(err.message); }
  },
  escolher: () => escolherArquivo($('#dados-arquivo')),
  importar: async () => {
    try { await api.post('dados/importar', { arquivo: S.importar.b64 }); S.importar = null; S.dados = null; toast('Importado.'); await carregar(); } catch (err) { toast(err.message); }
  },
  // Importar o que já vi
  'ass-abrir': el => {
    const p = procuraAss();
    Object.assign(S.ass, { fonte: el.dataset.v, erro: '', pergunta: null, colunas: null }, p || S.ass.fonte === el.dataset.v ? {} : { texto: '' }, p ? {} : { quem: S.e.ajustes.quem && S.e.eu ? [S.e.eu] : [] });
    abrirFolha({ tipo: 'assistidos' });
  },
  'ass-quem': el => { const q = S.ass.quem, v = el.dataset.v; S.ass.quem = q.includes(v) ? q.filter(x => x !== v) : [...q, v]; render(); },
  'ass-programa': async () => {
    try {
      const r = await fetch('already-seen.js', { cache: 'no-cache' });
      if (!r.ok) throw new Error(r.status);
      await copiar(await r.text());
      toast('Programa copiado. Cole no Console do site.');
    } catch { toast('Não consegui copiar o programa. Tente de novo.'); }
  },
  'copy-shortcut': () => copiar(S.e.atalho).then(() => toast('Caminho copiado'), () => toast('Não consegui copiar. Copie o caminho à mão.')),
  'ass-arquivo': () => escolherArquivo($('#ass-arquivo')),
  'ass-ler': () => { if (!S.ass.texto.trim()) { recusar($('#ass-texto')); return toast('Cole o histórico ou escolha o arquivo.'); } return lerAss({ texto: S.ass.texto }); },
  'ass-ordem': el => lerAss(Object.assign({}, S.ass.pergunta.corpo, { ordem: el.dataset.v })),
  'ass-colunas': () => lerAss(Object.assign({}, S.ass.colunas.corpo, { colunas: S.ass.colunas.escolha })),
  'ass-colunas-nao': () => { S.ass.colunas = null; render(); },
  'ass-ir': async el => {
    S.conf = '';
    try { porAss(await api.post('assistidos', { acao: el.dataset.v, id: S.ass.id })); } catch (err) { toast(err.message); }
    render();
  },
  'ass-aba': el => { S.ass.aba = el.dataset.v; render(); },
  'ass-mais': el => { pedirGrupoAss(el.dataset.v); render(); },
  'ass-marcar': el => { const k = el.dataset.k, M = S.ass.marcas; if (M[k] != null) delete M[k]; else M[k] = S.ass.certos ? -1 : 0; render(); },
  'ass-opcao': el => { const k = el.dataset.k, i = +el.dataset.i, M = S.ass.marcas; if (M[k] === i) delete M[k]; else M[k] = i; render(); },
  // as marcas das Dúvidas ficam: o botão é dos Certos
  'ass-todos': () => { const A = S.ass, d = new Set(((A.g.duvida || {}).itens || []).map(x => String(x.k))); A.certos = !A.certos; A.marcas = Object.fromEntries(Object.entries(A.marcas).filter(([k]) => d.has(k))); render(); },
  'ass-gravar': async () => {
    try { porAss(await api.post('assistidos', { acao: 'gravar', id: S.ass.id, certos: S.ass.certos, escolhas: S.ass.marcas })); } catch (err) { toast(err.message); }
    render();
  },
  'ass-desfazer': async () => {
    S.conf = '';
    try {
      const r = await api.post('assistidos', { acao: 'desfazer', id: S.ass.r.ultima.id });
      porAss(r);
      toast(`Importação desfeita.${r.ficaram ? ` ${titulosN(r.ficaram)} que a casa mudou depois ${r.ficaram === 1 ? 'ficou como está' : 'ficaram como estão'}.` : ''}`);
      await carregar();
    } catch (err) { toast(err.message); }
    render();
  },
  zerar: async () => { try { await api.post('dados/zerar', { confirmar: true }); S.conf = ''; S.dados = null; S.conv = null; toast('Tudo apagado. Uma cópia ficou em Versões anteriores.'); await carregar(); } catch (err) { toast(err.message); } },
};
