/* A Conversa. */
import { API } from "../api/server.js";
import { openDialog, ovSync, requestClose } from "../components/dialog.js";
import { stack } from "../components/fields.js";
import { dlgT, sectionIcon } from "../components/item-row.js";
import { nav } from "../components/nav.js";
import { b64, camera, imageFiles, loadImg, toJpeg } from "../components/photos.js";
import { SEARCH } from "../components/search-box.js";
import { fail, toast } from "../components/toast.js";
import { voiceReady } from "../components/voice.js";
import { renderView } from "../core/render.js";
import { base, hashOf, parseHash, renderedEl, sheet } from "../core/router.js";
import { houseNumber, D, aiOn, assetsOn, consOn, isSearch, itemsOn, newsOn, researchName, researchOn, researchTabs, zonesOn } from "../core/state.js";
import { ALL_TABS, moreTab } from "../core/theme.js";
import { $, COARSE, MULTI_PICK, ic } from "../helpers/format.js";
import { tooMuch } from "../shared/request-size.js";
import { draw, asText, html, chunks, travar, excerpts, valorVivo } from "../shared/lit.js";
import { Recorder, talkFor, VOICE_MAX_S, VOICE_RATE, micError } from "../shared/voice-recorder.js";
import { shortagesOf, filtersOf, searchItems, searchKind, kinds } from "./search.js";
import { setCFGALL } from "./settings-data.js";
import { NAME } from "../shared/text-sizes.js";

// ------------------------------------------------------------------ conversar com a IA (ao lado do microfone, em qualquer tela) A conversa fica até
// fechar o app. Cada pergunta leva onde a pessoa está (o item, o cômodo, a busca) e o servidor junta os dados. As telas que a resposta diz, cada uma
// com o Abrir (o open-path.js, igual em todos os apps, abre a tela, a aba e o cartão e mostra o lugar)
const screenMap = (names = []) => ({
  telas: [itemsOn() && ["#/itens", "Itens"], itemsOn() && ["#/comodos", "Cômodos"], assetsOn() && ["#/bens", "Bens"], consOn() && ["#/consumiveis", "Consumíveis"],
    consOn() && ["#/amados", "Gostos"], (itemsOn() || assetsOn()) && ["#/vendas", "Vendas"], ["#/graficos", "Gráficos"], researchOn() && ["#/pesquisas", researchName()],
    ["#/categorias", "Categorias"], ["#/relatorio", "Relatório"], ["#/config", "Configurações"], ["#/sobre", "Sobre"]].filter(Boolean),
  abas: ALL_TABS, config: "#/config",
  abre: (screen, tab) => {
    SEARCH.config = SEARCH.pesq = ""; setCFGALL(false); // a busca de antes esconderia o lugar
    const p = screen === "#/pesquisas" && researchTabs().find(([, n]) => n === names[2]);
    const h = screen + (tab || p ? `/${tab || p[0]}` : "");
    if (hashOf(parseHash(h)) === renderedEl && !sheet) renderView(true); else nav(h);
  },
  raiz: () => $("#view"), fora: '[aria-label="Seções de Configurações"]', cor: "var(--accent)" });
window.abreCaminho.mapa = screenMap; // o teste abre cada caminho do manual
export const openPath = (v) => { const names = v.split("/").map(decodeURIComponent).filter(Boolean).slice(0, 8); return window.abreCaminho.ir(names, screenMap(names)); };
const answerScreens = (m) => chunks((m.caminhos || []).filter((c) => window.abreCaminho.sabe(c, screenMap())).map((c) => html`<div class="msg-screen">${sectionIcon("pin")}
    <span class="msg-screen-t"><b>${c[c.length - 1]}</b><small>${c.slice(0, -1).join(" › ")}</small></span><button type="button" class="btn" data-abrir="${c.map(encodeURIComponent).join("/")}">${ic("chev")}Abrir</button></div>`));
