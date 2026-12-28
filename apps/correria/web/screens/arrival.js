/* O que avisar na chegada e na saída. */
import { api, pedir } from "../api/server.js";
import { $, esc, ic } from "../components/icons.js";
import { FALTOU, deNovo, veio } from "../components/news-badge.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { rotulo, tituloLinha } from "../core/theme.js";
import { administra } from "../shared/home-assistant.js";
import { daCasa } from "../shared/house.js";
import { PALETA } from "../shared/palette.js";
import { recusar } from "../shared/refuse-field.js";
import { toast } from "../shared/toast.js";
import { juntarE } from "./boards.js";
import { DIAS_CHG } from "./program.js";
import { noCel } from "./settings-apps.js";
import { digitado } from "./settings-messages.js";

export const sigChg = x => JSON.stringify([x.pessoa, x.lugar, digitado('chg-ate', x.ate), x.dias, x.para, x.descansa]);
export function carregarChegadas() {
  return pedir('chegadas').then(r => { S.cheg = r; veio('cheg'); render(); }).catch(err => { FALTOU.cheg = err; render(); });
}
export function chegadaOpcoes() {
  if (!S.chegPedido) { S.chegPedido = true; carregarChegadas(); }
  const C = S.cheg, pode = administra();
  if (FALTOU.cheg) return deNovo('cheg');
  if (!C) return '<p class="vazio">Abrindo…</p>';
  const linha = x => `<li data-chegada="${esc(x.id)}"><span><b>${esc(x.nome)}</b><small>${esc(x.onde)} · ${esc(x.quando)}</small><small>Avisa ${esc(juntarE(x.recebe))}</small><small class="cheg-agora${x.agora.tem ? '' : ' erro'}">${esc(x.agora.texto)}</small></span>
      ${pode ? `<button class="bt-icone" data-a="chegada-editar" data-v="${esc(x.id)}" aria-label="Editar a chegada de ${esc(x.nome)}" title="Editar">${ic('nova', 'ic-s')}</button>` : ''}</li>`;
  const sem = [...new Set(C.lista.filter(x => !x.agora.tem).map(x => x.nome))];
  return `${C.lista.length ? `<ul class="zips">${C.lista.map(linha).join('')}</ul>` : '<p class="vazio">Nenhuma chegada.</p>'}
      ${sem.length ? `<p class="dica">${esc(juntarE(sem))}: o app não vê a localização. ${daCasa().ha ? 'Ligue-a no app do Home Assistant, no celular de cada um.' : noCel('Localização')}</p>` : ''}
      <div class="dados-acoes${C.lista.length && pode ? ' dois' : ''}">${C.lista.length ? `<button class="btn out" data-a="chegada-testar">${ic('bell', 'ic-s')}Testar no meu celular</button>` : ''}${pode ? `<button class="btn nova" data-a="chegada-nova">${ic('plus', 'ic-s')}Nova chegada</button>` : ''}</div>`;
}
export function abrirChegada(x) {
  delete S.num['chg-ate'];
  S.chg = x ? { id: x.id, pessoa: x.pessoa, lugar: x.lugar, ate: x.ate, dias: [...x.dias], para: [...x.para], descansa: x.descansa }
    : { id: '', pessoa: '', lugar: 'zone.home', ate: '', dias: [0, 1, 2, 3, 4], para: ((S.avisoPessoas || {}).pessoas || []).filter(p => p.eu).map(p => p.id), descansa: true };
  S.chg.orig = sigChg(S.chg);
  S.janela = 'chegada';
  render();
}
export function chegadaCorpo() {
  const X = S.chg, C = S.cheg || { pessoas: [], lugares: [] }, da = id => ((S.avisoPessoas || {}).pessoas || []).find(p => p.id === id) || {};
  const pessoa = (p, a, on, papel) => {
    const c = PALETA.find(k => k.id === da(p.id).cor);
    return `<button class="quem-p${on ? ' on' : ''}${c ? ' pcor' : ''}" data-a="${a}" data-v="${esc(p.id)}" ${papel}${c ? ` style="--c:${c.fill}"` : ''}>${c ? '<i class="pdot" aria-hidden="true"></i>' : ic('user', 'ic-s')}<b>${esc(p.nome)}</b></button>`;
  };
  const com = C.pessoas.filter(p => p.tem || p.id === X.pessoa), sem = C.pessoas.filter(p => !p.tem).map(p => p.nome);
  const chip = (acao, v, on, icone, nome, papel) => `<button class="chip${on ? ' on' : ''}" data-a="${acao}" data-v="${esc(v)}" ${papel}>${icone ? ic(icone, 'ic-s') : ''}${esc(nome)}</button>`;
  const mudo = C.pessoas.filter(p => X.para.includes(p.id) && p.id !== X.pessoa && da(p.id).celular === false).map(p => p.nome);
  const quem = C.pessoas.find(p => p.id === X.pessoa);
  return `<div class="campo" id="chg-pessoas">${tituloLinha('user', 'Pessoa')}${com.length ? `<div class="quem" role="radiogroup" aria-label="Pessoa">${com.map(p => pessoa(p, 'chg-pessoa', X.pessoa === p.id, `role="radio" aria-checked="${X.pessoa === p.id}"`)).join('')}</div>` : ''}
        ${sem.length ? `<span class="dica">${esc(juntarE(sem))}: sem localização. ${daCasa().ha ? 'Ligue o celular à pessoa no Home Assistant.' : noCel('Localização')}</span>` : ''}${quem ? `<span class="dica">O celular de ${esc(quem.nome)} recebe um aviso de que a chegada é acompanhada.</span>` : ''}</div>
      <div class="campo" id="chg-lugares">${tituloLinha('map-pin', 'Lugar')}<div class="chips-tempo" role="radiogroup" aria-label="Lugar">${C.lugares.map(z => chip('chg-lugar', z.id, X.lugar === z.id, z.id === 'zone.home' ? 'casa' : 'map-pin', z.nome, `role="radio" aria-checked="${X.lugar === z.id}"`)).join('')}</div>
        <span class="dica">Para pôr a escola ou o trabalho, ${daCasa().ha ? 'crie uma <a data-a="abrir-app" href="/config/zone" target="_top">zona no Home Assistant</a>' : 'crie o lugar em <b>Administrar o site › Lugares e tempo</b>'}.</span></div>
      <div class="campo" id="chg-hora">${rotulo('chg-ate', 'clock', 'Até que horas')}<input id="chg-ate" class="inp" type="text" inputmode="numeric" data-hora maxlength="5" autocomplete="off" placeholder="12:40" value="${digitado('chg-ate', X.ate)}">
        <span class="dica">A chegada conta a partir de 4 horas antes.</span></div>
      <div class="campo" id="chg-dias">${tituloLinha('calendar-days', 'Dias')}<div class="chips-tempo sete" data-sc-grade role="group" aria-label="Dias">${DIAS_CHG.map((n, i) => chip('chg-dia', i, X.dias.includes(i), '', n, `aria-pressed="${X.dias.includes(i)}"`)).join('')}</div></div>
      <div class="campo" id="chg-para">${tituloLinha('users', 'Quem recebe')}<div class="quem">${C.pessoas.filter(p => p.id !== X.pessoa).map(p => pessoa(p, 'chg-quem', X.para.includes(p.id), `aria-pressed="${X.para.includes(p.id)}"`)).join('')}</div>
        ${mudo.length ? `<span class="dica">Sem celular para ${esc(juntarE(mudo))}: ${daCasa().comoLigar}</span>` : ''}</div>
      ${C.agenda ? `<div class="linha-sw"><div>${tituloLinha('calendar', 'Descansar nos feriados e nas férias')}<span>Pela agenda do CronologIA, também no dia todo de recesso ou sem aula.</span></div>
        <button class="sw${X.descansa ? ' on' : ''}" data-a="chg-descansa" role="switch" aria-checked="${X.descansa}" aria-label="Descansar nos feriados e nas férias"></button></div>` : ''}
      <div class="jn-pe"><div class="dados-acoes${X.id ? ' pe-apagar' : ' dois outro-pe'}">${X.id ? `<button class="btn perigo so-ic" data-a="chegada-apagar" aria-label="Apagar chegada" title="Apagar chegada">${ic('trash', 'ic-s')}</button>` : `<button class="btn out outro" data-a="chegada-outro">${ic('plus', 'ic-s')}Adicionar e abrir outro</button>`}
        <button class="btn pri" data-a="chegada-salvar">${ic(X.id ? 'check' : 'plus', 'ic-s')}${X.id ? 'Salvar' : 'Adicionar'}</button></div></div>`;
}
export async function chegadaMudar(rota, corpo, dito, volta) {
  try {
    S.cheg = await api.post(`chegadas/${rota}`, corpo);
    if (S.e.avisos) S.e.avisos.chegada = { on: S.cheg.on };
    veio('cheg'); render();
    if (dito) toast(dito, volta ? { rotulo: 'Desfazer', fazer: volta } : undefined);
    return true;
  } catch (err) { toast(err.message); return false; }
}
export async function salvarChegada(outro) {
  const X = S.chg, ate = String(S.num['chg-ate'] == null ? X.ate : S.num['chg-ate']).trim(), hora = /^(\d{1,2}):?(\d{2})$/.exec(ate);
  if (!X.pessoa) { toast('Escolha a pessoa.'); return; }
  if (!hora || Number(hora[1]) > 23 || Number(hora[2]) > 59) { toast('Escreva até que horas, como 12:40.'); recusar($('#chg-ate')); return; }
  if (!X.dias.length) { toast('Escolha ao menos um dia.'); return; }
  if (!X.para.some(p => p !== X.pessoa)) { toast('Escolha quem recebe o aviso.'); return; }
  const { orig, ...v } = X, nome = ((S.cheg.pessoas.find(p => p.id === X.pessoa)) || {}).nome;
  v.ate = `${hora[1].padStart(2, '0')}:${hora[2]}`;
  if (!await chegadaMudar('salvar', v)) return;
  toast(outro ? 'Adicionado. Pode adicionar o próximo.' : X.id ? 'Chegada salva' : `A chegada de ${nome} avisa`);
  delete S.num['chg-ate'];
  if (outro) {  // o próximo costuma ser no mesmo lugar, na mesma hora
    S.chg = { ...v, id: '', pessoa: '' }; S.chg.orig = sigChg(S.chg); render();
    const jn = document.querySelector('#janela .janela'); if (jn) jn.scrollTop = 0;
  } else { S.chg = S.janela = null; render(); }
}
