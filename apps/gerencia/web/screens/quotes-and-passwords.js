/* As cotações e as senhas dos PDFs. */
import { MISSING, missingCard, wasMissing } from "../api/server.js";
import { ic } from "../components/date-field.js";
import { moreHeader, moreLead, fieldLabel } from "../components/search.js";
import { openSheet, closeSheet, renderSheet } from "../components/sheet.js";
import { $, DEMO } from "../core/constants.js";
import { render } from "../core/render.js";
import { api } from "../core/save.js";
import { S, normalize } from "../core/state.js";
import { KEYS_SOLO } from "../core/theme.js";
import { fData, pData } from "../helpers/format.js";
import { site } from "../shared/ai-usage.js";
import { manages } from "../shared/home-assistant.js";
import { classes, html, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { ADDED, otherButton, afterTheOther } from "./benefit-form.js";

export function brapiQuotaHtml(quota) {
  if (!quota) return '';
  const u = Math.max(0, Number(quota.usadas) || 0), lim = Number(quota.limite) || 0;
  // Até a brapi dizer o limite do plano, só quantas foram feitas
  if (lim <= 0) return u ? html`<div class="api-cota"><div class="api-cota-top"><span class="api-cota-k">Usado neste mês</span><b class="api-cota-v">${u.toLocaleString('pt-BR')} ${u === 1 ? 'consulta' : 'consultas'}</b></div></div>` : '';
  const rest = Math.max(0, Number(quota.restam != null ? quota.restam : lim - u) || 0);
  const pct = Math.min(100, Math.round((u * 100) / lim));
  const hue = pct >= 90 || rest === 0 ? ' erro' : pct >= 70 ? ' aviso' : '';
  return html`<div class="api-cota${hue}"><div class="api-cota-top"><span class="api-cota-k">Usado neste mês</span><b class="api-cota-v">${u.toLocaleString('pt-BR')} de ${lim.toLocaleString('pt-BR')} consultas</b><span class="api-cota-r">restam ${rest.toLocaleString('pt-BR')}${quota.renova ? ` até ${fData(pData(String(quota.renova).slice(0, 10)))}` : ''}</span></div><div class="api-cota-bar" aria-hidden="true"><i style="width:${pct}%"></i></div></div>`;
}
export function quotesCard() {
  if (S.cotacoes === undefined && !MISSING.has('cotacoes')) loadQuotes();
  const C = S.cotacoes, owner = manages();
  const brapi = site('https://brapi.dev', 'brapi');
  let body;
  if (!C) body = missingCard('cotacoes') || html`<div class="status manual">Carregando…</div>`;
  else if (!C.tem && !owner) body = html`<div class="status manual">Nenhuma chave guardada.</div>${KEYS_SOLO}`;
  else if (!C.tem) body = html`<div class="campo">${fieldLabel('lock', 'Chave da brapi', 'brapi-token')}
      <input class="inp" id="brapi-token" type="password" autocomplete="off" .value=${valorVivo(S.cotRasc || '')} placeholder="Cole a chave aqui">
      <div class="ajuda">Grátis, criada no site da ${brapi}.</div></div>
    <button class="btn out" data-a="cot-salvar">${ic('check')}Salvar e testar</button>`;
  else {
    const when = C.atualizado_em ? 'atualizado em ' + fData(pData(String(C.atualizado_em).slice(0, 10))) : 'toque em Atualizar agora';
    const quotaHtml = brapiQuotaHtml(C.cota);
    body = html`<div class="status${C.erro ? ' manual' : ''}" id="cot-status">Chave ${C.fim} · ${C.papeis ? (C.papeis === 1 ? '1 investimento com código' : C.papeis + ' investimentos com código') + ' · ' + when : 'nenhum investimento com código'}${C.erro ? html`<br>${C.erro}` : ''}</div>
      ${quotaHtml}
      ${!owner ? html`<button class="btn out pe" data-a="cot-atualizar" ?disabled=${!C.papeis}>${ic('refresh')}Atualizar agora</button>${KEYS_SOLO}` : html`
      <div class="inv-acoes pe"><button class="btn out" data-a="cot-atualizar" ?disabled=${!C.papeis}>${ic('refresh')}Atualizar agora</button>
        <button class="btn perigo" data-a="cot-apagar">${ic('trash')}Tirar a chave</button></div>`}`;
  }
  return html`<section class="card" id="cotacoes">${moreHeader('trend', 'Cotações da B3')}
    ${moreLead(html`Ações e fundos com o código e a quantidade ficam com o valor do dia, pela ${brapi}.`)}
    ${body}</section>`;
}
export function loadQuotes() {
  if (S.cotacoesPedido) return;
  S.cotacoesPedido = api.cotacoes().then(r => { S.cotacoes = r; }, e => wasMissing('cotacoes', e, loadQuotes))
    .then(() => { S.cotacoesPedido = null; if (S.ui.maisTela === 'config' || S.ui.maisTela === 'graficos') render(); });
}
export function quotesAction(body, ok) {
  return api.changeQuotes(body).then(r => { S.cotacoes = r; if (r.tem) S.cotRasc = ''; toast(r.erro || ok); if (!DEMO) return api.state().then(d => { S.d = normalize(d); }); })
    .catch(e => toast(e.message)).then(() => render());
}
export function passwordsCard() {
  if (S.senhas === undefined && !MISSING.has('senhas')) loadPasswords();
  const L = S.senhas;
  const rows = !L ? missingCard('senhas') || html`<div class="status manual">Carregando…</div>`
    : !L.length ? html`<p class="nota" style="margin:0">Nenhuma senha cadastrada.</p>`
    : html`<div class="senhas">${L.map(x => html`<div class="senha-l">${ic('lock', 'ic-s')}<span><b>${x.nome}</b><small>${x.fim}</small></span>
        <button class="icbtn" data-a="senha-apagar" data-v="${x.id}" tabindex="-1" aria-label="Apagar a senha ${x.nome}">${ic('trash')}</button></div>`)}</div>`;
  return html`<section class="card" id="senhas-pdf">${moreHeader('lock', 'Senhas dos PDFs')}
    ${moreLead('As faturas com senha abrem sozinhas na leitura por IA.')}
    ${rows}
    <button class="btn nova pe" data-a="senha-nova">${ic('plus')}Adicionar senha</button></section>`;
}
function loadPasswords() {
  if (S.senhasPedido) return;
  S.senhasPedido = api.senhas().then(r => { S.senhas = r.senhas || []; }, e => wasMissing('senhas', e, loadPasswords))
    .then(() => { S.senhasPedido = null; if (S.ui.maisTela === 'config') render(); });
}
export let FS = null;
export function openNewPassword() {
  FS = { nome: '', senha: '', erro: '' };
  openSheet(() => ({
    titulo: 'Nova senha',
    corpo: html`<div class="campo"><label for="sn-nome">Nome</label><input id="sn-nome" class="inp" data-fs="nome" .value=${valorVivo(FS.nome)} placeholder="Ex.: CPF da Ana" autocomplete="off"></div>
      <div class="campo"><label for="sn-senha">Senha</label><input id="sn-senha" class="inp" ${classes({ erro: FS.erro })} data-fs="senha" aria-required="true" .value=${valorVivo(FS.senha)} autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="Ex.: 5 primeiros dígitos do CPF"></div>
      ${FS.erro ? html`<div class="msg-erro">${FS.erro}</div>` : ''}`,
    pe: html`${otherButton('senha-salvar')}<button class="btn pri" data-a="senha-salvar">${ic('plus')}Adicionar</button>`,
  }), () => { FS = null; });
  setTimeout(() => { const i = $('#sn-nome'); if (i) i.focus(); }, 60);
}
// O Adicionar e abrir outro (outro) guarda e deixa a janela aberta, limpa
export function saveNewPassword(other) {
  if (!FS) return;
  if (!FS.senha.trim()) { FS.erro = 'Digite a senha.'; renderSheet(); return; }
  api.passwordNew(FS.nome.trim(), FS.senha.trim()).then(r => {
    S.senhas = r.senhas;
    if (!other) { closeSheet(); render(); toast('Senha guardada'); return; }
    FS = { nome: '', senha: '', erro: '' };
    render(); toast(ADDED); afterTheOther('#sn-nome');
  }, e => { if (FS) { FS.erro = e.message; renderSheet(); } });
}
