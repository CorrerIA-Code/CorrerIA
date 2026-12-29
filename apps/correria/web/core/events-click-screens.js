/* Os toques que trocam de tela, os da Conversa, do Relatório e do Uso da IA. */
import { enviarConversa, trocou } from "../api/chat.js";
import { acao, api } from "../api/server.js";
import { abrirCamera, camFoto, camPronto, fecharCamera } from "../components/camera.js";
import { $, guardada, guardar } from "../components/icons.js";
import { LER, veio } from "../components/news-badge.js";
import { falar, pararFala } from "../components/voice.js";
import { edDobrar, guardarPerguntas, perguntaNova, perguntas } from "../screens/chat.js";
import { carregarLista } from "../screens/conversations.js";
import { abrirProcurar } from "../screens/find-things.js";
import { isoDia, mesMais } from "../screens/more.js";
import { REL_FECHADO, carregarRelatorio, relFechado, trocarHist } from "../screens/report.js";
import { abrirRondas, lerEscolhaRondas, paraConversa, rondaPasso } from "../screens/rounds-ask.js";
import { ANO_REAIS, anoReais } from "../screens/settings.js";
import { anoAgora, carregarAno } from "../screens/year.js";
import { teclado } from "../shared/keep-focus.js";
import { semPular } from "../shared/keep-scroll.js";
import { desenhar, nothing } from "../shared/lit.js";
import { opening } from "../shared/opening.js";
import { PALETA } from "../shared/palette.js";
import { dobrarLado } from "../shared/side-menu.js";
import { toast } from "../shared/toast.js";
import { escolherArquivo, noCelular } from "./events.js";
import { abrirTela, voltar } from "./navigation.js";
import { render } from "./render.js";
import { S } from "./state.js";
import { aplicarTema } from "./theme.js";

