/* O clique em cada botão da tela. */
import { action, api, putStrip } from "../api/server.js";
import { CH } from "../components/ai-card.js";
import { foldField } from "../components/fields.js";
import { $, stored, stash } from "../components/icons.js";
import { fold } from "../components/search.js";
import { stopSpeech } from "../components/voice.js";
import { CR_RECURRINGS, styleOf, closeWindow, sigQd } from "../components/window.js";
import { adNew, chooseApp, closeMenu, showSub, menuChanged, requestCloseNew, renderAdd } from "../screens/add-menu.js";
import { openArrival, arrivalChange, saveArrival } from "../screens/arrival.js";
import { fetchSensors, editorList, changeBoard, visitDisappears } from "../screens/board-editor.js";
import { chooseCopies, lookInFolder } from "../screens/photos-source.js";
import { blockOf, goToBlock, joinAnd, modelOf, timeTxt } from "../screens/boards.js";
import { ORDER } from "../screens/charts.js";
import { pathOf, screenMap } from "../screens/chat.js";
import { openMcp, connectExtra, mcpChange, saveMcp } from "../screens/external-mcps.js";
import { boardsOn } from "../screens/find-things.js";
import { fullScreen } from "../screens/full-screen.js";
import { relHist, replaceHist } from "../screens/report.js";
import { SILENCES, freeTime } from "../screens/settings-house.js";
import { DURATIONS, amount, loadRounds } from "../screens/settings-messages.js";
import { loadLeft } from "../screens/settings.js";
import { editAccess } from "../shared/access.js";
import { goInHA } from "../shared/go-to-panel.js";
import { keyboard } from "../shared/keep-focus.js";
import { travar } from "../shared/lit.js";
import { refuse } from "../shared/refuse-field.js";
import { toast } from "../shared/toast.js";
import { accountsClick } from "./events-click-accounts.js";
import { openScreen, loadConversation } from "./navigation.js";
import { render } from "./render.js";
import { S } from "./state.js";

