/* O cartão da IA, a Memória da IA e o Falar nas Configurações. */
import { render } from "../core/render.js";
import { site } from "../core/shared-html.js";
import { S, api } from "../core/state.js";
import { FALTA, faltaHtml, faltou } from "../screens/home.js";
import { IA_CENTRAL } from "../shared/ai-usage.js";
import { daCasa } from "../shared/house.js";
import { emTexto, html, live, pedacos } from "../shared/lit.js";
import { card, lbl } from "./header.js";
import { ic } from "./icons.js";
import { campoBusca } from "./search.js";
import { nomeIA } from "./voice.js";

const passosDe = l => pedacos(l.map(p => html`<li>${p}</li>`));
export function cardIA() {
  const a = S.e.ajustes, i = S.ia, on = a.ia;
  const chave = html`<div class="linha-sw"><div><b>${ic('sparkles', 'ic-s')}Usar IA</b><span>Você pergunta e pede à IA, fala em vez de digitar e manda a foto de um pôster.</span></div>
      <button class="sw${on ? ' on' : ''}" data-a="aj" data-k="ia" role="switch" aria-checked="${on}" aria-label="Usar IA"></button></div>`;
  if (!on) return card('ia', 'sparkles', 'IA', html`<p class="lead">${daCasa().ha ? 'Usa a IA do Home Assistant ou o Claude, o Gemini e o ChatGPT pelo CorrerIA.' : daCasa().ia}</p>${chave}`);
  // O Claude ou o Gemini do CorrerIA que saiu: o porquê no alto do cartão (i.saiu), e ele fica na caixa
  const st = !i ? ['manual', 'Verificando a IA do Home Assistant…'] : i.pronta ? ['', `Pronta. Usando ${emTexto(nomeIA(i.conversa))}.`] : ['erro', daCasa().ha ? i.motivo || 'A IA não está pronta.' : (i.entidades || []).length ? 'Nenhuma IA escolhida. Escolha uma na lista abaixo.' : 'Nenhuma IA ligada. Siga os passos abaixo.'];
  const saiu = i && i.pronta && i.saiu ? html`<p class="status erro">${i.saiu}</p>` : '';
  const ents = (i && i.entidades) || [];
  // a de pesquisar «Igual à de conversar» com a de conversar pelo CorrerIA que não pesquisa: ela não busca na web. Com o CorrerIA que
  // pesquisa, a nota fala só das do Home Assistant (a frase do GerencIA)
  const nota = IA_CENTRAL[a.ia_conversa] && !a.ia_pesquisa && !ents.some(e => e.id === a.ia_conversa && e.pesquisar)
    ? `O ${IA_CENTRAL[a.ia_conversa]} não pesquisa na internet: escolha aqui uma do Home Assistant com a busca na web.`
    : ents.some(e => e.central && e.pesquisar) ? 'Para pesquisar, as IAs do Home Assistant precisam da busca na web ligada lá.'
    : 'Para pesquisar, a IA precisa da busca na web ligada no Home Assistant.';
  // Com o CorrerIA ligado, o Claude e o Gemini de lá também; o que saiu fica escolhido, só com o nome (um sufixo cortava na caixa do celular de 390
  // px), nunca outra no lugar. Na de pesquisar, os de lá só com o CorrerIA que pesquisa
  const op = (k, primeira, soImagem, pesquisa) => {
    const lista = pesquisa ? ents.filter(e => !e.central || e.pesquisar) : ents, sel = a[k] || '';
    return html`<option value="">${primeira}</option>${lista.map(e => html`<option value="${e.id}" .selected=${live(e.id === sel)} ?disabled=${soImagem && !e.imagens}>${e.nome}${soImagem && !e.imagens ? ' (só texto)' : ''}</option>`)}${IA_CENTRAL[sel] && !lista.some(e => e.id === sel) ? html`<option value="${sel}" selected>${IA_CENTRAL[sel]}</option>` : ''}`;
  };
  return card('ia', 'sparkles', 'IA', html`<p class="lead">${daCasa().ha ? 'Usa a IA do Home Assistant ou o Claude, o Gemini e o ChatGPT pelo CorrerIA.' : daCasa().ia}</p>${chave}
      <div class="sub-box"><p class="status ${st[0]}">${st[1]}</p>${saiu}
        ${!daCasa().ha && i && !ents.length ? html`<div class="passos-box"><b>Como configurar</b><ol class="passos">${passosDe(daCasa().passosIa)}</ol></div>` : html`<div class="campo">${lbl('chat', 'Para conversar', 'ia-conversa')}<select id="ia-conversa" class="inp select" data-aj-sel="ia_conversa">${op('ia_conversa', daCasa().ha ? 'Padrão do Home Assistant' : 'Escolha uma')}</select></div>
        <div class="campo">${lbl('image', 'Para ler fotos', 'ia-fotos')}<select id="ia-fotos" class="inp select" data-aj-sel="ia_fotos">${op('ia_fotos', 'Igual à de conversar', true)}</select></div>
        <div class="campo">${lbl('search', 'Para pesquisar na internet', 'ia-pesquisa')}<select id="ia-pesquisa" class="inp select" data-aj-sel="ia_pesquisa">${op('ia_pesquisa', 'Igual à de conversar', false, true)}</select></div>
        ${daCasa().ha ? html`<p class="nota">${nota}</p>` : ''}`}</div>
      <div class="acoes"><button class="btn out" data-a="ia-verificar">${ic('refresh', 'ic-s')}Verificar de novo</button></div>`);
}
function carregarMem() {
  S.memPedida = true;
  FALTA.delete('memoria');
  api.get('memoria-ia').then(r => { S.mem = r; }).catch(err => faltou('memoria', err, carregarMem)).finally(render);
}
export function cardMemoria() {
  if (!S.mem && !S.memPedida) carregarMem();
  const lista = (S.mem && S.mem.lista) || [];
  const quando = x => { const t = /^(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d)/.exec(x.em || ''); return [t ? `${t[3]}/${t[2]}/${t[1]} ${t[4]}:${t[5]}` : '', x.app, x.quem].filter(Boolean).join(' · '); };
  return card('memoria-ia', 'sparkles', 'Memória da IA', html`<p class="lead">O que você escreve aqui a IA lembra em toda conversa, em todos os apps.</p>
      <div class="campo">${lbl('texto', 'O que lembrar', 'mem-texto')}<textarea id="mem-texto" class="inp umalinha" rows="1" maxlength="240" placeholder="A Ana não gosta de filme de terror"></textarea></div>
      <div class="acoes"><button class="btn nova" data-a="mem-add">${ic('plus', 'ic-s')}Adicionar na memória</button></div>
      ${lista.length > 1 ? campoBusca('mem', 'Procurar na memória') : ''}
      ${!S.mem ? FALTA.has('memoria') ? faltaHtml('memoria') : html`<p class="lead mem-vazio">Carregando…</p>` : lista.length ? html`<ul class="mem-lista">${lista.map(x => html`<li><span><b>${x.texto}</b><small>${quando(x)}</small></span>
        <button class="icbtn" data-a="mem-del" data-v="${x.id}" tabindex="-1" aria-label="Apagar">${ic('trash')}</button></li>`)}</ul>` : ''}`);
}
// O Gemini do CorrerIA na Fala para texto (e o ChatGPT); a tela diz para onde o áudio vai
const FALA_FORA = { 'correria.gemini': 'O áudio vai para o Google. No nível grátis, o Google usa o áudio para melhorar os produtos dele.', 'correria.chatgpt': 'O áudio vai para a OpenAI.' };
export function cardFalar() {
  // A Fala para texto, Automático ou um motor
  const f = (S.ia && S.ia.fala) || null, escolha = S.e.ajustes.fala || '', ops = (f && f.opcoes) || [];
  const st = !f ? ['manual', 'Verificando…', ''] : f.pronta && !S.ia.pronta ? ['manual', 'Sem fala para texto', 'Só com a IA pronta.']
    : f.pronta ? ['', 'Pronto para ouvir', `Transcreve com ${emTexto(f.nome || 'a fala para texto do Home Assistant')}.${f.escolha_sumiu ? ' O escolhido não foi encontrado: usando o automático.' : ''}`]
    : ['erro', 'Sem fala para texto', f.sem_motor || !daCasa().ha ? 'Veja abaixo como ligar.' : f.motivo || ''];
  const auto = f && f.automatico ? `: ${emTexto(f.automatico)}` : '';
  return card('falar', 'mic', 'Falar', html`<p class="lead">Quem transforma a sua fala em texto, na Conversa.</p>
      <p class="status ${st[0]}"><span><b>${st[1]}</b>${st[2] ? ` · ${st[2]}` : ''}</span></p>
      ${ops.length ? html`<div class="campo">${lbl('mic', 'Fala para texto', 'fala-motor')}<select id="fala-motor" class="inp select" data-aj-sel="fala" aria-label="Fala para texto">
        <option value="">Automático${auto}</option>${ops.map(o => html`<option value="${o.id}" .selected=${live(o.id === escolha)}>${o.nome}</option>`)}</select>${FALA_FORA[escolha] && !f.escolha_sumiu ? html`<p class="ajuda">${FALA_FORA[escolha]}</p>` : ''}</div>` : ''}
      <div class="acoes"><button class="btn out" data-a="ia-verificar">${ic('refresh', 'ic-s')}Verificar de novo</button></div>
      ${f && !f.pronta && !f.fora ? html`<div class="passos-box"><b>Como configurar</b><ol class="passos">${!daCasa().ha ? passosDe(daCasa().passosFala) : html`
        <li>Com o ${site('https://www.nabucasa.com/', 'Home Assistant Cloud')}, a fala para texto já vem pronta.</li>
        <li>Sem ele, instale o app Whisper e aceite a integração que o Home Assistant oferecer. Ele é de graça e roda em casa.</li>
        <li>Volte aqui, toque em Verificar de novo e escolha o motor na lista.</li>`}</ol></div>` : ''}`);
}
