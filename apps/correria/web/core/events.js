/* Escrever, escolher, colar, arrastar com o dedo e as teclas. */
import { encolher, enviarConversa, poeAnexo } from "../api/chat.js";
import { acao, api } from "../api/server.js";
import { CH, NOVO, nomeIA } from "../components/ai-card.js";
import { dobrarCampo } from "../components/fields.js";
import { $ } from "../components/icons.js";
import { dobrar } from "../components/search.js";
import { fecharJanela } from "../components/window.js";
import { agendarPrevia, buscarSensores, pintarPrevia, setBoardLimit } from "../screens/board-editor.js";
import { perguntaNova } from "../screens/chat.js";
import { buscaMudou } from "../screens/conversations.js";
import { YT, botaoFalar2, cheia, mainAction } from "../screens/full-screen.js";
import { pickHour } from "../screens/followed-topics.js";
import { quandoDiz } from "../screens/rounds.js";
import { ytAmplo, ytEhLink, ytIr } from "../screens/youtube.js";
import { CAM } from "../shared/camera.js";
import { arrastarTelas } from "../shared/swipe.js";
import { toast } from "../shared/toast.js";
import { alternarConversa } from "./panel-messages.js";
import { drawScreen, render } from "./render.js";
import { S } from "./state.js";

// As Últimas chamadas abertas continuam abertas quando a tela se redesenha. Vale o toque no título: o toggle também vem de uma que já nasce
// aberta (os Últimos pedidos no computador)
document.addEventListener('click', ev => {
  const s = ev.target.closest && ev.target.closest('details > summary'), d = s && s.parentElement;
  if (!d) return;
  const abre = !d.open, tem = c => d.classList.contains(c);  // o navegador abre ou fecha depois deste toque
  if (tem('mudancas')) S.mudAberto = abre;
  else if (tem('leu')) (S.leuAberto = S.leuAberto || {})[d.dataset.v] = abre;  // O que cada IA conectada leu
  else if (tem('ronda-ult')) S.rondaUltAberta = abre;
  else if (tem('nb-ult')) S.nbAberto = abre;  // Os Últimos envios do Gemini Notebook
  else if (tem('trk-hist')) (S.trackOpen = S.trackOpen || {})[d.dataset.v] = abre;  // O histórico de cada encomenda
  else if (tem('trk-how')) S.trackHow = abre;
  else if (tem('yt-como')) S.ytComoAberto = abre;  // O Como criar outra chave do YouTube
  else if (tem('ch-como')) (S.chComo = S.chComo || {})[d.dataset.v] = abre;
  else if (tem('reader-used')) S.readerUsed = abre;
  else if (tem('ch-usado')) S.chUsado = abre;  // O Quem usou, recolhido como o Como criar outra chave
  else if (tem('uso-onde')) S.usoOndeAberto = abre;
  else if (tem('uso-ult')) S.usoAberto = abre;
}, true);
document.addEventListener('input', ev => {
  const el = ev.target;
  // O campo de número é o de texto, e o que não é número sai ao digitar
  if (el.hasAttribute && el.hasAttribute('data-hora')) {  // A hora escrita à mão, com os dois pontos no lugar
    const d = el.value.replace(/\D/g, '').slice(0, 4), v = d.length > 2 ? `${d.slice(0, -2)}:${d.slice(-2)}` : d;
    if (v !== el.value) el.value = v;
    S.num[el.id] = v; return;
  }
  if (el.hasAttribute && el.hasAttribute('data-digitos')) { const v = el.value.replace(/\D/g, ''); if (v !== el.value) el.value = v; S.num[el.id] = v; if (S.qd && el.dataset.qdLimit) setBoardLimit(el.dataset.qdLimit, v); return; }
  if (el.hasAttribute && el.hasAttribute('data-escrito')) { S.num[el.id] = el.value; return; }  // Um campo de texto de janela
  if (el.dataset.busca) { buscaMudou(el); return; }
  if (el.id === 'yt-q') {  // O link ou a busca do YouTube
    YT.q = el.value;
    const x = $('#yt .busca-x'), n = $('#yt-ir-n');
    if (x) x.hidden = !el.value;
    if (n) n.textContent = !(YT.dados && YT.dados.chave) || ytEhLink(el.value) ? 'Abrir' : 'Procurar';
    return;
  }
  if (el.dataset.f) S.form[el.dataset.f] = el.value;
  if (el.id === 'ch-ed-txt' && S.ch.editando) S.ch.editando.rascunho = el.value;
  if (S.qd && el.id === 'qd-nome') { S.qd.nome = el.value; S.qd.falta = false; }  // A lista do Quadro que se edita
  if (S.qd && el.id === 'qd-nome' && S.qdVer) { agendarPrevia(); pintarPrevia(); }  // E a Prévia (o nome é o título dela), se aberta
  if (S.qd && el.id === 'qd-album') { S.qd.album = el.value; S.qd.falta = false; }
  if (S.qd && el.id === 'qd-busca') { S.qdBusca = el.value; buscarSensores(el.value); }
  if (S.ed) {  // O editor das rondas guarda o que se escreve (a tela é refeita a cada toque)
    if (el.id === 'rd-nome') { S.ed.nome = el.value; S.ed.falta = false; }
    if (el.id === 'rd-objetivo') S.ed.resumo = el.value;
    if (el.dataset.rdP != null && S.ed.etapas[Number(el.dataset.rdP)]) S.ed.etapas[Number(el.dataset.rdP)].pergunta = el.value;
    if (el.dataset.rdL != null && S.ed.etapas[Number(el.dataset.rdL)]) S.ed.etapas[Number(el.dataset.rdL)].pedido = el.value;
    if (el.dataset.rdQ != null && S.ed.etapas[Number(el.dataset.rdQ)]) {  // O que foi entendido aparece na hora, embaixo do campo
      S.ed.etapas[Number(el.dataset.rdQ)].quando = el.value;
      const diz = $(`[data-rd-diz="${el.dataset.rdQ}"]`);
      if (diz) diz.textContent = quandoDiz(el.value, (S.editor || {}).comodos);
    }
  }
  if (el.dataset.edI != null && S.ch.editando) S.ch.editando.lista[Number(el.dataset.edI)] = el.value;  // Mudar uma pergunta
  if (el.id === 'ch-txt') {
    S.ch.texto = el.value;
    if (!(window.CSS && CSS.supports && CSS.supports('field-sizing', 'content'))) { el.style.height = 'auto'; el.style.height = Math.min(el.scrollHeight, 140) + 'px'; }
    const b = $('#ch-pri');  // o microfone vira Enviar ao escrever (e volta com a caixa vazia)
    if (b && (b.dataset.a !== mainAction(S.e) || !$('.ch-falar2') !== !botaoFalar2(S.e))) drawScreen();
  }
});
/* O Enter envia (o Shift+Enter quebra a linha, como no WhatsApp Web, no Telegram e no Slack) quando há um teclado de verdade: um computador (um
   mouse ou um touchpad), ou uma tecla de letra que não veio do teclado da tela (o do Android manda 229). No celular, o Enter do teclado da tela
   quebra a linha. */