document.addEventListener('click', async ev => {
  const labelText = ev.target.closest('.rot[data-fold]');
  if (labelText && !ev.target.closest('button, a, input')) return fold(labelText);
  if (ev.target.id === 'window') { closeWindow(); return; }  // O toque no fundo fecha a janela
  if (ev.target.id === 'add-menu-list') { closeMenu(); return; }  // O toque fora do menu do Adicionar
  if (ev.target.id === 'add-menu-window') { requestCloseNew(); return; }  // e fora da janela do app (o app decide)
  const field = ev.target.closest('.fold-field[data-campo]');
  if (field && !ev.target.closest('a')) { ev.preventDefault(); return foldField(field); }
  const el = ev.target.closest('[data-a]');
  if (!el || el.disabled) return;
  // O Adicionar das Rondas e dos Quadros faz a Nova ronda e o Novo quadro (o data-aqui, com o data-v vazio)
  const a = el.dataset.a === 'adicionar' && el.dataset.aqui ? el.dataset.aqui : el.dataset.a;
  if (a === 'conferir') {
    const r = await action('conferir', {}, null);
    if (r && r.conta) toast('Conferido com a Meta');
  } else if (a === 'ligado') {
    await action('config', { ligado: !S.e.config.ligado }, S.e.config.ligado ? 'Respostas pausadas' : 'Respondendo');
  } else if (a === 'whatsapp') {  // Liga e desliga o WhatsApp, como o conector MCP
    await action('config', { whatsapp: !S.e.config.whatsapp }, S.e.config.whatsapp ? 'WhatsApp desligado' : 'WhatsApp ligado');
  } else if (a === 'tunel') {  // O túnel da Cloudflare
    const on = !!(S.e.webhook && S.e.webhook.tunel && S.e.webhook.tunel.ligado);
    await action('config', { tunel: !on }, on ? 'Túnel desligado' : 'Túnel ligado');
  } else if (a === 'mcp') {
    await action('config', { mcp: !S.e.mcp.ligado }, S.e.mcp.ligado ? 'Conector desligado' : 'Conector ligado');
  } else if (a === 'ia-verificar') {  // a lista das IAs de novo e esquece o erro da última chamada
    if (await action('ia/verificar', {})) toast((($('#ia .status b') || {}).textContent || 'Pronta para conversar').trim());  // O resultado, não «Verificado»
  } else if (a === 'fala-verificar') {  // Os motores de fala para texto de novo
    if (await action('fala/verificar', {})) toast((($('#falar .status b') || {}).textContent || 'Pronto para ouvir').trim());
  } else if (a === 'casa') {
    const on = !!(S.e.casa && S.e.casa.ligado);
    await action('config', { casa: !on }, on ? 'Casa desligada' : 'Casa ligada');
  } else if (a === 'recolher' || a === 'apagar-dias' || a === 'google-cada' || a === 'gov-minutos' || a === 'numero' || a === 'tempo-salvar') {  // Com o Outro (TEMPOS)
    const k = el.dataset.k, T = DURATIONS[k], id = 'time-' + k, field = $('#' + id);
    if (el.dataset.v === 'outro') {  // só abre o campo: nada muda até o Salvar
      S.outro[k] = true; render();
      const i = $('#' + id); if (i) i.focus({ preventScroll: true });
      return;
    }
    const v = Number(a === 'tempo-salvar' ? field && field.value : el.dataset.v), n = a === 'tempo-salvar' ? v * (T.vezes || 1) : v;
    if (a === 'tempo-salvar' && !(v >= (T.low || 1) && v <= T.max)) { refuse(field); toast(`De ${T.low || 1} a ${amount(T.max, T.uns)}.`); return; }
    const spoken = T.dito(T.vezes && a !== 'tempo-salvar' ? T.nomes[n] : v && amount(v, T.uns));
    if (!await (T.gravar ? T.gravar(n, spoken) : action('config', { [k]: n }, spoken))) return;  // não gravou: o que se escreveu fica
    delete S.outro[k]; delete S.num[id];
    if (k === 'apagar_dias') S.ch.lista = undefined;
    render();
    if (keyboard() && document.activeElement === document.body) { const c = $(`[data-k="${k}"][aria-checked="true"]`); if (c) c.focus({ preventScroll: true }); }  // o número era um dos prontos: o Outro fechou
  } else if (a === 'ia-capricho') {
    await action('config', { capricho: el.dataset.v }, `Capricho da resposta: ${el.textContent.trim()}`);
  } else if (a === 'ia-ligar') {
    const turnsOn = S.e.ia_on === false;
    if (!turnsOn) { Object.assign(S.ch, { rondas: null, ronda: null, rapidas: false, editando: null, menu: false }); stopSpeech(); }
    await action('config', { ia_on: turnsOn }, turnsOn ? 'IA ligada' : 'IA desligada');
  } else if (a === 'cheia-ligar') {  // A Tela cheia liga e desliga (desligada de início)
    const turnsOn = !S.e.cheia;
    if (!turnsOn && S.cheia) fullScreen(false);
    await action('config', { cheia: turnsOn }, turnsOn ? 'Tela cheia ligada' : 'Tela cheia desligada');
  } else if (a === 'rondas-ligar') {  // As Rondas ligam e desligam (desligadas de início)
    const turnsOn = !(S.e.rondas && S.e.rondas.escolha);
    if (!turnsOn) { S.ch.rondas = null; S.ch.ronda = null; }
    await action('config', { rondas_on: turnsOn }, turnsOn ? 'Rondas ligadas' : 'Rondas desligadas');
    S.rondas = null; S.rondasPedidas = false;
  } else if (a === 'qd-ligar') {  // O Quadro da Tela cheia
    const turnsOn = !S.e.quadro.ligado; S.qd = null;
    await changeBoard({ ligado: turnsOn }, turnsOn ? 'Quadro ligado' : 'Quadro desligado');
  } else if (a === 'qd-mapa') {
    goToBlock(el.dataset.v);
  } else if (a === 'qd-tempo') {
    S.qdOutro = { ...(S.qdOutro || {}), [el.dataset.b]: false }; delete S.num['board-other-' + el.dataset.b];
    await changeBoard({ trocas: { [el.dataset.b]: Number(el.dataset.v) } }, 'Salvo');
  } else if (a === 'qd-tempo-outro') {  // O Outro abre o campo dos segundos
    S.qdOutro = { ...(S.qdOutro || {}), [el.dataset.b]: true }; render();
    const i = $(`#board-other-${el.dataset.b}`); if (i) i.focus();
  } else if (a === 'qd-tempo-salvar') {
    const n = Number(($(`#board-other-${el.dataset.b}`) || {}).value);
    if (!Number.isInteger(n) || n < 5 || n > 3600) { toast('Escolha de 5 a 3600 segundos.'); return; }
    if (await changeBoard({ trocas: { [el.dataset.b]: n } }, `Troca a cada ${timeTxt(n)}`)) delete S.num['board-other-' + el.dataset.b];
  } else if (a === 'qd-bloco') {
    if (S.qd) { S.qd.bloco = el.dataset.v; render(); }
  } else if (a === 'qd-estilo') {  // Linhas ou Cartões; as colunas voltam às de início do estilo
    if (S.qd && S.qd.estilo !== el.dataset.v) { S.qd.estilo = el.dataset.v; S.qd.colunas = el.dataset.v === 'linhas' ? 1 : 2; render(); }
  } else if (a === 'qd-tamanho') {  // O Placar compacto ou confortável
    if (S.qd) { S.qd.tamanho = el.dataset.v === 'compacto' ? 'compacto' : ''; render(); }
  } else if (a === 'qd-colunas') {
    if (S.qd) { S.qd.colunas = Number(el.dataset.v); render(); }
  } else if (a === 'qd-modo') {
    if (S.qd) {
      S.qd.modo = el.dataset.v;
      if (S.qd.modo === 'escolher' && !S.qd.sensores.length) S.qd.sensores = (S.qdAuto || []).map(s => ({ id: s.id, rotulo: s.nome, valor: s.valor, area: s.area }));
      render();
    }
  } else if (a === 'gr-ordem-abrir' || a === 'rel-ordem-abrir') {  // a do Relatório
    S.janela = a.replace('-abrir', ''); S.confirma = '';
    render();
  } else if (a === 'gr-mostrar' || a === 'rel-mostrar') {
    const id = el.dataset.v, O = ORDER[a.split('-')[0]];
    if (id.startsWith('q:')) {  // o quadro: a mesma chave dos Quadros
      const l = S.e.quadro.listas.find(x => x.id === id.slice(2));
      if (l) await changeBoard({ ligada: { [l.id]: !l.ligada } }, l.ligada ? 'Escondido' : 'À vista');
    } else if (id === 'historico') {  // A mesma chave do Filtros
      toast(relHist() ? 'Escondido' : 'À vista');
      replaceHist();
    } else {
      const oc = new Set(O.de(S.e).ocultos || []), goes = !oc.has(id);
      if (goes) oc.add(id); else oc.delete(id);
      await action('config', { [O.ocultos]: [...oc] }, goes ? 'Escondido' : 'À vista');
    }
  } else if (a === 'gr-ordem-voltar' || a === 'rel-ordem-voltar') {
    await action('config', { [ORDER[a.split('-')[0]].ordem]: [] }, 'Ordem de sempre');
  } else if (a === 'qd-lista') {
    const l = S.e.quadro.listas.find(x => x.id === el.dataset.v);
    if (l) await changeBoard({ ligada: { [l.id]: !l.ligada } }, l.ligada ? 'Fora do quadro' : 'No quadro');
  } else if (a === 'qd-nova' || a === 'qd-editar') {
    const l = a === 'qd-editar' ? S.e.quadro.listas.find(x => x.id === el.dataset.v) : null;
    S.qd = l ? { id: l.id, nome: l.nome, pronta: l.pronta || '', bloco: blockOf(l.bloco), modo: l.sensores.length ? 'escolher' : 'auto', ligada: l.ligada, sensores: l.sensores.map(s => ({ ...s })) }
      : { id: '', nome: '', pronta: '', bloco: 'esq_baixo', ligada: true, sensores: [], lista: true };
    S.qd.album = (l && l.album) || ''; S.qd.origem = (l && l.origem) || ''; S.qd.quantas = l ? l.quantas : undefined;
    S.qd.limites = { ...(l && l.limites) };
    [S.qd.estilo, S.qd.colunas] = styleOf(l || {});
    S.qd.tamanho = l && l.tamanho === 'compacto' ? 'compacto' : '';
    S.qd.visita = visitDisappears(l || {});
    S.qd.orig = sigQd(S.qd);
    S.qdBusca = ''; S.qdAchados = null; S.qdAuto = null; S.confirma = null; delete S.busca.modelos;
    render();
    if (S.qd.origem) lookInFolder();
    if (S.qd.pronta !== 'placar' && S.qd.pronta !== 'tempo' && !CR_RECURRINGS.includes(S.qd.pronta)) fetchSensors('');
  } else if (a === 'qd-modelo' || (a === 'qd-ver' && el.dataset.v !== undefined && S.qd && el.dataset.v !== (S.qd.pronta || ''))) {  // No Novo quadro, um quadro pronto ou Meus sensores
    const m = modelOf(el.dataset.v);
    if (S.qd) {
      S.qd.pronta = m ? m.tipo : ''; S.qd.nome = m ? m.nome : ''; [S.qd.estilo, S.qd.colunas] = styleOf({ pronta: S.qd.pronta }); S.qd.visita = visitDisappears({ pronta: S.qd.pronta }); S.qd.limites = {}; S.qd.falta = false;
      if (a === 'qd-ver') { S.qdVer = true; render(); }
      else {  // Escolhido, a lista fecha e a janela volta ao alto; no computador, o Tab segue pelo resto dela
        S.qd.lista = false; delete S.busca.modelos;
        render();
        const dlg = document.querySelector('#window .window');
        if (dlg) { dlg.scrollTop = 0; if (keyboard()) dlg.focus({ preventScroll: true }); }
      }
    }
  } else if (a === 'qd-photos-from') {  // O quadro Fotos: o Google Fotos ou a pasta da casa
    if (S.qd && (S.qd.origem || '') !== el.dataset.v) { S.qd.origem = el.dataset.v; S.qd.falta = false; if (S.qd.origem) lookInFolder(); else render(); }
  } else if (a === 'qd-photos-copies') {
    if (S.qd) chooseCopies(el.dataset.v);
  } else if (a === 'qd-photos-again') {
    if (S.qd) lookInFolder();
  } else if (a === 'qd-ver') {  // A janelinha da Prévia
    if (S.qd) { S.qdVer = true; render(); }
  } else if (a === 'qd-ver-fechar' || (a === 'qd-ver-fora' && ev.target === el)) {
    S.qdVer = false; render();
  } else if (a === 'qd-cancelar') {
    S.qd = null; S.confirma = null; render();
  } else if (a === 'qd-por') {
    const s = (S.qdAchados || []).find(x => x.id === el.dataset.v);
    if (s && S.qd && S.qd.sensores.length < (S.qd.pronta ? S.e.quadro.max_pronta : S.e.quadro.max_sensores)) { S.qd.sensores.push({ id: s.id, rotulo: s.nome, valor: s.valor, area: s.area }); render(); }
  } else if (a === 'qd-tirar') {
    if (S.qd) { S.qd.sensores.splice(Number(el.dataset.v), 1); render(); }
  } else if (a === 'qd-salvar' || a === 'qd-outro' || a === 'qd-apagar') {
    const qd = S.qd;
    if (!qd) return;
    // O nome que o servidor recusaria, recusado aqui, com o campo à vista
    if (a !== 'qd-apagar' && !qd.pronta && !String(qd.nome || '').trim()) { qd.falta = true; toast('Dê um nome ao quadro.'); render(); refuse($('#qd-nome')); return; }
    if (a !== 'qd-apagar' && qd.pronta === 'fotos' && !qd.origem && !String(qd.album || '').trim()) { qd.falta = true; toast('Cole o link do álbum.'); render(); refuse($('#qd-album')); return; }
    // A mesma lista que a Prévia mostra (editorList), com o código e o bloco (a chave fica como está)
    const m = a === 'qd-apagar' ? { apagar: qd.id }
      : { lista: { id: qd.id || (modelOf(qd.pronta) ? qd.pronta : 'q' + Math.random().toString(36).slice(2, 8)), ...editorList(qd), bloco: blockOf(qd.bloco) } };
    // O Adicionar e abrir outro deixa a janela aberta, com um quadro novo, limpo, no mesmo bloco
    const other = a === 'qd-outro' && !qd.id;
    travar(el);
    const r = await changeBoard(m, a === 'qd-apagar' ? 'Quadro apagado' : other ? 'Adicionado. Pode adicionar o próximo.' : 'Quadro salvo');
    if (!r) el.disabled = false;
    if (r && other) {
      S.qd = { id: '', nome: '', pronta: '', bloco: blockOf(qd.bloco), ligada: true, sensores: [], lista: true };
      [S.qd.estilo, S.qd.colunas] = styleOf({});
      S.qd.tamanho = '';
      S.qd.visita = false;
      S.qd.orig = sigQd(S.qd);
      S.qdBusca = ''; S.qdAchados = null; S.qdAuto = null; S.confirma = null; delete S.busca.modelos;
      render();
      const dlg = document.querySelector('#window .window'); if (dlg) dlg.scrollTop = 0;
      fetchSensors('');
    } else if (r) { S.qd = null; S.confirma = null; render(); }
  } else if (a === 'ronda-aviso') {  // A chave liga (com 30 dias, ou o prazo de antes) e desliga; A de cada ronda
    const rid = el.dataset.r || 'casa', d = (S.e.rondas.prazos || {})[rid] || 0, on = d > 0;
    const key = rid === 'casa' ? 'correria-ronda-dias' : 'correria-ronda-dias-' + rid;
    if (on) stash(key, String(d));
    S.rondaOutro = false;
    await action('config', { ronda_prazo: { ronda: rid, dias: on ? 0 : (Number(stored(key)) || 30) } }, on ? 'Aviso de ronda desligado' : 'Aviso de ronda ligado');
  } else if (a === 'ronda-celular') {
    const turnsOn = !(S.e.rondas && S.e.rondas.celular), P = S.avisoPessoas, me = P && P.pessoas ? P.pessoas.find(p => p.eu) : null;
    // como nos outros apps: ligar sem ninguém escolhido começa com você
    await action('config', { ronda_aviso: turnsOn, ...(turnsOn && !(S.e.rondas.para || []).length && me ? { ronda_para: [me.id] } : {}) },
      turnsOn ? 'Aviso no celular ligado' : 'Aviso no celular desligado');
  } else if (a === 'aviso-parado') {
    const turnsOn = !(S.e.avisos || {}).parado;
    await action('config', { avisa_parado: turnsOn }, `Aviso de módulo parado ${turnsOn ? 'ligado' : 'desligado'}`);
  } else if (a === 'aviso-urgente') {
    const turnsOn = !(S.e.avisos || {}).urgente;
    await action('config', { urgente_aviso: turnsOn }, `Aviso de correção urgente ${turnsOn ? 'ligado' : 'desligado'}`);
    if (turnsOn) loadRounds();  // e diz para quem ele chega
  } else if (a === 'aviso-saiu') {  // Ao ligar, começa com quem está na tela
    const Q = (S.e.avisos || {}).saiu || {}, turnsOn = !Q.on;
    if (turnsOn && !S.avisoPessoas) { S.rondasPedidas = true; await loadRounds(); }
    const me = ((S.avisoPessoas || {}).pessoas || []).find(p => p.eu);
    S.saiuPedido = false;
    await action('config', { saiu_aviso: turnsOn, ...(turnsOn && !(Q.para || []).length && me ? { saiu_para: [me.id] } : {}) }, `Aviso ao sair de casa ${turnsOn ? 'ligado' : 'desligado'}`);
  } else if (a === 'aviso-chegada') {
    const turnsOn = !((S.e.avisos || {}).chegada || {}).on;
    if (turnsOn && !S.avisoPessoas) { S.rondasPedidas = true; await loadRounds(); }
    S.chegPedido = true;
    await arrivalChange('ligar', { on: turnsOn }, `Chegou em casa: ${turnsOn ? 'ligado' : 'desligado'}`);
  } else if (a === 'mc-novo' || a === 'mc-editar') {
    openMcp(a === 'mc-novo' ? null : S.mcps.find(x => x.id === el.dataset.v));
  } else if (a === 'mc-ler') {
    if (await mcpChange('ler', { id: el.dataset.v })) render();
  } else if (a === 'mc-extra') {
    await connectExtra(el.dataset.v);
  } else if (a === 'mc-todos') {
    S.mc.todos = !S.mc.todos; render();
  } else if (a === 'mc-usa' || a === 'mc-direto') {
    const k = a === 'mc-usa' ? 'fora' : 'direto', l = S.mc[k], v = el.dataset.v;
    S.mc[k] = l.includes(v) ? l.filter(x => x !== v) : [...l, v]; render();
  } else if (a === 'mc-salvar') {
    await saveMcp();
  } else if (a === 'mc-apagar') {
    const name = S.mc.nome;
    if (await mcpChange('apagar', { id: S.mc.id }, `${name} apagado`, async () => { if (await mcpChange('desfazer', {}, 'De volta')) render(); })) { S.mc = S.janela = null; render(); }
  } else if (a === 'chegada-nova' || a === 'chegada-editar') {
    openArrival(a === 'chegada-nova' ? null : S.cheg.lista.find(x => x.id === el.dataset.v));
  } else if (a === 'chegada-testar') {
    try { await api.post('chegadas/testar', {}); toast('Aviso enviado para o seu celular.'); } catch (err) { toast(err.message); }
  } else if (a === 'chg-pessoa' || a === 'chg-lugar') {
    S.chg[a.slice(4)] = el.dataset.v; render();
  } else if (a === 'chg-dia' || a === 'chg-quem') {  // o mesmo toque põe e tira
    const k = a === 'chg-dia' ? 'dias' : 'para', v = k === 'dias' ? Number(el.dataset.v) : el.dataset.v, l = S.chg[k];
    S.chg[k] = l.includes(v) ? l.filter(x => x !== v) : [...l, v].sort(); render();
  } else if (a === 'chg-descansa') {
    S.chg.descansa = !S.chg.descansa; render();
  } else if (a === 'chegada-salvar' || a === 'chegada-outro') {
    await saveArrival(a === 'chegada-outro');
  } else if (a === 'chegada-apagar') {
    const x = S.cheg.lista.find(y => y.id === S.chg.id);
    if (await arrivalChange('apagar', { id: S.chg.id }, `Chegada de ${x.nome} apagada`, () => arrivalChange('salvar', x, 'De volta'))) { S.chg = S.janela = null; render(); }
  } else if (a === 'aviso-desp') {  // Ao ligar, começa com quem está na tela
    const D = (S.e.avisos || {}).desp || {}, turnsOn = !D.on;
    if (turnsOn && !S.avisoPessoas) { S.rondasPedidas = true; await loadRounds(); }
    const me = ((S.avisoPessoas || {}).pessoas || []).find(p => p.eu);
    S.despPedido = S.despOutro = false;
    await action('config', { desp_on: turnsOn, ...(turnsOn && !(D.para || []).length && me ? { desp_para: [me.id] } : {}) }, `Despertador de amanhã ${turnsOn ? 'ligado' : 'desligado'}`);
  } else if (a === 'acesso-todos') {
    const v = !!el.dataset.v;
    if (S.acesso.todos !== v) await editAccess({ todos: v }, v ? 'Todos da casa abrem o CorrerIA' : 'Só quem você escolher abre o CorrerIA');
  } else if (a === 'acesso-quem') {
    const u = S.acesso.logins.find(x => x.id === el.dataset.v);
    if (u && !u.admin) await editAccess({ quem: S.acesso.logins.filter(x => (x === u ? !x.pode : x.pode) && !x.admin).map(x => x.id) }, u.pode ? `${u.nome} não abre mais o CorrerIA` : `${u.nome} abre o CorrerIA`);
  } else if (a === 'desp-pessoa') {
    await putStrip(el.dataset.v, () => S.e.avisos.desp.para, wakeTo => action('config', { desp_para: wakeTo }));
  } else if (a === 'desp-antes') {
    if (el.dataset.v === 'outro') { S.despOutro = true; render(); const i = $('#expense-other'); if (i) i.focus({ preventScroll: true }); return; }
    S.despOutro = false; delete S.num['expense-other'];
    await action('config', { desp_folga: Number(el.dataset.v) }, `Acordar ${el.textContent.trim()} antes`);
  } else if (a === 'desp-outro') {
    const i = $('#expense-other'), n = Number(i && i.value);
    if (!i || !i.value.trim() || n > 240) { toast('Escreva os minutos, de 0 a 240.'); if (i) i.focus(); return; }
    S.despOutro = false;
    if (await action('config', { desp_folga: n }, 'Salvo')) delete S.num['expense-other'];
  } else if (a === 'saiu-conta' || a === 'saiu-fora' || a === 'saiu-pessoa') {  // o mesmo toque põe e tira
    const k = a.slice(5) === 'pessoa' ? 'para' : a.slice(5);
    await putStrip(el.dataset.v, () => S.e.avisos.saiu[k], v => action('config', { ['saiu_' + k]: v }));
    if (k === 'conta') await loadLeft();
  } else if (a === 'voz') {
    const turnsOn = !(S.e.voz || {}).ligado;
    await action('voz/mudar', { on: turnsOn }, `Perguntar por voz ${turnsOn ? 'ligado' : 'desligado'}`);
  } else if (a === 'voz-pode') {
    const change = el.dataset.pode !== 'ver';
    if (change !== !!S.e.voz.muda) await action('voz/mudar', { muda: change }, change ? 'Por voz, agora vê e muda os módulos' : 'Por voz, agora só vê os módulos');
  } else if (a === 'voz-app') {
    const x = S.e.voz.apps.find(y => y.id === el.dataset.v);
    if (x) await action('voz/mudar', { fora: S.e.voz.apps.filter(y => (y.id === x.id ? !y.fora : y.fora)).map(y => y.id) }, `${x.nome} ${x.fora ? 'responde' : 'não responde mais'} por voz`);
  } else if (a === 'caixas-ligar') {
    const turnsOn = !(S.e.caixas || {}).on;
    S.caixasPedidas = false;
    await action('config', { falar_on: turnsOn }, `Falar nas caixas da casa ${turnsOn ? 'ligado' : 'desligado'}`);
  } else if (a === 'caixa-onde' || a === 'caixa-que') {  // o mesmo toque põe e tira; a caixa que saiu da casa sai da escolha
    const k = a.slice(6), v = new Set(k === 'onde' ? S.e.caixas.onde.filter(id => S.caixas.caixas.some(x => x.id === id)) : S.e.caixas.que);
    if (v.has(el.dataset.v)) v.delete(el.dataset.v); else v.add(el.dataset.v);
    await action('config', { ['falar_' + k]: [...v] });
  } else if (a === 'caixa-como') {
    await action('config', { falar_sino: !!el.dataset.v }, el.dataset.v ? 'A Alexa toca o sininho antes' : 'A Alexa só fala');
  } else if (a === 'caixa-silencio' || a === 'caixa-silencio-salvar') {  // com o Outro: nada muda até o Salvar
    if (el.dataset.v === 'outro') {
      S.outro.caixas = true; render();
      const i = $('#speakers-from'); if (i) i.focus({ preventScroll: true });
      return;
    }
    const save = a === 'caixa-silencio-salvar', [cFrom, cUntil] = [$('#speakers-from'), $('#speakers-until')];
    const [src, until] = save ? [freeTime(cFrom.value), freeTime(cUntil.value)] : SILENCES[Number(el.dataset.v)];
    if (save && (!src || !until || src === until)) { refuse(!src ? cFrom : cUntil); toast('Escreva duas horas, como 22:00 e 07:00.'); return; }
    if (!await action('config', { falar_de: src, falar_ate: until }, src ? `Em silêncio das ${src} às ${until}` : 'Sem horário de silêncio')) return;
    delete S.outro.caixas; delete S.num['speakers-from']; delete S.num['speakers-until'];
    render();
  } else if (a === 'quieto' || a === 'quieto-salvar') {  // com o Outro: nada muda até o Salvar
    if (el.dataset.v === 'outro') {
      S.outro.quieto = true; render();
      const i = $('#quiet-from'); if (i) i.focus({ preventScroll: true });
      return;
    }
    const save = a === 'quieto-salvar', [cFrom, cUntil] = [$('#quiet-from'), $('#quiet-until')];
    const [src, until] = save ? [freeTime(cFrom.value), freeTime(cUntil.value)] : SILENCES[Number(el.dataset.v)];
    if (save && (!src || !until || src === until)) { refuse(!src ? cFrom : cUntil); toast('Escreva duas horas, como 22:00 e 07:00.'); return; }
    if (!await action('config', { quieto_de: src, quieto_ate: until }, src ? `Sem avisos das ${src} às ${until}` : 'Os avisos saem a qualquer hora')) return;
    delete S.outro.quieto; delete S.num['quiet-from']; delete S.num['quiet-until'];
    render();
  } else if (a === 'caixas-testar') {
    travar(el);
    try { const r = await api.post('caixas/testar', {}); toast(`Falando em: ${joinAnd(r.caixas)}.`); } catch (err) { toast(err.message); }
    el.disabled = false;
  } else if (a === 'aviso-modelo') {  // Ligar sem ninguém escolhido começa com você
    const A = S.e.avisos || {}, turnsOn = !A.modelo, P = S.avisoPessoas, me = P && P.pessoas ? P.pessoas.find(p => p.eu) : null;
    await action('config', { modelo_aviso: turnsOn, ...(turnsOn && !(A.para || []).length && me ? { modelo_para: [me.id] } : {}) }, `Aviso de modelo novo ${turnsOn ? 'ligado' : 'desligado'}`);
  } else if (a === 'modelo-pessoa') {
    await putStrip(el.dataset.v, () => (S.e.avisos || {}).para || [], modelFor => action('config', { modelo_para: modelFor }));
  } else if (a === 'ronda-pessoa') {  // Quem recebe o aviso no celular
    await putStrip(el.dataset.v, () => S.e.rondas.para || [], roundFor => action('config', { ronda_para: roundFor }));
  } else if (a === 'resumo-dia' || a === 'resumo-semana') {
    const k = a === 'resumo-dia' ? 'dia' : 'semana', on = !!(S.e.resumo || {})[k];
    await action('config', { [k === 'dia' ? 'resumo' : 'resumo_semana']: !on }, (k === 'dia' ? 'Resumo do dia ' : 'Resumo da semana ') + (on ? 'desligado' : 'ligado'));
  } else if (a === 'resumo-pessoa') {
    await putStrip(el.dataset.v, () => (S.e.resumo || {}).para || [], summaryFor => action('config', { resumo_para: summaryFor }));
  } else if (a === 'resumo-testar') {
    travar(el);
    toast('Montando o resumo…');
    try { await api.post('resumo/testar', {}); toast('Resumo enviado para o seu celular'); loadConversation(); } catch (err) { toast(err.message); }
    el.disabled = false;
  } else if (a === 'ronda-testar' || a === 'modelo-testar' || a === 'saiu-testar' || a === 'emails-testar' || a === 'desp-testar') {
    try { await api.post(a === 'desp-testar' ? 'despertador/testar' : a.replace('-', '/'), {}); toast('Aviso enviado para o seu celular.'); } catch (err) { toast(err.message); }
  } else if (a === 'aprovar-ligar') {  // O Aprovar no celular
    const on = !!(S.e.aprovar || {}).ligado;
    await action('config', { aprovar: !on }, 'Aprovar no celular ' + (on ? 'desligado' : 'ligado'));
  } else if (a === 'aprovar-pessoa') {  // o primeiro botão, Quem conectou a IA, é a lista vazia
    const G = (S.avisoPessoas || {}).pessoas || [];  // quem saiu do Home Assistant sai também da lista
    if (!el.dataset.v) await action('config', { aprovar_para: [] });
    else await putStrip(el.dataset.v, () => ((S.e.aprovar || {}).para || []).filter(id => G.some(p => p.id === id)), approveFor => action('config', { aprovar_para: approveFor }));
  } else if (a === 'aprovar-testar') {
    travar(el);
    try { await api.post('aprovar/testar', {}); toast('Aviso enviado para o seu celular.'); } catch (err) { toast(err.message); }
    el.disabled = false;
  } else if (a === 'ronda-dias') {
    const rid = el.dataset.r || 'casa';
    if (el.dataset.v === 'outro') { S.rondaOutro = rid; render(); const i = $('#round-other-' + rid); if (i) i.focus({ preventScroll: true }); return; }
    S.rondaOutro = false; delete S.num['round-other-' + rid];
    const n = Number(el.dataset.v);
    await action('config', { ronda_prazo: { ronda: rid, dias: n } }, `Aviso depois de ${n} ${n === 1 ? 'dia' : 'dias'} sem ronda`);
  } else if (a === 'ronda-outro') {
    const rid = el.dataset.r || 'casa', n = Math.round(Number(($('#round-other-' + rid) || {}).value));
    if (!(n >= 1 && n <= 365)) { toast('Escreva de 1 a 365 dias.'); return; }
    S.rondaOutro = false;
    if (await action('config', { ronda_prazo: { ronda: rid, dias: n } }, `Aviso depois de ${n} ${n === 1 ? 'dia' : 'dias'} sem ronda`)) delete S.num['round-other-' + rid];
  } else if (a === 'abre-caminho') {
    window.abreCaminho.ir(pathOf(el.dataset.v), screenMap());
  } else if (a === 'abrir-app') {  // Outro app, dentro do Home Assistant, sem recarregar (o Voltar volta para cá)
    if (goInHA(el.getAttribute('href'))) ev.preventDefault();  // fora dele (outra origem em volta), o link abre sozinho
  } else if (a === 'adicionar') {  // O menu dos apps; com o teclado, já no primeiro que pode criar
    if (S.add) closeMenu();
    else {
      S.add = { app: null };
      menuChanged();
      const p = !ev.detail && $('#add-menu-list .add-menu-app:not([disabled])');
      if (p) p.focus();
    }
  } else if (a === 'nv-app') {  // o toque (no celular) num app mostra o que criar nele; com o teclado, entra nele
    // No celular (o que criar embaixo do app), o toque no app que já estava aberto antes do toque fecha; o foco do toque abre antes do clique, por
    // isso o «antes»
    const sub = document.getElementById(`add-menu-sub-${el.dataset.v}`);
    if (ev.detail && S.add && S.add.antes === el.dataset.v && sub && getComputedStyle(sub).position === 'static') {
      S.add.app = null; S.add.antes = null; showSub(); return;
    }
    chooseApp(el.dataset.v);
    const p = !ev.detail && document.querySelector(`#add-menu-sub-${CSS.escape(el.dataset.v)} .add-menu-op`);
    if (p) p.focus();
  } else if (a === 'nv-correria') {  // O Novo quadro e a Nova ronda, como o Adicionar dos Quadros e das Rondas
    // o menu fecha sem o Voltar dele: a tela que abre (Quadros, ou a Nova ronda) fica no lugar da entrada do menu
    S.add = null;
    const bt = $('#app [data-a="adicionar"]');
    if (bt) bt.setAttribute('aria-expanded', 'false');
    renderAdd();
    if (el.dataset.v === 'qd-nova') openScreen('quadros');
    const target = document.createElement('button');
    target.hidden = true; target.dataset.a = el.dataset.v; target.dataset.v = '';
    document.body.appendChild(target); target.click(); target.remove();
  } else if (a === 'ad-novo') {
    adNew(el.dataset.v, !!el.dataset.solo);
  } else if (a === 'sensores') {
    const on = !!(S.e.sensores && S.e.sensores.ligado);
    await action('config', { sensores: !on }, on ? 'Sensores desligados' : 'Sensores ligados');
  } else if (a === 'mcp-aprovar' || a === 'mcp-recusar') {
    await action('mcp/decidir', { id: el.dataset.v, aprovar: a === 'mcp-aprovar', so_ver: !!(S.mcpVer || {})[el.dataset.v] }, a === 'mcp-aprovar' ? 'Aprovado: volte para a IA' : 'Recusado');
  } else if (a === 'mcp-pode') {  // A escolha do pedido, que vai junto com o Aprovar
    S.mcpVer = { ...S.mcpVer, [el.dataset.v]: el.dataset.pode === 'ver' };
    render();
  } else if (a === 'mcp-escolher') {
    const c = S.e.mcp.conexoes.find(x => x.id === el.dataset.v), viewOnly = el.dataset.pode === 'ver';
    if (c && !!c.so_ver !== viewOnly) await action('mcp/escolher', { id: c.id, so_ver: viewOnly }, `${c.nome} ${viewOnly ? 'agora só vê os módulos' : 'agora vê e muda os módulos'}`);
  } else if (a === 'mcp-avisar') {
    const turnsOn = !S.e.mcp.avisa;
    await action('mcp/avisar', { on: turnsOn }, `Aviso de acesso estranho ${turnsOn ? 'ligado' : 'desligado'}`);
    if (turnsOn) loadRounds();  // e diz para quem ele chega
  } else if (a === 'mcp-telas') {
    await action('mcp/telas', { on: !S.e.mcp.telas }, `Telas dentro do Claude ${S.e.mcp.telas ? 'desligadas' : 'ligadas'}`);
  } else if (a === 'mcp-desconectar-todas') {
    if (await action('mcp/desconectar-todas', {}, 'IAs desconectadas')) { S.confirma = ''; render(); }
  } else if (a === 'mcp-desconectar') {
    await action('mcp/desconectar', { id: el.dataset.v }, 'Desconectado');
  } else if (a === 'ir-quadro') {  // Do Agora vazio para o Quadro (ou para os apps, sem nenhum)
    if (S.e.apps.length && boardsOn(S.e)) { openScreen('quadros'); return; }  // Os quadros têm a tela deles
    const tab = S.e.apps.length && S.e.quadro && S.e.quadro.disponivel ? 'opcoes' : 'apps';
    S.aba = tab; stash('correria-aba', tab);
    openScreen('opcoes');
    const c = $(tab === 'opcoes' ? '#quadro' : '#apps'); if (c) c.scrollIntoView({ block: 'start' });
  } else if (a === 'ir-ia') {  // Da Conversa sem IA para a chave dela
    S.aba = 'apps'; stash('correria-aba', 'apps');
    if (S.tela !== 'opcoes') openScreen('opcoes'); else render();
    const c = $('#ia'); if (c) c.scrollIntoView({ block: 'start' });
  } else if (a === 'ir-modelos') {  // Da linha (ou do aviso no celular) para a lista de modelos, já aberta
    const C = S.e.central || {}, prov = el.dataset.v || Object.keys(CH).find(p => (C[p] || {}).linhas) || Object.keys(CH).find(p => (C[p] || {}).chave);
    S.aba = 'apps'; stash('correria-aba', 'apps');
    if (S.tela !== 'opcoes') openScreen('opcoes'); else render();
    const closed = $(`#ch-${prov} > .rot[aria-expanded="false"]`);
    if (closed) closed.click();
    const field = $(`#f-ch-${prov}-model`);
    if (!field) return;
    $('#ch-' + prov).scrollIntoView({ block: 'start' });
    window.__selectSheet.open(field);
  } else if (a === 'ir-google') {  // Da linha do login que venceu
    S.aba = 'apps'; stash('correria-aba', 'apps');
    if (S.tela !== 'opcoes') openScreen('opcoes'); else render();
    const where = `#${el.dataset.v}`, closed = $(`${where} > .rot[aria-expanded="false"]`);
    if (closed) closed.click();
    const c = $(where); if (c) c.scrollIntoView({ block: 'start' });
  } else if (a === 'ir-mcp') {
    S.aba = 'mcp'; stash('correria-aba', 'mcp');
    if (S.tela !== 'opcoes') openScreen('opcoes'); else render();
    const c = $('#mcp'); if (c) c.scrollIntoView({ block: 'start' });
  } else if (a === 'copiar') {
    const inp = document.getElementById(el.dataset.v);
    inp.select();
    try {
      if (!navigator.clipboard) throw new Error('sem área de transferência');
      await navigator.clipboard.writeText(inp.value);
      toast('Copiado');
    } catch {
      toast('Toque e segure no texto para copiar');  // em http, o navegador não deixa copiar sozinho
    }
  } else return accountsClick(a, el, ev);
});
