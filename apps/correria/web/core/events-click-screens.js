/* Os toques que trocam de tela, os da Conversa, do Relatório e do Uso da IA. */
import { sendConversation, replaced } from "../api/chat.js";
import { action, api, load } from "../api/server.js";
import { openCamera, camPhoto, camReady, closeCamera } from "../components/camera.js";
import { $, stored, stash } from "../components/icons.js";
import { READ, came } from "../components/news-badge.js";
import { speak, stopSpeech } from "../components/voice.js";
import { editFoldAll, storeAsked, newQuestion, questions } from "../screens/chat.js";
import { loadList } from "../screens/conversations.js";
import { openSearch } from "../screens/find-things.js";
import { inNow, rereadCharts } from "../screens/home.js";
import { isoDay, addMonth } from "../screens/more.js";
import { REL_CLOSED, loadReport, relClosed, replaceHist } from "../screens/report.js";
import { openRounds, readRoundsChoice, toConversation, roundStep } from "../screens/rounds-ask.js";
import { BRL_YEAR, brlYear } from "../screens/settings.js";
import { currentYear, loadYear } from "../screens/year.js";
import { earlierMessages, inList, moreConversations, showConversation, showList } from "../screens/chat-pages.js";
import { keyboard } from "../shared/keep-focus.js";
import { noSkip } from "../shared/keep-scroll.js";
import { draw, nothing } from "../shared/lit.js";
import { opening } from "../shared/opening.js";
import { PALETTE } from "../shared/palette.js";
import { foldSide } from "../shared/side-menu.js";
import { toast } from "../shared/toast.js";
import { chooseFile, onCellphone } from "./events.js";
import { openScreen, goBack } from "./navigation.js";
import { render } from "./render.js";
import { S, dropUnsaved } from "./state.js";
import { applyTheme } from "./theme.js";

