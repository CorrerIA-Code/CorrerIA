/* Os toques das rondas, das janelas, dos dados, do celular, do Programar, da Alexa e das encomendas. */
import { enviarConversa } from "../api/chat.js";
import { acao, api, carregar } from "../api/server.js";
import { APP_NOME } from "../components/ai-usage.js";
import { rdAppsFechados } from "../components/fields.js";
import { $, guardar } from "../components/icons.js";
import { veio } from "../components/news-badge.js";
import { backupFora } from "../components/quota.js";
import { aplicarBuscas, buscaTxt } from "../components/search.js";
import { VOZ, VOZ_ALTA, chaveDaVoz, vozAlta } from "../components/voice.js";
import { descartarEditor, fecharJanela, sigEd } from "../components/window.js";
import { adNovo } from "../screens/add-menu.js";
import { alexaOnde, alexaPost, criarAlarme, gravarAlexa, pararAlexa, sigAl } from "../screens/alexa.js";
import { buscarSensores } from "../screens/board-editor.js";
import { pintarConversas } from "../screens/conversations.js";
import { carregarAlexa, comAlexa } from "../screens/external-mcps.js";
import { abrirGuardar, abrirProcurar, encMudar, procurarNaCasa } from "../screens/find-things.js";
import { armarRecolher } from "../screens/full-screen.js";
import { carregarEncomendas, comEncomendas } from "../screens/gov-emails.js";
import { clickTracking } from "../screens/parcel-tracking.js";
import { carregarProg, comProg, progOlhar, progPost } from "../screens/program.js";
import { abrirEditor, erroEtapa, semAcento } from "../screens/rounds.js";
import { carregarDados, refreshTables } from "../screens/settings-data.js";
import { abrirCelular, carregarCelular, celMudar, comCelular } from "../screens/settings-house.js";
import { carregarEditor, carregarRondas } from "../screens/settings-messages.js";
import { clickTopics } from "../screens/followed-topics.js";
import { clickWatchedPages } from "../screens/watched-pages.js";
import { travar } from "../shared/lit.js";
import { recusar } from "../shared/refuse-field.js";
import { toast } from "../shared/toast.js";
import { cliqueTelas } from "./events-click-screens.js";
import { escolherArquivo } from "./events.js";
import { abrirTela, carregarConversa, voltar } from "./navigation.js";
import { fixa } from "./panel-messages.js";
import { render } from "./render.js";
import { S } from "./state.js";