// a continuação do toque num botão com data-a (events-click.js): a, a ação; el, o que se tocou
export async function cliqueTelas(a, el, ev) {
  if (a === 'tela-relatorio') {
    abrirTela('relatorio'); carregarRelatorio(true);
  } else if (a === 'tela-ano') {
    abrirTela('ano'); carregarAno();
  } else if (a === 'ano-qual') {
    if (Number(el.dataset.v) !== anoAgora()) { S.ano.qual = Number(el.dataset.v); carregarAno(); semPular('.rel-tools', render); }
  } else if (a === 'ano-reais') {
    guardar(ANO_REAIS, anoReais() ? '0' : '1'); carregarAno(); semPular('.rel-tools', render);
  } else if (a === 'tela-quadros') {
    abrirTela('quadros');
  } else if (a === 'quadros-ligar') {  // Os Quadros ligam e desligam
    const on = !!S.e.quadro.usar;
    await acao('config', { quadros_on: !on }, on ? 'Quadros desligados' : 'Quadros ligados');
    S.agEm = 0; veio('agora');
  } else if (a === 'tela-agora') {
    abrirTela('agora');
  } else if (a === 'nov-antes') {  // As Versões anteriores do Novidades da versão
    S.novAntes = !S.novAntes; semPular('#nov-antes', render);
  } else if (a === 'opcoes' || a === 'sobre' || a === 'mais') {
    abrirTela(a);
  } else if (a === 'lado-dobrar') {
    dobrarLado();
  } else if (a === 'lado-ir' && el.dataset.v === 'procurar') {
    abrirProcurar();
  } else if (a === 'lado-ir') {  // Conversa e Mais, na barra lateral
    abrirTela(el.dataset.v);
    if (el.dataset.v === 'relatorio') carregarRelatorio(true);
  } else if (a === 'tema') {
    S.tema = el.dataset.v; guardar('correria-tema', S.tema); aplicarTema(); render();
  } else if (a === 'cor') {  // escolher uma cor desliga a Cor do dia; vale para a casa toda
    const c = PALETA.find(x => x.id === el.dataset.v);
    S.e.aparencia = { cor: c.id, cor_dia: false }; render();
    await acao('config', { cor: c.id, cor_dia: false }, 'Cor do módulo: ' + c.nome);
  } else if (a === 'cor-dia') {
    const on = !((S.e.aparencia || {}).cor_dia !== false);
    S.e.aparencia = Object.assign({}, S.e.aparencia, { cor_dia: on }); render();
    await acao('config', { cor_dia: on }, on ? 'Cor do dia ligada' : 'Cor do dia desligada');
  } else if (a === 'aba') {
    S.aba = el.dataset.v; guardar('correria-aba', S.aba); S.outro = {}; S.num = {}; S.dadosPedidos = false; S.saiuPedido = false; S.despPedido = false; S.caixasPedidas = false; S.mcpsPedidos = false; render();
  } else if (a === 'voltar') {
    voltar();
  } else if (a === 'ch-enviar') {
    enviarConversa();
  } else if (a === 'ch-falar') {
    falar();
  } else if (a === 'ch-falar-x') {
    pararFala(); render();
  } else if (a === 'ch-sug') {
    Object.assign(S.ch, { rapidas: false, editando: null });
    enviarConversa(el.dataset.v);
  } else if (a === 'ch-para') {  // O arquivo era para outro app
    enviarConversa(`É para o ${el.dataset.nome}.`, el.dataset.app);
  } else if (a === 'ch-resp') {  // O Sim ou o Não de uma mudança, num toque
    enviarConversa(el.dataset.v);
  } else if (a === 'rondas') {
    abrirRondas();
  } else if (a === 'de-novo') {  // O Tentar de novo do que não carregou
    const k = el.dataset.v;
    veio(k);
    if (k === 'abertura') { desenhar(nothing, $('#app')); opening(true); }
    if (k === 'escolha' && S.ch.rondas) S.ch.rondas.lista = null;
    render();
    LER[k]();
  } else if (a === 'rondas-de-novo') {
    if (S.ch.rondas) { S.ch.rondas.lista = null; render(); lerEscolhaRondas(); }
  } else if (a === 'ronda-ir') {
    const sem = !!el.dataset.sem, onde = sem ? '' : el.dataset.onde || (($('#ch-ronda-onde') || {}).value || '').trim();
    if (!onde && !sem) { toast('Escreva o cômodo.'); return; }
    paraConversa();
    rondaPasso({ acao: 'iniciar', ronda: el.dataset.v, onde, rotulo: sem ? 'Ronda' : onde });
  } else if (a === 'ronda-proxima' || a === 'ronda-voltar') {
    const r = S.ch.ronda;
    if (r) rondaPasso({ acao: a === 'ronda-proxima' ? 'proxima' : 'voltar', rotulo: r.onde || r.nome });
  } else if (a === 'ronda-sair') {
    rondaPasso({ acao: 'sair' });
  } else if (a === 'ch-rapidas') {
    Object.assign(S.ch, { rapidas: !(S.ch.rapidas || S.ch.editando), editando: null, menu: false }); render();
  } else if (a === 'ch-ed-abrir') {
    Object.assign(S.ch, { editando: { lista: perguntas(S.e).lista.slice(), rascunho: '' }, menu: false, edTopo: true }); render();
  } else if (a === 'ch-ed-dobra') {
    edDobrar(el.dataset.v); render();
  } else if (a === 'ch-ed-por') {
    if (!S.ch.editando.lista.includes(el.dataset.v)) S.ch.editando.lista.push(el.dataset.v);
    render();
  } else if (a === 'ch-ed-tirar') {
    S.ch.editando.lista.splice(Number(el.dataset.v), 1); render();
  } else if (a === 'ch-ed-add') {
    perguntaNova();
  } else if (a === 'ch-ed-padrao') {
    guardarPerguntas(null);
    S.ch.editando = { lista: perguntas(S.e).pad.slice(), rascunho: '' }; render();
  } else if (a === 'ch-ed-pronto') {
    // uma pergunta mudada vale como ficou; uma apagada até ficar vazia sai
    const ed = S.ch.editando, t = (ed.rascunho || '').trim(), lista = ed.lista.map(q => String(q || '').trim()).filter(Boolean).concat(t ? [t] : []);
    guardarPerguntas(lista.join('\n') === perguntas(S.e).pad.join('\n') ? null : lista);  // as dos apps: seguem os apps
    S.ch.editando = null; render();
  } else if (a === 'ch-menu') {
    S.ch.menu = !S.ch.menu; if (S.ch.menu) S.ch.rapidas = false; render();
  } else if (a === 'ch-galeria') {
    S.ch.menu = false; S.ch.fonte = 'galeria'; render();
    escolherArquivo($('#ch-galeria'));
  } else if (a === 'ch-anexar') {
    S.ch.menu = false; S.ch.fonte = 'arquivo'; render();
    escolherArquivo($('#ch-arquivo'));
  } else if (a === 'ch-mais') {  // Mais um do mesmo jeito (no app do Android, o seletor é de um em um)
    const fonte = S.ch.fonte || 'galeria';
    if (fonte === 'camera') abrirCamera();
    else escolherArquivo($(fonte === 'arquivo' ? '#ch-arquivo' : '#ch-galeria'));
  } else if (a === 'ch-anexo-rm') {
    S.ch.anexos.splice(+el.dataset.i || 0, 1); render();
  } else if (a === 'ch-limpar') {
    try { S.ch.msgs = (await api.post('conversa/limpar', {})).mensagens; trocou(); render(); toast('Conversa apagada'); } catch (err) { toast(err.message); }
  } else if (a === 'conversas') {
    S.ch.lista = undefined; abrirTela('conversas'); carregarLista();
  } else if (a === 'ch-nova' || a === 'conv-abrir') {
    pararFala();
    try {
      const r = a === 'ch-nova' ? await api.post('conversa/nova', {}) : await api.post('conversa/abrir', { id: el.dataset.v }); S.ch.ronda = null; S.ch.rondas = null;
      Object.assign(S.ch, { msgs: r.mensagens || [], conversa: r.conversa || null, lista: r.conversas, texto: a === 'ch-nova' ? '' : S.ch.texto, anexos: [], rapidas: false, menu: false });
      trocou();
      // Pela barra lateral, de outra tela, abre a Conversa. E pelo aviso de um e-mail, no celular, de qualquer tela
      if (S.tela === 'conversas') voltar(); else if (S.tela) abrirTela(''); else render();
      // Só com teclado de verdade
      if (a === 'ch-nova' && !noCelular()) setTimeout(() => { const t = $('#ch-txt'); if (t) t.focus(); }, 60);
    } catch (err) { toast(err.message); if (a === 'conv-abrir') carregarLista(); }
  } else if (a === 'conv-apagar-todas') {
    try {
      const r = await api.post('conversa/apagar-todas', {}); S.ch.ronda = null; S.ch.rondas = null; S.confirma = ''; S.ladoTodas = false; S.ch.novas = {};
      Object.assign(S.ch, { msgs: r.mensagens || [], conversa: null, lista: r.conversas || [] });
      trocou();
      render(); toast('Conversas apagadas');
    } catch (err) { toast(err.message); }
  } else if (a === 'conv-todas-lado') {  // No computador, a pergunta ali mesmo, na barra lateral
    S.ladoTodas = true; render();
  } else if (a === 'lado-todas-nao') {
    S.ladoTodas = false; render();
  } else if (a === 'rel-periodo') {  // O Outro abre com as datas que estão na tela, e os números continuam os mesmos
    const v = el.dataset.v, p = (S.rel.dados || {}).periodo, h = new Date();
    if (v === S.rel.periodo) return;
    if (v === 'outro') { S.rel.de = p ? p.de : isoDia(new Date(h.getFullYear(), h.getMonth(), h.getDate() - 29)); S.rel.ate = p ? p.ate : isoDia(h); }
    S.rel.periodo = v; S.rel.cal = null;
    carregarRelatorio(true);
  } else if (a === 'rel-ronda') {  // A Ronda em botões
    if (el.dataset.v === S.rel.ronda) return;
    S.rel.ronda = el.dataset.v;
    carregarRelatorio(true);
  } else if (a === 'rel-dia') {  // o De ou o Até: o mês abre embaixo dele, e outro toque fecha
    const v = el.dataset.v, c = S.rel.cal;
    S.rel.cal = c && c.lado === v ? null : { lado: v, mes: S.rel[v].slice(0, 7), meses: false };
    render();
    const t = $('.tcal'); if (t) t.scrollIntoView({ block: 'nearest' });
  } else if ((a === 'cal-mes' || a === 'cal-meses' || a === 'cal-ir') && S.rel.cal) {
    const c = S.rel.cal, v = el.dataset.v;
    S.rel.cal = a === 'cal-mes' ? { ...c, mes: mesMais(c.mes, Number(v)) } : a === 'cal-ir' ? { ...c, mes: v, meses: false } : { ...c, meses: !c.meses };
    render();
    const t = $('.tcal-t');  // o mês escolhido e a seta que parou saíram da tela: o foco do teclado fica no título
    if (t && teclado() && (a === 'cal-ir' || document.activeElement === document.body)) t.focus({ preventScroll: true });
  } else if (a === 'cal-dia' && S.rel.cal) {
    const R = S.rel, lado = R.cal.lado, dia = el.dataset.v;
    R[lado] = dia;
    if (R.de > R.ate) R[lado === 'de' ? 'ate' : 'de'] = dia;  // o outro lado acompanha
    R.cal = null;
    carregarRelatorio(true);
    const b = $('#rel-' + lado); if (b) b.focus({ preventScroll: true });
  } else if (a === 'rel-hist') {  // O Mostrar histórico do Relatório de rondas
    trocarHist();
  } else if (a === 'rondas-lado') {  // As Rondas da barra lateral, a escolha da ronda
    if (S.tela !== 'ronda-escolha') abrirRondas('lado');
  } else if (a === 'conv-apagar') {
    try {
      // Apagar outra só mexe na lista: a aberta (com a ronda dela, ou esperando a resposta) fica como está
      const id = el.dataset.v, achadas = S.convAchadas && S.convAchadas.lista, aberta = id === S.ch.conversa;
      const poe = (r, abre) => { S.ch.lista = r.conversas || []; if (abre) { Object.assign(S.ch, { msgs: r.mensagens || [], conversa: r.conversa || null }); trocou(); } };
      const r = await api.post('conversa/apagar', { id });
      delete S.ch.novas[id];
      if (aberta) { S.ch.ronda = null; S.ch.rondas = null; }
      poe(r, aberta);
      if (S.convAchadas) S.convAchadas.lista = S.convAchadas.lista.filter(x => x.id !== id);
      render();
      toast('Conversa apagada', { rotulo: 'Desfazer', fazer: async () => {
        try {
          const v = await api.post('conversa/desfazer-apagar', { id });
          poe(v, v.conversa === id && !S.ch.enviando);
          if (S.convAchadas && achadas) S.convAchadas.lista = achadas;
          render();
        } catch (err) { toast(err.message); }
      } });
    } catch (err) { toast(err.message); }
  } else if (a === 'ch-camera') {
    S.ch.menu = false; S.ch.fonte = 'camera'; render();
    abrirCamera();
  } else if (a === 'cam-fechar') {
    camPronto();
  } else if (a === 'cam-foto') {
    camFoto();
  } else if (a === 'cam-galeria') {
    fecharCamera();
    escolherArquivo($('#ch-foto'));
  } else if (a === 'uso-dia') {  // Uso da IA: o dia da barra tocada
    S.usoDia = el.dataset.v; render();
  } else if (a === 'uso-por') {  // Uso da IA › Custo: o agrupamento, guardado neste aparelho
    // No mesmo lugar
    S.usoPor = el.dataset.v; guardar('correria-uso-por', S.usoPor); semPular('#uso .uso-agrupar', render);
  } else if (a === 'rel-filtros') {
    guardar(REL_FECHADO, relFechado() ? '0' : '1'); semPular('.rel-tools', render);
  } else if (a === 'uso-por-dobra') {  // o Agrupar por fecha e abre; o aparelho lembra
    guardar('correria-uso-por-fechado', guardada('correria-uso-por-fechado') === '1' ? '0' : '1'); semPular('#uso .uso-agrupar', render);
  } else if (a === 'limpar') {
    await acao('registro/limpar', { canal: el.dataset.v }, el.dataset.v === 'mcp' ? 'Mudanças apagadas' : 'Mensagens apagadas');
  }
}
