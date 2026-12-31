/* Os toques da Tela cheia, do YouTube e das contas (IA, Google, Outlook, notebook). */
import { action, api, askFor, putStrip } from "../api/server.js";
import { CH } from "../components/ai-card.js";
import { $, stash } from "../components/icons.js";
import { YT, openConversation, fullScreen, fsOpen, collectBack, ytPinned, ytWatch } from "../screens/full-screen.js";
import { OUTSIDE } from "../screens/google-outlook.js";
import { govSend, govInPlace } from "../screens/gov-emails.js";
import { toggleSpotify } from "../screens/spotify-place.js";
import { clearTyped } from "../screens/settings-messages.js";
import { clickServices } from "../screens/settings-services.js";
import { clickPageReader } from "../screens/page-reader.js";
import { clickRadio } from "../screens/radio.js";
import { flipSpotify } from "../screens/spotify-settings.js";
import { clickTelegram } from "../screens/telegram.js";
import { ytToggle, ytWide, playNext, ytDraw, ytClose, ytGo, ytCan, ytPlay } from "../screens/youtube.js";
import { travar } from "../shared/lit.js";
import { refuse } from "../shared/refuse-field.js";
import { toast } from "../shared/toast.js";
import { dialogsClick } from "./events-click-windows.js";
import { reportToPanel, ytMeasure } from "./panel-messages.js";
import { render } from "./render.js";
import { S } from "./state.js";

