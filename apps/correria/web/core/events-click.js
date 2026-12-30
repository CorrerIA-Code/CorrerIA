/* O clique em cada botão da tela. */
import { acao, api, poeTira } from "../api/server.js";
import { CH } from "../components/ai-card.js";
import { dobrarCampo } from "../components/fields.js";
import { $, guardada, guardar } from "../components/icons.js";
import { dobrar } from "../components/search.js";
import { pararFala } from "../components/voice.js";
import { FIXOS_CR, estiloDe, fecharJanela, sigQd } from "../components/window.js";
import { adNovo, escolherApp, fecharMenu, mostrarSub, mudouMenu, pedirFecharNovo, pintarAdd } from "../screens/add-menu.js";
import { abrirChegada, chegadaMudar, salvarChegada } from "../screens/arrival.js";
import { buscarSensores, listaDoEditor, mudarQuadro, someVisita } from "../screens/board-editor.js";
import { lookInFolder } from "../screens/photos-source.js";
import { blocoDe, irAoBloco, juntarE, modeloDe, tempoTxt } from "../screens/boards.js";
import { ORDEM } from "../screens/charts.js";
import { caminhoDe, mapaTelas } from "../screens/chat.js";
import { abrirMcp, connectExtra, mcpMudar, salvarMcp } from "../screens/external-mcps.js";
import { quadrosOn } from "../screens/find-things.js";
import { cheia } from "../screens/full-screen.js";
import { relHist, trocarHist } from "../screens/report.js";
import { SILENCIOS, horaLivre } from "../screens/settings-house.js";
import { TEMPOS, carregarRondas } from "../screens/settings-messages.js";
import { carregarSaiu } from "../screens/settings.js";
import { mudarAcesso } from "../shared/access.js";
import { irNoHA } from "../shared/go-to-panel.js";
import { teclado } from "../shared/keep-focus.js";
import { travar } from "../shared/lit.js";
import { recusar } from "../shared/refuse-field.js";
import { toast } from "../shared/toast.js";
import { cliqueContas } from "./events-click-accounts.js";
import { abrirTela, carregarConversa } from "./navigation.js";
import { render } from "./render.js";
import { S } from "./state.js";

