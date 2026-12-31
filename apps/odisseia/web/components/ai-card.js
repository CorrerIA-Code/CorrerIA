/* O cartão da IA, a Memória da IA e o Falar nas Configurações. */
import { render } from "../core/render.js";
import { S, api } from "../core/state.js";
import { MISSING, missingHtml, wasMissing } from "../screens/home.js";
import { IA_CENTRAL, site } from "../shared/ai-usage.js";
import { ofHome } from "../shared/house.js";
import { asText, html, live, chunks } from "../shared/lit.js";
import { card, lbl } from "./header.js";
import { ic } from "./icons.js";
import { searchField } from "./search.js";
import { aiName } from "./voice.js";
import { memoryCost } from "../shared/memory-cost.js";
import { VOICE_NUMBERS } from "../shared/number-field.js";
import { COPIES } from "../screens/settings-data.js";

const stepsOf = l => chunks(l.map(p => html`<li>${p}</li>`));
export function iaCard() {
  const a = S.e.ajustes, i = S.ia, on = a.ia;
  const key = html`<div class="line-sw"><div><b>${ic('sparkles', 'ic-s')}Usar IA</b><span>Você pergunta e pede à IA, fala em vez de digitar e manda a foto de um pôster.</span></div>
      <button class="sw${on ? ' on' : ''}" data-a="aj" data-k="ia" role="switch" aria-checked="${on}" aria-label="Usar IA"></button></div>`;
  if (!on) return card('ia', 'sparkles', 'IA', html`<p class="lead">${ofHome().aiSource(a.correria === true)}</p>${key}`);
  // O Claude ou o Gemini do CorrerIA que saiu: o porquê no alto do cartão (i.saiu), e ele fica na caixa
  const st = !i ? ['manual', 'Verificando a IA do Home Assistant…'] : i.pronta ? ['', `Pronta. Usando ${asText(aiName(i.conversa))}.`] : ['error', ofHome().ha ? i.motivo || 'A IA não está pronta.' : (i.entidades || []).length ? 'Nenhuma IA escolhida. Escolha uma na lista abaixo.' : 'Nenhuma IA ligada. Siga os passos abaixo.'];
  const hasLeft = i && i.pronta && i.saiu ? html`<p class="status error">${i.saiu}</p>` : '';
  const ents = (i && i.entidades) || [];
  // a de pesquisar «Igual à de conversar» com a de conversar pelo CorrerIA que não pesquisa: ela não busca na web. Com o CorrerIA que
  // pesquisa, a nota fala só das do Home Assistant (a frase do GerencIA)
  const note = IA_CENTRAL[a.ia_conversa] && !a.ia_pesquisa && !ents.some(e => e.id === a.ia_conversa && e.pesquisar)
    ? `O ${IA_CENTRAL[a.ia_conversa]} não pesquisa na internet: escolha aqui uma do Home Assistant com a busca na web.`
    : ents.some(e => e.central && e.pesquisar) ? 'Para pesquisar, as IAs do Home Assistant precisam da busca na web ligada lá.'
    : 'Para pesquisar, a IA precisa da busca na web ligada no Home Assistant.';
  // Com o CorrerIA ligado, o Claude e o Gemini de lá também; o que saiu fica escolhido, só com o nome (um sufixo cortava na caixa do celular de 390
  // px), nunca outra no lugar. Na de pesquisar, os de lá só com o CorrerIA que pesquisa
  const op = (k, first, imageOnly, researchTask) => {
    const itemList = researchTask ? ents.filter(e => !e.central || e.pesquisar) : ents, sel = a[k] || '';
    return html`<option value="">${first}</option>${itemList.map(e => html`<option value="${e.id}" .selected=${live(e.id === sel)} ?disabled=${imageOnly && !e.imagens}>${e.nome}${imageOnly && !e.imagens ? ' (só texto)' : ''}</option>`)}${IA_CENTRAL[sel] && !itemList.some(e => e.id === sel) ? html`<option value="${sel}" selected>${IA_CENTRAL[sel]}</option>` : ''}`;
  };
  return card('ia', 'sparkles', 'IA', html`<p class="lead">${ofHome().aiSource(a.correria === true)}</p>${key}
      <div class="sub-box"><p class="status ${st[0]}">${st[1]}</p>${hasLeft}
        ${!ofHome().ha && i && !ents.length ? html`<div class="instructions-box"><b>Como configurar</b><ol class="instructions">${stepsOf(ofHome().passosIa)}</ol></div>` : html`<div class="form-field">${lbl('chat', 'Para conversar', 'ai-conversation')}<select id="ai-conversation" class="inp select" data-aj-sel="ia_conversa">${op('ia_conversa', ofHome().ha ? 'Padrão do Home Assistant' : 'Escolha uma')}</select></div>
        <div class="form-field">${lbl('scan-text', 'Para ler fotos', 'ai-photos')}<select id="ai-photos" class="inp select" data-aj-sel="ia_fotos">${op('ia_fotos', 'Igual à de conversar', true)}</select></div>
        <div class="form-field">${lbl('search', 'Para pesquisar na internet', 'ai-research')}<select id="ai-research" class="inp select" data-aj-sel="ia_pesquisa">${op('ia_pesquisa', 'Igual à de conversar', false, true)}</select></div>
        ${ofHome().ha ? html`<p class="note-text">${note}</p>` : ''}`}</div>
      <div class="actions"><button class="btn out" data-a="ia-verificar">${ic('refresh', 'ic-s')}Verificar de novo</button></div>`);
}
function loadMem() {
  S.memPedida = true;
  MISSING.delete('memoria');
  api.get('memoria-ia').then(r => { S.mem = r; }).catch(err => wasMissing('memoria', err, loadMem)).finally(render);
}
export function memoryCard() {
  if (!S.mem && !S.memPedida) loadMem();
  const itemList = (S.mem && S.mem.lista) || [];
  const when = x => { const t = /^(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d)/.exec(x.em || ''); return [t ? `${t[3]}/${t[2]}/${t[1]} ${t[4]}:${t[5]}` : '', x.app, x.quem].filter(Boolean).join(' · '); };
  return card('memoria-ia', 'sparkles', 'Memória da IA', html`<p class="lead">O que você escreve aqui a IA lembra em toda conversa, em todos os módulos. ${memoryCost(itemList)}</p>
      <div class="form-field">${lbl('pencil', 'O que lembrar', 'mem-texto')}<textarea id="mem-texto" class="inp one-line" rows="1" maxlength="4000" placeholder="A Ana não gosta de filme de terror"></textarea></div>
      <div class="actions"><button class="btn new-button" data-a="mem-add">${ic('plus', 'ic-s')}Adicionar na memória</button></div>
      ${itemList.length > 1 ? searchField('mem', 'Procurar na memória') : ''}
      ${!S.mem ? MISSING.has('memoria') ? missingHtml('memoria') : html`<p class="lead mem-empty">Carregando…</p>` : itemList.length ? html`<ul class="mem-list">${itemList.map(x => html`<li><span><b>${x.texto}</b><small>${when(x)}</small></span>
        <button class="icbtn" data-a="mem-del" data-v="${x.id}" tabindex="-1" aria-label="Apagar">${ic('trash')}</button></li>`)}</ul>` : ''}`);
}
export function speakCard() {
  // A fala para texto, Automático ou um motor
  const f = (S.ia && S.ia.fala) || null, choice = S.e.ajustes.fala || '', ops = (f && f.opcoes) || [];
  const st = !f ? ['manual', 'Verificando…', ''] : f.pronta && !S.ia.pronta ? ['manual', 'Sem fala para texto', 'Só com a IA pronta.']
    : f.pronta ? ['', 'Pronto para ouvir', `Transcreve com ${asText(f.nome || 'a fala para texto do Home Assistant')}.${f.escolha_sumiu ? ' O escolhido não foi encontrado: usando o automático.' : ''}`]
    : ['error', 'Sem fala para texto', f.sem_motor || !ofHome().ha ? 'Veja abaixo como ligar.' : f.motivo || ''];
  const notice = (ops.find(o => o.id === choice) || {}).aviso;  // para onde o áudio vai, nas do CorrerIA
  const auto = f && f.automatico ? `: ${asText(f.automatico)}` : '';
  return card('falar', 'mic', 'Falar', html`<p class="lead">Quem transforma a sua fala em texto, na Conversa.</p>
      <p class="status ${st[0]}"><span><b>${st[1]}</b>${st[2] ? ` · ${st[2]}` : ''}</span></p>
      ${ops.length ? html`<div class="form-field">${lbl('mic', 'Passar a fala para texto', 'talk-engine')}<select id="talk-engine" class="inp select" data-aj-sel="fala" aria-label="Passar a fala para texto">
        <option value="">Automático${auto}</option>${ops.map(o => html`<option value="${o.id}" .selected=${live(o.id === choice)}>${o.nome}</option>`)}</select>${notice && !f.escolha_sumiu ? html`<p class="help-text">${notice}</p>` : ''}</div>` : ''}
      ${COPIES.of('speak', VOICE_NUMBERS, S.e.ajustes)}
      <div class="actions"><button class="btn out" data-a="ia-verificar">${ic('refresh', 'ic-s')}Verificar de novo</button></div>
      ${f && !f.pronta && !f.fora ? html`<div class="instructions-box"><b>Como configurar</b><ol class="instructions">${!ofHome().ha ? stepsOf(ofHome().passosFala) : html`
        <li>Com o ${site('https://www.nabucasa.com/', 'Home Assistant Cloud')}, a fala para texto já vem pronta.</li>
        <li>Sem ele, instale o app Whisper e aceite a integração que o Home Assistant oferecer. Ele é de graça e roda em casa.</li>
        <li>Volte aqui, toque em Verificar de novo e escolha o motor na lista.</li>`}</ol></div>` : ''}`);
}
