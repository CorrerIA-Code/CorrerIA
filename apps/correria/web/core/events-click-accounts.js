/* Os toques da Tela cheia, do YouTube e das contas (IA, Google, Outlook, notebook). */
import { acao, api, pedir, poeTira } from "../api/server.js";
import { CH } from "../components/ai-card.js";
import { $, guardar } from "../components/icons.js";
import { YT, abrirConversa, cheia, nvAbrir, recolher, ytFixo, ytVigiar } from "../screens/full-screen.js";
import { DE_FORA } from "../screens/google-outlook.js";
import { govMandar, govNoLugar } from "../screens/gov-emails.js";
import { toggleSpotify } from "../screens/spotify-place.js";
import { clickServices } from "../screens/settings-services.js";
import { clickPageReader } from "../screens/page-reader.js";
import { clickRadio } from "../screens/radio.js";
import { flipSpotify } from "../screens/spotify-settings.js";
import { clickTelegram } from "../screens/telegram.js";
import { ytAlternar, ytAmplo, ytComando, ytDesenhar, ytFechar, ytIr, ytPode, ytTocar } from "../screens/youtube.js";
import { travar } from "../shared/lit.js";
import { recusar } from "../shared/refuse-field.js";
import { toast } from "../shared/toast.js";
import { cliqueJanelas } from "./events-click-windows.js";
import { contarAoPainel, ytMedir } from "./panel-messages.js";
import { render } from "./render.js";
import { S } from "./state.js";

