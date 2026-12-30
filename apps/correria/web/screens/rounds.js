/* As rondas: a tela e o editor. */
import { alca } from "../api/server.js";
import { rdAppsFechados } from "../components/fields.js";
import { ic } from "../components/icons.js";
import { FALTOU, LIGAR_APPS, cardDeNovo } from "../components/news-badge.js";
import { bqAttr, campoBusca } from "../components/search.js";
import { sigEd } from "../components/window.js";
import { abrirTela } from "../core/navigation.js";
import { S } from "../core/state.js";
import { cab, dobrarTudoB, dobrarTudoBt, rotulo, tituloLinha } from "../core/theme.js";
import { attrs, html, keyedRow, keyedRows, live, nothing, pedacos, valorVivo } from "../shared/lit.js";
import { comAddAqui } from "./add-menu.js";
import { icApp } from "./home.js";
import { topoTela } from "./more.js";
import { apagarPe, confirma } from "./settings-data.js";
import { HORAS, RONDA_DIAS, carregarRondas, digitado, quemRecebe } from "./settings-messages.js";

export function abrirEditor(id) {
  const r = id && S.editor ? S.editor.rondas.find(x => x.id === id) : null;
  S.ed = r ? { id: r.id, nome: r.nome, resumo: r.resumo || '', onde: r.onde, minha: r.minha, mudada: r.mudada, etapas: r.etapas.map(e => ({ ...e })), add: false }
    : { id: '', nome: '', resumo: '', onde: false, minha: true, mudada: false, etapas: [], add: true };
  S.ed.orig = sigEd(S.ed);  // O que era, para perguntar antes de fechar sem salvar
  S.confirma = '';
  abrirTela('ronda-editor');
}
const nomeEtapa = e => `${e.app} · ${e.grupo && e.grupo !== e.app ? e.grupo + ': ' : ''}${e.titulo}`;
/* O Quando perguntar de cada etapa de uma ronda por cômodo, com a mesma regra do rondas.quando_regra. Quem decide é o servidor; aqui é
   só para mostrar, embaixo do campo, o que foi entendido. */