// a continuação do toque num botão com data-a (events-click.js): a, a ação; el, o que se tocou
export async function accountsClick(a, el, ev) {
  if (await clickServices(a, el) || await clickPageReader(a, el) || await clickTelegram(a, el) || await clickRadio(a, el)) return;
  if (a === 'cheia') {
    fullScreen(!S.cheia);
  } else if (a === 'conversa-abrir') {
    openConversation();
  } else if (a === 'conversa-recolher') {
    collectBack();
  } else if (a === 'yt-abrir') {  // O YouTube da Tela cheia
    ytToggle();
  } else if (a === 'yt-fechar') {
    ytClose();
  } else if (a === 'yt-fixar') {
    stash('correria-youtube-fixo', ytPinned() ? '' : '1');
    ytDraw();
    reportToPanel();
  } else if (a === 'yt-amplo') {
    ytWide(!YT.amplo);
  } else if (a === 'yt-modo') {
    YT.modo = el.dataset.v === 'chrome' ? 'chrome' : 'embutido';
    stash('correria-youtube-modo', YT.modo);
    if (YT.modo === 'chrome') fsOpen(); else YT.nv = null;
    ytMeasure();
    ytDraw();
  } else if (a === 'yt-nv-tentar') {
    fsOpen();
  } else if (a === 'yt-ir') {
    ytGo();
  } else if (a === 'yt-video') {
    // Os vídeos de baixo, na mesma lista, vão para a fila
    const lis = [...el.closest('.yt-list').querySelectorAll('.yt-go')], queue = lis.slice(lis.indexOf(el) + 1)
      .filter(b => !b.dataset.inList && /^[A-Za-z0-9_-]{11}$/.test(b.dataset.id)).map(b => b.dataset.id);
    ytPlay({ id: el.dataset.id, lista: el.dataset.inList, titulo: el.dataset.titulo, canal: el.dataset.canal }, queue);
  } else if (a === 'yt-proxima') {
    playNext();
  } else if (a === 'yt-outro') {
    Object.assign(YT, { video: null, erro: 0, agora: '', playing: '', pos: null });
    ytDraw();
    const i = $('#yt-q'); if (i) i.focus();
  } else if (a === 'yt-limpar') {
    Object.assign(YT, { q: '', res: null, msg: '' });
    ytDraw();
  } else if (a === 'yt-saiba') {
    YT.saiba = YT.saiba === el.dataset.v ? '' : el.dataset.v;
    ytDraw();
  } else if (a === 'yt-esquecer') {
    try { Object.assign(YT.dados, await api.post('youtube/esquecer', { id: el.dataset.id, lista: el.dataset.inList, quantos: YT.dados.recentes.length })); } catch (err) { toast(err.message); }
    ytDraw();
  } else if (a === 'yt-mais') {
    try { Object.assign(YT.dados, await askFor(`youtube?quantos=${YT.dados.recentes.length + 20}`)); } catch (err) { toast(err.message); }
    ytDraw();
  } else if (a === 'spotify-toggle') {
    toggleSpotify();
  } else if (a === 'spotify-switch') {
    await flipSpotify();
  } else if (a === 'visita-ligar') {
    const on = !!(S.e.visita && S.e.visita.ligada);
    await action('config', { visita_on: !on }, on ? 'Visita em casa desligada' : 'Visita em casa ligada');
  } else if (a === 'qd-visita') {
    if (S.qd) { S.qd.visita = !S.qd.visita; render(); }
  } else if (a === 'yt-ligar') {
    const on = !!(S.e.youtube && S.e.youtube.ligado);
    await action('config', { youtube_on: !on }, on ? 'YouTube desligado' : 'YouTube ligado');
    if (S.cheia) { if (on) ytClose(); ytWatch(ytCan(S.e)); }
  } else if (a === 'chrome-ligar') {
    const on = !!(S.e.chrome && S.e.chrome.ligado);
    await action('config', { chrome_on: !on }, on ? 'Chrome virtual desligado' : 'Chrome virtual ligado');
    if (on) { YT.nv = null; if (YT.aberto) ytDraw(); }
  } else if (a === 'yt-chave-salvar') {
    const v = ($('#f-yt-key') || {}).value || '';
    if (!v.trim()) { toast('Cole a chave do YouTube.'); return; }
    travar(el);
    if (await action('youtube/chave', { chave: v.trim() }, 'Chave do YouTube funcionando')) clearTyped('f-yt-key'); else el.disabled = false;
  } else if (a === 'yt-chave-apagar') {
    await action('youtube/chave', { chave: '' }, 'Chave do YouTube apagada');
  } else if (a === 'ch-salvar') {  // A chave do Gemini, do Claude, do ChatGPT ou do OpenRouter
    const name = CH[el.dataset.v].nome, v = ($('#f-ch-' + el.dataset.v) || {}).value || '';
    if (!v.trim()) { toast(`Cole a chave do ${name}.`); return; }
    travar(el);
    if (await action('central/chave', { provedor: el.dataset.v, chave: v.trim() }, `Chave do ${name} funcionando`)) clearTyped('f-ch-' + el.dataset.v); else el.disabled = false;
  } else if (a === 'ch-apagar') {
    await action('central/chave', { provedor: el.dataset.v, chave: '' }, `Chave do ${CH[el.dataset.v].nome} apagada`);
  } else if (a === 'or-pagos') {  // Os modelos pagos do OpenRouter
    const on = !!S.e.central.openrouter.pagos;
    await action('config', { openrouter_pagos: !on }, on ? 'Modelos pagos fora da lista' : 'Modelos pagos na lista');
  } else if (a === 'ia-sentido') {
    const on = !!(((S.e.conversa_ia || {}).sentido || {}).ligado);
    await action('config', { sentido: !on }, on ? 'Ajuda do Gemini desligada' : 'Ajuda do Gemini ligada');
  } else if (a === 'central-ligar') {
    const on = !!(S.e.central && S.e.central.apps !== false);
    await action('config', { central_apps: !on }, on ? 'Os outros módulos não usam mais as chaves daqui' : 'Os outros módulos usam as chaves daqui');
  } else if (a === 'nb-ligar') {  // O Gemini Notebook
    const on = !!(S.e.notebook && S.e.notebook.ligado);
    S.nbLista = null;
    await action('config', { notebook_on: !on }, on ? 'Gemini Notebook desligado' : 'Gemini Notebook ligado');
  } else if (a === 'nb-cliente') {
    const id = (($('#f-nb-id') || {}).value || '').trim(), sec = (($('#f-nb-seg') || {}).value || '').trim();
    if (!id || !sec) { toast('Cole o ID e a chave secreta do cliente.'); return; }
    if (await action('notebook/cliente', { client_id: id, client_secret: sec }, 'ID do cliente salvo')) clearTyped('f-nb-id', 'f-nb-seg');
  } else if (a === 'google-ligar') {  // A Conta do Google
    const on = !!(S.e.google && S.e.google.ligado);
    await action('config', { planilhas_on: !on }, on ? 'Listas em planilhas desligadas' : 'Listas em planilhas ligadas');
  } else if (a === 'google-cliente') {
    const id = $('#f-g-id'), sec = $('#f-g-seg'), missing = [id, sec].find(x => !x.value.trim());
    if (missing) { refuse(missing); toast('Cole o ID e a chave secreta do cliente.'); return; }
    if (await action('google/cliente', { client_id: id.value, client_secret: sec.value }, 'ID do cliente salvo')) { delete S.form['g-id']; delete S.form['g-seg']; }
  } else if (a === 'google-outro') {  // com o data-v, um ID só daqui; sem ele, o do Gemini Notebook
    await action('google/outro', { on: !!el.dataset.v });
  } else if (a === 'google-esquecer') {
    await action('google/esquecer', {}, 'ID do cliente apagado');
  } else if (a === 'google-concluir') {
    const v = $('#f-g-end').value.trim();
    if (!v) { refuse($('#f-g-end')); toast('Cole o endereço que você copiou da barra.'); return; }
    travar(el);
    if (await action('google/concluir', { endereco: v }, 'Conta do Google conectada')) delete S.form['g-end']; else el.disabled = false;
  } else if (a === 'fora-ligar') {  // O Google Agenda, o Google Tasks e a Agenda do Outlook
    const x = OUTSIDE.find(y => y.id === el.dataset.v), on = !!S.e.agendas[x.id].on;
    await action('agendas/mudar', { qual: x.id, on: !on }, `${x.nome} ${on ? 'desligad' : 'ligad'}${x.a ? 'a' : 'o'}`);
  } else if (a === 'fora-escolher') {
    await action('agendas/mudar', { qual: el.dataset.v, id: el.dataset.id, sim: !el.classList.contains('on') });
  } else if (a === 'fora-atualizar') {
    const which = el.dataset.v;
    travar(el);
    if (await action('agendas/atualizar', { qual: which }) && !S.e.agendas[which].erro) toast('Atualizado');
    el.disabled = false;
  } else if (a === 'outlook-cliente') {
    const id = $('#f-o-id');
    if (await action('outlook/cliente', { client_id: id.value }, 'ID do aplicativo salvo')) delete S.form['o-id']; else refuse($('#f-o-id'));
  } else if (a === 'outlook-login') {
    travar(el);
    if (!(await action('outlook/login', {}))) el.disabled = false;
  } else if (a === 'outlook-cancelar') {
    await action('outlook/cancelar', {});
  } else if (a === 'outlook-sair') {
    await action('outlook/sair', {}, 'Você saiu da conta.');
  } else if (a === 'outlook-esquecer') {
    await action('outlook/esquecer', {}, 'ID do aplicativo apagado');
  } else if (a === 'google-escolher') {  // uma lista, o Resumo do mês ou um bloco: o mesmo toque põe e tira
    await action('google/escolher', { chave: el.dataset.v, on: !el.classList.contains('on'), nome: el.dataset.nome || '' });
  } else if (a === 'google-atualizar') {
    await action('google/atualizar', {});
  } else if (a === 'google-sair') {
    await action('google/sair', {}, `Você saiu da conta.${S.e.google.ligado ? ' As planilhas continuam no Drive.' : ''}`);
  } else if (a === 'emails-ligar') {  // Os E-mails do governo
    const on = !!(S.e.emails || {}).on;
    await action('emails/mudar', { on: !on }, on ? 'E-mails do governo desligados' : 'E-mails do governo ligados');
  } else if (a === 'emails-de') {  // o mesmo toque põe e tira; o endereço tirado some da tela, e o Desfazer o traz de volta
    const v = el.dataset.v, brand = !el.classList.contains('on');
    if (await action('emails/mudar', { remetente: v, marca: brand }) && !brand && v !== 'gov.br') toast(`Sem os e-mails de ${v}`, { rotulo: 'Desfazer', fazer: () => action('emails/mudar', { remetente: v, marca: true }) });
  } else if (a === 'emails-outro') {
    S.outro.gov = !S.outro.gov; render();
    const i = $('#f-gov-from'); if (i) i.focus({ preventScroll: true });
  } else if (a === 'emails-de-salvar') {
    const i = $('#f-gov-from');
    if (!i.value.trim()) { refuse(i); toast('Escreva um endereço, ou só o que vem depois do @.'); return; }
    if (await action('emails/mudar', { remetente: i.value, marca: true })) { delete S.outro.gov; delete S.form['gov-de']; render(); } else refuse(i);
  } else if (a === 'agenda-ligar') {  // Os Compromissos por e-mail
    const on = S.e.emails.agenda_on;
    await action('emails/mudar', { agenda_on: !on }, on ? 'Compromissos por e-mail desligados' : 'Compromissos por e-mail ligados');
  } else if (a === 'agenda-de') {
    const v = el.dataset.v;
    if (await action('emails/mudar', { agenda: v, marca: false })) toast(`Sem os compromissos de ${v}`, { rotulo: 'Desfazer', fazer: () => action('emails/mudar', { agenda: v, marca: true }) });
  } else if (a === 'agenda-outro') {
    S.outro.agenda = !S.outro.agenda; render();
    const i = $('#f-agenda-from'); if (i) i.focus({ preventScroll: true });
  } else if (a === 'agenda-de-salvar') {
    const i = $('#f-agenda-from');
    if (!i.value.trim()) { refuse(i); toast('Escreva um endereço, ou só o que vem depois do @.'); return; }
    if (await action('emails/mudar', { agenda: i.value, marca: true })) { delete S.outro.agenda; delete S.form['agenda-de']; render(); } else refuse(i);
  } else if (a === 'entregas-ligar') {  // As Encomendas por e-mail
    const on = S.e.emails.entregas_on;
    S.enc = null;
    await action('emails/mudar', { entregas_on: !on }, on ? 'Encomendas por e-mail desligadas' : 'Encomendas por e-mail ligadas');
  } else if (a === 'entregas-de') {
    const v = el.dataset.v, brand = !S.e.emails.entregas.includes(v);
    if (!brand && Array.isArray(S.lojasG) && !S.lojasG.some(x => x.dominio === v)) S.lojasG.push({ dominio: v });  // a que saiu fica à vista, apagada
    if (await action('emails/mudar', { entregas: v, marca: brand }) && !brand) toast(`Sem as encomendas de ${v}`, { rotulo: 'Desfazer', fazer: () => action('emails/mudar', { entregas: v, marca: true }) });
  } else if (a === 'entregas-outro') {
    S.outro.entregas = !S.outro.entregas; render();
    const i = $('#f-deliveries-from'); if (i) i.focus({ preventScroll: true });
  } else if (a === 'entregas-de-salvar') {
    const i = $('#f-deliveries-from');
    if (!i.value.trim()) { refuse(i); toast('Escreva um endereço, ou só o que vem depois do @.'); return; }
    if (await action('emails/mudar', { entregas: i.value, marca: true })) { delete S.outro.entregas; delete S.form['entregas-de']; render(); } else refuse(i);
  } else if (a === 'entregas-lojas') {
    const before = S.lojasG, turn = el.dataset.v === 'mais' ? (S.lojasVez || 0) + 1 : 0;  // o Procurar mais lê os e-mails de antes
    S.lojasG = 'lendo'; render();
    try {
      const r = await api.post('emails/lojas', { vez: turn }), known = turn && Array.isArray(before) ? before : [];
      Object.assign(S, { lojasG: known.concat(r.lojas.filter(x => !known.some(k => k.dominio === x.dominio))), lojasVez: turn, lojasMais: r.mais });
      if (turn && S.lojasG.length === known.length) toast(r.mais ? 'Nenhuma loja nova nesses. Dá para procurar mais.' : 'Nenhuma loja nova. Esses eram os últimos.');
    } catch (err) { S.lojasG = before; toast(err.message); }
    render();
  } else if (a === 'emails-pessoa') {
    await putStrip(el.dataset.v, () => S.e.emails.recebe, receives => action('emails/mudar', { recebe: receives }));
  } else if (a === 'emails-conferir') {
    await action('emails/conferir', {});
  } else if (a === 'gov-pede') {  // os botões de um e-mail: primeiro, a pergunta
    const id = el.dataset.v, where = el.dataset.onde;
    govInPlace(id, () => { S.govPede = { id, onde: where, por: el.getAttribute('aria-pressed') !== 'true' }; render(); });
  } else if (a === 'gov-nao') {
    govInPlace(el.dataset.v, () => { S.govPede = null; render(); });
  } else if (a === 'gov-sim') {
    const P = S.govPede;
    govInPlace(P.id, () => { P.indo = true; render(); });
    const r = await govSend('fazer', { id: P.id, onde: P.onde, por: P.por });
    if (r) toast(r.dito);
  } else if (a === 'gov-dispensar') {
    const id = el.dataset.v;
    if (await govSend('dispensar', { id })) toast('E-mail dispensado', { rotulo: 'Desfazer', fazer: () => govSend('dispensar', { id, on: false }) });
  } else if (a === 'nb-login' || a === 'google-login') {
    const w = window.open('', '_blank');  // já no toque (depois de esperar o servidor, o navegador barraria a aba)
    try {
      const r = await api.post(a === 'nb-login' ? 'notebook/login' : 'google/login');
      if (w) { w.opener = null; w.location.href = r.url; } else window.open(r.url, '_blank', 'noopener');
    } catch (err) { if (w) w.close(); toast(err.message); }
  } else if (a === 'nb-concluir') {
    const v = (($('#f-nb-end') || {}).value || '').trim();
    if (!v) { toast('Cole o endereço que você copiou da barra.'); return; }
    travar(el);
    if (await action('notebook/concluir', { endereco: v }, 'Gemini Notebook conectado')) clearTyped('f-nb-end'); else el.disabled = false;
  } else if (a === 'nb-esquecer') {
    await action('notebook/esquecer', {}, 'Cliente apagado');
  } else if (a === 'nb-lista') {
    travar(el);
    try { S.nbLista = (await askFor('notebook/notebooks')).notebooks; S.nbNegou = false; }
    catch (err) { S.nbNegou = /API do Gemini Notebook/.test(err.message); toast(err.message); }  // Os passos, com o link
    el.disabled = false;
    render();
  } else if (a === 'nb-escolher') {
    if (await action('notebook/escolher', { id: el.dataset.v }, 'Notebook escolhido')) { S.nbLista = null; render(); }
  } else if (a === 'nb-criar') {
    travar(el);
    if (await action('notebook/criar', { nome: el.dataset.v || 'Casa' }, `Notebook «${el.dataset.v || 'Casa'}» criado`)) { S.nbLista = null; render(); } else el.disabled = false;
  } else if (a === 'nb-enviar') {
    const k = el.dataset.v, on = !!(S.e.notebook && S.e.notebook.enviar && S.e.notebook.enviar[k]);
    await action('notebook/enviar', { item: k, on: !on });
  } else if (a === 'nb-desconectar') {
    S.nbLista = null;
    await action('notebook/desconectar', {}, 'Gemini Notebook desconectado');
  } else return dialogsClick(a, el, ev);
}
