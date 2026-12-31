/* O cartão da IA, a Memória da IA e o Falar nas Configurações. */
import { MISSING, missingCard, wasMissing } from "../api/server.js";
import { DEMO } from "../core/constants.js";
import { render } from "../core/render.js";
import { api } from "../core/save.js";
import { S } from "../core/state.js";
import { subOptions } from "../screens/settings.js";
import { site } from "../shared/ai-usage.js";
import { ofHome } from "../shared/house.js";
import { asText, html, live, chunks } from "../shared/lit.js";
import { aiName } from "./ai-usage.js";
import { ic } from "./date-field.js";
import { searchField, iaOn, keyRow, moreHeader, moreLead } from "./search.js";
import { TOP_SHEET } from "./sheet.js";
import { memoryCost } from "../shared/memory-cost.js";
import { more, numberChoice } from "./number-choice.js";

const stepsOf = l => chunks(l.map(p => html`<li>${p}</li>`));
export function iaCard() {
  const on = iaOn();
  const aiKey = keyRow('ia', on, 'Usar IA', `A IA lê as faturas e os recibos, ouve você, conversa e atualiza os saldos${S.d.ajustes.dicas === false ? '' : ' e os preços das dicas'}.`);
  const hdr = html`${moreHeader('ia', 'IA')}
    ${moreLead(ofHome().aiSource(S.d.ajustes.correria === true))}
    ${aiKey}`;
  if (!on) return html`<section class="card" id="ia">${hdr}</section>`;
  const s = S.ia;
  let st;
  if (DEMO) st = ['', 'Na prévia, a leitura por IA é simulada.'];
  else if (!s) st = MISSING.has('ia') ? ['error', MISSING.get('ia').texto] : ['manual', 'Verificando a IA do Home Assistant…'];
  else if (s.pronta) st = ['', `Pronta. Usando ${s.selecionada ? (s.entidades.find(e => e.id === s.selecionada) || {}).nome || s.selecionada : 'a IA padrão do Home Assistant'}.`];
  else st = ['error', !ofHome().ha && s.sem_ia ? `Nenhuma IA escolhida. ${(s.entidades || []).length ? 'Escolha uma na lista abaixo.' : 'Siga os passos abaixo.'}` : s.motivo || 'A IA não está pronta.'];
  const ents = (s && s.entidades) || [];
  // A IA de cada uso, como nos outros apps (a de fotos e a de pesquisar vazias são a de conversar). Com o CorrerIA ligado, o Claude e o
  // Gemini de lá também; a escolhida que saiu fica na caixa e a IA fica sem uso até escolher outra. Na caixa, só o nome da que saiu (o
  // «(não encontrada)» cortava o nome a 390 px); o porquê fica no alto do cartão: na de pesquisar, o Claude e o Gemini de lá só com o
  // CorrerIA que pesquisa (o pesquisar das entidades, do central.json); com o CorrerIA antigo, que não busca na web, ficam fora dela
  const aj = S.d.ajustes, opIA = (k, first, imageOnly, researchTask) => {
    const itemList = researchTask ? ents.filter(e => !e.central || e.pesquisar) : ents, sel = aj[k] || '';
    return html`<option value="">${first}</option>${itemList.map(e => html`<option value="${e.id}" .selected=${live(e.id === sel)} ?disabled=${imageOnly && !e.imagens}>${e.nome}${imageOnly && !e.imagens ? ' (só texto)' : ''}</option>`)}${
      sel && !itemList.some(e => e.id === sel) ? html`<option value="${sel}" selected>${aiName(sel)}</option>` : ''}`;
  };
  // sem nenhuma IA no Home Assistant, o Como configurar dos outros apps
  const how = !DEMO && s && s.sem_ia ? html`<div class="instructions-box"><b>Como configurar</b><ol class="instructions">${!ofHome().ha ? stepsOf(ofHome().passosIa) : html`
      <li>No Home Assistant, abra Configurações › Dispositivos e serviços › Adicionar integração.</li>
      <li>Escolha a IA: Anthropic para o Claude, OpenAI, Google Gemini ou Ollama, que roda em casa e é de graça. Cole a chave quando o Home Assistant pedir.</li>
      <li>Na integração, adicione uma tarefa de IA. Para ler fotos, escolha um modelo que entenda imagens.</li>
      <li>Volte aqui, toque em Verificar de novo e escolha essa IA na lista.</li>`}</ol></div>` : '';
  // Tudo o que depende de Usar IA fica no quadro recuado, logo abaixo dela
  return html`<section class="card" id="ia">${hdr}${subOptions(html`<div class="status ${st[0]}">${st[1]}</div>${how}
    ${!ofHome().ha && !ents.length ? '' : html`<div class="form-field"><label class="lbl" for="ai-incoming">${ic('chat', 'ic-s')}Para conversar</label><select id="ai-incoming" class="inp" data-ajuste-sel="ia_entidade" aria-label="IA para conversar">${opIA('ia_entidade', ofHome().ha ? 'Padrão do Home Assistant' : 'Escolha uma')}</select></div>
    <div class="form-field"><label class="lbl" for="ai-photos">${ic('scan', 'ic-s')}Para ler fotos e PDFs</label><select id="ai-photos" class="inp" data-ajuste-sel="ia_fotos" aria-label="IA para ler fotos e PDFs">${opIA('ia_fotos', 'Igual à de conversar', true)}</select></div>
    <div class="form-field"><label class="lbl" for="ai-research">${ic('search', 'ic-s')}Para pesquisar na internet</label><select id="ai-research" class="inp" data-ajuste-sel="ia_pesquisa" aria-label="IA para pesquisar na internet">${opIA('ia_pesquisa', 'Igual à de conversar', false, true)}</select></div>
    ${!ofHome().ha ? '' : html`<p class="note-text loose">${ents.some(e => e.central && e.pesquisar) ? 'Para pesquisar, as IAs do Home Assistant precisam da busca na web ligada lá.' : 'Para pesquisar, a IA precisa da busca na web ligada no Home Assistant.'}</p>`}`}`)}<button
    class="btn out footer" data-a="ia-verificar">${// O Verificar de novo fora do quadro recuado, como os outros botões
    ic('refresh')}Verificar de novo</button></section>`;
}