let teclaDeVerdade = false;
document.addEventListener('keydown', ev => { if (ev.key && ev.key.length === 1 && ev.keyCode !== 229 && !ev.isComposing) teclaDeVerdade = true; }, true);
// O celular é o aparelho cujo jeito principal de usar é o dedo; com uma tecla de verdade apertada, é teclado
export const noCelular = () => matchMedia('(hover: none) and (pointer: coarse)').matches;
const comTeclado = () => teclaDeVerdade || !noCelular();
document.addEventListener('keydown', ev => {
  // Ctrl+Espaço abre a Conversa e, aberta, recolhe (na Tela cheia; fora dela, o cursor vai para a caixa)
  if (ev.ctrlKey && !ev.altKey && !ev.metaKey && (ev.code === 'Space' || ev.key === ' ')) {
    ev.preventDefault();
    if (S.cheia) return alternarConversa();
    const t = $('#ch-txt'); if (t) t.focus();
    return;
  }
  // O Esc fecha a janela (o X saiu do Tab); com a pergunta de salvar aberta, fecha só a pergunta (continua editando)
  if (ev.key === 'Escape' && document.getElementById('janela') && !CAM && !(window.__selectSheet && window.__selectSheet.isOpen && window.__selectSheet.isOpen())) {
    ev.preventDefault();
    if (S.sair) { S.sair = false; render(); } else if (S.qdVer) { S.qdVer = false; render(); } else fecharJanela();  // A Prévia primeiro
    return;
  }
  // Tela cheia: o Esc sai (a câmera e o menu do anexo fecham antes, pelo Esc deles)
  if (ev.key === 'Escape' && YT.amplo) { ytAmplo(false); return; }  // O Esc volta do Ampliar
  if (ev.key === 'Enter' && !ev.isComposing && ev.target.id === 'yt-q') { ev.preventDefault(); ytIr(); return; }
  if (ev.key === 'Escape' && S.cheia && !CAM && !S.ch.menu) { cheia(false); return; }
  if ((ev.key === 'Enter' || ev.key === ' ') && ev.target.matches && ev.target.matches('.rot[data-dobra]')) { ev.preventDefault(); return dobrar(ev.target); }
  if ((ev.key === 'Enter' || ev.key === ' ') && ev.target.matches && ev.target.matches('.dobra-campo[data-campo]')) { ev.preventDefault(); return dobrarCampo(ev.target); }
  // com teclado, Enter envia (Shift+Enter quebra a linha); no celular, o botão Enviar
  if (ev.key === 'Enter' && !ev.shiftKey && !ev.isComposing && ev.target.id === 'ch-txt' && comTeclado()) { ev.preventDefault(); enviarConversa(); }
  if (ev.key === 'Enter' && !ev.isComposing && ev.target.id === 'ch-ed-txt') { ev.preventDefault(); perguntaNova(); }
  if (ev.key === 'Enter' && !ev.isComposing && ev.target.id === 'tp-site') { ev.preventDefault(); $('[data-a="tp-site-add"]').click(); }  // põe o site, e não salva a janela
  if (ev.key === 'Enter' && !ev.isComposing && ev.target.dataset && ev.target.dataset.edI != null) { ev.preventDefault(); ev.target.blur(); }
  // num campo de uma linha de um cartão, o Enter faz o botão verde de baixo dele (Salvar, Concluir)
  if (ev.key === 'Enter' && !ev.isComposing && !ev.defaultPrevented && ev.target.matches && ev.target.matches('.card input.inp:not([readonly]):not([type="search"])') && !document.getElementById('janela')) {
    const verde = [...ev.target.closest('.ch-ed-nova, .sub-box, .card').querySelectorAll('.btn.pri')].find(b => !b.disabled && ev.target.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING);
    if (verde) { ev.preventDefault(); verde.click(); }
  }
});
async function anexarArquivos(fs) {
  for (const f of fs) {
    if (f.size > 15 * 1024 * 1024) { toast('O arquivo passa de 15 MB: mande um menor.'); continue; }
    const b64 = await new Promise((ok2, erro) => { const r = new FileReader(); r.onload = () => ok2(r.result); r.onerror = erro; r.readAsDataURL(f); });
    // A foto da galeria vai como a da câmera, com até 1600 px (o app guarda e manda aos outros apps)
    if (!poeAnexo({ nome: f.name || 'Foto', b64: /^image\/(jpeg|png|webp)$/.test(f.type) ? await encolher(b64) : b64 })) break;
  }
  render();
}
// Com a caixa da Conversa à vista, as fotos e os PDFs colados vão junto da próxima mensagem (como o clipe); o texto colado continua indo para a
// caixa
document.addEventListener('paste', ev => {
  const t = $('#ch-txt');
  if (!t || t.disabled) return;
  const fs = Array.from((ev.clipboardData && ev.clipboardData.files) || []).filter(f => /^image\//.test(f.type) || f.type === 'application/pdf');
  if (!fs.length) return;
  ev.preventDefault();
  if (!S.ch.fonte) S.ch.fonte = 'arquivo';
  anexarArquivos(fs);
});
/* Com a janela de escolher o arquivo aberta, a tela se redesenha e o campo sai da página, com o arquivo escolhido. Por isso o campo
   tocado fica guardado e avisa também quando já saiu */
export function escolherArquivo(i) {
  if (!i) return;
  i.onchange = () => { if (!i.isConnected) arquivoEscolhido(i); };
  i.click();
}
async function arquivoEscolhido(el) {
  const fs = Array.from(el.files || []);
  el.value = '';
  if (el.id !== 'dados-arquivo') { await anexarArquivos(fs); return; }  // as fotos ou o PDF da conversa
  const f = fs[0];  // O .zip do Importar; a troca só depois de confirmar
  if (!f) return;
  if (f.size > 30 * 1024 * 1024) { toast('O arquivo passa de 30 MB, o máximo para importar.'); return; }
  const b64 = await new Promise((ok2, erro) => { const r = new FileReader(); r.onload = () => ok2(r.result); r.onerror = erro; r.readAsDataURL(f); });
  S.importar = { nome: f.name || 'backup.zip', b64 };
  render();
}
document.addEventListener('change', async ev => {
  const el = ev.target;
  if (el.type === 'file') { await arquivoEscolhido(el); return; }
  if (el.matches('[data-resumo-hora]')) {
    acao('config', { resumo_hora: el.value }, `Resumo às ${el.value}`);
    return;
  }
  if (el.matches('[data-tp-hour]')) {
    pickHour(el.value);
    return;
  }
  if (el.matches('[data-desp-hora]')) {
    acao('config', { desp_hora: el.value }, `Aviso às ${el.value}`);
    return;
  }
  if (el.matches('[data-entregas-hora]')) {
    acao('emails/mudar', { entregas_hora: el.value }, el.value ? `Aviso às ${el.value}` : 'Sem aviso das encomendas');
    return;
  }
  if (el.matches('[data-google-hora]')) {
    acao('google/quando', { hora: el.value }, `As planilhas atualizam às ${el.value}`);
    return;
  }
  if (el.id === 'f-yt-limit') {  // Vazio, o limite da tabela
    await acao('config', { youtube_limite: Number(el.value) || null }, Number(el.value) ? `Até ${el.value} buscas por dia` : 'Voltou ao limite da tabela');
    return;
  }
  if (el.matches('[data-ronda-hora]')) {  // O horário do aviso das rondas
    acao('config', { ronda_hora: el.value }, `Aviso às ${el.value}`);
    return;
  }
  if (el.matches('[data-fala]')) {  // A Fala para texto
    const x = (((S.e.fala_tela || {}).opcoes) || []).find(o => o.id === el.value);
    await acao('config', { fala: el.value }, 'Fala para texto: ' + (x ? x.nome : 'automático'));
    return;
  }
  if (el.matches('[data-ch-modelo]')) {  // O modelo de cada IA com chave; Depois de responder a um teste
    const prov = el.dataset.chModelo, C = (S.e.central || {})[prov] || {}, novo = el.value === NOVO, id = novo ? C.mais_novo : el.value, x = (C.modelos || []).find(o => o.id === id);
    S.chTesta[prov] = el.value;
    render();
    await acao('central/modelo', { provedor: prov, modelo: el.value }, `Modelo: ${x ? x.nome : id}${novo ? ', o mais novo' : ''}`);
    delete S.chTesta[prov];
    render();  // sem resposta, o campo volta para o de antes
    const campo = $(`#f-ch-${prov}-modelo`);
    if (campo && document.activeElement === document.body) campo.focus({ preventScroll: true });  // desligado, ele perdeu o foco do teclado
    return;
  }
  if (el.matches('[data-or-reserva]')) {  // Quem responde quando o limite do dia do OpenRouter acaba
    await acao('config', { openrouter_reserva: el.value }, 'Se o limite do dia acabar: ' + el.options[el.selectedIndex].text);
    return;
  }
  if (el.matches('[data-ch-limite]')) {  // os limites de cada app na central
    await acao('config', { central_limites: { [el.dataset.chLimite]: Number(el.value) } }, 'Limite salvo');
    return;
  }
  if (el.matches('[data-ia-conversa]')) {  // A IA para conversar; Também as que têm a chave aqui
    const direta = !!CH[el.value];
    await acao('config', direta ? { conversa_ia: el.value } : { conversa_ia: 'ha', ia_entidade: el.value }, 'IA para conversar: ' + (nomeIA(el.value) || 'a padrão do Home Assistant'));
    return;
  }
  if (el.matches('[data-ia-fotos]')) {  // A IA para ler fotos e PDFs
    await acao('config', { ia_fotos: el.value }, 'IA para ler fotos e PDFs: ' + (nomeIA(el.value) || 'igual à de conversar'));
    return;
  }
  if (el.matches('[data-ia-pesq]')) {  // A IA para pesquisar na internet
    await acao('config', { ia_pesquisa: el.value }, 'IA para pesquisar na internet: ' + (nomeIA(el.value) || 'igual à de conversar'));
    return;
  }
  if (['numero_id', 'token', 'segredo'].includes(el.dataset.f)) {  // Salva ao sair do campo (sem o botão Salvar)
    if (el.dataset.f !== 'numero_id' && !el.value.trim()) return;  // o token e a chave vazios: fica o que estava
    const r = await acao('config', { [el.dataset.f]: el.value }, 'Salvo');
    if (r) { S.form[el.dataset.f] = el.dataset.f === 'numero_id' ? null : ''; render(); if (r.pronto) await acao('conferir', {}, null).then(x => x && x.conta && toast('Conferido com a Meta')); }
    return;
  }
  if (el.dataset.f === 'endereco' || el.dataset.f === 'endereco_mcp') {  // O do webhook e o do conector, cada um o seu
    const r = await acao('config', { [el.dataset.f]: el.value }, 'Endereço salvo');
    if (r) S.form[el.dataset.f] = null;
    render();
  } else if (el.dataset.pessoa) {
    await acao('pessoa', { id: el.dataset.pessoa, numero: el.value }, el.value.trim() ? 'Número salvo' : 'Número tirado');
  }
});

/* Arrastar para o lado na Conversa troca de conversa: o dedo para a esquerda, a seguinte da lista (mais antiga); para a direita, a
   anterior; a nova, ainda vazia, vem antes de todas. Não vale começando na borda da tela (é o Voltar do celular), num campo, numa
   fileira que rola para o lado, com a câmera aberta ou enquanto a IA responde. */
arrastarTelas({ pode: () => !S.tela && !CAM && !S.ch.fala, trocar: trocarConversa });
function deslizar(d, fim) {  // a conversa entra do lado para onde o dedo foi; no fim da lista, só um toque de leve
  const el = $('#ch-lista');
  if (!el || !el.animate || matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  el.animate(fim ? [{ transform: 'none' }, { transform: `translateX(${d > 0 ? -14 : 14}px)` }, { transform: 'none' }]
    : [{ opacity: 0, transform: `translateX(${d > 0 ? 40 : -40}px)` }, { opacity: 1, transform: 'none' }],
  { duration: fim ? 220 : 280, easing: 'cubic-bezier(0.2, 0.8, 0.2, 1)' });
}
async function trocarConversa(d) {
  const c = S.ch;
  if (c.enviando || c.trocando || !c.msgs) return;
  c.trocando = true;
  try {
    if (c.lista === undefined) c.lista = (await api.conversas()).conversas || [];
    const L = c.lista, i = L.findIndex(x => x.id === c.conversa), j = i + d;  // i = -1: a conversa nova, antes de todas
    if (j < 0 || j >= L.length) { deslizar(d, true); return; }
    const r = await api.post('conversa/abrir', { id: L[j].id }); S.ch.ronda = null; S.ch.rondas = null;
    if (S.tela) return;
    Object.assign(c, { msgs: r.mensagens || [], conversa: r.conversa || null, lista: r.conversas || L });
    render();
    deslizar(d);
  } catch (err) {
    c.lista = undefined;
    toast(err.message);
  } finally {
    c.trocando = false;
  }
}