// a continuação do toque num botão com data-a (events-click.js): a, a ação; el, o que se tocou
export async function cliqueContas(a, el, ev) {
  if (await clickServices(a, el) || await clickPageReader(a, el) || await clickTelegram(a, el) || await clickRadio(a, el)) return;
  if (a === 'cheia') {
    cheia(!S.cheia);
  } else if (a === 'conversa-abrir') {
    abrirConversa();
  } else if (a === 'conversa-recolher') {
    recolher();
  } else if (a === 'yt-abrir') {  // O YouTube da Tela cheia
    ytAlternar();
  } else if (a === 'yt-fechar') {
    ytFechar();
  } else if (a === 'yt-fixar') {
    guardar('correria-youtube-fixo', ytFixo() ? '' : '1');
    ytDesenhar();
    contarAoPainel();
  } else if (a === 'yt-amplo') {
    ytAmplo(!YT.amplo);
  } else if (a === 'yt-modo') {
    YT.modo = el.dataset.v === 'chrome' ? 'chrome' : 'embutido';
    guardar('correria-youtube-modo', YT.modo);
    if (YT.modo === 'chrome') nvAbrir(); else YT.nv = null;
    ytMedir();
    ytDesenhar();
  } else if (a === 'yt-nv-tentar') {
    nvAbrir();
  } else if (a === 'yt-ir') {
    ytIr();
  } else if (a === 'yt-video') {
    // Os vídeos de baixo, na mesma lista, vão para a fila
    const lis = [...el.closest('.yt-lista').querySelectorAll('.yt-ir')], fila = lis.slice(lis.indexOf(el) + 1)
      .filter(b => !b.dataset.lista && /^[A-Za-z0-9_-]{11}$/.test(b.dataset.id)).map(b => b.dataset.id).slice(0, 25);
    ytTocar({ id: el.dataset.id, lista: el.dataset.lista, titulo: el.dataset.titulo, canal: el.dataset.canal }, fila);
  } else if (a === 'yt-proxima') {
    ytComando('nextVideo');
  } else if (a === 'yt-outro') {
    Object.assign(YT, { video: null, erro: 0, agora: '', pos: null });
    ytDesenhar();
    const i = $('#yt-q'); if (i) i.focus();
  } else if (a === 'yt-limpar') {
    Object.assign(YT, { q: '', res: null, msg: '' });
    ytDesenhar();
  } else if (a === 'yt-saiba') {
    YT.saiba = YT.saiba === el.dataset.v ? '' : el.dataset.v;
    ytDesenhar();
  } else if (a === 'yt-esquecer') {
    try { YT.dados.recentes = (await api.post('youtube/esquecer', { id: el.dataset.id, lista: el.dataset.lista })).recentes; } catch (err) { toast(err.message); }
    ytDesenhar();
  } else if (a === 'spotify-toggle') {
    toggleSpotify();
  } else if (a === 'spotify-switch') {
    await flipSpotify();
  } else if (a === 'visita-ligar') {
    const on = !!(S.e.visita && S.e.visita.ligada);
    await acao('config', { visita_on: !on }, on ? 'Visita em casa desligada' : 'Visita em casa ligada');
  } else if (a === 'qd-visita') {
    if (S.qd) { S.qd.visita = !S.qd.visita; render(); }
  } else if (a === 'yt-ligar') {
    const on = !!(S.e.youtube && S.e.youtube.ligado);
    await acao('config', { youtube_on: !on }, on ? 'YouTube desligado' : 'YouTube ligado');
    if (S.cheia) { if (on) ytFechar(); ytVigiar(ytPode(S.e)); }
  } else if (a === 'chrome-ligar') {
    const on = !!(S.e.chrome && S.e.chrome.ligado);
    await acao('config', { chrome_on: !on }, on ? 'Chrome virtual desligado' : 'Chrome virtual ligado');
    if (on) { YT.nv = null; if (YT.aberto) ytDesenhar(); }
  } else if (a === 'yt-chave-salvar') {
    const v = ($('#f-yt-chave') || {}).value || '';
    if (!v.trim()) { toast('Cole a chave do YouTube.'); return; }
    travar(el);
    const r = await acao('youtube/chave', { chave: v.trim() }, 'Chave do YouTube funcionando');
    if (!r) el.disabled = false;
  } else if (a === 'yt-chave-apagar') {
    await acao('youtube/chave', { chave: '' }, 'Chave do YouTube apagada');
  } else if (a === 'ch-salvar') {  // A chave do Gemini, do Claude, do ChatGPT ou do OpenRouter
    const nome = CH[el.dataset.v].nome, v = ($('#f-ch-' + el.dataset.v) || {}).value || '';
    if (!v.trim()) { toast(`Cole a chave do ${nome}.`); return; }
    travar(el);
    const r = await acao('central/chave', { provedor: el.dataset.v, chave: v.trim() }, `Chave do ${nome} funcionando`);
    if (!r) el.disabled = false;
  } else if (a === 'ch-apagar') {
    await acao('central/chave', { provedor: el.dataset.v, chave: '' }, `Chave do ${CH[el.dataset.v].nome} apagada`);
  } else if (a === 'or-pagos') {  // Os modelos pagos do OpenRouter
    const on = !!S.e.central.openrouter.pagos;
    await acao('config', { openrouter_pagos: !on }, on ? 'Modelos pagos fora da lista' : 'Modelos pagos na lista');
  } else if (a === 'ia-sentido') {
    const on = !!(((S.e.conversa_ia || {}).sentido || {}).ligado);
    await acao('config', { sentido: !on }, on ? 'Ajuda do Gemini desligada' : 'Ajuda do Gemini ligada');
  } else if (a === 'central-ligar') {
    const on = !!(S.e.central && S.e.central.apps !== false);
    await acao('config', { central_apps: !on }, on ? 'Os outros módulos não usam mais as chaves daqui' : 'Os outros módulos usam as chaves daqui');
  } else if (a === 'nb-ligar') {  // O Gemini Notebook
    const on = !!(S.e.notebook && S.e.notebook.ligado);
    S.nbLista = null;
    await acao('config', { notebook_on: !on }, on ? 'Gemini Notebook desligado' : 'Gemini Notebook ligado');
  } else if (a === 'nb-cliente') {
    const id = (($('#f-nb-id') || {}).value || '').trim(), seg = (($('#f-nb-seg') || {}).value || '').trim();
    if (!id || !seg) { toast('Cole o ID e a chave secreta do cliente.'); return; }
    await acao('notebook/cliente', { client_id: id, client_secret: seg }, 'ID do cliente salvo');
  } else if (a === 'google-ligar') {  // A Conta do Google
    const on = !!(S.e.google && S.e.google.ligado);
    await acao('config', { planilhas_on: !on }, on ? 'Listas em planilhas desligadas' : 'Listas em planilhas ligadas');
  } else if (a === 'google-cliente') {
    const id = $('#f-g-id'), seg = $('#f-g-seg'), falta = [id, seg].find(x => !x.value.trim());
    if (falta) { recusar(falta); toast('Cole o ID e a chave secreta do cliente.'); return; }
    if (await acao('google/cliente', { client_id: id.value, client_secret: seg.value }, 'ID do cliente salvo')) { delete S.form['g-id']; delete S.form['g-seg']; }
  } else if (a === 'google-outro') {  // com o data-v, um ID só daqui; sem ele, o do Gemini Notebook
    await acao('google/outro', { on: !!el.dataset.v });
  } else if (a === 'google-esquecer') {
    await acao('google/esquecer', {}, 'ID do cliente apagado');
  } else if (a === 'google-concluir') {
    const v = $('#f-g-end').value.trim();
    if (!v) { recusar($('#f-g-end')); toast('Cole o endereço que você copiou da barra.'); return; }
    travar(el);
    if (await acao('google/concluir', { endereco: v }, 'Conta do Google conectada')) delete S.form['g-end']; else el.disabled = false;
  } else if (a === 'fora-ligar') {  // O Google Agenda, o Google Tasks e a Agenda do Outlook
    const x = DE_FORA.find(y => y.id === el.dataset.v), on = !!S.e.agendas[x.id].on;
    await acao('agendas/mudar', { qual: x.id, on: !on }, `${x.nome} ${on ? 'desligad' : 'ligad'}${x.a ? 'a' : 'o'}`);
  } else if (a === 'fora-escolher') {
    await acao('agendas/mudar', { qual: el.dataset.v, id: el.dataset.id, sim: !el.classList.contains('on') });
  } else if (a === 'fora-atualizar') {
    const qual = el.dataset.v;
    travar(el);
    if (await acao('agendas/atualizar', { qual }) && !S.e.agendas[qual].erro) toast('Atualizado');
    el.disabled = false;
  } else if (a === 'outlook-cliente') {
    const id = $('#f-o-id');
    if (await acao('outlook/cliente', { client_id: id.value }, 'ID do aplicativo salvo')) delete S.form['o-id']; else recusar($('#f-o-id'));
  } else if (a === 'outlook-login') {
    travar(el);
    if (!(await acao('outlook/login', {}))) el.disabled = false;
  } else if (a === 'outlook-cancelar') {
    await acao('outlook/cancelar', {});
  } else if (a === 'outlook-sair') {
    await acao('outlook/sair', {}, 'Você saiu da conta.');
  } else if (a === 'outlook-esquecer') {
    await acao('outlook/esquecer', {}, 'ID do aplicativo apagado');
  } else if (a === 'google-escolher') {  // uma lista, o Resumo do mês ou um bloco: o mesmo toque põe e tira
    await acao('google/escolher', { chave: el.dataset.v, on: !el.classList.contains('on'), nome: el.dataset.nome || '' });
  } else if (a === 'google-atualizar') {
    await acao('google/atualizar', {});
  } else if (a === 'google-sair') {
    await acao('google/sair', {}, `Você saiu da conta.${S.e.google.ligado ? ' As planilhas continuam no Drive.' : ''}`);
  } else if (a === 'emails-ligar') {  // Os E-mails do governo
    const on = !!(S.e.emails || {}).on;
    await acao('emails/mudar', { on: !on }, on ? 'E-mails do governo desligados' : 'E-mails do governo ligados');
  } else if (a === 'emails-de') {  // o mesmo toque põe e tira; o endereço tirado some da tela, e o Desfazer o traz de volta
    const v = el.dataset.v, marca = !el.classList.contains('on');
    if (await acao('emails/mudar', { remetente: v, marca }) && !marca && v !== 'gov.br') toast(`Sem os e-mails de ${v}`, { rotulo: 'Desfazer', fazer: () => acao('emails/mudar', { remetente: v, marca: true }) });
  } else if (a === 'emails-outro') {
    S.outro.gov = !S.outro.gov; render();
    const i = $('#f-gov-de'); if (i) i.focus({ preventScroll: true });
  } else if (a === 'emails-de-salvar') {
    const i = $('#f-gov-de');
    if (!i.value.trim()) { recusar(i); toast('Escreva um endereço, ou só o que vem depois do @.'); return; }
    if (await acao('emails/mudar', { remetente: i.value, marca: true })) { delete S.outro.gov; delete S.form['gov-de']; render(); } else recusar(i);
  } else if (a === 'agenda-ligar') {  // Os Compromissos por e-mail
    const on = S.e.emails.agenda_on;
    await acao('emails/mudar', { agenda_on: !on }, on ? 'Compromissos por e-mail desligados' : 'Compromissos por e-mail ligados');
  } else if (a === 'agenda-de') {
    const v = el.dataset.v;
    if (await acao('emails/mudar', { agenda: v, marca: false })) toast(`Sem os compromissos de ${v}`, { rotulo: 'Desfazer', fazer: () => acao('emails/mudar', { agenda: v, marca: true }) });
  } else if (a === 'agenda-outro') {
    S.outro.agenda = !S.outro.agenda; render();
    const i = $('#f-agenda-de'); if (i) i.focus({ preventScroll: true });
  } else if (a === 'agenda-de-salvar') {
    const i = $('#f-agenda-de');
    if (!i.value.trim()) { recusar(i); toast('Escreva um endereço, ou só o que vem depois do @.'); return; }
    if (await acao('emails/mudar', { agenda: i.value, marca: true })) { delete S.outro.agenda; delete S.form['agenda-de']; render(); } else recusar(i);
  } else if (a === 'entregas-ligar') {  // As Encomendas por e-mail
    const on = S.e.emails.entregas_on;
    S.enc = null;
    await acao('emails/mudar', { entregas_on: !on }, on ? 'Encomendas por e-mail desligadas' : 'Encomendas por e-mail ligadas');
  } else if (a === 'entregas-de') {
    const v = el.dataset.v, marca = !S.e.emails.entregas.includes(v);
    if (!marca && Array.isArray(S.lojasG) && !S.lojasG.some(x => x.dominio === v)) S.lojasG.push({ dominio: v });  // a que saiu fica à vista, apagada
    if (await acao('emails/mudar', { entregas: v, marca }) && !marca) toast(`Sem as encomendas de ${v}`, { rotulo: 'Desfazer', fazer: () => acao('emails/mudar', { entregas: v, marca: true }) });
  } else if (a === 'entregas-outro') {
    S.outro.entregas = !S.outro.entregas; render();
    const i = $('#f-entregas-de'); if (i) i.focus({ preventScroll: true });
  } else if (a === 'entregas-de-salvar') {
    const i = $('#f-entregas-de');
    if (!i.value.trim()) { recusar(i); toast('Escreva um endereço, ou só o que vem depois do @.'); return; }
    if (await acao('emails/mudar', { entregas: i.value, marca: true })) { delete S.outro.entregas; delete S.form['entregas-de']; render(); } else recusar(i);
  } else if (a === 'entregas-lojas') {
    const antes = S.lojasG;
    S.lojasG = 'lendo'; render();
    try { S.lojasG = (await api.post('emails/lojas', {})).lojas; } catch (err) { S.lojasG = antes; toast(err.message); }
    render();
  } else if (a === 'emails-pessoa') {
    await poeTira(el.dataset.v, () => S.e.emails.recebe, recebe => acao('emails/mudar', { recebe }));
  } else if (a === 'emails-conferir') {
    await acao('emails/conferir', {});
  } else if (a === 'gov-pede') {  // os botões de um e-mail: primeiro, a pergunta
    const id = el.dataset.v, onde = el.dataset.onde;
    govNoLugar(id, () => { S.govPede = { id, onde, por: el.getAttribute('aria-pressed') !== 'true' }; render(); });
  } else if (a === 'gov-nao') {
    govNoLugar(el.dataset.v, () => { S.govPede = null; render(); });
  } else if (a === 'gov-sim') {
    const P = S.govPede;
    govNoLugar(P.id, () => { P.indo = true; render(); });
    const r = await govMandar('fazer', { id: P.id, onde: P.onde, por: P.por });
    if (r) toast(r.dito);
  } else if (a === 'gov-dispensar') {
    const id = el.dataset.v;
    if (await govMandar('dispensar', { id })) toast('E-mail dispensado', { rotulo: 'Desfazer', fazer: () => govMandar('dispensar', { id, on: false }) });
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
    if (!(await acao('notebook/concluir', { endereco: v }, 'Gemini Notebook conectado'))) el.disabled = false;
  } else if (a === 'nb-esquecer') {
    await acao('notebook/esquecer', {}, 'Cliente apagado');
  } else if (a === 'nb-lista') {
    travar(el);
    try { S.nbLista = (await pedir('notebook/notebooks')).notebooks; S.nbNegou = false; }
    catch (err) { S.nbNegou = /API do Gemini Notebook/.test(err.message); toast(err.message); }  // Os passos, com o link
    el.disabled = false;
    render();
  } else if (a === 'nb-escolher') {
    if (await acao('notebook/escolher', { id: el.dataset.v }, 'Notebook escolhido')) { S.nbLista = null; render(); }
  } else if (a === 'nb-criar') {
    travar(el);
    if (await acao('notebook/criar', { nome: el.dataset.v || 'Casa' }, `Notebook «${el.dataset.v || 'Casa'}» criado`)) { S.nbLista = null; render(); } else el.disabled = false;
  } else if (a === 'nb-enviar') {
    const k = el.dataset.v, on = !!(S.e.notebook && S.e.notebook.enviar && S.e.notebook.enviar[k]);
    await acao('notebook/enviar', { item: k, on: !on });
  } else if (a === 'nb-desconectar') {
    S.nbLista = null;
    await acao('notebook/desconectar', {}, 'Gemini Notebook desconectado');
  } else return cliqueJanelas(a, el, ev);
}