/* --------- Falar: um cartão só dele, depois do IA, com os mesmos textos dos outros apps da família: quem transcreve, a fala para texto
   para escolher e o Verificar de novo */
// A Memória da IA (Integrações, depois do IA): uma lista só, da casa, compartilhada por todos os apps (fica na pasta share); escrever uma frase, ver
// a lista, apagar
function loadMemory() {
  api.memoria().then(r => { S.mem = r; }, e => wasMissing('mem', e, loadMemory)).then(() => { if (!TOP_SHEET) render(); });
}
export function memoryCard() {
  if (!S.mem && !S.memPedida) { S.memPedida = true; loadMemory(); }
  const m = S.mem, itemList = (m && m.lista) || [];
  const when = x => { const t = /^(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d)/.exec(x.em || ''); return [t ? `${t[3]}/${t[2]}/${t[1]} ${t[4]}:${t[5]}` : '', x.app, x.quem].filter(Boolean).join(' · '); };
  return html`<section class="card" id="memoria-ia">${moreHeader('ia', 'Memória da IA')}
    ${moreLead(`O que você escreve aqui a IA lembra em toda conversa, em todos os módulos. ${memoryCost(itemList)}`.trim())}
    <div class="form-field"><label class="lbl" for="mem-texto">${ic('edit', 'ic-s')}O que lembrar</label>
      <textarea id="mem-texto" class="inp" rows="1" maxlength="4000" placeholder="Padaria é sempre Alimentação"></textarea></div>
    <button class="btn new-button is-wide mem-save" data-a="mem-add">${ic('plus', 'ic-s')}Adicionar na memória</button>
    ${itemList.length > 1 ? searchField('mem', 'Procurar na memória') : ''}
    ${!m ? missingCard('mem') || html`<p class="panel-intro mem-empty">Carregando…</p>` : itemList.length ? html`<div class="mem-list">${itemList.map(x => html`<div class="password-l"><span><b>${x.texto}</b><small>${when(x)}</small></span>
      <button class="icbtn" data-a="mem-del" data-v="${x.id}" tabindex="-1" aria-label="Apagar">${ic('trash')}</button></div>`)}</div>` : ''}
  </section>`;
}
export function speakCard() {
  const v = S.voz, s = S.ia, speeches = (v && v.opcoes) || [], engine = S.d.ajustes.voz_motor || '';
  // o microfone só aparece com a IA pronta (readyVoice): com ela fora do ar, não diz que está pronto
  const st = DEMO ? ['', 'Pronto para ouvir', 'Na prévia, a fala é simulada.'] : !v ? (MISSING.has('voz') ? ['error', MISSING.get('voz').texto, ''] : ['manual', 'Verificando…', ''])
    : v.pronta && s && s.pronta === false ? ['manual', 'Sem fala para texto', 'Só com a IA pronta.']
    : v.pronta ? ['', 'Pronto para ouvir', `Transcreve com ${asText(v.nome || 'a fala para texto do Home Assistant')}.${v.escolha_sumiu ? ' O escolhido não foi encontrado: usando o automático.' : ''}`]
    : ['error', 'Sem fala para texto', ofHome().ha ? v.motivo || '' : 'Veja abaixo como ligar.'];
  const notice = (speeches.find(o => o.id === engine) || {}).aviso;  // para onde o áudio vai, nas do CorrerIA
  const auto = !engine && v && v.pronta && v.nome ? `: ${asText(v.nome)}` : '';
  return html`<section class="card" id="falar">${moreHeader('mic', 'Falar')}
    ${moreLead('Quem transforma a sua fala em texto, na Conversa.')}
    <div class="status ${st[0]}"><span><b>${st[1]}</b>${st[2] ? ` · ${st[2]}` : ''}</span></div>
    ${speeches.length ? html`<div class="form-field"><label class="lbl" for="speech-engine">${ic('mic', 'ic-s')}Passar a fala para texto</label><select id="speech-engine" class="inp" data-ajuste-sel="voz_motor" aria-label="Passar a fala para texto">
      <option value="">Automático${auto}</option>${speeches.map(o => html`<option value="${o.id}" .selected=${live(o.id === engine)}>${o.nome}</option>`)}</select>${notice && !v.escolha_sumiu ? html`<p class="help-text">${notice}</p>` : ''}</div>` : ''}
    ${more('speak', () => numberChoice('falar_minutos'))}
    ${DEMO ? '' : html`<button class="btn out" data-a="voz-verificar">${ic('refresh')}Verificar de novo</button>`}
    ${v && !v.pronta && !v.fora && !DEMO ? html`<div class="instructions-box"><b>Como configurar</b><ol class="instructions">${!ofHome().ha ? stepsOf(ofHome().passosFala) : html`
      <li>Com o ${site('https://www.nabucasa.com/', 'Home Assistant Cloud')}, a fala para texto já vem pronta.</li>
      <li>Sem ele, instale o app Whisper e aceite a integração que o Home Assistant oferecer. Ele é de graça e roda em casa.</li>
      <li>Volte aqui, toque em Verificar de novo e escolha o motor na lista.</li>`}</ol></div>` : ''}
  </section>`;
}
