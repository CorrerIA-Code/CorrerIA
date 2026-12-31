/* Os toques das rondas, das janelas, dos dados, do celular, do Programar, da Alexa e das encomendas. */
import { sendConversation } from "../api/chat.js";
import { action, api, load, putStrip } from "../api/server.js";
import { APP_NAME } from "../components/ai-usage.js";
import { rdClosedApps } from "../components/fields.js";
import { $, stash } from "../components/icons.js";
import { came } from "../components/news-badge.js";
import { externalBackup } from "../components/quota.js";
import { applySearches, searchTxt } from "../components/search.js";
import { VOICE_PT, ALOUD, voiceKey, aloud } from "../components/voice.js";
import { discardEditor, closeWindow, sigEd } from "../components/window.js";
import { adNew } from "../screens/add-menu.js";
import { alexaWhere, alexaPost, createAlarm, writeAlexa, stopAlexa, sigAl } from "../screens/alexa.js";
import { fetchSensors } from "../screens/board-editor.js";
import { renderConversations } from "../screens/conversations.js";
import { loadAlexa, withAlexa } from "../screens/external-mcps.js";
import { openKeep, openSearch, encChange, searchHome } from "../screens/find-things.js";
import { armCollapse } from "../screens/full-screen.js";
import { loadPackages, withPackages } from "../screens/gov-emails.js";
import { clickTracking } from "../screens/parcel-tracking.js";
import { loadProg, progFind, withProg, progLook, progPost } from "../screens/program.js";
import { openEditor, stepError, noAccent } from "../screens/rounds.js";
import { loadData, refreshTables } from "../screens/settings-data.js";
import { openPhone, loadPhone, celChange, withPhone } from "../screens/settings-house.js";
import { loadEditor, loadRounds } from "../screens/settings-messages.js";
import { clickTopics } from "../screens/followed-topics.js";
import { clickWatchedPages } from "../screens/watched-pages.js";
import { travar } from "../shared/lit.js";
import { refuse } from "../shared/refuse-field.js";
import { toast } from "../shared/toast.js";
import { screensClick } from "./events-click-screens.js";
import { chooseFile } from "./events.js";
import { openScreen, loadConversation, goBack } from "./navigation.js";
import { pinned } from "./panel-messages.js";
import { render } from "./render.js";
import { S } from "./state.js";

