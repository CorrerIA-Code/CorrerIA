/* Configurações › Integrações › Leitor de página: quem abre as páginas que só se montam num navegador, o Crawl4AI e o Testar com um link. */
import { action, api, changed } from "../api/server.js";
import { ic } from "../components/icons.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { hdr, label, ownerOnly, rowTitle } from "../core/theme.js";
import { site } from "../shared/ai-usage.js";
import { asText, html, live, nothing, chunks, travar, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { typed } from "./settings-messages.js";
import { moreOptions, numberField } from "../components/more-options.js";

const typedText = id => String(S.num[id] || '').trim();
const FIELDS = { cloud: ['f-key-crawl4ai'], home: ['f-crawl-address', 'f-crawl-password'] };
const forget = ids => ids.forEach(id => { delete S.num[id]; });

const choices = (action, label, icon, chosen, options) => html`<div class="form-field">${rowTitle(icon, label)}<div class="chips-time" role="radiogroup" aria-label="${label}">
      ${options.map(([value, name, i]) => html`<button role="radio" aria-checked="${chosen === value}" class="chip${chosen === value ? ' on' : ''}" data-a="${action}" data-v="${value}">${ic(i, 'ic-s')}${name}</button>`)}</div></div>`;
const field = (id, icon, name, placeholder, secret) => html`<div class="form-field">${label(id, icon, name)}<input id="${id}" class="inp" type="${secret ? 'password' : 'text'}" data-escrito autocomplete="off" autocapitalize="none" spellcheck="false" placeholder="${placeholder}" .value=${valorVivo(typed(id, ''))}></div>`;
const buttons = (place, saved) => html`<div class="data-actions${saved ? ' two-cols' : ''}">${saved ? html`<button class="btn risk" data-a="crawl-delete" data-v="${place}">${ic('trash', 'ic-s')}Apagar</button>` : ''}<button class="btn pri" data-a="crawl-save" data-v="${place}">${ic('check', 'ic-s')}Salvar e testar</button></div>`;

function cloudPart(e, C) {
  const key = (((e.services || {}).crawl4ai) || {}).key || '';
  return chunks([
    C.restam != null ? html`<div class="status">Restam ${Math.floor(C.restam).toLocaleString('pt-BR')} créditos neste mês</div>` : '',
    html`<div class="yt-learn-more"><ol><li>Crie uma conta grátis em ${site('https://crawl4ai.com/signin', 'crawl4ai.com')} e confirme o e-mail. Não pede cartão.</li>
        <li>Copie a chave, que começa com sk_live_, cole aqui e toque em <b>Salvar e testar</b>.</li></ol></div>`,
    html`<p class="tip-text">O plano grátis dá créditos todo mês. O link de cada página vai para o Crawl4AI.</p>`,
    field('f-key-crawl4ai', 'key', 'Chave do Crawl4AI', key ? `${key} · cole outra para trocar` : 'Cole aqui', true),
    buttons('cloud', !!key)]);
}
const homePart = C => chunks([
  html`<div class="yt-learn-more"><ol><li>Instale o Crawl4AI num computador que fica ligado, com a memória que ele pede livre. O ${site('https://docs.crawl4ai.com/core/self-hosting/', 'passo a passo')} é deles.</li>
      <li>Escreva o endereço e a senha dele, o CRAWL4AI_API_TOKEN, e toque em <b>Salvar e testar</b>.</li></ol></div>`,
  field('f-crawl-address', 'link', 'Endereço', C.endereco ? asText(C.endereco) : 'http://192.168.0.10:11235'),
  field('f-crawl-password', 'key', 'Senha', C.senha ? 'Escreva outra para trocar' : 'Cole aqui', true),
  buttons('home', !!C.endereco)]);

function status(R) {
  if (R.leitor) return html`<div class="status">Pronto: quem lê é o ${R.leitor === 'chrome' ? 'Chrome do CorrerIA' : 'Crawl4AI'}</div>`;
  return html`<div class="status manual"><span>${R.chrome ? 'Falta ligar o Crawl4AI.' : 'O Chrome só vem no CorrerIA dos computadores Intel/AMD. Aqui, ligue o Crawl4AI.'}</span></div>`;
}
function tryPart() {
  const T = S.readerTest || {}, got = T.got;
  return html`<div class="form-field">${label('f-reader-link', 'link', 'Testar com um link')}
        <div class="ch-ed-new round-other"><input id="f-reader-link" class="inp" type="text" inputmode="url" data-escrito autocomplete="off" autocapitalize="none" spellcheck="false" placeholder="https://" .value=${valorVivo(typed('f-reader-link', ''))}>
          <button class="btn out" data-a="reader-try" ?disabled=${!!T.busy} aria-busy=${T.busy ? 'true' : nothing}>${ic('play', 'ic-s')}${T.busy ? 'Lendo…' : 'Testar'}</button></div></div>
      ${T.error ? html`<div class="status error"><span>${T.error}</span></div>` : ''}
      ${got ? html`<div class="status"><span><b>${got.titulo || 'Página sem título'}</b> · ${got.letras.toLocaleString('pt-BR')} letras · ${String(got.segundos).replace('.', ',')} s</span></div>
        ${got.comeco ? html`<p class="tip-text">${got.comeco}…</p>` : ''}` : ''}`;
}

/* Com quem leia: o teste, o limite e quem usou */
function usePart(e, R) {
  const central = e.central || {}, limits = (central.opcoes || {}).pagina || [], limit = (central.limites || {}).pagina, used = R.hoje || [];
  return html`${tryPart()}
      <div class="form-field">${label('f-lim-page', 'gauge', 'Limite de cada módulo')}<select id="f-lim-page" class="inp" data-ch-limite="pagina" aria-label="Limite de cada módulo">${limits.map(n => html`<option value="${n}" .selected=${live(n === limit)}>${n} páginas por dia</option>`)}</select></div>
      ${used.length ? html`<details class="usage-last reader-used" ?open=${live(!!S.readerUsed)}><summary>${ic('chev', 'ic-s')}${ic('clock', 'ic-s')}Quem usou hoje (${used.length})</summary><ul>${used.map(u => html`<li><b>${u.nome}</b><span>${u.hoje} ${u.hoje === 1 ? 'página' : 'páginas'}</span></li>`)}</ul></details>` : ''}`;
}

export function pageReaderCard(e) {
  const R = e.leitor || {}, C = R.crawl4ai || {}, on = !!R.on, name = 'Abrir páginas num navegador';
  const crawl = !R.chrome || (R.escolhido || R.leitor) === 'crawl4ai';
  return html`<section class="card" id="page-reader">${hdr('file-text', 'Leitor de página')}
      <div class="line-sw"><div>${rowTitle('file-text', name)}<span>Os módulos leem a receita, o preço e o produto nos sites que só aparecem num navegador.</span></div>
        <button class="sw${on ? ' on' : ''}" data-a="reader-toggle" role="switch" aria-checked="${on}" aria-label="${name}"></button></div>
      ${on ? html`<div class="sub-op"><div class="sub-box">${status(R)}
        ${R.chrome ? choices('reader-engine', 'Quem lê', 'chrome', crawl ? 'crawl4ai' : 'chrome', [['chrome', 'Chrome do CorrerIA', 'chrome'], ['crawl4ai', 'Crawl4AI', 'globe']]) : ''}
        ${R.leitor ? usePart(e, R) : ''}
        ${crawl ? html`${choices('crawl-place', 'Onde fica o Crawl4AI', 'map-pin', C.onde, [['cloud', 'No site deles', 'cloud'], ['home', 'Na sua casa', 'casa']])}
          ${ownerOnly(C.onde === 'home' ? homePart(C) : cloudPart(e, C))}` : ''}
        ${moreOptions('leitor', numberField('leitor_espera', 'hourglass', 'Esperar uma página por', 'Com internet lenta, uma loja pesada precisa de mais tempo.'))}</div></div>` : ''}</section>`;
}

async function save(place, el) {
  const cloud = place === 'cloud', ids = FIELDS[place], saved = ((S.e.leitor || {}).crawl4ai || {}).endereco || '';
  if (cloud ? !typedText(ids[0]) : !(typedText(ids[0]) || (saved && typedText(ids[1])))) { toast(cloud ? 'Cole a chave do Crawl4AI.' : 'Escreva o endereço do Crawl4AI.'); return; }
  travar(el);
  const ok = cloud ? await action('services/key', { service: 'crawl4ai', key: typedText(ids[0]) }, 'Chave do Crawl4AI funcionando')
    : await action('leitor/casa', { endereco: typedText(ids[0]) || saved, senha: typedText(ids[1]) }, 'Crawl4AI funcionando');
  if (!ok) { el.disabled = false; return; }
  forget(ids); render();
}
async function tryLink() {
  const link = typedText('f-reader-link');
  if (!link) { toast('Cole um link para testar.'); return; }
  S.readerTest = { busy: true }; render();
  try {
    const { estado: state, ...got } = await api.post('leitor/testar', { link: /^[a-z]+:/i.test(link) ? link : `https://${link}` });
    changed(state); S.readerTest = { got };
  } catch (err) { S.readerTest = { error: err.message }; }
  render();
}

/** O toque num botão deste cartão; false: não é daqui. */
export async function clickPageReader(actionName, el) {
  const value = el.dataset.v;
  if (actionName === 'reader-toggle') { const on = el.classList.contains('on'); await action('config', { reader_on: !on }, `Leitor de página ${on ? 'desligado' : 'ligado'}`); return true; }
  if (actionName === 'reader-engine') { await action('config', { reader_engine: value }); return true; }
  if (actionName === 'crawl-place') { await action('config', { crawl4ai_place: value }); return true; }
  if (actionName === 'crawl-save') { await save(value, el); return true; }
  if (actionName === 'crawl-delete') {
    if (value === 'cloud') await action('services/key', { service: 'crawl4ai', key: '' }, 'Chave do Crawl4AI apagada');
    else await action('leitor/casa', { endereco: '' }, 'Endereço do Crawl4AI apagado');
    return true;
  }
  if (actionName !== 'reader-try') return false;
  await tryLink();
  return true;
}
