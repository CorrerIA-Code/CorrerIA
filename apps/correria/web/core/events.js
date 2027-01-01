/* Escrever, escolher, colar, arrastar com o dedo e as teclas. */
import { shrink, sendConversation, putAttachment } from "../api/chat.js";
import { action, api } from "../api/server.js";
import { CH, NEW, aiName } from "../components/ai-card.js";
import { foldField } from "../components/fields.js";
import { $ } from "../components/icons.js";
import { fold } from "../components/search.js";
import { closeWindow } from "../components/window.js";
import { schedulePreview, fetchSensors, renderPreview, setBoardLimit } from "../screens/board-editor.js";
import { newQuestion } from "../screens/chat.js";
import { searchChanged } from "../screens/conversations.js";
import { YT, speakButton2, fullScreen, mainAction } from "../screens/full-screen.js";
import { pickHour } from "../screens/followed-topics.js";
import { whenSays } from "../screens/rounds.js";
import { ytWide, ytIsLink, ytGo } from "../screens/youtube.js";
import { inList, showConversation, showList } from "../screens/chat-pages.js";
import { CAM } from "../shared/camera.js";
import { dragScreens } from "../shared/swipe.js";
import { toast } from "../shared/toast.js";
import { toggleConversation } from "./panel-messages.js";
import { drawScreen, render } from "./render.js";
import { S } from "./state.js";
import { pastedFiles } from "../shared/pasted-files.js";