// a continuação do toque num botão com data-a (events-click.js): a, a ação; el, o que se tocou
export async function dialogsClick(a, el, ev) {
  if (a === 'conversa-fixar') {
    stash('correria-conversa-fixa', pinned() ? '' : '1');
    armCollapse();
    render();
  } else if (a === 'ronda-pular') {
    try {
      const r = await api.post('rondas/pular', { ronda: el.dataset.v, onde: JSON.parse(el.dataset.onde || '[""]') });
      S.ch.rondaPulos = r.pulos || {};
      toast(`Pulada: vence de novo em ${r.volta} ${r.volta === 1 ? 'dia' : 'dias'}`);
    } catch (err) { toast(err.message); }
    render();
  } else if (a === 'rd-editar') {  // Criar e mudar rondas
    if (!S.editor) await loadEditor();
    if (S.editor) openEditor(el.dataset.v);
  } else if (a === 'rd-avancado') {
    try { S.editor = await api.post('rondas/editor', { acao: 'avancado', liga: !(S.editor && S.editor.avancado) }); toast(S.editor.avancado ? 'Modo avançado ligado' : 'Modo avançado desligado'); }
    catch (err) { toast(err.message); }
    render();
  } else if (a === 'rd-onde') {
    S.ed.onde = !S.ed.onde; render();
  } else if (a === 'rd-etapa') {  // Os campos de uma etapa
    const et = S.ed.etapas[Number(el.dataset.i)];
    if (et) { et.aberta = !et.aberta; render(); }
  } else if (a === 'rd-tira') {
    S.ed.etapas.splice(Number(el.dataset.i), 1); render();
  } else if (a === 'rd-abrir-add') {
    S.ed.add = true; render();
  } else if (a === 'rd-add' || a === 'rd-add-livre') {
    // O Adicionar etapa fica aberto; um toque põe a etapa pronta (com o ✓) e outro tira. O catálogo fica no mesmo lugar da tela, embora a lista das
    // etapas, em cima, cresça
    const already = a === 'rd-add' ? S.ed.etapas.findIndex(x => x.de === el.dataset.v) : -1;
    if (already < 0 && S.ed.etapas.length >= S.editor.max.etapas) return toast(`Uma ronda tem até ${S.editor.max.etapas} etapas.`);
    if (already >= 0) S.ed.etapas.splice(already, 1);
    else if (a === 'rd-add') {
      const c = S.editor.catalogo.find(x => x.de === el.dataset.v);
      if (c) S.ed.etapas.push({ de: c.de, app: c.nome_app, grupo: c.grupo, titulo: c.titulo, pergunta: c.pergunta, pedido: '', le: c.le, ligada: c.ligada });
    } else {
      const f = S.editor.leituras.find(x => x.id === ($('#rounds-free') || {}).value);
      if (f) S.ed.etapas.push({ ferramenta: f.id, app: f.nome_app, grupo: '', titulo: f.titulo, pergunta: '', pedido: '', le: true, ligada: true, aberta: true });
    }
    const cat = $('#rd-catalogo'), before = cat ? cat.getBoundingClientRect().top : null;
    render();
    const after = $('#rd-catalogo');
    if (before != null && after) {
      const d = after.getBoundingClientRect().top - before, dlg = document.querySelector('#window .window');
      if (dlg && dlg.contains(after)) dlg.scrollTop += d; else window.scrollBy(0, d);
    }
    toast(already >= 0 ? 'Etapa tirada' : 'Etapa adicionada');
  } else if (a === 'rd-salvar' || a === 'rd-outro' || a === 'rd-apagar') {
    const ed = S.ed, save = a !== 'rd-apagar';
    if (save && ed && !String(ed.nome || '').trim()) { ed.falta = true; toast('Dê um nome à ronda.'); render(); refuse($('#rd-nome')); return; }
    travar(el);
    try {
      S.editor = await api.post('rondas/editor', save
        ? { acao: 'salvar', ronda: { id: ed.id, nome: ed.nome, resumo: ed.resumo || '', onde: ed.onde, etapas: ed.etapas.map(e => ({ id: e.id, de: e.de, ferramenta: e.ferramenta, titulo: e.titulo, pergunta: e.pergunta, pedido: e.pedido, quando: ed.onde ? e.quando : '' })) } }
        : { acao: ed.mudada ? 'restaurar' : 'apagar', id: ed.id });
      S.confirma = ''; S.rondas = null; S.ch.rondas = null; S.ch.ronda = null;
      // O Adicionar e abrir outro: a janela fica, com uma ronda nova, limpa (com ou sem cômodo, como esta)
      if (a === 'rd-outro' && !ed.id) {
        S.ed = { id: '', nome: '', resumo: '', onde: ed.onde, minha: true, mudada: false, etapas: [], add: true };
        S.ed.orig = sigEd(S.ed);
        toast('Adicionado. Pode adicionar o próximo.');
        render();
        const dlg = document.querySelector('#window .window'); if (dlg) dlg.scrollTop = 0;
        loadRounds();
        return;
      }
      S.ed = null;
      toast(a === 'rd-salvar' ? 'Ronda salva' : ed.mudada ? 'Ronda como era' : 'Ronda apagada');
      goBack();
      loadRounds();
    } catch (err) {  // O porquê também em cima do Salvar, na janela
      el.disabled = false; toast(err.message);
      if (S.ed === ed) {
        ed.erro = err.message;
        const bad = save ? ed.etapas.filter(x => x.ligada !== false && stepError(x, ed)) : [];
        bad.forEach(x => { x.aberta = true; });
        render();
        if (bad.length) refuse($(`#rd-${stepError(bad[0], ed)}-${ed.etapas.indexOf(bad[0])}`));
      }
    }
  } else if (a === 'janela') {  // Ver backups, Ver versões
    S.janela = el.dataset.v; S.confirma = '';
    if (S.dados) loadData(); else await loadData();  // A lista de antes já aparece, e a de agora entra em seguida
    render();
  } else if (a === 'backup-fora') {
    S.bkFora = externalBackup();  // o de agora: a leitura seguinte não troca os passos no meio
    if (S.bkFora) S.janela = a;
    render();
  } else if (a === 'janela-fechar') {
    closeWindow();
  } else if (a === 'sair-ficar') {  // O toque fora da pergunta continua editando
    if (ev.target === el) { S.sair = false; render(); }
  } else if (a === 'sair-descartar') {
    discardEditor();
  } else if (a === 'sair-salvar') {
    S.sair = false; render();
    const b = document.querySelector('#window [data-a="rd-salvar"], #window [data-a="qd-salvar"], #window [data-a="chegada-salvar"], #window [data-a="mc-salvar"], #window [data-a="alexa-criar"], #window [data-a="prog-mais-enviar"], #window [data-a="trk-add"], #window [data-a="pw-add"], #window [data-a="tp-save"]');
    if (b) b.click();
  } else if (a === 'busca-limpar') {  // O X limpa o campo e a lista volta inteira
    const k = el.dataset.v, everything = k === 'config' && !!noAccent(searchTxt(k));
    if (k === 'sensores') { S.qdBusca = ''; S.qdAchados = null; render(); fetchSensors(''); return; }  // o Adicionar sensor do quadro
    delete S.busca[k];
    if (k === 'conv') { S.convAchadas = null; renderConversations(); }
    if (k === 'casa') searchHome();
    if (everything) render(); else { const i = document.getElementById('search-' + k); if (i) i.value = ''; applySearches(); }
  } else if (a === 'rd-app-dobra') {  // Cada app do Adicionar etapa fecha pelo nome
    const F = rdClosedApps(), k = el.dataset.v;
    if (F.has(k)) F.delete(k); else F.add(k);
    stash('correria-rd-apps', JSON.stringify([...F]));
    render();
  } else if (a === 'dados-entendi') {  // O aviso sai, para a casa toda
    await action('dados/entendi', {});
  } else if (a === 'dados-pedir') {  // Configurações › Dados
    S.confirma = el.dataset.v; render();
  } else if (a === 'dados-cancelar') {
    S.confirma = ''; S.importar = null; render();
  } else if (a === 'backup-auto') {
    await action('config', { backup_auto: !S.e.backup_auto }, S.e.backup_auto ? 'Criar backup sozinho desligado' : 'Criar backup sozinho ligado');
  } else if (a === 'tables-refresh') {
    refreshTables();
  } else if (a === 'dados-escolher') {
    chooseFile($('#data-file'));
  } else if (a === 'dados-backup' || a === 'dados-restaurar' || a === 'dados-importar' || a === 'dados-zerar') {
    const request = { 'dados-backup': ['dados/backup', {}, 'Backup criado'],
      'dados-restaurar': ['dados/restaurar', { origem: el.dataset.origem, nome: el.dataset.nome }, 'Restaurado'],
      'dados-importar': ['dados/importar', { zip: (S.importar || {}).b64 }, 'Importado'],
      'dados-zerar': ['dados/zerar', { confirmar: true }, 'Começou do zero'] }[a];
    travar(el);
    try {
      S.dados = await api.post(request[0], request[1]); came('dados');
      S.confirma = ''; S.importar = null;
      if (a === 'dados-restaurar') S.janela = null;
      if (a !== 'dados-backup') {  // os dados são outros: a tela busca tudo de novo
        Object.assign(S.ch, { lista: undefined, ronda: null, rondas: null });
        loadConversation();
        S.lembrancas = null; S.lembPedidas = false; S.rondas = null; S.editor = null; S.ed = null; S.rondasPedidas = false; S.editorPedido = false;
        await load();
      }
      toast(request[2]);
    } catch (err) { toast(err.message); }
    render();
  } else if (a === 'lembrar-nova' || a === 'lembrar-apagar') {
    const field = $('#lembrar-texto');
    try {
      const r = await api.post('lembrancas', a === 'lembrar-nova' ? { acao: 'nova', texto: field ? field.value : '' } : { acao: 'apagar', id: el.dataset.v });
      S.lembrancas = r.lembrancas || []; came('memoria');
      if (a === 'lembrar-nova') delete S.num['lembrar-texto'];
      toast(a === 'lembrar-nova' ? 'A IA vai lembrar' : 'Apagado da memória');
      render();
    } catch (err) { toast(err.message); }
  } else if (a === 'ch-ouvir') {  // Ouvir a última resposta, ou parar
    const m = (S.ch.msgs || []).filter(x => !x.gov).pop();
    if (VOICE_PT.qual()) { VOICE_PT.calar(); render(); } else if (m) VOICE_PT.falar(voiceKey(m), m.texto);
  } else if (a === 'voz-alta') {
    stash(ALOUD, aloud() ? '0' : '1');
    if (!aloud()) VOICE_PT.calar();
    render();
  } else if (a === 'ch-desfazer') {  // Desfazer o que o último sim fez
    sendConversation('Desfazer', { undo: true, answer: true });
  } else if (a === 'tela-rondas') {
    openScreen('rondas'); loadRounds(); loadEditor();
  } else if (a === 'tela-procurar') {
    openSearch();
  } else if (a === 'proc-de-novo') {
    searchHome(true);
  } else if (a === 'procurar-ligar') {
    const on = !!(S.e.procurar || {}).on;
    await action('config', { procurar_on: !on }, `Procurar na casa toda ${on ? 'desligado' : 'ligado'}`);
  } else if (a === 'celular-ligar') {
    const on = withPhone(S.e);
    await action('config', { mandar_on: !on }, `Mandar do celular ${on ? 'desligado' : 'ligado'}`);
  } else if (a === 'celular-bloco') {
    const b = (S.celBlocos || []).find(x => x.id === el.dataset.v);
    await action('config', { mandar_bloco: el.dataset.v }, `As folhas vão para ${b ? b.nome : 'Do celular'}`);
  } else if (a === 'tela-celular') {
    if (withPhone(S.e)) { openScreen('celular'); loadPhone(); }
  } else if (a === 'cel-abrir') {
    openPhone(el.dataset.v);
  } else if (a === 'cel-tirar') {
    await celChange('tirar', { id: el.dataset.v }, 'Tirado da lista', true);
  } else if (a === 'cel-guardar' || a === 'cel-janela') {
    const v = el.dataset.v, G = S.celG, name = (S.form['cel-nome'] || '').trim();
    if (!name) { refuse($('#f-phone-name')); toast('Escreva o nome.'); return; }
    if (a === 'cel-janela') {  // a janela do próprio app, com o nome escrito; salvou lá, sai daqui
      closeWindow();
      adNew(v, true, { nome: name, salvou: () => celChange('tirar', { id: G.id }, `Salvo no ${APP_NAME[v.split(':')[0]]}`) });
      return;
    }
    G.indo = v; render();
    const wasDone = await celChange('guardar', { id: G.id, onde: v, nome: name });
    G.indo = '';
    if (wasDone && S.janela === 'cel-guardar' && S.celG === G) closeWindow(); else render();
  } else if (a === 'tela-encomendas') {
    if (withPackages(S.e)) { openScreen('encomendas'); loadPackages(); }
  } else if (a === 'tela-programar') {
    if (withProg(S.e)) { openScreen('programar'); loadProg(); }
  } else if (a === 'prog-projeto' || a === 'prog-programa') {
    S.pgNovo[a.slice(5)] = el.dataset.v; render();
  } else if (a === 'prog-enviar') {
    const text = String(S.num['prog-texto'] || '').trim();
    if (!S.pgNovo.projeto) { toast('Escolha um projeto.'); return; }
    if (!text) { toast('Escreva o que fazer.'); refuse($('#prog-texto')); return; }
    if (await progPost('pedir', { ...S.pgNovo, texto: text }, 'Pedido enviado', 'novo')) { delete S.num['prog-texto']; render(); }
  } else if (a === 'prog-sim' || a === 'prog-nao') {
    const p = progFind(el.dataset.v);
    await progPost('responder', { id: p.id, sim: a === 'prog-sim', k: (p.pede || {}).k || '' });
  } else if (a === 'prog-parar') {
    await progPost('parar', { id: el.dataset.v });
  } else if (a === 'prog-apagar') {
    if (await progPost('apagar', { id: el.dataset.v }, 'Pedido apagado') && S.pgAntigos) { S.pgAntigos.pedidos = S.pgAntigos.pedidos.filter(p => p.id !== el.dataset.v); render(); }
  } else if (a === 'prog-mais') {
    S.pgV = progFind(el.dataset.v); S.janela = 'prog-mais'; render();
  } else if (a === 'prog-mais-enviar') {
    const text = String(S.num['prog-mais'] || '').trim();
    if (!text) { toast('Escreva o que fazer.'); refuse($('#prog-mais')); return; }
    if (await progPost('continuar', { id: S.pgV.id, texto: text }, 'Pedido enviado')) { delete S.num['prog-mais']; S.pgV = S.janela = null; render(); }
  } else if (a === 'prog-dif') {
    const v = S.pgV = { ...progFind(el.dataset.v), dif: null }; S.janela = 'prog-dif'; render();
    try { v.dif = (await api.post('programar/diferenca', { id: v.id })).texto; } catch (err) { v.dif = ''; toast(err.message); }
    render();
  } else if (a === 'prog-dif-mais') {
    S.pgV.linhas = (S.pgV.linhas || 4000) + 4000; render();
  } else if (a === 'prog-passos') {
    const v = S.pgV = { ...progFind(el.dataset.v), passos: null }; S.janela = 'prog-passos'; render();
    try { v.passos = (await api.post('programar/passos', { id: v.id })).passos; } catch (err) { v.passos = progFind(v.id).passos; toast(err.message); }
    render();
  } else if (a === 'prog-antigos') {
    const A = S.pgAntigos || { pedidos: [] }, last = A.pedidos[A.pedidos.length - 1];
    try { const r = await api.post('programar/antigos', { id: last ? last.id : '' }); S.pgAntigos = { pedidos: A.pedidos.concat(r.pedidos), mais: r.mais }; } catch (err) { toast(err.message); }
    render();
  } else if (a === 'prog-baixar') {
    const c = $('#program-end'), address = c.value.trim().replace(/\/+$/, '');
    if (!address) { toast('Escreva o endereço do CorrerIA.'); refuse(c); return; }
    const r = await progPost('baixar', { endereco: address });
    if (r) {
      const l = document.createElement('a');
      l.href = URL.createObjectURL(new Blob([r.arquivo], { type: 'text/x-python' })); l.download = 'correria-ajudante.py'; l.click();
      setTimeout(() => URL.revokeObjectURL(l.href), 10000);
      S.pgBaixou = true; toast('Baixado. Dê dois cliques no arquivo.'); progLook();
    }
  } else if (a === 'prog-outro') {
    S.pgOutro = true; render();
  } else if (a === 'prog-tirar') {
    if (await progPost('tirar', { id: el.dataset.v }, 'Computador tirado')) { S.pgOutro = false; render(); }
  } else if (a === 'prog-ia') {
    await progPost('opcoes', { ia: el.dataset.v });
  } else if (a === 'prog-fora') {
    await putStrip(el.dataset.v, () => S.prog.fora, outside => progPost('opcoes', { fora: outside }));
  } else if (a === 'tela-alexa') {
    if (withAlexa(S.e)) { openScreen('alexa'); loadAlexa(); }
  } else if (a === 'alexa-comecar') {
    const r = await alexaPost('comecar', {});
    if (r) { S.alexaUrl = r.url; render(); }
  } else if (a === 'alexa-entrar') {
    const v = String(S.num['alexa-end'] || '').trim();
    if (!v) { toast('Cole o endereço da página final.'); refuse($('#alexa-end')); return; }
    S.alexaIndo = true; render();
    const r = await alexaPost('entrar', { endereco: v }, 'Alexa ligada');
    S.alexaIndo = false;
    if (r) { delete S.num['alexa-end']; S.alexaUrl = ''; S.alexaListasPedidas = false; }
    render();
  } else if (a === 'alexa-sair') {
    const r = await alexaPost('sair', {}, '');
    if (r) { S.alexa = null; S.e.alexa = { ...S.e.alexa, compras: false, tarefas: '' }; toast(r.na_amazon ? 'Alexa desligada' : 'Alexa desligada. Tire o CorrerIA dos aparelhos da sua conta, no site da Amazon.'); render(); }
  } else if (a === 'alexa-compras') {
    const turnsOn = !S.e.alexa.compras;
    await action('config', { alexa_compras: turnsOn }, `Lista de compras da Alexa ${turnsOn ? 'ligada' : 'desligada'}`);
  } else if (a === 'alexa-tarefas') {
    if (el.dataset.v !== S.e.alexa.tarefas) await action('config', { alexa_tarefas: el.dataset.v }, `Lista de tarefas da Alexa ${el.dataset.v ? 'ligada' : 'desligada'}`);
  } else if (a === 'alexa-onde') {
    const l = alexaWhere(), v = el.dataset.v;
    S.alOnde = l.includes(v) ? l.filter(x => x !== v) : [...l, v];
    stash('correria-alexa', JSON.stringify(S.alOnde)); render();
  } else if (a === 'alexa-sino') {
    S.alSino = !S.alSino; render();
  } else if (a === 'alexa-mandar') {
    const text = String(S.num['alexa-texto'] || '').trim();
    if (!alexaWhere().length) { toast('Escolha uma Alexa.'); return; }
    if (!text) { toast('Escreva o que a Alexa vai falar.'); refuse($('#alexa-texto')); return; }
    S.alFala = 'mandando'; render();
    if (await alexaPost('mandar', { texto: text, onde: alexaWhere(), sino: !!S.alSino })) delete S.num['alexa-texto'];
    S.alFala = ''; render();
  } else if (a === 'alexa-gravar') {
    await writeAlexa();
  } else if (a === 'alexa-parar') {
    stopAlexa(); render();
  } else if (a === 'alexa-novo') {
    delete S.num['alexa-time'];
    const speakers = S.alexa.aparelhos.filter(x => x.tipo !== 'grupo');
    S.al = { onde: speakers.length === 1 ? speakers[0].id : '', hora: '', dias: [] };
    S.al.orig = sigAl(S.al); S.janela = 'alexa-alarme'; render();
  } else if (a === 'alexa-qual') {
    S.al.onde = el.dataset.v; render();
  } else if (a === 'alexa-dia') {
    const v = Number(el.dataset.v);
    S.al.dias = S.al.dias.includes(v) ? S.al.dias.filter(x => x !== v) : [...S.al.dias, v]; render();
  } else if (a === 'alexa-criar') {
    await createAlarm();
  } else if (a === 'alexa-apagar') {
    const x = S.alexa.avisos.find(y => y.id === el.dataset.v);
    if (await alexaPost('apagar-alarme', { id: x.id })) {
      render();
      toast('Alarme apagado', x.hora && x.repete ? { rotulo: 'Desfazer', fazer: async () => { if (await alexaPost('alarme', { onde: [x.aparelho], hora: x.hora, dias: x.repete }, 'De volta')) render(); } } : undefined);
    }
  } else if (a.startsWith('trk-')) {
    await clickTracking(a, el);
  } else if (a.startsWith('pw-')) {
    await clickWatchedPages(a, el);
  } else if (a.startsWith('tp-')) {
    await clickTopics(a, el);
  } else if (a === 'enc-chegou') {
    const v = el.dataset.v;
    if (await encChange({ id: v, acao: 'chegou' }, 'Chegou', 'nao_chegou') && S.enc.inventario && S.tela === 'encomendas') openKeep(v);
  } else if (a === 'enc-tirar') {
    await encChange({ id: el.dataset.v, acao: 'tirar' }, 'Fora da lista', 'trazer_de_volta');
  } else if (a === 'enc-voltar') {
    await encChange({ id: el.dataset.v, acao: 'nao_chegou' }, 'De volta às encomendas a caminho', 'chegou');
  } else if (a === 'enc-guardar') {
    openKeep(el.dataset.v);
  } else if (a === 'enc-comodo') {
    S.encG.comodo = el.dataset.v; render();
  } else if (a === 'enc-guardar-ok') {
    const G = S.encG, name = (S.form['enc-nome'] || '').trim();
    if (!name) { refuse($('#f-parcel-name')); toast('Escreva o nome do item.'); return; }
    if (!G.comodo) { toast('Escolha o cômodo.'); return; }
    G.indo = true; render();
    const wasDone = await encChange({ id: G.id, acao: 'guardar', nome: name, comodo: G.comodo }, 'Guardado no InventarIA', 'nao_guardar');
    G.indo = false;
    if (wasDone && S.janela === 'enc-guardar' && S.encG === G) closeWindow(); else render();
  } else return screensClick(a, el, ev);
}
