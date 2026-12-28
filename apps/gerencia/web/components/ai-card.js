/* O cartão da IA, a Memória da IA e o Falar nas Configurações. */
import { FALTA, faltaCartao, faltou } from "../api/server.js";
import { DEMO } from "../core/constants.js";
import { render } from "../core/render.js";
import { api } from "../core/save.js";
import { S } from "../core/state.js";
import { esc } from "../helpers/format.js";
import { subOpcoes } from "../screens/settings.js";
import { site } from "../shared/ai-usage.js";
import { daCasa } from "../shared/house.js";
import { nomeIA } from "./ai-usage.js";
import { ic } from "./date-field.js";
import { campoBusca, iaOn, linhaChave, maisCab, maisLead } from "./search.js";
import { FOLHA } from "./sheet.js";

const passosDe = l => l.map(p => `<li>${p}</li>`).join('');
export function cardIA() {
  const on = iaOn();
  const chaveIA = linhaChave('ia', on, 'Usar IA', 'A IA lê as faturas e os recibos, ouve você, conversa e atualiza os saldos e os preços das dicas.');
  const cab = `<section class="card" id="ia">${maisCab('ia', 'IA')}
    ${maisLead(daCasa().ha ? 'Usa a IA do Home Assistant ou o Claude, o Gemini e o ChatGPT pelo CorrerIA.' : daCasa().ia)}
    ${chaveIA}`;
  if (!on) return cab + `</section>`;
  const s = S.ia;
  let st;
  if (DEMO) st = ['', 'Na prévia, a leitura por IA é simulada.'];
  else if (!s) st = FALTA.has('ia') ? ['erro', esc(FALTA.get('ia').texto)] : ['manual', 'Verificando a IA do Home Assistant…'];
  else if (s.pronta) st = ['', `Pronta. Usando ${s.selecionada ? esc((s.entidades.find(e => e.id === s.selecionada) || {}).nome || s.selecionada) : 'a IA padrão do Home Assistant'}.`];
  else st = ['erro', !daCasa().ha && s.sem_ia ? `Nenhuma IA escolhida. ${(s.entidades || []).length ? 'Escolha uma na lista abaixo.' : 'Siga os passos abaixo.'}` : esc(s.motivo || 'A IA não está pronta.')];
  const ents = (s && s.entidades) || [];
  // A IA de cada uso, como nos outros apps (a de fotos e a de pesquisar vazias são a de conversar) 1.169.0: com o CorrerIA ligado, o Claude e o
  // Gemini de lá também; a escolhida que saiu fica na caixa e a IA fica sem uso até escolher outra 1.170.1: na caixa, só o nome da que saiu (o «(não
  // encontrada)» cortava o nome a 390 px); o porquê fica no alto do cartão: na de pesquisar, o Claude e o Gemini de lá só com o CorrerIA que
  // pesquisa (o pesquisar das entidades, do central.json); com o CorrerIA antigo, que não busca na web, ficam fora dela
  const aj = S.d.ajustes, opIA = (k, primeira, soImagem, pesquisa) => {
    const lista = pesquisa ? ents.filter(e => !e.central || e.pesquisar) : ents, sel = aj[k] || '';
    return `<option value="">${primeira}</option>${lista.map(e => `<option value="${esc(e.id)}"${e.id === sel ? ' selected' : ''}${soImagem && !e.imagens ? ' disabled' : ''}>${esc(e.nome)}${soImagem && !e.imagens ? ' (só texto)' : ''}</option>`).join('')}`
      + (sel && !lista.some(e => e.id === sel) ? `<option value="${esc(sel)}" selected>${esc(nomeIA(sel))}</option>` : '');
  };
  // 1.171.0 (os textos da família, «sim, pode seguir»): sem nenhuma IA no Home Assistant, o Como configurar dos outros apps
  const como = !DEMO && s && s.sem_ia ? `<div class="passos-box"><b>Como configurar</b><ol class="passos">${!daCasa().ha ? passosDe(daCasa().passosIa) : `
      <li>No Home Assistant, abra Configurações › Dispositivos e serviços › Adicionar integração.</li>
      <li>Escolha a IA: Anthropic para o Claude, OpenAI, Google Gemini ou Ollama, que roda em casa e é de graça. Cole a chave quando o Home Assistant pedir.</li>
      <li>Na integração, adicione uma tarefa de IA. Para ler fotos, escolha um modelo que entenda imagens.</li>
      <li>Volte aqui, toque em Verificar de novo e escolha essa IA na lista.</li>`}</ol></div>` : '';
  // Tudo o que depende de Usar IA fica no quadro recuado, logo abaixo dela
  return cab + subOpcoes(`<div class="status ${st[0]}">${st[1]}</div>${como}
    ${!daCasa().ha && !ents.length ? '' : `<div class="campo"><label class="lbl" for="ia-ent">${ic('chat', 'ic-s')}Para conversar</label><select id="ia-ent" class="inp" data-ajuste-sel="ia_entidade" aria-label="IA para conversar">${opIA('ia_entidade', daCasa().ha ? 'Padrão do Home Assistant' : 'Escolha uma')}</select></div>
    <div class="campo"><label class="lbl" for="ia-fotos">${ic('camera', 'ic-s')}Para ler fotos e PDFs</label><select id="ia-fotos" class="inp" data-ajuste-sel="ia_fotos" aria-label="IA para ler fotos e PDFs">${opIA('ia_fotos', 'Igual à de conversar', true)}</select></div>
    <div class="campo"><label class="lbl" for="ia-pesquisa">${ic('search', 'ic-s')}Para pesquisar na internet</label><select id="ia-pesquisa" class="inp" data-ajuste-sel="ia_pesquisa" aria-label="IA para pesquisar na internet">${opIA('ia_pesquisa', 'Igual à de conversar', false, true)}</select></div>
    ${!daCasa().ha ? '' : `<p class="nota solta">${ents.some(e => e.central && e.pesquisar) ? 'Para pesquisar, as IAs do Home Assistant precisam da busca na web ligada lá.' : 'Para pesquisar, a IA precisa da busca na web ligada no Home Assistant.'}</p>`}`}`)
    // O Verificar de novo fora do quadro recuado, como os outros botões
    + `<button class="btn out pe" data-a="ia-verificar">${ic('refresh')}Verificar de novo</button></section>`;
}