export const semAcento = t => String(t || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').split(/\s+/).filter(Boolean).join(' ');
// As palavras em qualquer ordem («chave casa» acha «Chave da casa»), como nos outros apps; txt e q já sem acento nem maiúscula
export const temTudo = (txt, q) => q.split(' ').every(p => txt.includes(p));
const NEGA_RE = /(^|[^a-z0-9])(nao|nunca|menos|exceto|sem|fora|pular|pule|tirar|tire)(?![a-z0-9])/;
function quandoRegra(texto, comodos) {
  let t = ` ${semAcento(texto)} `;
  const achados = [];
  [...new Set((comodos || []).filter(c => semAcento(c)))].sort((a, b) => semAcento(b).length - semAcento(a).length || (a < b ? -1 : 1)).forEach(c => {
    const alvo = new RegExp('(^|[^a-z0-9])' + semAcento(c).replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '(?![a-z0-9])', 'g');
    if (alvo.test(t)) { achados.push(c); t = t.replace(alvo, '$1 '); }
  });
  if (!achados.length) return null;
  const ordem = (comodos || []).filter(c => achados.includes(c));
  return NEGA_RE.test(semAcento(texto)) ? { fora: ordem } : { so: ordem };
}
export function quandoDiz(texto, comodos) {
  if (!String(texto || '').trim()) return '';
  const r = quandoRegra(texto, comodos);
  return !r ? 'Nenhum cômodo reconhecido.' : r.fora ? `Não pergunta em: ${r.fora.join(', ')}.` : `Só pergunta em: ${r.so.join(', ')}.`;
}
/* Cada etapa da ronda é uma linha que abre os campos no toque: o roteiro inteiro fica à vista e curto para arrastar. A que o Salvar
   recusa abre sozinha (erroEtapa: o campo que falta); a pergunta em branco de uma etapa pronta é a da pronta. */
const perguntaDe = e => String(e.pergunta || '').trim() || (((S.editor || {}).catalogo || []).find(c => c.de === e.de) || {}).pergunta || '';
export function erroEtapa(e, ed) {
  const p = perguntaDe(e);
  if (p.length < 5 || !p.endsWith('?') || p.split('?').length !== 2) return 'p';
  return ed.onde && String(e.quando || '').trim() && !quandoRegra(e.quando, S.editor.comodos) ? 'q' : '';
}
export function telaEditor(naJanela) {
  const ed = S.ed, E = S.editor;
  if (!ed || !E) return naJanela ? html`<p class="vazio">Carregando…</p>` : html`${topoTela('Editar ronda', 'Rondas')}<section class="card"><p class="vazio">Carregando…</p></section>`;
  // As etapas de um app desligado ficam guardadas na ronda, sem aparecer; o app ligado de novo, elas voltam
  const av = E.avancado, vis = ed.etapas.map((e, i) => i).filter(i => ed.etapas[i].ligada !== false), n = vis.length;
  const etapas = keyedRows(vis.map(i => [ed.etapas[i], i]).map(([e, i]) => keyedRow(e, html`<li class="rd-etapa" data-ordem="${i}" ${attrs(bqAttr('etapas', nomeEtapa(e), e.pergunta || '', e.quando || ''))}>
        <div class="rd-cab"><button type="button" class="ch-ed-h ch-ed-dobra" id="rd-e-${i}" data-a="rd-etapa" data-i="${i}" aria-expanded="${!!e.aberta}">${ic(icApp(e.app), 'ic-s')}<span><b>${nomeEtapa(e)}</b>${e.aberta ? '' : html`<small>${perguntaDe(e) || 'Falta a pergunta.'}</small>${ed.onde && e.quando ? html`<small>${quandoDiz(e.quando, E.comodos)}</small>` : ''}`}</span><span class="dobra-ic" aria-hidden="true">${ic('chev', 'ic-s')}</span></button>
          ${n > 1 ? alca('rd', nomeEtapa(e)) : ''}
          <button class="bt-icone" data-a="rd-tira" data-i="${i}" tabindex="-1" aria-label="Tirar da ronda">${ic('trash', 'ic-s')}</button></div>
        ${!e.aberta ? '' : html`<div class="campo">${rotulo('rd-p-' + i, 'chat', 'Pergunta')}<textarea id="rd-p-${i}" class="inp umalinha" rows="1" maxlength="${E.max.pergunta}" data-rd-p="${i}" .value=${valorVivo(e.pergunta)}></textarea></div>
        ${ed.onde ? html`<div class="campo">${rotulo('rd-q-' + i, 'casa', 'Quando perguntar')}<textarea id="rd-q-${i}" class="inp umalinha" rows="1" maxlength="${E.max.quando || 160}" data-rd-q="${i}" placeholder="Sempre" .value=${valorVivo(e.quando || '')}></textarea>
          <small class="dica rd-q-diz" data-rd-diz="${i}" .textContent=${live(quandoDiz(e.quando, E.comodos))}></small></div>` : ''}
        ${av ? html`<div class="campo">${rotulo('rd-l-' + i, 'book', 'O que a IA lê')}<textarea id="rd-l-${i}" class="inp" rows="2" maxlength="${E.max.pedido}" data-rd-l="${i}" placeholder="${e.ferramenta ? 'O que a IA deve contar' : 'Em branco: o mesmo da etapa pronta'}" .value=${valorVivo(e.pedido || '')}></textarea></div>` : ''}`}</li>`)));
  // Só as etapas que valem agora (o app ligado e a opção ligada nele)
  const porApp = {};  // um laço, não o Object.groupBy: num WebView antigo ele não existe, e a tela ficaria em branco
  for (const c of E.catalogo) if (c.ligada) (porApp[c.nome_app] ||= []).push(c);
  // Cada app é um grupo que fecha pelo nome (o aparelho lembra); a busca filtra as etapas de todos, também dos fechados
  const appsF = rdAppsFechados();
  const catalogo = Object.keys(porApp).length ? pedacos(Object.keys(porApp).map(app => html`<div class="rd-app${appsF.has(app) ? ' fechado' : ''}" data-bq-grupo="catalogo">
        <button type="button" class="rd-app-h" data-a="rd-app-dobra" tabindex="-1" data-v="${app}" aria-expanded="${!appsF.has(app)}"><span class="rd-app-ic">${ic(icApp(app), 'ic-s')}</span><b>${app}</b><small>${porApp[app].length}</small><span class="dobra-ic" aria-hidden="true">${ic('chev', 'ic-s')}</span></button>
        <div class="rd-app-lista sub-op"><div class="sub-box rd-lista">${porApp[app].map(c => (on => html`<button class="btn out rd-pronta${on ? ' na-ronda' : ''}" data-resultado data-a="rd-add" data-v="${c.de}" aria-pressed="${on}" ${attrs(bqAttr('catalogo', app, c.grupo, c.titulo, c.pergunta))}>${ic(on ? 'check' : 'plus', 'ic-s')}<span>${c.grupo}: ${c.titulo}<small>${c.pergunta}</small></span></button>`)(ed.etapas.some(x => x.de === c.de)))}</div></div></div>`)) : html`<p class="vazio">Nenhum módulo ligado.</p>`;
  // Um grupo como os dos apps
  const LIVRE = ' livre', livreF = appsF.has(LIVRE);
  const livre = av ? html`<div class="rd-app rd-livre${livreF ? ' fechado' : ''}">
        <button type="button" class="rd-app-h" data-a="rd-app-dobra" tabindex="-1" data-v="${LIVRE}" aria-expanded="${!livreF}"><span class="rd-app-ic">${ic('sparkles', 'ic-s')}</span><b>Etapa livre</b><span class="dobra-ic" aria-hidden="true">${ic('chev', 'ic-s')}</span></button>
        <div class="rd-app-lista sub-op"><div class="sub-box">${E.leituras.length ? html`<div class="campo">${rotulo('rd-livre', 'book', 'O que a IA lê')}<select id="rd-livre" class="inp" aria-label="O que a IA lê">${E.leituras.map(f => html`<option value="${f.id}">${f.nome_app} · ${f.titulo}</option>`)}</select></div>
          <div class="dados-acoes"><button class="btn nova" data-a="rd-add-livre">${ic('plus', 'ic-s')}Adicionar etapa livre</button></div>` : html`<p class="vazio">Nenhum módulo ligado.</p>`}</div></div></div>` : '';
  const fim = S.confirma === 'rd-fim'
    ? confirma('rd-apagar', ed.mudada ? 'Voltar esta ronda ao que era?' : 'Apagar esta ronda?', ed.mudada ? 'rotate-ccw' : 'trash', ed.mudada ? 'Voltar ao original' : 'Apagar')
    // O Apagar é só a lixeira, à esquerda do Salvar (o apagarPe); O Voltar ao original, que não apaga, fica antes do pé, com o nome
    : html`${ed.erro ? html`<div class="status erro rd-erro" role="alert"><span>${ed.erro}</span></div>` : ''}<div class="dados-acoes${ed.id && ed.minha && !ed.mudada ? ' pe-apagar' : ed.id ? '' : ' dois outro-pe'}">${ed.id && ed.minha && !ed.mudada ? apagarPe('rd-fim', 'Apagar ronda') : ''}${ed.id ? '' : html`<button class="btn out outro" data-a="rd-outro">${ic('plus', 'ic-s')}Adicionar e abrir outro</button>`}<button class="btn pri" data-a="rd-salvar">${ed.id ? html`${ic('check', 'ic-s')}Salvar` : html`${ic('plus', 'ic-s')}Adicionar`}</button></div>`;
  return html`${naJanela ? '' : topoTela(ed.id ? 'Editar ronda' : 'Nova ronda', 'Rondas')}
      <section class="card" id="rd-ronda">
        <div class="campo">${rotulo('rd-nome', 'pencil', 'Nome')}<textarea id="rd-nome" class="inp umalinha" rows="1" maxlength="40" aria-required="true" aria-invalid=${ed.falta ? 'true' : nothing} placeholder="Ronda da garagem" .value=${valorVivo(ed.nome)}></textarea></div>
        <div class="campo">${rotulo('rd-objetivo', 'info', 'Objetivo')}<textarea id="rd-objetivo" class="inp umalinha" rows="1" maxlength="200" placeholder="Para que serve esta ronda" .value=${valorVivo(ed.resumo || '')}></textarea></div></section>
      <section class="card" id="rd-etapas">${cab('layers', `Etapas${n ? ` (${n})` : ''}`)}
        ${n > 1 ? campoBusca('etapas', 'Procurar etapa', dobrarTudoB('.rd-cab > [aria-expanded]', '#rd-etapas')) : ''}
        <ul class="rd-etapas" data-resultados>${etapas || html`<li class="vazio">Nenhuma etapa.</li>`}</ul>
        ${ed.add ? '' : html`<div class="dados-acoes"><button class="btn nova" data-a="rd-abrir-add">${ic('plus', 'ic-s')}Adicionar etapa</button></div>`}</section>
      ${ed.add ? html`<section class="card" id="rd-catalogo">${cab('plus', 'Adicionar etapa')}${Object.keys(porApp).length ? campoBusca('catalogo', 'Procurar etapa pronta', dobrarTudoB('.rd-app-h', '#rd-catalogo')) : ''}<div data-resultados>${catalogo}${livre}</div></section>` : ''}
      ${/* Fechado, o título diz as ligadas */ ''}<section class="card" id="rd-opcoes">${cab('toggle', html`Opções<span class="fl-val"> · ${ed.onde ? 'Por cômodo' : 'Nenhuma'}</span>`, '', 'rd-opcoes')}
        <div class="linha-sw"><div>${tituloLinha('door-open', 'Por cômodo')}<span>A ronda passa cômodo por cômodo: você escolhe qual ao começar.</span></div>
          <button class="sw${ed.onde ? ' on' : ''}" data-a="rd-onde" role="switch" aria-checked="${!!ed.onde}" aria-label="Por cômodo"></button></div></section>
      ${ed.id && ed.mudada ? html`<div class="dados-acoes rd-fim"><button class="btn out" data-a="dados-pedir" data-v="rd-fim" ?disabled=${S.confirma === 'rd-fim'}>${ic('rotate-ccw', 'ic-s')}Voltar ao original</button></div>` : ''}
      <div class="jn-pe" id="rd-acoes">${fim}</div>`;  // Os botões soltos no fim, como nos outros apps; Presos no fim da janela
}
export function telaRondas(e) {
  const R = e.rondas || {}, L = S.rondas;
  // Cada cartão tem a chave do aviso e o prazo dela; o cartão Aviso fica com o que vale para todas (o horário, quem recebe e o Testar)
  const prazos = R.prazos || {};
  const aviso = r => {
    const d = prazos[r.id] || 0, on = d > 0, outro = on && (S.rondaOutro === r.id || !RONDA_DIAS.includes(d));
    const chip = (v, txt, ligado, icone) => html`<button role="radio" aria-checked="${ligado}" class="chip${ligado ? ' on' : ''}" data-a="ronda-dias" data-r="${r.id}" data-v="${v}">${ic(icone, 'ic-s')}${txt}</button>`;
    const nome = r.sem_onde ? 'Lembrar desta ronda' : 'Lembrar de cada cômodo';
    return html`<div class="linha-sw ronda-av"><div>${tituloLinha('bell', nome)}<span>Avisa quando passa do prazo.</span></div>
          <button class="sw${on ? ' on' : ''}" data-a="ronda-aviso" data-r="${r.id}" role="switch" aria-checked="${on}" aria-label="${nome}"></button></div>
        ${on ? html`<div class="sub-op"><div class="sub-box"><div class="campo">${tituloLinha('calendar', 'Há mais de')}
          <div class="chips-tempo" role="radiogroup" aria-label="Há mais de">${RONDA_DIAS.map(n => chip(n, n + ' dias', !outro && d === n, 'calendar'))}${chip('outro', 'Outro', !!outro, 'pencil')}</div>
          ${outro ? html`<div class="ch-ed-nova ronda-outro"><input id="ronda-outro-${r.id}" class="inp" type="text" inputmode="numeric" data-digitos maxlength="3" autocomplete="off" aria-label="Dias" placeholder="Dias" .value=${valorVivo(digitado(`ronda-outro-${r.id}`, RONDA_DIAS.includes(d) ? '' : d))}>
            <button class="btn pri" data-a="ronda-outro" data-r="${r.id}">${ic('check', 'ic-s')}Salvar</button></div>` : ''}</div></div></div>` : ''}`;
  };
  const cartoes = !L ? html`<section class="card"><p class="sr-only">Carregando…</p><div class="skeleton" aria-busy="true" aria-hidden="true"><div class="skel-bar" style="width:48%"></div><div class="skel-bar" style="width:88%"></div></div></section>`
    : !L.length && FALTOU.rondas ? cardDeNovo('rondas', 'Não consegui abrir as rondas. ')
    : !L.length ? html`<section class="card"><p class="vazio">Nenhuma ronda disponível. ${LIGAR_APPS}</p></section>`
    : keyedRows(L.map(r => keyedRow(r.id, html`<section class="card ronda-card" id="ronda-${r.id}" ${attrs(bqAttr('rondas', r.nome, r.resumo || '', r.etapas.map(x => `${x.grupo} ${x.titulo || ''}`).join(' ')))}>${cab('ronda', r.nome)}
          ${r.resumo ? html`<p class="lead">${r.resumo}</p>` : ''}
          <p class="ronda-grupos">${[...new Set(r.etapas.map(x => x.grupo))].join(' › ')} · ${r.etapas.length} ${r.etapas.length === 1 ? 'pergunta' : 'perguntas'}</p>
          <div class="dados-acoes"><button class="btn out" data-resultado data-a="rd-editar" data-v="${r.id}">${ic('pencil', 'ic-s')}Editar</button></div>
          ${r.livre ? '' : aviso(r)}</section>`)));
  // Criar uma ronda (o modo avançado foi para Configurações › Opções): a Nova ronda no fim da lista, com contorno: com o Adicionar do alto
  // à vista, só com a lista vazia (carregando, nada)
  const suas = (!L || L.length) && comAddAqui(e) ? '' : html`<div class="dados-acoes nova-fim" id="ronda-suas"><button class="btn nova" data-a="rd-editar" data-v="">${ic('plus', 'ic-s')}Nova ronda</button></div>`;
  // O campo no alto filtra os cartões pelo nome, o objetivo e as etapas
  return html`${topoTela('Rondas', 'Mais')}
      ${L && L.length > 1 ? campoBusca('rondas', 'Procurar ronda', dobrarTudoB('.card > .rot')) : dobrarTudoBt('.card > .rot')}
      ${L && L.length ? html`<div class="ronda-cols" data-resultados>${cartoes}</div>` : cartoes}
      ${suas}`;
}
// Em Configurações › Opções, o cartão Rondas: o Modo avançado, o aviso (o que vale para todas: o horário, quem recebe e o Testar; a chave e o prazo
// de cada uma ficam no cartão dela, em Mais › Rondas) e as Últimas rondas, recolhidas
/* O Resumo do dia e o da semana no celular (a IA lê os apps no horário); desligados de início */
export function cardResumo(e) {
  if (!e.apps.length) return '';
  if (S.rondas == null && !S.rondasPedidas) { S.rondasPedidas = true; carregarRondas(); }
  const R = e.resumo || {}, on = !!(R.dia || R.semana);
  return html`<section class="card" id="resumo">${cab('sun', 'Resumo')}
      <div class="linha-sw"><div>${tituloLinha('sun', 'Resumo do dia')}<span>Todo dia, no celular: a agenda, as tarefas, as contas, o tempo e o que foge do costume.</span></div>
        <button class="sw${R.dia ? ' on' : ''}" data-a="resumo-dia" role="switch" aria-checked="${!!R.dia}" aria-label="Resumo do dia"></button></div>
      <div class="linha-sw"><div>${tituloLinha('calendar', 'Resumo da semana')}<span>Aos domingos: os gastos, o que ficou parado e a semana que vem.</span></div>
        <button class="sw${R.semana ? ' on' : ''}" data-a="resumo-semana" role="switch" aria-checked="${!!R.semana}" aria-label="Resumo da semana"></button></div>
      ${on ? html`<div class="sub-op"><div class="sub-box" id="resumo-aviso">
        <div class="campo">${rotulo('resumo-hora', 'clock', 'Horário')}<select id="resumo-hora" class="inp" data-resumo-hora aria-label="Horário do resumo">${HORAS.map(h => html`<option value="${h}" .selected=${live(h === R.hora)}>${h}</option>`)}</select></div>
        ${quemRecebe(R, 'resumo-pessoa', 'resumo-testar')}</div></div>` : ''}
    </section>`;
}