// show: desenha a janela aberta agora; kept: os arquivos de uma pergunta que falhou com a janela fechada
const CHAT = { msgs: [], busy: false, show: null, kept: [] };
function chatScreen() {
  const sc = { view: base.name };
  if (sheet && sheet.itemId && D.itemById.has(sheet.itemId)) { sc.view = "item"; sc.item = sheet.itemId; }
  else if (base.name === "room") sc.room = base.id;
  else if (isSearch(base.name)) {
    // What the screen found (its filters, fields and order), not a search of its own on the server
    const q = base.q || {};
    sc.q = q.q || "";
    const { list } = searchItems(q);
    sc.ids = list.slice(0, 40).map((i) => i.id);
    sc.total = list.length;
    const KINDS = kinds(), kind = searchKind(q), F = filtersOf(kind), f = [];
    if (kind && KINDS.length) f.push((KINDS.find(([k]) => k === kind) || ["", ""])[1]);
    const r = F.room && D.rooms.find((x) => x.id === q.room);
    if (r) f.push(r.name);
    const c = F.cats.find(([k]) => k === q.cat);
    if (c) f.push(c[1]);
    if (F.falta) f.push(...shortagesOf(q).map((x) => x[1]));
    if (F.emp && q.emp) f.push("Emprestados");
    if (f.filter(Boolean).length) sc.filtros = f.filter(Boolean).join(" · ");
  }
  else if (base.name === "data") sc.tab = moreTab(base.tab);
  return sc;
}
function chatAbout(sc) {
  if (sc.item) return D.itemById.get(sc.item)?.name || "este item";
  if (sc.room) return D.roomById.get(sc.room)?.name || "este cômodo";
  if (sc.view === "search") return sc.q ? `a busca “${sc.q}”` : "a busca";
  if (sc.view === "news") return "as pesquisas da IA";
  return ""; // Fora de um item, de um cômodo, da busca ou das novidades, nada (já se sabe que é o inventário)
}
// 6 perguntas à vista (as da tela primeiro) e, em Editar perguntas, mais 20 modelos (um toque põe); as dos itens e dos cômodos, as dos bens, das
// zonas, dos consumíveis e das novidades só com cada um ligado
function chatPool() {
  const q = (ok, ...questions) => (ok ? questions : []), valued = itemsOn() || assetsOn();  // o consumível não tem valor nem vai para o seguro
  return [
    // Só perguntas que valem em qualquer casa, sem cômodos ou itens inventados
    ...q(itemsOn(), "Quais cômodos valem mais?", "Quantos itens tem cada categoria?"), ...q(valued, "O que eu devia pôr no seguro?"), ...q(itemsOn(), "Quanto vale a casa toda?",
      "Quais são os 10 itens mais caros?", "Quanto vale cada cômodo?"), ...q(valued, "Quanto vale cada categoria?"), ...q(itemsOn(), "Quais itens estão sem valor?",
      "Quais itens estão sem foto?"), "O que eu cadastrei por último?", ...q(itemsOn(), "Como faço para dividir um cômodo em zonas?"), ...q(valued, "Qual categoria vale mais?"),
    ...q(assetsOn(), "Quanto valem os bens?", "Quais imóveis e veículos eu tenho?"), ...q(itemsOn() && zonesOn(), "Quais zonas tem cada cômodo?"),
    ...q(consOn(), "Quais consumíveis nós temos?", "Quais consumíveis estão acabando?"),
    ...q(itemsOn() && newsOn(), "Alguma novidade importante nos meus itens?"), ...q(itemsOn(), "Quais eletrodomésticos eu tenho?", "Qual é o item mais caro de cada cômodo?",
      "Tem algum item repetido?", "Quais cômodos têm menos itens cadastrados?", "Quais itens têm mais de uma unidade?"), "O que eu cadastrei este mês?",
    ...q(itemsOn(), "Quais itens têm observação?", "Qual é o item mais antigo?"), "Faz um resumo do inventário", ...q(itemsOn(), "Qual cômodo eu devia revisar primeiro?",
      "Faz uma lista do que levar numa mudança", "Quais itens eu devia fotografar para o seguro?", "Separa os itens por categoria", "Quantos itens eu tenho ao todo?"),
  ];
}
function chatIdeas(sc) {
  const first = sc.item ? ["Vale a pena pôr no seguro?", "Como conservar melhor?", "Quanto vale hoje, mais ou menos?"]
    : sc.room ? ["Qual o item mais caro daqui?", "O que falta cadastrar num cômodo assim?"]
      : sc.view === "news" ? [...(newsOn() ? ["Alguma novidade importante?", "Tem algum recall?"] : []), ...(consOn() ? ["Qual consumível tem a melhor nota?"] : [])] : [];
  return [...new Set([...first, ...chatPool()])].slice(0, 6);
}
function chatModels(sc) {
  const at = chatIdeas(sc);
  return chatPool().filter((t) => !at.includes(t));
}
const withLinks = (t) => excerpts(t, /https?:\/\/[^\s<>"]+[^\s<>".,;:)!?]/g, (m) => html`<a href="${m[0]}" target="_blank" rel="noopener noreferrer">${m[0]}</a>`);
const lineTemplate = (l) => [excerpts(l, /\*\*(.+?)\*\*/g, (m) => html`<b>${withLinks(m[1])}</b>`)].flat().map((x) => (typeof x === "string" ? withLinks(x) : x));
export function chatHtml(t) { // texto simples da IA: negrito, listas, links e quebras de linha (numa lista, cada linha já é um bloco)
  const item = /^\s*[-*•]\s+/, out = [];
  asText(t).split("\n").forEach((l, i, everyOne) => {
    const li = item.test(l);
    if (i && !li && !item.test(everyOne[i - 1])) out.push(html`<br>`);
    out.push(li ? html`<span class="li">${lineTemplate(l.replace(item, ""))}</span>` : lineTemplate(l));
  });
  return chunks(out);
}
// Perguntas prontas: as da tela até a pessoa editar (Editar perguntas, guardadas no aparelho em inv.perguntas); na conversa vazia ficam à vista, e o
// ✨ ao lado da caixa abre as mesmas a qualquer momento
const QUESTIONS_KEY = "inv.perguntas";
function chatQuestions(sc) {
  try {
    const v = JSON.parse(localStorage.getItem(QUESTIONS_KEY) || "null");
    if (Array.isArray(v)) return v.filter((x) => typeof x === "string" && x.trim());
  } catch { /* sem o armazenamento do aparelho: as da tela */ }
  return chatIdeas(sc);
}
function saveQuestions(list) {
  try { if (list == null) localStorage.removeItem(QUESTIONS_KEY); else localStorage.setItem(QUESTIONS_KEY, JSON.stringify(list)); } catch { /* modo privado */ }
}
// Em Editar perguntas, Perguntas prontas e Mais perguntas fecham num toque no título, com a seta no canto (o aparelho lembra, em
// inv.perguntas-fechadas); de início, as duas abertas. Um toque numa pergunta muda o texto dela.
const QUESTIONS_SHUT = "inv.perguntas-fechadas";
function edShut() {
  try { const v = JSON.parse(localStorage.getItem(QUESTIONS_SHUT) || "[]"); return new Set(Array.isArray(v) ? v : []); } catch { return new Set(); }
}
function edToggle(k) {
  const s = edShut();
  if (s.has(k)) s.delete(k); else s.add(k);
  try { localStorage.setItem(QUESTIONS_SHUT, JSON.stringify([...s])); } catch { /* modo privado */ }
}
const edHead = (k, icon, title, shut, cls = "") => html`<button type="button" class="chat-ed-h chat-ed-fold${cls}" data-ed-fold="${k}" aria-expanded="${!shut}">${ic(icon, "sm")}<span>${title}</span><span class="chat-ed-arrow" aria-hidden="true">${ic("chev", "sm")}</span></button>`;
// Fotos e PDFs juntos; o Adicionar mais abre o mesmo de antes; com arquivo, o Falar ao lado do Enviar
export function openChat() {
  if (!aiOn()) return;
  const sc = chatScreen();
  let rec = null, opening = null; // o microfone que ouve, e o que ainda abre
  // a parte de baixo: o menu do clipe, as perguntas prontas (ou a edição delas) e os arquivos escolhidos
  const U = { menu: false, quick: false, ed: null, files: CHAT.kept.splice(0), fonte: "" };
  const entry = openDialog({
    cls: "modal chat", label: "Conversa",
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("chat", "Conversa")}</h2>
          <button type="button" class="btn ghost sm" data-new aria-label="Nova conversa" ?hidden=${!CHAT.msgs.length}>${ic("plus", "sm")}<span>Nova conversa</span></button>
          <button type="button" class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <div class="dlg-b chat-b" data-slot="msgs" aria-live="polite"></div>
        <form class="chat-f" data-chat>
          ${chatAbout(sc) ? html`<p class="chat-ctx">Sobre ${chatAbout(sc)}</p>` : ""}
          <div class="chat-extra" data-slot="extra"></div>
          <div class="chat-in"><button type="button" class="btn icon chat-clip" data-clip aria-label="Anexar" title="Anexar" aria-expanded="false">${ic("clip")}<span class="cb-n">Anexar</span></button>
            <button type="button" class="btn icon chat-cancel" data-mic-x aria-label="Cancelar: não enviar o que falei" title="Cancelar" hidden>${ic("close")}<span class="cb-n">Cancelar</span></button>
            <textarea class="input" name="t" rows="1" data-size="off" placeholder="Pergunte o que quiser" aria-label="Mensagem" enterkeyhint="send"></textarea>
            <button type="button" class="btn icon chat-q" data-quick aria-label="Perguntas prontas" title="Perguntas prontas" aria-expanded="false" hidden>${ic("spark")}<span class="cb-n">Perguntas prontas</span></button>
            <span data-slot="pri"></span></div>
        </form></div>`,
    onClose: () => { if (rec) { rec.cancel(); rec = null; } opening = CHAT.show = null; document.removeEventListener("keydown", f3); },
    // ouvindo, ou com o menu do clipe (ou as perguntas prontas) aberto, o Voltar só para o microfone ou fecha o menu ("se
    // cliquei no botão anexos e clico em voltar, ele deve fechar a parte de anexos e não sair da tela"); ovSync
    over: () => !!rec || U.menu || !!(CHAT.msgs.length && (U.quick || U.ed)),
    backOver: () => {
      if (rec) { rec.cancel(); rec = null; }
      Object.assign(U, { menu: false, quick: false, ed: null });
      redraw();
    },
  });
  // O keyboard-keys.js (igual em todos os apps) abre pelo Conversar e, com uma janela aberta, deixa a tecla passar; aqui, com a Conversa por cima, o F3
  // fecha pelo mesmo caminho do X dela
  function f3(e) {
    if (e.key !== "F3" || e.shiftKey || e.ctrlKey || e.altKey || e.metaKey || e.repeat || e.defaultPrevented) return;
    if (stack[stack.length - 1] !== entry || (window.__selectSheet && window.__selectSheet.isOpen())) return;
    e.preventDefault();
    requestClose(entry, { force: true });
  }
  document.addEventListener("keydown", f3);
  const dlg = entry.dlg, box = $('[data-slot="msgs"]', dlg), form = $("[data-chat]", dlg), ta = form.t, extra = $('[data-slot="extra"]', dlg);
  const quickBlock = () => {
    const ed = U.ed;
    const shut = edShut();
    if (ed) return html`<div class="chat-ed">${edHead("prontas", "edit", `Perguntas prontas (${ed.list.length})`, shut.has("prontas"))}
          ${shut.has("prontas") ? "" : html`${ed.list.map((q, i) => html`<div class="chat-ed-row"><textarea class="chat-ed-txt" data-ed-q="${i}" rows="${Math.min(4, Math.max(1, Math.ceil(q.length / 32)))}" maxlength="${NAME}" enterkeyhint="done" data-size="off" aria-label="Mudar “${q}”" .value=${valorVivo(q)}></textarea><button type="button" class="btn ghost icon" data-ed-rm="${i}" aria-label="Tirar “${q}”" title="Tirar">${ic("close", "sm")}</button></div>`)}
          <div class="chat-ed-new"><input class="input" data-ed-in maxlength="${NAME}" placeholder="Nova pergunta" aria-label="Nova pergunta" enterkeyhint="done" .value=${valorVivo(ed.draft)}>
            <button type="button" class="btn new-button" data-ed-add>${ic("plus")}Adicionar</button></div>`}
          ${((more) => (more.length ? html`${edHead("mais", "spark", `Mais perguntas (${more.length})`, shut.has("mais"), " chat-ed-more")}
            ${shut.has("mais") ? "" : more.map((q) => html`<button type="button" class="chat-ed-row chat-ed-template" data-ed-put="${q}" aria-label="Pôr “${q}”"><span>${q}</span><span class="chat-ed-more-ic">${ic("plus", "sm")}</span></button>`)}` : ""))(
          chatModels(sc).filter((q) => !ed.list.includes(q)))}
          <div class="chat-ed-acts"><button type="button" class="btn" data-ed-def>${ic("rotate-ccw")}Padrão</button><button type="button" class="btn primary" data-ed-ok>${ic("check")}Pronto</button></div></div>`;
    const qs = chatQuestions(sc);
    return html`${qs.length ? html`<div class="chat-ideas">${qs.map((t) => html`<button type="button" class="chip" data-idea>${ic("spark", "sm")}${t}</button>`)}</div>` : ""}
        <button type="button" class="btn ghost sm chat-ed-open" data-ed-open>${ic("edit", "sm")}Editar perguntas</button>`;
  };
  // o botão redondo da direita: com a caixa vazia, o microfone (ouvindo, o visto); com texto ou arquivo, o Enviar
  const priHtml = () => (voiceReady() && (rec || (!ta.value.trim() && !U.files.length))
    ? html`<button type="button" class="btn icon${rec ? " on" : ""}" data-mic aria-label="${rec ? "Pronto: enviar o que falei" : "Falar a pergunta"}">${ic(rec ? "check" : "mic")}<span class="cb-n">${rec ? "Pronto" : "Falar"}</span></button>`
    : html`${voiceReady() && U.files.length && !ta.value.trim() ? html`<button type="button" class="btn icon chat-speak-2" data-mic aria-label="Falar: junto com os arquivos" title="Falar">${ic("mic")}<span class="cb-n">Falar</span></button>` : ""}<button type="submit" class="btn primary icon" aria-label="Enviar">${ic("send")}<span class="cb-n">Enviar</span></button>`);
  // Ouvindo, o clipe dá lugar ao Cancelar (para o microfone sem mandar nada) e a caixa diz Ouvindo…
  const pri = () => {
    draw(priHtml(), $('[data-slot="pri"]', dlg));
    $("[data-mic-x]", dlg).hidden = !rec; $("[data-clip]", dlg).hidden = !!rec;
    $("[data-quick]", dlg).hidden = !CHAT.msgs.length || !!rec || !!U.files.length;
    ta.disabled = !!rec; ta.placeholder = rec ? "Ouvindo…" : "Pergunte o que quiser";
    ovSync();
  };
  const drawExtra = () => {
    const open = CHAT.msgs.length && !U.files.length && (U.quick || U.ed);
    draw(chunks([open ? html`<div class="chat-quick">${quickBlock()}</div>` : "", U.menu ? html`<div class="chat-menu" role="menu">
            <button type="button" class="chat-op" role="menuitem" data-op="camera">${ic("camera")}Tirar foto</button>
            <button type="button" class="chat-op" role="menuitem" data-op="fotos">${ic("image")}Escolher fotos</button>
            <button type="button" class="chat-op" role="menuitem" data-op="arquivo">${ic("file")}Escolher arquivo</button></div>` : "", U.files.length ? html`<div class="chat-prevs">${U.files.map((f, i) => html`<div class="chat-prev">${f.pdf ? html`<span class="chat-pdf">${ic("file")}</span>` : html`<img src="${f.b64}" alt="" width="40" height="40" decoding="async">`}<span>${f.nome}</span><button type="button" class="btn ghost icon" data-file-rm="${i}" aria-label="Tirar ${f.nome}" tabindex="-1">${ic("close", "sm")}</button></div>`)}${!rec ? html`<button type="button" class="chat-more" data-mais>${ic("plus", "sm")}<span>Adicionar mais</span></button>` : ""}</div>` : ""]), extra);
    const q = $("[data-quick]", dlg), clip = $("[data-clip]", dlg);
    q.hidden = !CHAT.msgs.length || !!U.files.length; q.classList.toggle("on", !!open); q.setAttribute("aria-expanded", open ? "true" : "false");
    clip.classList.toggle("on", U.menu); clip.setAttribute("aria-expanded", U.menu ? "true" : "false");
    pri();
  };
  const render = () => {
    draw(CHAT.msgs.length ? chunks([CHAT.msgs.map((m) => html`<div class="msg ${m.role === "user" ? "me" : m.error ? "ai err" : "ai"}">${(m.anexos || []).map((n) => html`<span class="msg-file">${ic("file", "sm")}${n}</span>`)}${m.role === "user" ? m.text : chatHtml(m.text)}${m.error ? html`<button type="button" class="btn sm" data-retry>${ic("refresh", "sm")}Tentar de novo</button>` : ""}</div>${answerScreens(m)}`), CHAT.busy ? html`<div class="msg ai typing" aria-label="A IA está escrevendo"><i></i><i></i><i></i></div>` : ""])
      : html`<div class="chat-empty">${quickBlock()}</div>`, box);
    $("[data-new]", dlg).hidden = !CHAT.msgs.length;
    $("[data-new]", dlg).disabled = CHAT.busy; // a resposta cairia na conversa nova
    drawExtra();
    box.scrollTop = box.scrollHeight;
  };
  const grow = () => { ta.style.height = "auto"; ta.style.height = `${Math.min(140, ta.scrollHeight + 2)}px`; };
  async function ask(files = []) {
    CHAT.busy = true; render();
    try {
      const body = { messages: CHAT.msgs.filter((m) => !m.error).map(({ role, text, anexos: attachments }) => (attachments ? { role, text, anexos: attachments } : { role, text })), screen: sc };
      const much = tooMuch(files);
      if (much) throw new Error(much);
      if (files.length) body.anexos = files.map((f) => ({ nome: f.nome, b64: f.b64 }));
      const res = await API.post("api/chat", body);
      CHAT.msgs.push({ role: "assistant", text: res.reply || "", caminhos: res.caminhos });
    } catch (e) {
      CHAT.msgs.push({ role: "assistant", text: e.message, error: true });
      CHAT.kept = files; // o arquivo volta, para mandar de novo
    }
    CHAT.busy = false;
    if (CHAT.show) CHAT.show(); // a janela pode ser outra: fechou e abriu de novo enquanto esperava
  }
  CHAT.show = () => { if (!U.files.length) U.files = CHAT.kept.splice(0); CHAT.kept = []; render(); ta.focus(); };
  // ready: uma pergunta pronta, num toque, ou o que se falou, que não mexem no que está escrito na caixa
  function send(text, ready = false) {
    const t = String(text || "").trim(), files = U.files;
    if ((!t && !files.length) || CHAT.busy) return;
    CHAT.msgs = CHAT.msgs.filter((m) => !m.error);
    CHAT.msgs.push(files.length ? { role: "user", text: t, anexos: files.map((f) => f.nome) } : { role: "user", text: t });
    Object.assign(U, { files: [], menu: false, quick: false, ed: null });
    if (!ready) { ta.value = ""; grow(); }
    ask(files);
  }
  async function addFiles(list) {
    for (const f of list) {
      const pdf = f.type === "application/pdf" || /\.pdf$/i.test(f.name || "");
      try {
        if (pdf) {
          if (f.size > 15 * 1024 * 1024) throw new Error("O arquivo passa de 15 MB, o máximo para anexar.");
          const pdfData = await b64(f); // antes do push: mandando nesse meio-tempo, o U.files já é outro
          U.files.push({ nome: f.name || "arquivo.pdf", pdf: true, b64: "data:application/pdf;base64," + pdfData });
          continue;
        }
        if (!imageFiles([f]).length) throw new Error("Escolha uma foto ou um PDF.");
        let img, url;
        try {
          try { img = await createImageBitmap(f, { imageOrientation: "from-image" }); } catch { url = URL.createObjectURL(f); img = await loadImg(url); }
          const jpeg = await b64(await toJpeg(img, 1600, 0.85));
          U.files.push({ nome: f.name || `Foto ${U.files.length + 1}.jpg`, pdf: false, b64: "data:image/jpeg;base64," + jpeg });
        } finally { if (url) URL.revokeObjectURL(url); if (img && img.close) img.close(); }
      } catch (e) { fail(e); }
    }
    if (document.contains(dlg)) drawExtra();
  }
  // As fotos e os PDFs colados vão junto da próxima mensagem, como o clipe (o paste do documento chama o onFiles da janela de cima); o texto vai
  // para a caixa
  entry.pdfs = true;
  entry.onFiles = (list) => { if (rec || CHAT.busy) return; if (!U.fonte) U.fonte = "arquivo"; addFiles(list); };
  function chooseFile(accept, multiple) {
    const inp = document.createElement("input");
    inp.type = "file"; inp.accept = accept; inp.multiple = multiple && MULTI_PICK; inp.hidden = true;
    inp.addEventListener("change", () => { const fs = [...(inp.files || [])]; inp.remove(); if (fs.length) addFiles(fs); });
    document.body.appendChild(inp); inp.click();
  }
  function addQuestion() {
    const ed = U.ed, t = ed && (ed.draft || "").trim();
    if (!t) return;
    ed.list.push(t); ed.draft = "";
    redraw(); const inp = $("[data-ed-in]", dlg); if (inp) inp.focus();
  }
  const redraw = () => (CHAT.msgs.length ? drawExtra() : render());
  async function dictate() {
    if (rec) { // segunda vez: para, transcreve e manda
      const r = rec; rec = null;
      const pcm = r.stop();
      pri();
      if (pcm.length < VOICE_RATE * 0.4) { toast("Não ouvi nada. Toque no microfone e fale."); return; }
      const mic = $("[data-mic]", dlg); if (mic) travar(mic);
      try {
        const said = String((await API.raw("POST", "api/voice", pcm)).text || "").trim();
        // com outra pergunta esperando a resposta, o que se falou fica na caixa: mandar agora o perderia
        if (CHAT.busy) { ta.value = [ta.value.trim(), said].filter(Boolean).join("\n"); grow(); pri(); } else send(said, true);
      } catch (e) { fail(e); }
      finally { const m = $("[data-mic]", dlg); if (m) m.disabled = false; }
      return;
    }
    if (opening) return;
    talkFor(houseNumber("falar_minutos"));
    const r = opening = new (window.INV_RECORDER || Recorder)(() => {});
    try { await r.start(); } catch (err) { r.cancel(); if (opening === r) { opening = null; toast(micError(err), { error: true }); } return; }
    if (opening !== r) { r.cancel(); return; } // fechou a Conversa enquanto ele abria
    opening = null; rec = r;
    setTimeout(() => { if (rec === r) $("[data-mic]", dlg)?.click(); }, VOICE_MAX_S * 1000); // no fim do tempo, como no toque do visto
    Object.assign(U, { menu: false, quick: false, ed: null });
    redraw();
  }
  form.addEventListener("submit", (e) => { e.preventDefault(); send(ta.value); });
  ta.addEventListener("input", () => { grow(); pri(); });
  // No celular (o teclado da tela), o Enter vai para a próxima linha e quem envia é o botão; com teclado de verdade, envia
  const onCellphone = () => matchMedia("(hover: none) and (pointer: coarse)").matches;
  ta.setAttribute("enterkeyhint", onCellphone() ? "enter" : "send");
  ta.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey && !e.isComposing && !onCellphone()) { e.preventDefault(); send(ta.value); } });
  dlg.addEventListener("input", (e) => {
    if (e.target.matches("[data-ed-in]") && U.ed) U.ed.draft = e.target.value;
    if (e.target.matches("[data-ed-q]") && U.ed) U.ed.list[Number(e.target.dataset.edQ)] = e.target.value; // mudar uma pergunta
  });
  dlg.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.isComposing && e.target.matches("[data-ed-in]")) { e.preventDefault(); addQuestion(); }
    if (e.key === "Enter" && !e.isComposing && e.target.matches("[data-ed-q]")) { e.preventDefault(); e.target.blur(); }
  });
  dlg.addEventListener("click", (e) => {
    const t = e.target;
    if (t.closest("[data-x]")) { requestClose(entry, { force: true }); return; }
    if (t.closest("[data-new]")) { CHAT.msgs = []; Object.assign(U, { quick: false, menu: false }); render(); if (!COARSE) ta.focus(); return; }  // No celular, sem o teclado
    const screen = t.closest("[data-abrir]");
    if (screen) { // depois de a Conversa sair (com a entrada dela no histórico)
      const before = entry.onClose;
      entry.onClose = () => { if (before) before(); setTimeout(() => openPath(screen.dataset.abrir), 0); };
      requestClose(entry, { force: true });
      return;
    }
    const idea = t.closest("[data-idea]");
    if (idea) { send(idea.textContent, true); return; }
    if (t.closest("[data-retry]")) { CHAT.msgs = CHAT.msgs.filter((m) => !m.error); const fs = U.files; U.files = []; render(); ask(fs); return; }
    if (t.closest("[data-mic-x]")) { if (rec) { rec.cancel(); rec = null; } pri(); ta.focus(); return; } // Cancelar: nada é enviado
    if (t.closest("[data-mic]")) { dictate(); return; }
    if (t.closest("[data-quick]")) { Object.assign(U, { quick: !(U.quick || U.ed), ed: null, menu: false }); drawExtra(); return; }
    if (t.closest("[data-clip]")) { U.menu = !U.menu; if (U.menu) U.quick = false; drawExtra(); return; }
    const op = t.closest("[data-op]");
    const source = op ? op.dataset.op : t.closest("[data-mais]") ? U.fonte || "fotos" : "";
    if (source) {
      U.menu = false; U.fonte = source; drawExtra();
      if (source === "camera") camera(addFiles, { max: Infinity, title: "Tirar foto" });
      else chooseFile(source === "fotos" ? "image/*" : "image/*,application/pdf", true);
      return;
    }
    const rm = t.closest("[data-file-rm]");
    if (rm) { U.files.splice(Number(rm.dataset.fileRm), 1); drawExtra(); return; }
    if (t.closest("[data-ed-open]")) { Object.assign(U, { ed: { list: chatQuestions(sc).slice(), draft: "" }, menu: false }); redraw(); return; }
    const put = t.closest("[data-ed-put]");
    if (put && U.ed) { if (!U.ed.list.includes(put.dataset.edPut)) U.ed.list.push(put.dataset.edPut); redraw(); return; }
    const edrm = t.closest("[data-ed-rm]");
    if (edrm && U.ed) { U.ed.list.splice(Number(edrm.dataset.edRm), 1); redraw(); return; }
    if (t.closest("[data-ed-add]")) { addQuestion(); return; }
    const fold = t.closest("[data-ed-fold]");
    if (fold && U.ed) { edToggle(fold.dataset.edFold); redraw(); return; }
    if (t.closest("[data-ed-def]")) { saveQuestions(null); U.ed = { list: chatIdeas(sc).slice(), draft: "" }; redraw(); return; }
    if (t.closest("[data-ed-ok]") && U.ed) {
      // uma pergunta mudada vale como ficou; uma apagada até ficar vazia sai
      const d = (U.ed.draft || "").trim(), list = U.ed.list.map((q) => String(q || "").trim()).filter(Boolean).concat(d ? [d] : []);
      saveQuestions(list.join("\n") === chatIdeas(sc).join("\n") ? null : list); // as da tela: seguem a tela
      U.ed = null; redraw();
    }
  });
  render();
  let moved = false;  // quem já tocou em algo ou andou com o Tab fica onde está: num computador lento, este foco chegava depois
  dlg.addEventListener("pointerdown", () => { moved = true; }, { once: true });
  dlg.addEventListener("keydown", (e) => { if (e.key === "Tab") moved = true; });
  if (!COARSE) setTimeout(() => { if (!moved) ta.focus(); }, 60);
}