/* --------- Falar: um cartão só dele, depois do IA, com os mesmos textos dos outros apps da família (antes, duas linhas dentro do IA): quem
   transcreve, a Fala para texto para escolher e o Verificar de novo */
// A Memória da IA (Integrações, depois do IA): uma lista só, da casa, compartilhada por todos os apps (fica na pasta share); escrever uma frase, ver
// a lista, apagar
function carregarMemoria() {
  api.memoria().then(r => { S.mem = r; }, e => faltou('mem', e, carregarMemoria)).then(() => { if (!FOLHA) render(); });
}
export function cardMemoria() {
  if (!S.mem && !S.memPedida) { S.memPedida = true; carregarMemoria(); }
  const m = S.mem, lista = (m && m.lista) || [];
  const quando = x => { const t = /^(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d)/.exec(x.em || ''); return [t ? `${t[3]}/${t[2]}/${t[1]} ${t[4]}:${t[5]}` : '', x.app, x.quem].filter(Boolean).join(' · '); };
  return `<section class="card" id="memoria-ia">${maisCab('ia', 'Memória da IA')}
    ${maisLead('O que você escreve aqui a IA lembra em toda conversa, em todos os apps.')}
    <div class="campo"><label class="lbl" for="mem-texto">${ic('edit', 'ic-s')}O que lembrar</label>
      <textarea id="mem-texto" class="inp" rows="1" maxlength="240" placeholder="Padaria é sempre Alimentação"></textarea></div>
    <button class="btn nova larga mem-salvar" data-a="mem-add">${ic('plus', 'ic-s')}Adicionar na memória</button>
    ${lista.length > 1 ? campoBusca('mem', 'Procurar na memória') : ''}
    ${!m ? faltaCartao('mem') || '<p class="painel-lead mem-vazio">Carregando…</p>' : lista.length ? `<div class="mem-lista">${lista.map(x => `<div class="senha-l"><span><b>${esc(x.texto)}</b><small>${esc(quando(x))}</small></span>
      <button class="icbtn" data-a="mem-del" data-v="${esc(x.id)}" tabindex="-1" aria-label="Apagar">${ic('trash')}</button></div>`).join('')}</div>` : ''}
  </section>`;
}
// O Gemini do CorrerIA na Fala para texto (e o ChatGPT); a tela diz para onde o áudio vai
const FALA_FORA = { 'correria.gemini': 'O áudio vai para o Google. No nível grátis, o Google usa o áudio para melhorar os produtos dele.', 'correria.chatgpt': 'O áudio vai para a OpenAI.' };
export function cardFalar() {
  const v = S.voz, s = S.ia, falas = (v && v.opcoes) || [], motor = S.d.ajustes.voz_motor || '';
  // o microfone só aparece com a IA pronta (vozPronta): com ela fora do ar, não diz que está pronto
  const st = DEMO ? ['', 'Pronto para ouvir', 'Na prévia, a fala é simulada.'] : !v ? (FALTA.has('voz') ? ['erro', esc(FALTA.get('voz').texto), ''] : ['manual', 'Verificando…', ''])
    : v.pronta && s && s.pronta === false ? ['manual', 'Sem fala para texto', 'Só com a IA pronta.']
    : v.pronta ? ['', 'Pronto para ouvir', `Transcreve com ${esc(v.nome || 'a fala para texto do Home Assistant')}.${v.escolha_sumiu ? ' O escolhido não foi encontrado: usando o automático.' : ''}`]
    : ['erro', 'Sem fala para texto', daCasa().ha ? esc(v.motivo || '') : 'Veja abaixo como ligar.'];
  const auto = !motor && v && v.pronta && v.nome ? `: ${esc(v.nome)}` : '';
  return `<section class="card" id="falar">${maisCab('mic', 'Falar')}
    ${maisLead('Quem transforma a sua fala em texto, na Conversa.')}
    <div class="status ${st[0]}"><span><b>${st[1]}</b>${st[2] ? ` · ${st[2]}` : ''}</span></div>
    ${falas.length ? `<div class="campo"><label class="lbl" for="voz-motor">${ic('mic', 'ic-s')}Fala para texto</label><select id="voz-motor" class="inp" data-ajuste-sel="voz_motor" aria-label="Fala para texto">
      <option value="">Automático${auto}</option>${falas.map(o => `<option value="${esc(o.id)}"${o.id === motor ? ' selected' : ''}>${esc(o.nome)}</option>`).join('')}</select>${FALA_FORA[motor] && !v.escolha_sumiu ? `<p class="ajuda">${FALA_FORA[motor]}</p>` : ''}</div>` : ''}
    ${DEMO ? '' : `<button class="btn out" data-a="voz-verificar">${ic('refresh')}Verificar de novo</button>`}
    ${v && !v.pronta && !v.fora && !DEMO ? `<div class="passos-box"><b>Como configurar</b><ol class="passos">${!daCasa().ha ? passosDe(daCasa().passosFala) : `
      <li>Com o ${site('https://www.nabucasa.com/', 'Home Assistant Cloud')}, a fala para texto já vem pronta.</li>
      <li>Sem ele, instale o app Whisper e aceite a integração que o Home Assistant oferecer. Ele é de graça e roda em casa.</li>
      <li>Volte aqui, toque em Verificar de novo e escolha o motor na lista.</li>`}</ol></div>` : ''}
  </section>`;
}