// As Últimas chamadas abertas continuam abertas quando a tela se redesenha. Vale o toque no título: o toggle também vem de uma que já nasce
// aberta (os Últimos pedidos no computador)
document.addEventListener('click', ev => {
  const s = ev.target.closest && ev.target.closest('details > summary'), d = s && s.parentElement;
  if (!d) return;
  const opens = !d.open, has = c => d.classList.contains(c);  // o navegador abre ou fecha depois deste toque
  if (has('changes')) S.mudAberto = opens;
  else if (has('was-read')) (S.leuAberto = S.leuAberto || {})[d.dataset.v] = opens;  // O que cada IA conectada leu
  else if (has('round-last')) S.rondaUltAberta = opens;
  else if (has('nb-last')) S.nbAberto = opens;  // Os Últimos envios do Gemini Notebook
  else if (has('trk-hist')) (S.trackOpen = S.trackOpen || {})[d.dataset.v] = opens;  // O histórico de cada encomenda
  else if (has('trk-how')) S.trackHow = opens;
  else if (has('yt-how-to')) S.ytComoAberto = opens;  // O Como criar outra chave do YouTube
  else if (has('ch-how-to')) (S.chComo = S.chComo || {})[d.dataset.v] = opens;
  else if (has('reader-used')) S.readerUsed = opens;
  else if (has('ch-used')) S.chUsado = opens;  // O Quem usou, recolhido como o Como criar outra chave
  else if (has('usage-where')) S.usoOndeAberto = opens;
  else if (has('usage-last')) S.usoAberto = opens;
}, true);
document.addEventListener('input', ev => {
  const el = ev.target;
  // O campo de número é o de texto, e o que não é número sai ao digitar
  if (el.hasAttribute && el.hasAttribute('data-hora')) {  // A hora escrita à mão, com os dois pontos no lugar
    const d = el.value.replace(/\D/g, '').slice(0, 4), v = d.length > 2 ? `${d.slice(0, -2)}:${d.slice(-2)}` : d;
    if (v !== el.value) el.value = v;
    S.num[el.id] = v; return;
  }
  if (el.hasAttribute && el.hasAttribute('data-digitos')) { const v = el.value.replace(/\D/g, ''); if (v !== el.value) el.value = v; S.num[el.id] = v; if (S.qd && el.dataset.qdLimit) setBoardLimit(el.dataset.qdLimit, v); if (S.qd && el.id === 'qd-copies') { S.qd.quantas = v ? Number(v) : ''; S.qd.copiesOther = true; } return; }
  if (el.hasAttribute && el.hasAttribute('data-escrito')) { S.num[el.id] = el.value; return; }  // Um campo de texto de janela
  if (el.dataset.busca) { searchChanged(el); return; }
  if (el.id === 'yt-q') {  // O link ou a busca do YouTube
    YT.q = el.value;
    const x = $('#yt .search-x'), n = $('#yt-go-n');
    if (x) x.hidden = !el.value;
    if (n) n.textContent = !(YT.dados && YT.dados.chave) || ytIsLink(el.value) ? 'Abrir' : 'Procurar';
    return;
  }
  if (el.dataset.f) S.form[el.dataset.f] = el.value;
  if (el.id === 'ch-ed-txt' && S.ch.editando) S.ch.editando.rascunho = el.value;
  if (S.qd && el.id === 'qd-nome') { S.qd.nome = el.value; S.qd.falta = false; }  // A lista do Quadro que se edita
  if (S.qd && el.id === 'qd-nome' && S.qdVer) { schedulePreview(); renderPreview(); }  // E a Prévia (o nome é o título dela), se aberta
  if (S.qd && el.id === 'qd-album') { S.qd.album = el.value; S.qd.falta = false; }
  if (S.qd && el.id === 'qd-busca') { S.qdBusca = el.value; fetchSensors(el.value); }
  if (S.ed) {  // O editor das rondas guarda o que se escreve (a tela é refeita a cada toque)
    if (el.id === 'rd-nome') { S.ed.nome = el.value; S.ed.falta = false; }
    if (el.id === 'rd-objetivo') S.ed.resumo = el.value;
    if (el.dataset.rdP != null && S.ed.etapas[Number(el.dataset.rdP)]) S.ed.etapas[Number(el.dataset.rdP)].pergunta = el.value;
    if (el.dataset.rdL != null && S.ed.etapas[Number(el.dataset.rdL)]) S.ed.etapas[Number(el.dataset.rdL)].pedido = el.value;
    if (el.dataset.rdQ != null && S.ed.etapas[Number(el.dataset.rdQ)]) {  // O que foi entendido aparece na hora, embaixo do campo
      S.ed.etapas[Number(el.dataset.rdQ)].quando = el.value;
      const says = $(`[data-rd-diz="${el.dataset.rdQ}"]`);
      if (says) says.textContent = whenSays(el.value, (S.editor || {}).comodos);
    }
  }
  if (el.dataset.edI != null && S.ch.editando) S.ch.editando.lista[Number(el.dataset.edI)] = el.value;  // Mudar uma pergunta
  if (el.id === 'ch-txt') {
    S.ch.texto = el.value;
    if (!(window.CSS && CSS.supports && CSS.supports('field-sizing', 'content'))) { el.style.height = 'auto'; el.style.height = Math.min(el.scrollHeight, 140) + 'px'; }
    const b = $('#ch-pri');  // o microfone vira Enviar ao escrever (e volta com a caixa vazia)
    if (b && (b.dataset.a !== mainAction(S.e) || !$('.ch-speak-2') !== !speakButton2(S.e))) drawScreen();
  }
});
/* O Enter envia (o Shift+Enter quebra a linha, como no WhatsApp Web, no Telegram e no Slack) quando há um teclado de verdade: um computador (um
   mouse ou um touchpad), ou uma tecla de letra que não veio do teclado da tela (o do Android manda 229). No celular, o Enter do teclado da tela
   quebra a linha. */
