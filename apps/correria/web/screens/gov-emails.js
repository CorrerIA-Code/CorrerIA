/* Os e-mails do governo. */
import { api, mudou, pedir } from "../api/server.js";
import { maiuscula } from "../components/ai-usage.js";
import { ic } from "../components/icons.js";
import { FALTOU, veio } from "../components/news-badge.js";
import { campoBusca } from "../components/search.js";
import { render } from "../core/render.js";
import { S, lateral } from "../core/state.js";
import { cab, dobrarTudoB, rotulo, tituloLinha } from "../core/theme.js";
import { site } from "../shared/ai-usage.js";
import { administra } from "../shared/home-assistant.js";
import { semPular } from "../shared/keep-scroll.js";
import { html, live, nothing, pedacos, renderInto, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { juntarE } from "./boards.js";
import { procCorpo, quandoG } from "./find-things.js";
import { SAIR_G, contaG, loginGoogle, permitirG } from "./google-outlook.js";
import { diaBR, topoTela } from "./more.js";
import { isTrackingOn } from "./parcel-tracking.js";
import { iaOn } from "./rounds-ask.js";
import { HORAS, carregarRondas, escolhaTempo, quemRecebe } from "./settings-messages.js";

/* O quadro dos E-mails do governo: de quem, de quanto em quanto tempo e quem recebe. O que a tela promete é o que existe: a multa e a Carteira de
   Trabalho não mandam e-mail. O login fica aqui só com as planilhas desligadas */
export function emailsGov(e) {
  const g = e.google, m = e.emails, so = !g.ligado, outro = !!S.outro.gov;
  const topo = html`<p class="lead">O pedágio eletrônico avisa por e-mail. A multa e a Carteira de Trabalho avisam pelo aplicativo.</p>`;
  if (!g.conta.conectado) return pedacos([topo, so ? loginGoogle(e) : html`<div class="status manual">Falta entrar com o Google</div>`]);
  if (!m.permitido) return pedacos([topo, permitirG(e, 'emails')]);
  if (S.rondas == null && !S.rondasPedidas) { S.rondasPedidas = true; carregarRondas(); }  // traz também as pessoas da casa
  const chip = (on, v, icone, nome) => html`<button class="chip${on ? ' on' : ''}" data-a="emails-de" data-v="${v}" aria-pressed="${on}">${ic(icone, 'ic-s')}${nome}</button>`;
  // Os remetentes dos compromissos, no mesmo quadro: a conta, o Conferir a cada e o Quem recebe são os de cima
  const agenda = () => {
    const falta = { ia: 'Precisa da IA ligada.', cronologia: 'Precisa do CronologIA ligado aqui.' }[m.agenda_falta], on = m.agenda_on && !falta, tem = m.agenda.length > 0, novo = !!S.outro.agenda || !tem;
    return html`<div class="linha-sw" id="agenda-chave"><div>${tituloLinha('calendar-plus', 'Compromissos por e-\u2060mail')}<span>${falta || 'A passagem, a consulta ou o ingresso chegou: o celular pergunta se põe na agenda.'}</span></div>
          <button class="sw${on ? ' on' : ''}" data-a="agenda-ligar" role="switch" aria-checked="${on}" aria-label="Compromissos por e-mail" ?disabled=${falta}></button></div>
        ${on ? html`<div class="campo" id="agenda-de">${tituloLinha('plane', 'De quem são os compromissos')}
          ${tem ? html`<div class="chips-tempo um" role="group" aria-label="De quem são os compromissos">${m.agenda.map(r => html`<button class="chip on" data-a="agenda-de" data-v="${r}" aria-pressed="true">${ic('mail', 'ic-s')}${r}</button>`)}
            <button class="chip${novo ? ' on' : ''}" data-a="agenda-outro" aria-expanded="${novo}">${ic('pencil', 'ic-s')}Outro</button></div>` : ''}
          ${novo ? html`<div class="ch-ed-nova ronda-outro"><input id="f-agenda-de" class="inp" type="text" inputmode="email" data-f="agenda-de" .value=${valorVivo(S.form['agenda-de'] || '')} maxlength="190" autocomplete="off" autocapitalize="none" spellcheck="false" aria-label="Endereço" placeholder="Endereço">
            <button class="btn pri" id="agenda-de-ok" data-a="agenda-de-salvar">${ic('check', 'ic-s')}Salvar</button></div>` : ''}
          ${novo ? html`<span class="dica">${tem ? '' : 'O da companhia aérea, da clínica ou da loja de ingressos. '}Um endereço, ou só o que vem depois do @.</span>` : ''}</div>` : ''}`;
  };
  /* As lojas de onde vêm as encomendas, no mesmo quadro. O Procurar lojas mostra, apagadas, as que já mandaram um e-mail de pedido (S.lojasG: null,
     'lendo' ou a lista) */
  const entregas = () => {
    const on = m.entregas_on, quiet = m.lojas_mudas || [], L = S.lojasG, lendo = L === 'lendo', outra = !!S.outro.entregas;
    const achadas = Array.isArray(L) ? L.map(x => x.dominio).filter(d => !m.entregas.includes(d)) : [];
    const loja = (r, sim) => html`<button class="chip${sim ? ' on' : ''}" data-a="entregas-de" data-v="${r}" aria-pressed="${sim}">${ic('cart', 'ic-s')}${r}</button>`;
    return html`<div class="linha-sw" id="entregas-chave"><div>${tituloLinha('package', 'Encomendas por e-\u2060mail')}<span>O que chega hoje e o que está a caminho, pelos e-mails das lojas.</span></div>
          <button class="sw${on ? ' on' : ''}" data-a="entregas-ligar" role="switch" aria-checked="${!!on}" aria-label="Encomendas por e-mail"></button></div>
        ${on ? html`<div class="campo" id="entregas-de">${tituloLinha('cart', 'De quais lojas')}
          <div class="chips-tempo um" role="group" aria-label="De quais lojas">${m.entregas.map(r => loja(r, true))}${achadas.map(r => loja(r, false))}
            <button class="chip${outra ? ' on' : ''}" data-a="entregas-outro" aria-expanded="${outra}">${ic('pencil', 'ic-s')}Outro</button></div>
          ${outra ? html`<div class="ch-ed-nova ronda-outro"><input id="f-entregas-de" class="inp" type="text" inputmode="email" data-f="entregas-de" .value=${valorVivo(S.form['entregas-de'] || '')} maxlength="190" autocomplete="off" autocapitalize="none" spellcheck="false" aria-label="Endereço" placeholder="Endereço">
            <button class="btn pri" id="entregas-de-ok" data-a="entregas-de-salvar">${ic('check', 'ic-s')}Salvar</button></div>` : ''}
          ${outra ? html`<span class="dica">Um endereço, ou só o que vem depois do @.</span>` : Array.isArray(L) && !achadas.length ? html`<span class="dica">Nenhuma outra loja nos e-mails dos últimos 3 meses.</span>` : ''}
          ${quiet.length ? html`<span class="dica" id="lojas-mudas">Os últimos e-mails de ${juntarE(quiet)} não falam de encomenda com nenhuma frase conhecida. Ligue a IA para ela ler, ou acompanhe pelo código em Rastreio de encomendas.</span>` : ''}
          <button class="btn out op-testar" id="entregas-lojas" data-a="entregas-lojas" ?disabled=${lendo}>${ic('busca', 'ic-s')}${lendo ? 'Procurando…' : 'Procurar lojas no meu e-\u2060mail'}</button></div>
          <div class="campo">${rotulo('entregas-hora', 'clock', 'Avisar o que chega hoje')}<select id="entregas-hora" class="inp" data-entregas-hora aria-label="Avisar o que chega hoje"><option value="" .selected=${live(!m.entregas_hora)}>Não avisar</option>${HORAS.map(h => html`<option value="${h}" .selected=${live(h === m.entregas_hora)}>${h}</option>`)}</select><span class="dica">A lista fica em Mais › Encomendas.</span></div>` : ''}`;
  };
  const veio = m.novos ? `${m.novos} ${m.novos === 1 ? 'novo' : 'novos'}` : 'nada novo';
  return html`${topo}${so ? contaG(e) : ''}
      ${m.erro ? html`<div class="status erro"><span>${m.erro.texto}${m.erro.link ? html` ${site(m.erro.link[1], m.erro.link[0])}` : ''}</span></div>` : ''}
      <div class="campo">${tituloLinha('user', 'De quem')}
        <div class="chips-tempo um" role="group" aria-label="De quem">${chip(m.gov, 'gov.br', 'landmark', 'Todo endereço .gov.br')}${m.outros.map(r => chip(true, r, 'mail', r))}
          <button class="chip${outro ? ' on' : ''}" data-a="emails-outro" aria-expanded="${outro}">${ic('pencil', 'ic-s')}Outro</button></div>
        ${outro ? html`<div class="ch-ed-nova ronda-outro"><input id="f-gov-de" class="inp" type="text" inputmode="email" data-f="gov-de" .value=${valorVivo(S.form['gov-de'] || '')} maxlength="190" autocomplete="off" autocapitalize="none" spellcheck="false" aria-label="Endereço" placeholder="Endereço">
          <button class="btn pri" id="gov-de-ok" data-a="emails-de-salvar">${ic('check', 'ic-s')}Salvar</button></div>` : ''}
        <span class="dica">${outro ? 'Um endereço, ou só o que vem depois do @.' : m.remetentes.length ? 'O CorrerIA lê só os e-mails de quem está marcado.' : 'Escolha de quem são os e-mails.'}</span></div>
      <div class="campo">${tituloLinha('rotate-cw', 'Conferir a cada')}${escolhaTempo('gov_minutos')}${m.ultima ? html`<span class="dica" id="gov-ultima">Última vez: ${quandoG(m.ultima)}, ${veio}.</span>` : ''}</div>
      ${quemRecebe({ para: m.recebe }, 'emails-pessoa', 'emails-testar', 'Escolha quem recebe.')}
      ${agenda()}
      ${entregas()}
      <div class="dados-acoes${so && administra() ? ' dois' : ''}">${so && administra() ? SAIR_G : ''}<button class="btn out" data-a="emails-conferir" ?disabled=${m.lendo || !m.le || !m.recebe.length}>${ic('refresh', 'ic-s')}${m.lendo ? 'Conferindo…' : 'Conferir agora'}</button></div>`;
}
/* os botões de um e-mail, embaixo da mensagem dele na Conversa (ou do resumo dele nos Gráficos, com a IA desligada). O mesmo botão põe e
   tira. Antes, a pergunta no lugar dos botões, com o Não e o Sim: nada vai para outro app só com o primeiro toque */
const GOV_ONDE = { contas: { ic: 'wallet', por: 'Pôr nas contas', em: 'Nas contas', tirar: 'Tirar das contas' }, calendario: { ic: 'calendar-plus', por: 'Pôr no calendário', em: 'No calendário', tirar: 'Tirar do calendário' },
  agenda: { ic: 'calendar-plus', por: 'Pôr na agenda', em: 'Na agenda', tirar: 'Tirar da agenda' } };
const govQuando = x => `${diaBR(x.data)}${x.hora ? `, às ${x.hora}` : ', sem a hora'}`;
export const itensGov = e => ((e || {}).emails || {}).itens || [];
// «R$ 830,00, vence em 15/01/2027»; no prazo, «até 31/01/2027»
const govMais = x => [x.valor ? x.valor.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' }) : '', x.vencimento ? `${x.valor ? 'vence em' : 'até'} ${diaBR(x.vencimento)}` : ''].filter(Boolean).join(', ');
export function botoesGov(id) {
  const x = itensGov(S.e).find(i => i.id === id), P = S.govPede;
  if (!x) return '';
  if (P && P.id === id) {
    const O = GOV_ONDE[P.onde], t = html`<b>${x.titulo}</b>`, contas = P.onde === 'contas';
    const pergunta = P.onde === 'agenda' ? (P.por ? html`Pôr ${t} na agenda do CronologIA, em ${govQuando(x)}?` : html`Tirar ${t} da agenda do CronologIA?`)
      : !P.por ? html`Tirar ${t} ${contas ? 'das contas do GerencIA' : 'do calendário do CronologIA'}?`
      : contas ? html`Pôr ${t} nas contas do GerencIA: ${govMais(x)}${x.vencimento ? '' : ', com a data de hoje'}?` : html`Pôr ${t} no calendário do CronologIA, em ${diaBR(x.vencimento)}?`;
    return html`<div class="ch-outros"><span>${ic(O.ic, 'ic-s')}<span>${pergunta}</span></span>
        <button class="btn out" data-a="gov-nao" data-v="${id}" ?disabled=${P.indo}>${ic('x', 'ic-s')}Não</button><button class="btn pri" data-a="gov-sim" data-v="${id}" ?disabled=${P.indo}>${ic('check', 'ic-s')}${!P.indo ? 'Sim' : P.por ? 'Pondo…' : 'Tirando…'}</button></div>`;
  }
  const bts = x.botoes.map(k => { const O = GOV_ONDE[k], on = x.feito.includes(k); return html`<button class="btn out" data-a="gov-pede" data-v="${id}" data-onde="${k}" aria-pressed="${on}" aria-label=${on ? O.tirar : nothing} title=${on ? O.tirar : nothing}>${ic(on ? 'check' : O.ic, 'ic-s')}${on ? O.em : O.por}</button>`; });
  bts.push(html`<button class="btn out" data-a="gov-dispensar" data-v="${id}">${ic('x', 'ic-s')}Dispensar</button>`);
  return html`<div class="${bts.length > 1 ? 'ch-outros' : 'ch-desfazer'}">${bts}</div>`;
}
// a tela, ao ser redesenhada, vai para o fim da conversa: aqui, a mensagem tocada fica no mesmo lugar
export const govNoLugar = (id, fazer) => semPular(`[data-gov="${CSS.escape(id)}"]`, fazer);
export async function govMandar(rota, corpo) {
  let r = null;
  try { r = await api.post('emails/' + rota, corpo); } catch (err) { toast(err.message); }
  govNoLugar(corpo.id, () => { S.govPede = null; if (r) mudou(r); render(); });
  return r;
}
export function cardGov(e) {
  const L = iaOn(e) ? [] : itensGov(e);
  return L.length ? html`<section class="card" id="gov-emails">${cab('mail', 'E-mails do governo')}<ul class="zips">${L.map(x => html`<li data-gov="${x.id}"><span><b>${x.titulo}</b><small>${[x.de, diaBR(x.dia)].filter(Boolean).join(' · ')}</small>
        <small>${x.data ? [govQuando(x), x.local].filter(Boolean).join('. ') : [x.resumo, govMais(x) && maiuscula(govMais(x)) + '.', x.onde].filter(Boolean).join(' ')}</small></span><div class="dados-conf">${botoesGov(x.id)}</div></li>`)}</ul></section>` : '';
}
/* Mais › Encomendas, das lojas e do rastreio pelo código: o que chega hoje, o atrasado, o que está a caminho e o que chegou (fechado). Depois do Chegou, a janela que guarda o produto no
   InventarIA (S.enc: a lista; S.encG: a janela) */
export const comEncomendas = e => { const m = (e || {}).emails || {}; return !!(m.on && m.entregas_on) || isTrackingOn(e); };
export const carregarEncomendas = () => pedir('encomendas').then(r => { S.enc = r; veio('encomendas'); render(); }).catch(err => { FALTOU.encomendas = err; render(); });
export const ENC_GRUPOS = [['hoje', 'package', 'Chega hoje'], ['atrasada', 'hourglass', 'Atrasadas'], ['caminho', 'refresh', 'A caminho'], ['chegou', 'check', 'Chegaram']];
/* Um campo só, e cada app ligado responde no seu tempo, num cartão com o que achou. O toque abre no lugar certo do app. S.proc: {texto, vez, de:
   {app: a resposta}} */
export function telaProcurar(e) {
  return html`${topoTela('Procurar', lateral() ? '' : iaOn(e) ? 'Conversa' : 'Gráficos')}
      ${campoBusca('casa', 'Procurar na casa toda', dobrarTudoB('.card > .rot', '#proc-corpo'))}
      <div id="proc-corpo" class="proc" aria-live="polite" ${renderInto(procCorpo(e))}></div>`;
}