// a continuação do toque num botão com data-a (events-click.js): a, a ação; el, o que se tocou
export async function screensClick(a, el, ev) {
  if (a === 'tela-relatorio') {
    openScreen('relatorio'); loadReport(true);
  } else if (a === 'tela-ano') {
    openScreen('ano'); loadYear();
  } else if (a === 'ano-qual') {
    if (Number(el.dataset.v) !== currentYear()) { S.ano.qual = Number(el.dataset.v); loadYear(); noSkip('.report-tools', render); }
  } else if (a === 'ano-reais') {
    stash(BRL_YEAR, brlYear() ? '0' : '1'); loadYear(); noSkip('.report-tools', render);
  } else if (a === 'tela-quadros') {
    openScreen('quadros');
  } else if (a === 'quadros-ligar') {  // Os Quadros ligam e desligam
    const on = !!S.e.quadro.usar;
    await action('config', { quadros_on: !on }, on ? 'Quadros desligados' : 'Quadros ligados');
    S.agEm = 0; came('agora');
  } else if (a === 'tela-agora') {
    openScreen('agora');
  } else if (a === 'nov-antes') {  // As Versões anteriores do Novidades da versão
    S.novAntes = !S.novAntes; noSkip('#news-before', render);
  } else if (a === 'opcoes' || a === 'sobre' || a === 'mais') {
    openScreen(a);
  } else if (a === 'lado-dobrar') {
    foldSide();
  } else if (a === 'lado-ir' && el.dataset.v === 'procurar') {
    openSearch();
  } else if (a === 'lado-ir') {  // Conversa e Mais, na barra lateral
    const already = inNow();
    openScreen(el.dataset.v);
    if (el.dataset.v === 'relatorio') loadReport(true);
    if (already && inNow()) rereadCharts();  // O ícone dos Gráficos, já neles, atualiza
  } else if (a === 'tema') {
    S.tema = el.dataset.v; stash('correria-tema', S.tema); applyTheme(); render();
  } else if (a === 'cor') {  // escolher uma cor desliga a Cor do dia; vale para a casa toda
    const c = PALETTE.find(x => x.id === el.dataset.v);
    S.e.aparencia = { cor: c.id, cor_dia: false }; render();
    await action('config', { cor: c.id, cor_dia: false }, 'Cor do módulo: ' + c.nome);
  } else if (a === 'cor-dia') {
    const on = !((S.e.aparencia || {}).cor_dia !== false);
    S.e.aparencia = Object.assign({}, S.e.aparencia, { cor_dia: on }); render();
    await action('config', { cor_dia: on }, on ? 'Cor do dia ligada' : 'Cor do dia desligada');
  } else if (a === 'aba') {
    S.aba = el.dataset.v; stash('correria-aba', S.aba); dropUnsaved(); S.dadosPedidos = false; S.saiuPedido = false; S.despPedido = false; S.caixasPedidas = false; S.mcpsPedidos = false; render();
  } else if (a === 'voltar') {
    goBack();
  } else if (a === 'ch-enviar') {
    sendConversation();
  } else if (a === 'ch-falar') {
    speak();
  } else if (a === 'ch-falar-x') {
    stopSpeech(); render();
  } else if (a === 'ch-sug') {
    Object.assign(S.ch, { rapidas: false, editando: null });
    sendConversation(el.dataset.v);
  } else if (a === 'ch-para') {  // O arquivo era para outro app
    sendConversation(`É para o ${el.dataset.nome}.`, { to: el.dataset.app, answer: true });  // O servidor usa o arquivo de antes: com outro junto, ele leria esse
  } else if (a === 'ch-resp') {  // O Sim ou o Não de uma mudança, num toque
    sendConversation(el.dataset.v, { answer: true });
  } else if (a === 'rondas') {
    openRounds();
  } else if (a === 'de-novo') {  // O Tentar de novo do que não carregou
    const k = el.dataset.v;
    came(k);
    if (k === 'abertura') { draw(nothing, $('#app')); opening(true); }
    if (k === 'escolha' && S.ch.rondas) S.ch.rondas.lista = null;
    render();
    READ[k]();
  } else if (a === 'rondas-de-novo') {
    if (S.ch.rondas) { S.ch.rondas.lista = null; render(); readRoundsChoice(); }
  } else if (a === 'ronda-ir') {
    const without = !!el.dataset.sem, where = without ? '' : el.dataset.onde || (($('#ch-ronda-onde') || {}).value || '').trim();
    if (!where && !without) { toast('Escreva o cômodo.'); return; }
    toConversation();
    roundStep({ acao: 'iniciar', ronda: el.dataset.v, onde: where, rotulo: without ? 'Ronda' : where });
  } else if (a === 'ronda-proxima' || a === 'ronda-voltar') {
    const r = S.ch.ronda;
    if (r) roundStep({ acao: a === 'ronda-proxima' ? 'proxima' : 'voltar', rotulo: r.onde || r.nome });
  } else if (a === 'ronda-sair') {
    roundStep({ acao: 'sair' });
  } else if (a === 'ch-rapidas') {
    Object.assign(S.ch, { rapidas: !(S.ch.rapidas || S.ch.editando), editando: null, menu: false }); render();
  } else if (a === 'ch-ed-abrir') {
    Object.assign(S.ch, { editando: { lista: questions(S.e).lista.slice(), rascunho: '' }, menu: false, edTopo: true }); render();
  } else if (a === 'ch-ed-dobra') {
    editFoldAll(el.dataset.v); render();
  } else if (a === 'ch-ed-por') {
    if (!S.ch.editando.lista.includes(el.dataset.v)) S.ch.editando.lista.push(el.dataset.v);
    render();
  } else if (a === 'ch-ed-tirar') {
    S.ch.editando.lista.splice(Number(el.dataset.v), 1); render();
  } else if (a === 'ch-ed-add') {
    newQuestion();
  } else if (a === 'ch-ed-padrao') {
    storeAsked(null);
    S.ch.editando = { lista: questions(S.e).pad.slice(), rascunho: '' }; render();
  } else if (a === 'ch-ed-pronto') {
    // uma pergunta mudada vale como ficou; uma apagada até ficar vazia sai
    const ed = S.ch.editando, t = (ed.rascunho || '').trim(), itemList = ed.lista.map(q => String(q || '').trim()).filter(Boolean).concat(t ? [t] : []);
    storeAsked(itemList.join('\n') === questions(S.e).pad.join('\n') ? null : itemList);  // as dos apps: seguem os apps
    S.ch.editando = null; render();
  } else if (a === 'ch-menu') {
    S.ch.menu = !S.ch.menu; if (S.ch.menu) S.ch.rapidas = false; render();
  } else if (a === 'ch-galeria') {
    S.ch.menu = false; S.ch.fonte = 'galeria'; render();
    chooseFile($('#ch-galeria'));
  } else if (a === 'ch-anexar') {
    S.ch.menu = false; S.ch.fonte = 'arquivo'; render();
    chooseFile($('#ch-arquivo'));
  } else if (a === 'ch-mais') {  // Mais um do mesmo jeito (no app do Android, o seletor é de um em um)
    const source = S.ch.fonte || 'galeria';
    if (source === 'camera') openCamera();
    else chooseFile($(source === 'arquivo' ? '#ch-arquivo' : '#ch-galeria'));
  } else if (a === 'ch-anexo-rm') {
    S.ch.anexos.splice(+el.dataset.i || 0, 1); render();
  } else if (a === 'ch-limpar') {
    try { showConversation(await api.post('conversa/limpar', {})); replaced(); render(); toast('Conversa apagada'); } catch (err) { toast(err.message); }
  } else if (a === 'conversas') {
    S.ch.lista = undefined; S.ch.quantas = 0; openScreen('conversas'); loadList();
  } else if (a === 'ch-nova' || a === 'conv-abrir') {
    stopSpeech();
    try {
      const r = a === 'ch-nova' ? await api.post('conversa/nova', inList()) : await api.post('conversa/abrir', { id: el.dataset.v, ...inList() }); S.ch.ronda = null; S.ch.rondas = null;
      showConversation(r); showList(r);
      Object.assign(S.ch, { texto: a === 'ch-nova' ? '' : S.ch.texto, anexos: a === 'ch-nova' ? [] : S.ch.anexos, rapidas: false, menu: false });
      replaced();
      // Pela barra lateral, de outra tela, abre a Conversa. E pelo aviso de um e-mail, no celular, de qualquer tela
      if (S.tela === 'conversas') goBack(); else if (S.tela) openScreen(''); else render();
      // Só com teclado de verdade
      if (a === 'ch-nova' && !onCellphone()) setTimeout(() => { const t = $('#ch-txt'); if (t) t.focus(); }, 60);
    } catch (err) { toast(err.message); if (a === 'conv-abrir') loadList(); }
  } else if (a === 'conv-mais') {
    moreConversations();
  } else if (a === 'ch-antes') {
    earlierMessages();
  } else if (a === 'conv-apagar-todas') {
    try {
      const r = await api.post('conversa/apagar-todas', {}); S.ch.ronda = null; S.ch.rondas = null; S.confirma = ''; S.ladoTodas = false; S.ch.novas = {};
      showConversation(r); showList(r);
      replaced();
      render(); toast('Conversas apagadas');
    } catch (err) { toast(err.message); }
  } else if (a === 'conv-todas-lado') {  // No computador, a pergunta ali mesmo, na barra lateral
    S.ladoTodas = true; render();
  } else if (a === 'lado-todas-nao') {
    S.ladoTodas = false; render();
  } else if (a === 'rel-periodo') {  // O Outro abre com as datas que estão na tela, e os números continuam os mesmos
    const v = el.dataset.v, p = (S.rel.dados || {}).periodo, h = new Date();
    if (v === S.rel.periodo) return;
    if (v === 'outro') { S.rel.de = p ? p.de : isoDay(new Date(h.getFullYear(), h.getMonth(), h.getDate() - 29)); S.rel.ate = p ? p.ate : isoDay(h); }
    S.rel.periodo = v; S.rel.cal = null;
    loadReport(true);
  } else if (a === 'rel-ronda') {  // A Ronda em botões
    if (el.dataset.v === S.rel.ronda) return;
    S.rel.ronda = el.dataset.v;
    loadReport(true);
  } else if (a === 'rel-dia') {  // o De ou o Até: o mês abre embaixo dele, e outro toque fecha
    const v = el.dataset.v, c = S.rel.cal;
    S.rel.cal = c && c.lado === v ? null : { lado: v, mes: S.rel[v].slice(0, 7), meses: false };
    render();
    const t = $('.tcal'); if (t) t.scrollIntoView({ block: 'nearest' });
  } else if ((a === 'cal-mes' || a === 'cal-meses' || a === 'cal-ir') && S.rel.cal) {
    const c = S.rel.cal, v = el.dataset.v;
    S.rel.cal = a === 'cal-mes' ? { ...c, mes: addMonth(c.mes, Number(v)) } : a === 'cal-ir' ? { ...c, mes: v, meses: false } : { ...c, meses: !c.meses };
    render();
    const t = $('.tcal-t');  // o mês escolhido e a seta que parou saíram da tela: o foco do teclado fica no título
    if (t && keyboard() && (a === 'cal-ir' || document.activeElement === document.body)) t.focus({ preventScroll: true });
  } else if (a === 'cal-dia' && S.rel.cal) {
    const R = S.rel, side = R.cal.lado, day = el.dataset.v;
    R[side] = day;
    if (R.de > R.ate) R[side === 'de' ? 'ate' : 'de'] = day;  // o outro lado acompanha
    R.cal = null;
    loadReport(true);
    const b = $('#rel-' + side); if (b) b.focus({ preventScroll: true });
  } else if (a === 'rel-mais') {
    S.rel.quantas = S.rel.dados.historico.length + 500; loadReport(true);
  } else if (a === 'rel-hist') {  // O Mostrar histórico do Relatório de rondas
    replaceHist();
  } else if (a === 'rondas-lado') {  // As Rondas da barra lateral, a escolha da ronda
    if (S.tela !== 'ronda-escolha') openRounds('lado');
  } else if (a === 'conv-apagar') {
    try {
      // Apagar outra só mexe na lista: a aberta (com a ronda dela, ou esperando a resposta) fica como está
      const id = el.dataset.v, found = S.convAchadas && S.convAchadas.lista, opened = id === S.ch.conversa;
      const put = (r, opens) => { showList(r); if (opens) { showConversation(r); replaced(); } };
      const r = await api.post('conversa/apagar', { id, ...inList() });
      delete S.ch.novas[id];
      if (opened) { S.ch.ronda = null; S.ch.rondas = null; }
      put(r, opened);
      if (S.convAchadas) S.convAchadas.lista = S.convAchadas.lista.filter(x => x.id !== id);
      render();
      toast('Conversa apagada', { rotulo: 'Desfazer', fazer: async () => {
        try {
          const v = await api.post('conversa/desfazer-apagar', { id, ...inList() });
          put(v, v.conversa === id && !S.ch.enviando);
          if (S.convAchadas && found) S.convAchadas.lista = found;
          render();
        } catch (err) { toast(err.message); }
      } });
    } catch (err) { toast(err.message); }
  } else if (a === 'ch-camera') {
    S.ch.menu = false; S.ch.fonte = 'camera'; render();
    openCamera();
  } else if (a === 'cam-fechar') {
    camReady();
  } else if (a === 'cam-foto') {
    camPhoto();
  } else if (a === 'cam-galeria') {
    closeCamera();
    chooseFile($('#ch-foto'));
  } else if (a === 'uso-dia') {  // Uso da IA: o dia da barra tocada
    S.usoDia = el.dataset.v; render();
  } else if (a === 'uso-por') {  // Uso da IA › Custo: o agrupamento, guardado neste aparelho
    // No mesmo lugar
    S.usoPor = el.dataset.v; stash('correria-uso-por', S.usoPor); noSkip('#uso .usage-grouping', render);
  } else if (a === 'rel-filtros') {
    stash(REL_CLOSED, relClosed() ? '0' : '1'); noSkip('.report-tools', render);
  } else if (a === 'uso-por-dobra') {  // o Agrupar por fecha e abre; o aparelho lembra
    stash('correria-uso-por-fechado', stored('correria-uso-por-fechado') === '1' ? '0' : '1'); noSkip('#uso .usage-grouping', render);
  } else if (a === 'log-mais') {
    S.mensagens = (S.mensagens || 30) + 90; load();
  } else if (a === 'limpar') {
    S.mensagens = 0;
    await action('registro/limpar', { canal: el.dataset.v }, el.dataset.v === 'mcp' ? 'Mudanças apagadas' : 'Mensagens apagadas');
  }
}