let realKey = false;
document.addEventListener('keydown', ev => { if (ev.key && ev.key.length === 1 && ev.keyCode !== 229 && !ev.isComposing) realKey = true; }, true);
// O celular é o aparelho cujo jeito principal de usar é o dedo; com uma tecla de verdade apertada, é teclado
export const onCellphone = () => matchMedia('(hover: none) and (pointer: coarse)').matches;
const withKeyboard = () => realKey || !onCellphone();
document.addEventListener('keydown', ev => {
  // Ctrl+Espaço abre a Conversa e, aberta, recolhe (na Tela cheia; fora dela, o cursor vai para a caixa)
  if (ev.ctrlKey && !ev.altKey && !ev.metaKey && (ev.code === 'Space' || ev.key === ' ')) {
    ev.preventDefault();
    if (S.cheia) return toggleConversation();
    const t = $('#ch-txt'); if (t) t.focus();
    return;
  }
  // O Esc fecha a janela (o X saiu do Tab); com a pergunta de salvar aberta, fecha só a pergunta (continua editando)
  if (ev.key === 'Escape' && document.getElementById('window') && !CAM && !(window.__selectSheet && window.__selectSheet.isOpen && window.__selectSheet.isOpen())) {
    ev.preventDefault();
    if (S.sair) { S.sair = false; render(); } else if (S.qdVer) { S.qdVer = false; render(); } else closeWindow();  // A Prévia primeiro
    return;
  }
  // Tela cheia: o Esc sai (a câmera e o menu do anexo fecham antes, pelo Esc deles)
  if (ev.key === 'Escape' && YT.amplo) { ytWide(false); return; }  // O Esc volta do Ampliar
  if (ev.key === 'Enter' && !ev.isComposing && ev.target.id === 'yt-q') { ev.preventDefault(); ytGo(); return; }
  if (ev.key === 'Escape' && S.cheia && !CAM && !S.ch.menu) { fullScreen(false); return; }
  if ((ev.key === 'Enter' || ev.key === ' ') && ev.target.matches && ev.target.matches('.rot[data-fold]')) { ev.preventDefault(); return fold(ev.target); }
  if ((ev.key === 'Enter' || ev.key === ' ') && ev.target.matches && ev.target.matches('.fold-field[data-campo]')) { ev.preventDefault(); return foldField(ev.target); }
  // com teclado, Enter envia (Shift+Enter quebra a linha); no celular, o botão Enviar
  if (ev.key === 'Enter' && !ev.shiftKey && !ev.isComposing && ev.target.id === 'ch-txt' && withKeyboard()) { ev.preventDefault(); sendConversation(); }
  if (ev.key === 'Enter' && !ev.isComposing && ev.target.id === 'ch-ed-txt') { ev.preventDefault(); newQuestion(); }
  if (ev.key === 'Enter' && !ev.isComposing && ev.target.id === 'tp-site') { ev.preventDefault(); $('[data-a="tp-site-add"]').click(); }  // põe o site, e não salva a janela
  if (ev.key === 'Enter' && !ev.isComposing && ev.target.dataset && ev.target.dataset.edI != null) { ev.preventDefault(); ev.target.blur(); }
  // num campo de uma linha de um cartão, o Enter faz o botão verde de baixo dele (Salvar, Concluir)
  if (ev.key === 'Enter' && !ev.isComposing && !ev.defaultPrevented && ev.target.matches && ev.target.matches('.card input.inp:not([readonly]):not([type="search"])') && !document.getElementById('window')) {
    const green = [...ev.target.closest('.ch-ed-new, .sub-box, .card').querySelectorAll('.btn.pri')].find(b => !b.disabled && ev.target.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING);
    if (green) { ev.preventDefault(); green.click(); }
  }
});
async function attachFiles(fs) {
  for (const f of fs) {
    const photo = /^image\/(jpeg|png|webp)$/.test(f.type), most = (S.e && S.e.arquivo_mb) || 15;  // a foto encolhe antes de ir
    if (!photo && f.size > most * 1024 * 1024) { toast(`O arquivo passa de ${most} MB: mande um menor.`); continue; }
    const b64 = await new Promise((ok2, error) => { const r = new FileReader(); r.onload = () => ok2(r.result); r.onerror = error; r.readAsDataURL(f); });
    // A foto da galeria vai como a da câmera, com até 1600 px (o app guarda e manda aos outros apps)
    if (!putAttachment({ nome: f.name || 'Foto', b64: photo ? await shrink(b64) : b64 })) break;
  }
  render();
}
// Com a caixa da Conversa à vista, as fotos e os PDFs colados vão junto da próxima mensagem (como o clipe); o texto colado continua indo para a
// caixa
document.addEventListener('paste', ev => {
  const t = $('#ch-txt');
  if (!t || t.disabled) return;
  const fs = pastedFiles(ev).filter(f => /^image\//.test(f.type) || f.type === 'application/pdf');
  if (!fs.length) return;
  ev.preventDefault();
  if (!S.ch.fonte) S.ch.fonte = 'arquivo';
  attachFiles(fs);
});
/* Com a janela de escolher o arquivo aberta, a tela se redesenha e o campo sai da página, com o arquivo escolhido. Por isso o campo
   tocado fica guardado e avisa também quando já saiu */
export function chooseFile(i) {
  if (!i) return;
  i.onchange = () => { if (!i.isConnected) chosenFile(i); };
  i.click();
}
async function chosenFile(el) {
  const fs = Array.from(el.files || []);
  el.value = '';
  if (el.id !== 'data-file') { await attachFiles(fs); return; }  // as fotos ou o PDF da conversa
  const f = fs[0];  // O .zip do Importar; a troca só depois de confirmar
  if (!f) return;
  if (f.size > 30 * 1024 * 1024) { toast('O arquivo passa de 30 MB, o máximo para importar.'); return; }
  const b64 = await new Promise((ok2, error) => { const r = new FileReader(); r.onload = () => ok2(r.result); r.onerror = error; r.readAsDataURL(f); });
  S.importar = { nome: f.name || 'backup.zip', b64 };
  render();
}
document.addEventListener('change', async ev => {
  const el = ev.target;
  if (el.type === 'file') { await chosenFile(el); return; }
  if (el.matches('[data-resumo-hora]')) {
    action('config', { resumo_hora: el.value }, `Resumo às ${el.value}`);
    return;
  }
  if (el.matches('[data-tp-hour]')) {
    pickHour(el.value);
    return;
  }
  if (el.matches('[data-desp-hora]')) {
    action('config', { desp_hora: el.value }, `Aviso às ${el.value}`);
    return;
  }
  if (el.matches('[data-entregas-hora]')) {
    action('emails/mudar', { entregas_hora: el.value }, el.value ? `Aviso às ${el.value}` : 'Sem aviso das encomendas');
    return;
  }
  if (el.matches('[data-google-hora]')) {
    action('google/quando', { hora: el.value }, `As planilhas atualizam às ${el.value}`);
    return;
  }
  if (el.id === 'f-yt-limit') {  // Vazio, o limite da tabela
    await action('config', { youtube_limite: Number(el.value) || null }, Number(el.value) ? `Até ${el.value} buscas por dia` : 'Voltou ao limite da tabela');
    return;
  }
  if (el.matches('[data-ronda-hora]')) {  // O horário do aviso das rondas
    action('config', { ronda_hora: el.value }, `Aviso às ${el.value}`);
    return;
  }
  if (el.matches('[data-fala]')) {  // A fala para texto
    const x = (((S.e.fala_tela || {}).opcoes) || []).find(o => o.id === el.value);
    await action('config', { fala: el.value }, 'Passar a fala para texto: ' + (x ? x.nome : 'automático'));
    return;
  }
  if (el.matches('[data-ch-modelo]')) {  // O modelo de cada IA com chave; Depois de responder a um teste
    const prov = el.dataset.chModelo, C = (S.e.central || {})[prov] || {}, newItem = el.value === NEW, id = newItem ? C.mais_novo : el.value, x = (C.modelos || []).find(o => o.id === id);
    S.chTesta[prov] = el.value;
    render();
    await action('central/modelo', { provedor: prov, modelo: el.value }, `Modelo: ${x ? x.nome : id}${newItem ? ', o mais novo' : ''}`);
    delete S.chTesta[prov];
    render();  // sem resposta, o campo volta para o de antes
    const field = $(`#f-ch-${prov}-model`);
    if (field && document.activeElement === document.body) field.focus({ preventScroll: true });  // desligado, ele perdeu o foco do teclado
    return;
  }
  if (el.matches('[data-or-reserva]')) {  // Quem responde quando o limite do dia do OpenRouter acaba
    await action('config', { openrouter_reserva: el.value }, 'Se o limite do dia acabar: ' + el.options[el.selectedIndex].text);
    return;
  }
  if (el.matches('[data-ch-limite]')) {  // os limites de cada app na central
    await action('config', { central_limites: { [el.dataset.chLimite]: Number(el.value) } }, 'Limite salvo');
    return;
  }
  if (el.matches('[data-ia-conversa]')) {  // A IA para conversar; Também as que têm a chave aqui
    const direct = !!CH[el.value];
    await action('config', direct ? { conversa_ia: el.value } : { conversa_ia: 'ha', ia_entidade: el.value }, 'IA para conversar: ' + (aiName(el.value) || 'a padrão do Home Assistant'));
    return;
  }
  if (el.matches('[data-ia-fotos]')) {  // A IA para ler fotos e PDFs
    await action('config', { ia_fotos: el.value }, 'IA para ler fotos e PDFs: ' + (aiName(el.value) || 'igual à de conversar'));
    return;
  }
  if (el.matches('[data-ia-pesq]')) {  // A IA para pesquisar na internet
    await action('config', { ia_pesquisa: el.value }, 'IA para pesquisar na internet: ' + (aiName(el.value) || 'igual à de conversar'));
    return;
  }
  if (['numero_id', 'token', 'segredo'].includes(el.dataset.f)) {  // Salva ao sair do campo (sem o botão Salvar)
    if (el.dataset.f !== 'numero_id' && !el.value.trim()) return;  // o token e a chave vazios: fica o que estava
    const r = await action('config', { [el.dataset.f]: el.value }, 'Salvo');
    if (r) { S.form[el.dataset.f] = el.dataset.f === 'numero_id' ? null : ''; render(); if (r.pronto) await action('conferir', {}, null).then(x => x && x.conta && toast('Conferido com a Meta')); }
    return;
  }
  if (el.dataset.f === 'endereco' || el.dataset.f === 'endereco_mcp') {  // O do webhook e o do conector, cada um o seu
    const r = await action('config', { [el.dataset.f]: el.value }, 'Endereço salvo');
    if (r) S.form[el.dataset.f] = null;
    render();
  } else if (el.dataset.pessoa) {
    await action('pessoa', { id: el.dataset.pessoa, numero: el.value }, el.value.trim() ? 'Número salvo' : 'Número tirado');
  }
});

/* Arrastar para o lado na Conversa troca de conversa: o dedo para a esquerda, a seguinte da lista (mais antiga); para a direita, a
   anterior; a nova, ainda vazia, vem antes de todas. Não vale começando na borda da tela (é o Voltar do celular), num campo, numa
   fileira que rola para o lado, com a câmera aberta ou enquanto a IA responde. */
dragScreens({ pode: () => !S.tela && !CAM && !S.ch.fala, trocar: switchConversation });
function swipe(d, end) {  // a conversa entra do lado para onde o dedo foi; no fim da lista, só um toque de leve
  const el = $('#ch-lista');
  if (!el || !el.animate || matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  el.animate(end ? [{ transform: 'none' }, { transform: `translateX(${d > 0 ? -14 : 14}px)` }, { transform: 'none' }]
    : [{ opacity: 0, transform: `translateX(${d > 0 ? 40 : -40}px)` }, { opacity: 1, transform: 'none' }],
  { duration: end ? 220 : 280, easing: 'cubic-bezier(0.2, 0.8, 0.2, 1)' });
}
async function switchConversation(d) {
  const c = S.ch;
  if (c.enviando || c.trocando || !c.msgs) return;
  if (!c.conversa && d < 0) { swipe(d, true); return; }  // a nova vem antes de todas
  c.trocando = true;
  try {
    const r = await api.post('conversa/abrir', { id: c.conversa || '', passo: d, ...inList() });  // o servidor sabe a vizinha, também a que a lista não mostrou
    if (r.fim) { swipe(d, true); return; }
    S.ch.ronda = null; S.ch.rondas = null;
    if (S.tela) return;
    showConversation(r); showList(r);
    render();
    swipe(d);
  } catch (err) {
    c.lista = undefined;
    toast(err.message);
  } finally {
    c.trocando = false;
  }
}