// a continuação do toque num botão com data-a (events-click.js): a, a ação; el, o que se tocou
export async function cliqueJanelas(a, el, ev) {
  if (a === 'conversa-fixar') {
    guardar('correria-conversa-fixa', fixa() ? '' : '1');
    armarRecolher();
    render();
  } else if (a === 'ronda-pular') {
    try {
      const r = await api.post('rondas/pular', { ronda: el.dataset.v, onde: JSON.parse(el.dataset.onde || '[""]') });
      S.ch.rondaPulos = r.pulos || {};
      toast(`Pulada: vence de novo em ${r.volta} ${r.volta === 1 ? 'dia' : 'dias'}`);
    } catch (err) { toast(err.message); }
    render();
  } else if (a === 'rd-editar') {  // Criar e mudar rondas
    if (!S.editor) await carregarEditor();
    if (S.editor) abrirEditor(el.dataset.v);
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
    const ja = a === 'rd-add' ? S.ed.etapas.findIndex(x => x.de === el.dataset.v) : -1;
    if (ja < 0 && S.ed.etapas.length >= S.editor.max.etapas) return toast(`Uma ronda tem até ${S.editor.max.etapas} etapas.`);
    if (ja >= 0) S.ed.etapas.splice(ja, 1);
    else if (a === 'rd-add') {
      const c = S.editor.catalogo.find(x => x.de === el.dataset.v);
      if (c) S.ed.etapas.push({ de: c.de, app: c.nome_app, grupo: c.grupo, titulo: c.titulo, pergunta: c.pergunta, pedido: '', le: c.le, ligada: c.ligada });
    } else {
      const f = S.editor.leituras.find(x => x.id === ($('#rd-livre') || {}).value);
      if (f) S.ed.etapas.push({ ferramenta: f.id, app: f.nome_app, grupo: '', titulo: f.titulo, pergunta: '', pedido: '', le: true, ligada: true, aberta: true });
    }
    const cat = $('#rd-catalogo'), antes = cat ? cat.getBoundingClientRect().top : null;
    render();
    const depois = $('#rd-catalogo');
    if (antes != null && depois) {
      const d = depois.getBoundingClientRect().top - antes, jn = document.querySelector('#janela .janela');
      if (jn && jn.contains(depois)) jn.scrollTop += d; else window.scrollBy(0, d);
    }
    toast(ja >= 0 ? 'Etapa tirada' : 'Etapa adicionada');
  } else if (a === 'rd-salvar' || a === 'rd-outro' || a === 'rd-apagar') {
    const ed = S.ed, salvar = a !== 'rd-apagar';
    if (salvar && ed && !String(ed.nome || '').trim()) { ed.falta = true; toast('Dê um nome à ronda.'); render(); recusar($('#rd-nome')); return; }
    travar(el);
    try {
      S.editor = await api.post('rondas/editor', salvar
        ? { acao: 'salvar', ronda: { id: ed.id, nome: ed.nome, resumo: ed.resumo || '', onde: ed.onde, etapas: ed.etapas.map(e => ({ id: e.id, de: e.de, ferramenta: e.ferramenta, titulo: e.titulo, pergunta: e.pergunta, pedido: e.pedido, quando: ed.onde ? e.quando : '' })) } }
        : { acao: ed.mudada ? 'restaurar' : 'apagar', id: ed.id });
      S.confirma = ''; S.rondas = null; S.ch.rondas = null; S.ch.ronda = null;
      // O Adicionar e abrir outro: a janela fica, com uma ronda nova, limpa (com ou sem cômodo, como esta)
      if (a === 'rd-outro' && !ed.id) {
        S.ed = { id: '', nome: '', resumo: '', onde: ed.onde, minha: true, mudada: false, etapas: [], add: true };
        S.ed.orig = sigEd(S.ed);
        toast('Adicionado. Pode adicionar o próximo.');
        render();
        const jn = document.querySelector('#janela .janela'); if (jn) jn.scrollTop = 0;
        carregarRondas();
        return;
      }
      S.ed = null;
      toast(a === 'rd-salvar' ? 'Ronda salva' : ed.mudada ? 'Ronda como era' : 'Ronda apagada');
      voltar();
      carregarRondas();
    } catch (err) {  // O porquê também em cima do Salvar, na janela
      el.disabled = false; toast(err.message);
      if (S.ed === ed) {
        ed.erro = err.message;
        const ruins = salvar ? ed.etapas.filter(x => x.ligada !== false && erroEtapa(x, ed)) : [];
        ruins.forEach(x => { x.aberta = true; });
        render();
        if (ruins.length) recusar($(`#rd-${erroEtapa(ruins[0], ed)}-${ed.etapas.indexOf(ruins[0])}`));
      }
    }
  } else if (a === 'janela') {  // Ver backups, Ver versões
    S.janela = el.dataset.v; S.confirma = '';
    if (S.dados) carregarDados(); else await carregarDados();  // A lista de antes já aparece, e a de agora entra em seguida
    render();
  } else if (a === 'backup-fora') {
    S.bkFora = backupFora();  // o de agora: a leitura seguinte não troca os passos no meio
    if (S.bkFora) S.janela = a;
    render();
  } else if (a === 'janela-fechar') {
    fecharJanela();
  } else if (a === 'sair-ficar') {  // O toque fora da pergunta continua editando
    if (ev.target === el) { S.sair = false; render(); }
  } else if (a === 'sair-descartar') {
    descartarEditor();
  } else if (a === 'sair-salvar') {
    S.sair = false; render();
    const b = document.querySelector('#janela [data-a="rd-salvar"], #janela [data-a="qd-salvar"], #janela [data-a="chegada-salvar"], #janela [data-a="mc-salvar"], #janela [data-a="alexa-criar"], #janela [data-a="prog-mais-enviar"], #janela [data-a="trk-add"], #janela [data-a="pw-add"], #janela [data-a="tp-save"]');
    if (b) b.click();
  } else if (a === 'busca-limpar') {  // O X limpa o campo e a lista volta inteira
    const k = el.dataset.v, tudo = k === 'config' && !!semAcento(buscaTxt(k));
    if (k === 'sensores') { S.qdBusca = ''; S.qdAchados = null; render(); buscarSensores(''); return; }  // o Adicionar sensor do quadro
    delete S.busca[k];
    if (k === 'conv') { S.convAchadas = null; pintarConversas(); }
    if (k === 'casa') procurarNaCasa();
    if (tudo) render(); else { const i = document.getElementById('busca-' + k); if (i) i.value = ''; aplicarBuscas(); }
  } else if (a === 'rd-app-dobra') {  // Cada app do Adicionar etapa fecha pelo nome
    const F = rdAppsFechados(), k = el.dataset.v;
    if (F.has(k)) F.delete(k); else F.add(k);
    guardar('correria-rd-apps', JSON.stringify([...F]));
    render();
  } else if (a === 'dados-entendi') {  // O aviso sai, para a casa toda
    await acao('dados/entendi', {});
  } else if (a === 'dados-pedir') {  // Configurações › Dados
    S.confirma = el.dataset.v; render();
  } else if (a === 'dados-cancelar') {
    S.confirma = ''; S.importar = null; render();
  } else if (a === 'backup-auto') {
    await acao('config', { backup_auto: !S.e.backup_auto }, S.e.backup_auto ? 'Criar backup sozinho desligado' : 'Criar backup sozinho ligado');
  } else if (a === 'tables-refresh') {
    refreshTables();
  } else if (a === 'dados-escolher') {
    escolherArquivo($('#dados-arquivo'));
  } else if (a === 'dados-backup' || a === 'dados-restaurar' || a === 'dados-importar' || a === 'dados-zerar') {
    const pedido = { 'dados-backup': ['dados/backup', {}, 'Backup criado'],
      'dados-restaurar': ['dados/restaurar', { origem: el.dataset.origem, nome: el.dataset.nome }, 'Restaurado'],
      'dados-importar': ['dados/importar', { zip: (S.importar || {}).b64 }, 'Importado'],
      'dados-zerar': ['dados/zerar', { confirmar: true }, 'Começou do zero'] }[a];
    travar(el);
    try {
      S.dados = await api.post(pedido[0], pedido[1]); veio('dados');
      S.confirma = ''; S.importar = null;
      if (a === 'dados-restaurar') S.janela = null;
      if (a !== 'dados-backup') {  // os dados são outros: a tela busca tudo de novo
        Object.assign(S.ch, { lista: undefined, ronda: null, rondas: null });
        carregarConversa();
        S.lembrancas = null; S.lembPedidas = false; S.rondas = null; S.editor = null; S.ed = null; S.rondasPedidas = false; S.editorPedido = false;
        await carregar();
      }
      toast(pedido[2]);
    } catch (err) { toast(err.message); }
    render();
  } else if (a === 'lembrar-nova' || a === 'lembrar-apagar') {
    const campo = $('#lembrar-texto');
    try {
      const r = await api.post('lembrancas', a === 'lembrar-nova' ? { acao: 'nova', texto: campo ? campo.value : '' } : { acao: 'apagar', id: el.dataset.v });
      S.lembrancas = r.lembrancas || []; veio('memoria');
      toast(a === 'lembrar-nova' ? 'A IA vai lembrar' : 'Apagado da memória');
      render();
    } catch (err) { toast(err.message); }
  } else if (a === 'ch-ouvir') {  // Ouvir a última resposta, ou parar
    const m = (S.ch.msgs || []).filter(x => !x.gov).pop();
    if (VOZ.qual()) { VOZ.calar(); render(); } else if (m) VOZ.falar(chaveDaVoz(m), m.texto);
  } else if (a === 'voz-alta') {
    guardar(VOZ_ALTA, vozAlta() ? '0' : '1');
    if (!vozAlta()) VOZ.calar();
    render();
  } else if (a === 'ch-desfazer') {  // Desfazer o que o último sim fez
    enviarConversa('Desfazer', null, true);
  } else if (a === 'tela-rondas') {
    abrirTela('rondas'); carregarRondas(); carregarEditor();
  } else if (a === 'tela-procurar') {
    abrirProcurar();
  } else if (a === 'proc-de-novo') {
    procurarNaCasa(true);
  } else if (a === 'procurar-ligar') {
    const on = !!(S.e.procurar || {}).on;
    await acao('config', { procurar_on: !on }, `Procurar na casa toda ${on ? 'desligado' : 'ligado'}`);
  } else if (a === 'celular-ligar') {
    const on = comCelular(S.e);
    await acao('config', { mandar_on: !on }, `Mandar do celular ${on ? 'desligado' : 'ligado'}`);
  } else if (a === 'celular-bloco') {
    const b = (S.celBlocos || []).find(x => x.id === el.dataset.v);
    await acao('config', { mandar_bloco: el.dataset.v }, `As folhas vão para ${b ? b.nome : 'Do celular'}`);
  } else if (a === 'tela-celular') {
    if (comCelular(S.e)) { abrirTela('celular'); carregarCelular(); }
  } else if (a === 'cel-abrir') {
    abrirCelular(el.dataset.v);
  } else if (a === 'cel-tirar') {
    await celMudar('tirar', { id: el.dataset.v }, 'Tirado da lista', true);
  } else if (a === 'cel-guardar' || a === 'cel-janela') {
    const v = el.dataset.v, G = S.celG, nome = (S.form['cel-nome'] || '').trim();
    if (!nome) { recusar($('#f-cel-nome')); toast('Escreva o nome.'); return; }
    if (a === 'cel-janela') {  // a janela do próprio app, com o nome escrito; salvou lá, sai daqui
      fecharJanela();
      adNovo(v, true, { nome, salvou: () => celMudar('tirar', { id: G.id }, `Salvo no ${APP_NOME[v.split(':')[0]]}`) });
      return;
    }
    G.indo = v; render();
    const foi = await celMudar('guardar', { id: G.id, onde: v, nome });
    G.indo = '';
    if (foi && S.janela === 'cel-guardar') fecharJanela(); else render();
  } else if (a === 'tela-encomendas') {
    if (comEncomendas(S.e)) { abrirTela('encomendas'); carregarEncomendas(); }
  } else if (a === 'tela-programar') {
    if (comProg(S.e)) { abrirTela('programar'); carregarProg(); }
  } else if (a === 'prog-projeto' || a === 'prog-programa') {
    S.pgNovo[a.slice(5)] = el.dataset.v; render();
  } else if (a === 'prog-enviar') {
    const texto = String(S.num['prog-texto'] || '').trim();
    if (!S.pgNovo.projeto) { toast('Escolha um projeto.'); return; }
    if (!texto) { toast('Escreva o que fazer.'); recusar($('#prog-texto')); return; }
    if (await progPost('pedir', { ...S.pgNovo, texto }, 'Pedido enviado', 'novo')) { delete S.num['prog-texto']; render(); }
  } else if (a === 'prog-sim' || a === 'prog-nao') {
    const p = S.prog.pedidos.find(x => x.id === el.dataset.v);
    await progPost('responder', { id: p.id, sim: a === 'prog-sim', k: (p.pede || {}).k || '' });
  } else if (a === 'prog-parar') {
    await progPost('parar', { id: el.dataset.v });
  } else if (a === 'prog-apagar') {
    await progPost('apagar', { id: el.dataset.v }, 'Pedido apagado');
  } else if (a === 'prog-mais') {
    S.pgV = S.prog.pedidos.find(x => x.id === el.dataset.v); S.janela = 'prog-mais'; render();
  } else if (a === 'prog-mais-enviar') {
    const texto = String(S.num['prog-mais'] || '').trim();
    if (!texto) { toast('Escreva o que fazer.'); recusar($('#prog-mais')); return; }
    if (await progPost('continuar', { id: S.pgV.id, texto }, 'Pedido enviado')) { delete S.num['prog-mais']; S.pgV = S.janela = null; render(); }
  } else if (a === 'prog-dif') {
    const v = S.pgV = { ...S.prog.pedidos.find(x => x.id === el.dataset.v), dif: null }; S.janela = 'prog-dif'; render();
    try { v.dif = (await api.post('programar/diferenca', { id: v.id })).texto; } catch (err) { v.dif = ''; toast(err.message); }
    render();
  } else if (a === 'prog-baixar') {
    const c = $('#prog-end'), endereco = c.value.trim().replace(/\/+$/, '');
    if (!endereco) { toast('Escreva o endereço do CorrerIA.'); recusar(c); return; }
    const r = await progPost('baixar', { endereco });
    if (r) {
      const l = document.createElement('a');
      l.href = URL.createObjectURL(new Blob([r.arquivo], { type: 'text/x-python' })); l.download = 'correria-ajudante.py'; l.click();
      setTimeout(() => URL.revokeObjectURL(l.href), 10000);
      S.pgBaixou = true; toast('Baixado. Dê dois cliques no arquivo.'); progOlhar();
    }
  } else if (a === 'prog-outro') {
    S.pgOutro = true; render();
  } else if (a === 'prog-tirar') {
    if (await progPost('tirar', { id: el.dataset.v }, 'Computador tirado')) { S.pgOutro = false; render(); }
  } else if (a === 'prog-ia') {
    await progPost('opcoes', { ia: el.dataset.v });
  } else if (a === 'prog-fora') {
    const F = S.prog.fora, v = el.dataset.v;
    await progPost('opcoes', { fora: F.includes(v) ? F.filter(x => x !== v) : [...F, v] });
  } else if (a === 'tela-alexa') {
    if (comAlexa(S.e)) { abrirTela('alexa'); carregarAlexa(); }
  } else if (a === 'alexa-comecar') {
    const r = await alexaPost('comecar', {});
    if (r) { S.alexaUrl = r.url; render(); }
  } else if (a === 'alexa-entrar') {
    const v = String(S.num['alexa-fim'] || '').trim();
    if (!v) { toast('Cole o endereço da página final.'); recusar($('#alexa-fim')); return; }
    S.alexaIndo = true; render();
    const r = await alexaPost('entrar', { endereco: v }, 'Alexa ligada');
    S.alexaIndo = false; delete S.num['alexa-fim'];
    if (r) { S.alexaUrl = ''; S.alexaListasPedidas = false; }
    render();
  } else if (a === 'alexa-sair') {
    const r = await alexaPost('sair', {}, '');
    if (r) { S.alexa = null; S.e.alexa = { ...S.e.alexa, compras: false, tarefas: '' }; toast(r.na_amazon ? 'Alexa desligada' : 'Alexa desligada. Tire o CorrerIA dos aparelhos da sua conta, no site da Amazon.'); render(); }
  } else if (a === 'alexa-compras') {
    const liga = !S.e.alexa.compras;
    await acao('config', { alexa_compras: liga }, `Lista de compras da Alexa ${liga ? 'ligada' : 'desligada'}`);
  } else if (a === 'alexa-tarefas') {
    if (el.dataset.v !== S.e.alexa.tarefas) await acao('config', { alexa_tarefas: el.dataset.v }, `Lista de tarefas da Alexa ${el.dataset.v ? 'ligada' : 'desligada'}`);
  } else if (a === 'alexa-onde') {
    const l = alexaOnde(), v = el.dataset.v;
    S.alOnde = l.includes(v) ? l.filter(x => x !== v) : [...l, v];
    guardar('correria-alexa', JSON.stringify(S.alOnde)); render();
  } else if (a === 'alexa-sino') {
    S.alSino = !S.alSino; render();
  } else if (a === 'alexa-mandar') {
    const texto = String(S.num['alexa-texto'] || '').trim();
    if (!alexaOnde().length) { toast('Escolha uma Alexa.'); return; }
    if (!texto) { toast('Escreva o que a Alexa vai falar.'); recusar($('#alexa-texto')); return; }
    S.alFala = 'mandando'; render();
    if (await alexaPost('mandar', { texto, onde: alexaOnde(), sino: !!S.alSino })) delete S.num['alexa-texto'];
    S.alFala = ''; render();
  } else if (a === 'alexa-gravar') {
    await gravarAlexa();
  } else if (a === 'alexa-parar') {
    pararAlexa(); render();
  } else if (a === 'alexa-novo') {
    delete S.num['alexa-hora'];
    const caixas = S.alexa.aparelhos.filter(x => x.tipo !== 'grupo');
    S.al = { onde: caixas.length === 1 ? caixas[0].id : '', hora: '', dias: [] };
    S.al.orig = sigAl(S.al); S.janela = 'alexa-alarme'; render();
  } else if (a === 'alexa-qual') {
    S.al.onde = el.dataset.v; render();
  } else if (a === 'alexa-dia') {
    const v = Number(el.dataset.v);
    S.al.dias = S.al.dias.includes(v) ? S.al.dias.filter(x => x !== v) : [...S.al.dias, v]; render();
  } else if (a === 'alexa-criar') {
    await criarAlarme();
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
    if (await encMudar({ id: v, acao: 'chegou' }, 'Chegou', 'nao_chegou') && S.enc.inventario && S.tela === 'encomendas') abrirGuardar(v);
  } else if (a === 'enc-tirar') {
    await encMudar({ id: el.dataset.v, acao: 'tirar' }, 'Fora da lista', 'trazer_de_volta');
  } else if (a === 'enc-voltar') {
    await encMudar({ id: el.dataset.v, acao: 'nao_chegou' }, 'De volta às encomendas a caminho', 'chegou');
  } else if (a === 'enc-guardar') {
    abrirGuardar(el.dataset.v);
  } else if (a === 'enc-comodo') {
    S.encG.comodo = el.dataset.v; render();
  } else if (a === 'enc-guardar-ok') {
    const G = S.encG, nome = (S.form['enc-nome'] || '').trim();
    if (!nome) { recusar($('#f-enc-nome')); toast('Escreva o nome do item.'); return; }
    if (!G.comodo) { toast('Escolha o cômodo.'); return; }
    G.indo = true; render();
    const foi = await encMudar({ id: G.id, acao: 'guardar', nome, comodo: G.comodo }, 'Guardado no InventarIA', 'nao_guardar');
    G.indo = false;
    if (foi && S.janela === 'enc-guardar') fecharJanela(); else render();
  } else return cliqueTelas(a, el, ev);
}