document.addEventListener('click', async ev => {
  const rot = ev.target.closest('.rot[data-dobra]');
  if (rot && !ev.target.closest('button, a, input')) return dobrar(rot);
  if (ev.target.id === 'janela') { fecharJanela(); return; }  // O toque no fundo fecha a janela
  if (ev.target.id === 'nv-menu') { fecharMenu(); return; }  // O toque fora do menu do Adicionar
  if (ev.target.id === 'nv-janela') { pedirFecharNovo(); return; }  // e fora da janela do app (o app decide)
  const campo = ev.target.closest('.dobra-campo[data-campo]');
  if (campo && !ev.target.closest('a')) { ev.preventDefault(); return dobrarCampo(campo); }
  const el = ev.target.closest('[data-a]');
  if (!el || el.disabled) return;
  // O Adicionar das Rondas e dos Quadros faz a Nova ronda e o Novo quadro (o data-aqui, com o data-v vazio)
  const a = el.dataset.a === 'adicionar' && el.dataset.aqui ? el.dataset.aqui : el.dataset.a;
  if (a === 'conferir') {
    const r = await acao('conferir', {}, null);
    if (r && r.conta) toast('Conferido com a Meta');
  } else if (a === 'ligado') {
    await acao('config', { ligado: !S.e.config.ligado }, S.e.config.ligado ? 'Respostas pausadas' : 'Respondendo');
  } else if (a === 'whatsapp') {  // Liga e desliga o WhatsApp, como o conector MCP
    await acao('config', { whatsapp: !S.e.config.whatsapp }, S.e.config.whatsapp ? 'WhatsApp desligado' : 'WhatsApp ligado');
  } else if (a === 'tunel') {  // O túnel da Cloudflare
    const on = !!(S.e.webhook && S.e.webhook.tunel && S.e.webhook.tunel.ligado);
    await acao('config', { tunel: !on }, on ? 'Túnel desligado' : 'Túnel ligado');
  } else if (a === 'mcp') {
    await acao('config', { mcp: !S.e.mcp.ligado }, S.e.mcp.ligado ? 'Conector desligado' : 'Conector ligado');
  } else if (a === 'ia-verificar') {  // a lista das IAs de novo e esquece o erro da última chamada
    if (await acao('ia/verificar', {})) toast((($('#ia .status b') || {}).textContent || 'Pronta para conversar').trim());  // O resultado, não «Verificado»
  } else if (a === 'fala-verificar') {  // Os motores de fala para texto de novo
    if (await acao('fala/verificar', {})) toast((($('#falar .status b') || {}).textContent || 'Pronto para ouvir').trim());
  } else if (a === 'casa') {
    const on = !!(S.e.casa && S.e.casa.ligado);
    await acao('config', { casa: !on }, on ? 'Casa desligada' : 'Casa ligada');
  } else if (a === 'recolher' || a === 'apagar-dias' || a === 'google-cada' || a === 'gov-minutos' || a === 'tempo-salvar') {  // Com o Outro (TEMPOS)
    const k = el.dataset.k, T = TEMPOS[k], id = 'tempo-' + k, campo = $('#' + id);
    if (el.dataset.v === 'outro') {  // só abre o campo: nada muda até o Salvar
      S.outro[k] = true; render();
      const i = $('#' + id); if (i) i.focus({ preventScroll: true });
      return;
    }
    const v = Number(a === 'tempo-salvar' ? campo && campo.value : el.dataset.v), n = a === 'tempo-salvar' ? v * (T.vezes || 1) : v;
    if (a === 'tempo-salvar' && !(v >= 1 && v <= T.max)) { recusar(campo); toast(`De 1 a ${T.max} ${T.uns[1]}.`); return; }
    const dito = T.dito(T.vezes && a !== 'tempo-salvar' ? T.nomes[n] : v && `${v} ${T.uns[v === 1 ? 0 : 1]}`);
    if (!await (T.gravar ? T.gravar(n, dito) : acao('config', { [k]: n }, dito))) return;  // não gravou: o que se escreveu fica
    delete S.outro[k]; delete S.num[id];
    if (k === 'apagar_dias') S.ch.lista = undefined;
    render();
    if (teclado() && document.activeElement === document.body) { const c = $(`[data-k="${k}"][aria-checked="true"]`); if (c) c.focus({ preventScroll: true }); }  // o número era um dos prontos: o Outro fechou
  } else if (a === 'ia-ligar') {
    const liga = S.e.ia_on === false;
    if (!liga) { Object.assign(S.ch, { rondas: null, ronda: null, rapidas: false, editando: null, menu: false }); pararFala(); }
    await acao('config', { ia_on: liga }, liga ? 'IA ligada' : 'IA desligada');
  } else if (a === 'cheia-ligar') {  // A Tela cheia liga e desliga (desligada de início)
    const liga = !S.e.cheia;
    if (!liga && S.cheia) cheia(false);
    await acao('config', { cheia: liga }, liga ? 'Tela cheia ligada' : 'Tela cheia desligada');
  } else if (a === 'rondas-ligar') {  // As Rondas ligam e desligam (desligadas de início)
    const liga = !(S.e.rondas && S.e.rondas.escolha);
    if (!liga) { S.ch.rondas = null; S.ch.ronda = null; }
    await acao('config', { rondas_on: liga }, liga ? 'Rondas ligadas' : 'Rondas desligadas');
    S.rondas = null; S.rondasPedidas = false;
  } else if (a === 'qd-ligar') {  // O Quadro da Tela cheia
    const liga = !S.e.quadro.ligado; S.qd = null;
    await mudarQuadro({ ligado: liga }, liga ? 'Quadro ligado' : 'Quadro desligado');
  } else if (a === 'qd-mapa') {
    irAoBloco(el.dataset.v);
  } else if (a === 'qd-tempo') {
    S.qdOutro = { ...(S.qdOutro || {}), [el.dataset.b]: false }; delete S.num['qd-outro-' + el.dataset.b];
    await mudarQuadro({ trocas: { [el.dataset.b]: Number(el.dataset.v) } }, 'Salvo');
  } else if (a === 'qd-tempo-outro') {  // O Outro abre o campo dos segundos
    S.qdOutro = { ...(S.qdOutro || {}), [el.dataset.b]: true }; render();
    const i = $(`#qd-outro-${el.dataset.b}`); if (i) i.focus();
  } else if (a === 'qd-tempo-salvar') {
    const n = Number(($(`#qd-outro-${el.dataset.b}`) || {}).value);
    if (!Number.isInteger(n) || n < 5 || n > 3600) { toast('Escolha de 5 a 3600 segundos.'); return; }
    if (await mudarQuadro({ trocas: { [el.dataset.b]: n } }, `Troca a cada ${tempoTxt(n)}`)) delete S.num['qd-outro-' + el.dataset.b];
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
    const id = el.dataset.v, O = ORDEM[a.split('-')[0]];
    if (id.startsWith('q:')) {  // o quadro: a mesma chave dos Quadros
      const l = S.e.quadro.listas.find(x => x.id === id.slice(2));
      if (l) await mudarQuadro({ ligada: { [l.id]: !l.ligada } }, l.ligada ? 'Escondido' : 'À vista');
    } else if (id === 'historico') {  // A mesma chave do Filtros
      toast(relHist() ? 'Escondido' : 'À vista');
      trocarHist();
    } else {
      const oc = new Set(O.de(S.e).ocultos || []), vai = !oc.has(id);
      if (vai) oc.add(id); else oc.delete(id);
      await acao('config', { [O.ocultos]: [...oc] }, vai ? 'Escondido' : 'À vista');
    }
  } else if (a === 'gr-ordem-voltar' || a === 'rel-ordem-voltar') {
    await acao('config', { [ORDEM[a.split('-')[0]].ordem]: [] }, 'Ordem de sempre');
  } else if (a === 'qd-lista') {
    const l = S.e.quadro.listas.find(x => x.id === el.dataset.v);
    if (l) await mudarQuadro({ ligada: { [l.id]: !l.ligada } }, l.ligada ? 'Fora do quadro' : 'No quadro');
  } else if (a === 'qd-nova' || a === 'qd-editar') {
    const l = a === 'qd-editar' ? S.e.quadro.listas.find(x => x.id === el.dataset.v) : null;
    S.qd = l ? { id: l.id, nome: l.nome, pronta: l.pronta || '', bloco: blocoDe(l.bloco), modo: l.sensores.length ? 'escolher' : 'auto', ligada: l.ligada, sensores: l.sensores.map(s => ({ ...s })) }
      : { id: '', nome: '', pronta: '', bloco: 'esq_baixo', ligada: true, sensores: [], lista: true };
    S.qd.album = (l && l.album) || ''; S.qd.origem = (l && l.origem) || '';
    S.qd.limites = { ...(l && l.limites) };
    [S.qd.estilo, S.qd.colunas] = estiloDe(l || {});
    S.qd.tamanho = l && l.tamanho === 'compacto' ? 'compacto' : '';
    S.qd.visita = someVisita(l || {});
    S.qd.orig = sigQd(S.qd);
    S.qdBusca = ''; S.qdAchados = null; S.qdAuto = null; S.confirma = null; delete S.busca.modelos;
    render();
    if (S.qd.origem) lookInFolder();
    if (S.qd.pronta !== 'placar' && S.qd.pronta !== 'tempo' && !FIXOS_CR.includes(S.qd.pronta)) buscarSensores('');
  } else if (a === 'qd-modelo' || (a === 'qd-ver' && el.dataset.v !== undefined && S.qd && el.dataset.v !== (S.qd.pronta || ''))) {  // No Novo quadro, um quadro pronto ou Meus sensores
    const m = modeloDe(el.dataset.v);
    if (S.qd) {
      S.qd.pronta = m ? m.tipo : ''; S.qd.nome = m ? m.nome : ''; [S.qd.estilo, S.qd.colunas] = estiloDe({ pronta: S.qd.pronta }); S.qd.visita = someVisita({ pronta: S.qd.pronta }); S.qd.limites = {}; S.qd.falta = false;
      if (a === 'qd-ver') { S.qdVer = true; render(); }
      else {  // Escolhido, a lista fecha e a janela volta ao alto; no computador, o Tab segue pelo resto dela
        S.qd.lista = false; delete S.busca.modelos;
        render();
        const jn = document.querySelector('#janela .janela');
        if (jn) { jn.scrollTop = 0; if (teclado()) jn.focus({ preventScroll: true }); }
      }
    }
  } else if (a === 'qd-photos-from') {  // O quadro Fotos: o Google Fotos ou a pasta da casa
    if (S.qd && (S.qd.origem || '') !== el.dataset.v) { S.qd.origem = el.dataset.v; S.qd.falta = false; if (S.qd.origem) lookInFolder(); else render(); }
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
    if (a !== 'qd-apagar' && !qd.pronta && !String(qd.nome || '').trim()) { qd.falta = true; toast('Dê um nome ao quadro.'); render(); recusar($('#qd-nome')); return; }
    if (a !== 'qd-apagar' && qd.pronta === 'fotos' && !qd.origem && !String(qd.album || '').trim()) { qd.falta = true; toast('Cole o link do álbum.'); render(); recusar($('#qd-album')); return; }
    // A mesma lista que a Prévia mostra (listaDoEditor), com o código e o bloco (a chave fica como está)
    const m = a === 'qd-apagar' ? { apagar: qd.id }
      : { lista: { id: qd.id || (modeloDe(qd.pronta) ? qd.pronta : 'q' + Math.random().toString(36).slice(2, 8)), ...listaDoEditor(qd), bloco: blocoDe(qd.bloco) } };
    // O Adicionar e abrir outro deixa a janela aberta, com um quadro novo, limpo, no mesmo bloco
    const outro = a === 'qd-outro' && !qd.id;
    const r = await mudarQuadro(m, a === 'qd-apagar' ? 'Quadro apagado' : outro ? 'Adicionado. Pode adicionar o próximo.' : 'Quadro salvo');
    if (r && outro) {
      S.qd = { id: '', nome: '', pronta: '', bloco: blocoDe(qd.bloco), ligada: true, sensores: [], lista: true };
      [S.qd.estilo, S.qd.colunas] = estiloDe({});
      S.qd.tamanho = '';
      S.qd.visita = false;
      S.qd.orig = sigQd(S.qd);
      S.qdBusca = ''; S.qdAchados = null; S.qdAuto = null; S.confirma = null; delete S.busca.modelos;
      render();
      const jn = document.querySelector('#janela .janela'); if (jn) jn.scrollTop = 0;
      buscarSensores('');
    } else if (r) { S.qd = null; S.confirma = null; render(); }
  } else if (a === 'ronda-aviso') {  // A chave liga (com 30 dias, ou o prazo de antes) e desliga; A de cada ronda
    const rid = el.dataset.r || 'casa', d = (S.e.rondas.prazos || {})[rid] || 0, on = d > 0;
    const chave = rid === 'casa' ? 'correria-ronda-dias' : 'correria-ronda-dias-' + rid;
    if (on) guardar(chave, String(d));
    S.rondaOutro = false;
    await acao('config', { ronda_prazo: { ronda: rid, dias: on ? 0 : (Number(guardada(chave)) || 30) } }, on ? 'Aviso de ronda desligado' : 'Aviso de ronda ligado');
  } else if (a === 'ronda-celular') {
    const liga = !(S.e.rondas && S.e.rondas.celular), P = S.avisoPessoas, eu = P && P.pessoas ? P.pessoas.find(p => p.eu) : null;
    // como nos outros apps: ligar sem ninguém escolhido começa com você
    await acao('config', { ronda_aviso: liga, ...(liga && !(S.e.rondas.para || []).length && eu ? { ronda_para: [eu.id] } : {}) },
      liga ? 'Aviso no celular ligado' : 'Aviso no celular desligado');
  } else if (a === 'aviso-parado') {
    const liga = !(S.e.avisos || {}).parado;
    await acao('config', { avisa_parado: liga }, `Aviso de módulo parado ${liga ? 'ligado' : 'desligado'}`);
  } else if (a === 'aviso-urgente') {
    const liga = !(S.e.avisos || {}).urgente;
    await acao('config', { urgente_aviso: liga }, `Aviso de correção urgente ${liga ? 'ligado' : 'desligado'}`);
    if (liga) carregarRondas();  // e diz para quem ele chega
  } else if (a === 'aviso-saiu') {  // Ao ligar, começa com quem está na tela
    const Q = (S.e.avisos || {}).saiu || {}, liga = !Q.on;
    if (liga && !S.avisoPessoas) { S.rondasPedidas = true; await carregarRondas(); }
    const eu = ((S.avisoPessoas || {}).pessoas || []).find(p => p.eu);
    S.saiuPedido = false;
    await acao('config', { saiu_aviso: liga, ...(liga && !(Q.para || []).length && eu ? { saiu_para: [eu.id] } : {}) }, `Aviso ao sair de casa ${liga ? 'ligado' : 'desligado'}`);
  } else if (a === 'aviso-chegada') {
    const liga = !((S.e.avisos || {}).chegada || {}).on;
    if (liga && !S.avisoPessoas) { S.rondasPedidas = true; await carregarRondas(); }
    S.chegPedido = true;
    await chegadaMudar('ligar', { on: liga }, `Chegou em casa: ${liga ? 'ligado' : 'desligado'}`);
  } else if (a === 'mc-novo' || a === 'mc-editar') {
    abrirMcp(a === 'mc-novo' ? null : S.mcps.find(x => x.id === el.dataset.v));
  } else if (a === 'mc-ler') {
    if (await mcpMudar('ler', { id: el.dataset.v })) render();
  } else if (a === 'mc-extra') {
    await connectExtra(el.dataset.v);
  } else if (a === 'mc-todos') {
    S.mc.todos = !S.mc.todos; render();
  } else if (a === 'mc-usa' || a === 'mc-direto') {
    const k = a === 'mc-usa' ? 'fora' : 'direto', l = S.mc[k], v = el.dataset.v;
    S.mc[k] = l.includes(v) ? l.filter(x => x !== v) : [...l, v]; render();
  } else if (a === 'mc-salvar') {
    await salvarMcp();
  } else if (a === 'mc-apagar') {
    const nome = S.mc.nome;
    if (await mcpMudar('apagar', { id: S.mc.id }, `${nome} apagado`, async () => { if (await mcpMudar('desfazer', {}, 'De volta')) render(); })) { S.mc = S.janela = null; render(); }
  } else if (a === 'chegada-nova' || a === 'chegada-editar') {
    abrirChegada(a === 'chegada-nova' ? null : S.cheg.lista.find(x => x.id === el.dataset.v));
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
    await salvarChegada(a === 'chegada-outro');
  } else if (a === 'chegada-apagar') {
    const x = S.cheg.lista.find(y => y.id === S.chg.id);
    if (await chegadaMudar('apagar', { id: S.chg.id }, `Chegada de ${x.nome} apagada`, () => chegadaMudar('salvar', x, 'De volta'))) { S.chg = S.janela = null; render(); }
  } else if (a === 'aviso-desp') {  // Ao ligar, começa com quem está na tela
    const D = (S.e.avisos || {}).desp || {}, liga = !D.on;
    if (liga && !S.avisoPessoas) { S.rondasPedidas = true; await carregarRondas(); }
    const eu = ((S.avisoPessoas || {}).pessoas || []).find(p => p.eu);
    S.despPedido = S.despOutro = false;
    await acao('config', { desp_on: liga, ...(liga && !(D.para || []).length && eu ? { desp_para: [eu.id] } : {}) }, `Despertador de amanhã ${liga ? 'ligado' : 'desligado'}`);
  } else if (a === 'acesso-todos') {
    const v = !!el.dataset.v;
    if (S.acesso.todos !== v) await mudarAcesso({ todos: v }, v ? 'Todos da casa abrem o CorrerIA' : 'Só quem você escolher abre o CorrerIA');
  } else if (a === 'acesso-quem') {
    const u = S.acesso.logins.find(x => x.id === el.dataset.v);
    if (u && !u.admin) await mudarAcesso({ quem: S.acesso.logins.filter(x => (x === u ? !x.pode : x.pode) && !x.admin).map(x => x.id) }, u.pode ? `${u.nome} não abre mais o CorrerIA` : `${u.nome} abre o CorrerIA`);
  } else if (a === 'desp-pessoa') {
    await poeTira(el.dataset.v, () => S.e.avisos.desp.para, desp_para => acao('config', { desp_para }));
  } else if (a === 'desp-antes') {
    if (el.dataset.v === 'outro') { S.despOutro = true; render(); const i = $('#desp-outro'); if (i) i.focus({ preventScroll: true }); return; }
    S.despOutro = false; delete S.num['desp-outro'];
    await acao('config', { desp_folga: Number(el.dataset.v) }, `Acordar ${el.textContent.trim()} antes`);
  } else if (a === 'desp-outro') {
    const i = $('#desp-outro'), n = Number(i && i.value);
    if (!i || !i.value.trim() || n > 240) { toast('Escreva os minutos, de 0 a 240.'); if (i) i.focus(); return; }
    S.despOutro = false;
    if (await acao('config', { desp_folga: n }, 'Salvo')) delete S.num['desp-outro'];
  } else if (a === 'saiu-conta' || a === 'saiu-fora' || a === 'saiu-pessoa') {  // o mesmo toque põe e tira
    const k = a.slice(5) === 'pessoa' ? 'para' : a.slice(5);
    await poeTira(el.dataset.v, () => S.e.avisos.saiu[k], v => acao('config', { ['saiu_' + k]: v }));
    if (k === 'conta') await carregarSaiu();
  } else if (a === 'voz') {
    const liga = !(S.e.voz || {}).ligado;
    await acao('voz/mudar', { on: liga }, `Perguntar por voz ${liga ? 'ligado' : 'desligado'}`);
  } else if (a === 'voz-pode') {
    const muda = el.dataset.pode !== 'ver';
    if (muda !== !!S.e.voz.muda) await acao('voz/mudar', { muda }, muda ? 'Por voz, agora vê e muda os módulos' : 'Por voz, agora só vê os módulos');
  } else if (a === 'voz-app') {
    const x = S.e.voz.apps.find(y => y.id === el.dataset.v);
    if (x) await acao('voz/mudar', { fora: S.e.voz.apps.filter(y => (y.id === x.id ? !y.fora : y.fora)).map(y => y.id) }, `${x.nome} ${x.fora ? 'responde' : 'não responde mais'} por voz`);
  } else if (a === 'caixas-ligar') {
    const liga = !(S.e.caixas || {}).on;
    S.caixasPedidas = false;
    await acao('config', { falar_on: liga }, `Falar nas caixas da casa ${liga ? 'ligado' : 'desligado'}`);
  } else if (a === 'caixa-onde' || a === 'caixa-que') {  // o mesmo toque põe e tira; a caixa que saiu da casa sai da escolha
    const k = a.slice(6), v = new Set(k === 'onde' ? S.e.caixas.onde.filter(id => S.caixas.caixas.some(x => x.id === id)) : S.e.caixas.que);
    if (v.has(el.dataset.v)) v.delete(el.dataset.v); else v.add(el.dataset.v);
    await acao('config', { ['falar_' + k]: [...v] });
  } else if (a === 'caixa-como') {
    await acao('config', { falar_sino: !!el.dataset.v }, el.dataset.v ? 'A Alexa toca o sininho antes' : 'A Alexa só fala');
  } else if (a === 'caixa-silencio' || a === 'caixa-silencio-salvar') {  // com o Outro: nada muda até o Salvar
    if (el.dataset.v === 'outro') {
      S.outro.caixas = true; render();
      const i = $('#caixas-de'); if (i) i.focus({ preventScroll: true });
      return;
    }
    const salvar = a === 'caixa-silencio-salvar', [cDe, cAte] = [$('#caixas-de'), $('#caixas-ate')];
    const [de, ate] = salvar ? [horaLivre(cDe.value), horaLivre(cAte.value)] : SILENCIOS[Number(el.dataset.v)];
    if (salvar && (!de || !ate || de === ate)) { recusar(!de ? cDe : cAte); toast('Escreva duas horas, como 22:00 e 07:00.'); return; }
    if (!await acao('config', { falar_de: de, falar_ate: ate }, de ? `Em silêncio das ${de} às ${ate}` : 'Sem horário de silêncio')) return;
    delete S.outro.caixas; delete S.num['caixas-de']; delete S.num['caixas-ate'];
    render();
  } else if (a === 'caixas-testar') {
    travar(el);
    try { const r = await api.post('caixas/testar', {}); toast(`Falando em: ${juntarE(r.caixas)}.`); } catch (err) { toast(err.message); }
    el.disabled = false;
  } else if (a === 'aviso-modelo') {  // Ligar sem ninguém escolhido começa com você
    const A = S.e.avisos || {}, liga = !A.modelo, P = S.avisoPessoas, eu = P && P.pessoas ? P.pessoas.find(p => p.eu) : null;
    await acao('config', { modelo_aviso: liga, ...(liga && !(A.para || []).length && eu ? { modelo_para: [eu.id] } : {}) }, `Aviso de modelo novo ${liga ? 'ligado' : 'desligado'}`);
  } else if (a === 'modelo-pessoa') {
    await poeTira(el.dataset.v, () => (S.e.avisos || {}).para || [], modelo_para => acao('config', { modelo_para }));
  } else if (a === 'ronda-pessoa') {  // Quem recebe o aviso no celular
    await poeTira(el.dataset.v, () => S.e.rondas.para || [], ronda_para => acao('config', { ronda_para }));
  } else if (a === 'resumo-dia' || a === 'resumo-semana') {
    const k = a === 'resumo-dia' ? 'dia' : 'semana', on = !!(S.e.resumo || {})[k];
    await acao('config', { [k === 'dia' ? 'resumo' : 'resumo_semana']: !on }, (k === 'dia' ? 'Resumo do dia ' : 'Resumo da semana ') + (on ? 'desligado' : 'ligado'));
  } else if (a === 'resumo-pessoa') {
    await poeTira(el.dataset.v, () => (S.e.resumo || {}).para || [], resumo_para => acao('config', { resumo_para }));
  } else if (a === 'resumo-testar') {
    travar(el);
    toast('Montando o resumo…');
    try { await api.post('resumo/testar', {}); toast('Resumo enviado para o seu celular'); carregarConversa(); } catch (err) { toast(err.message); }
    el.disabled = false;
  } else if (a === 'ronda-testar' || a === 'modelo-testar' || a === 'saiu-testar' || a === 'emails-testar' || a === 'desp-testar') {
    try { await api.post(a === 'desp-testar' ? 'despertador/testar' : a.replace('-', '/'), {}); toast('Aviso enviado para o seu celular.'); } catch (err) { toast(err.message); }
  } else if (a === 'aprovar-ligar') {  // O Aprovar no celular
    const on = !!(S.e.aprovar || {}).ligado;
    await acao('config', { aprovar: !on }, 'Aprovar no celular ' + (on ? 'desligado' : 'ligado'));
  } else if (a === 'aprovar-pessoa') {  // o primeiro botão, Quem conectou a IA, é a lista vazia
    const G = (S.avisoPessoas || {}).pessoas || [];  // quem saiu do Home Assistant sai também da lista
    if (!el.dataset.v) await acao('config', { aprovar_para: [] });
    else await poeTira(el.dataset.v, () => ((S.e.aprovar || {}).para || []).filter(id => G.some(p => p.id === id)), aprovar_para => acao('config', { aprovar_para }));
  } else if (a === 'aprovar-testar') {
    travar(el);
    try { await api.post('aprovar/testar', {}); toast('Aviso enviado para o seu celular.'); } catch (err) { toast(err.message); }
    el.disabled = false;
  } else if (a === 'ronda-dias') {
    const rid = el.dataset.r || 'casa';
    if (el.dataset.v === 'outro') { S.rondaOutro = rid; render(); const i = $('#ronda-outro-' + rid); if (i) i.focus({ preventScroll: true }); return; }
    S.rondaOutro = false; delete S.num['ronda-outro-' + rid];
    const n = Number(el.dataset.v);
    await acao('config', { ronda_prazo: { ronda: rid, dias: n } }, `Aviso depois de ${n} ${n === 1 ? 'dia' : 'dias'} sem ronda`);
  } else if (a === 'ronda-outro') {
    const rid = el.dataset.r || 'casa', n = Math.round(Number(($('#ronda-outro-' + rid) || {}).value));
    if (!(n >= 1 && n <= 365)) { toast('Escreva de 1 a 365 dias.'); return; }
    S.rondaOutro = false;
    if (await acao('config', { ronda_prazo: { ronda: rid, dias: n } }, `Aviso depois de ${n} ${n === 1 ? 'dia' : 'dias'} sem ronda`)) delete S.num['ronda-outro-' + rid];
  } else if (a === 'abre-caminho') {
    window.abreCaminho.ir(caminhoDe(el.dataset.v), mapaTelas());
  } else if (a === 'abrir-app') {  // Outro app, dentro do Home Assistant, sem recarregar (o Voltar volta para cá)
    if (irNoHA(el.getAttribute('href'))) ev.preventDefault();  // fora dele (outra origem em volta), o link abre sozinho
  } else if (a === 'adicionar') {  // O menu dos apps; com o teclado, já no primeiro que pode criar
    if (S.add) fecharMenu();
    else {
      S.add = { app: null };
      mudouMenu();
      const p = !ev.detail && $('#nv-menu .nv-app:not([disabled])');
      if (p) p.focus();
    }
  } else if (a === 'nv-app') {  // o toque (no celular) num app mostra o que criar nele; com o teclado, entra nele
    // No celular (o que criar embaixo do app), o toque no app que já estava aberto antes do toque fecha; o foco do toque abre antes do clique, por
    // isso o «antes»
    const sub = document.getElementById(`nv-sub-${el.dataset.v}`);
    if (ev.detail && S.add && S.add.antes === el.dataset.v && sub && getComputedStyle(sub).position === 'static') {
      S.add.app = null; S.add.antes = null; mostrarSub(); return;
    }
    escolherApp(el.dataset.v);
    const p = !ev.detail && document.querySelector(`#nv-sub-${CSS.escape(el.dataset.v)} .nv-op`);
    if (p) p.focus();
  } else if (a === 'nv-correria') {  // O Novo quadro e a Nova ronda, como o Adicionar dos Quadros e das Rondas
    // o menu fecha sem o Voltar dele: a tela que abre (Quadros, ou a Nova ronda) fica no lugar da entrada do menu
    S.add = null;
    const bt = $('#app [data-a="adicionar"]');
    if (bt) bt.setAttribute('aria-expanded', 'false');
    pintarAdd();
    if (el.dataset.v === 'qd-nova') abrirTela('quadros');
    const alvo = document.createElement('button');
    alvo.hidden = true; alvo.dataset.a = el.dataset.v; alvo.dataset.v = '';
    document.body.appendChild(alvo); alvo.click(); alvo.remove();
  } else if (a === 'ad-novo') {
    adNovo(el.dataset.v, !!el.dataset.solo);
  } else if (a === 'sensores') {
    const on = !!(S.e.sensores && S.e.sensores.ligado);
    await acao('config', { sensores: !on }, on ? 'Sensores desligados' : 'Sensores ligados');
  } else if (a === 'mcp-aprovar' || a === 'mcp-recusar') {
    await acao('mcp/decidir', { id: el.dataset.v, aprovar: a === 'mcp-aprovar', so_ver: !!(S.mcpVer || {})[el.dataset.v] }, a === 'mcp-aprovar' ? 'Aprovado: volte para a IA' : 'Recusado');
  } else if (a === 'mcp-pode') {  // A escolha do pedido, que vai junto com o Aprovar
    S.mcpVer = { ...S.mcpVer, [el.dataset.v]: el.dataset.pode === 'ver' };
    render();
  } else if (a === 'mcp-escolher') {
    const c = S.e.mcp.conexoes.find(x => x.id === el.dataset.v), soVer = el.dataset.pode === 'ver';
    if (c && !!c.so_ver !== soVer) await acao('mcp/escolher', { id: c.id, so_ver: soVer }, `${c.nome} ${soVer ? 'agora só vê os módulos' : 'agora vê e muda os módulos'}`);
  } else if (a === 'mcp-avisar') {
    const liga = !S.e.mcp.avisa;
    await acao('mcp/avisar', { on: liga }, `Aviso de acesso estranho ${liga ? 'ligado' : 'desligado'}`);
    if (liga) carregarRondas();  // e diz para quem ele chega
  } else if (a === 'mcp-telas') {
    await acao('mcp/telas', { on: !S.e.mcp.telas }, `Telas dentro do Claude ${S.e.mcp.telas ? 'desligadas' : 'ligadas'}`);
  } else if (a === 'mcp-desconectar-todas') {
    if (await acao('mcp/desconectar-todas', {}, 'IAs desconectadas')) { S.confirma = ''; render(); }
  } else if (a === 'mcp-desconectar') {
    await acao('mcp/desconectar', { id: el.dataset.v }, 'Desconectado');
  } else if (a === 'ir-quadro') {  // Do Agora vazio para o Quadro (ou para os apps, sem nenhum)
    if (S.e.apps.length && quadrosOn(S.e)) { abrirTela('quadros'); return; }  // Os quadros têm a tela deles
    const aba = S.e.apps.length && S.e.quadro && S.e.quadro.disponivel ? 'opcoes' : 'apps';
    S.aba = aba; guardar('correria-aba', aba);
    abrirTela('opcoes');
    const c = $(aba === 'opcoes' ? '#quadro' : '#apps'); if (c) c.scrollIntoView({ block: 'start' });
  } else if (a === 'ir-ia') {  // Da Conversa sem IA para a chave dela
    S.aba = 'apps'; guardar('correria-aba', 'apps');
    if (S.tela !== 'opcoes') abrirTela('opcoes'); else render();
    const c = $('#ia'); if (c) c.scrollIntoView({ block: 'start' });
  } else if (a === 'ir-modelos') {  // Da linha (ou do aviso no celular) para a lista de modelos, já aberta
    const C = S.e.central || {}, prov = el.dataset.v || Object.keys(CH).find(p => (C[p] || {}).linhas) || Object.keys(CH).find(p => (C[p] || {}).chave);
    S.aba = 'apps'; guardar('correria-aba', 'apps');
    if (S.tela !== 'opcoes') abrirTela('opcoes'); else render();
    const fechado = $(`#ch-${prov} > .rot[aria-expanded="false"]`);
    if (fechado) fechado.click();
    const campo = $(`#f-ch-${prov}-modelo`);
    if (!campo) return;
    $('#ch-' + prov).scrollIntoView({ block: 'start' });
    window.__selectSheet.open(campo);
  } else if (a === 'ir-google') {  // Da linha do login que venceu
    S.aba = 'apps'; guardar('correria-aba', 'apps');
    if (S.tela !== 'opcoes') abrirTela('opcoes'); else render();
    const onde = `#${el.dataset.v}`, fechado = $(`${onde} > .rot[aria-expanded="false"]`);
    if (fechado) fechado.click();
    const c = $(onde); if (c) c.scrollIntoView({ block: 'start' });
  } else if (a === 'ir-mcp') {
    S.aba = 'mcp'; guardar('correria-aba', 'mcp');
    if (S.tela !== 'opcoes') abrirTela('opcoes'); else render();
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
  } else return cliqueContas(a, el, ev);
});
