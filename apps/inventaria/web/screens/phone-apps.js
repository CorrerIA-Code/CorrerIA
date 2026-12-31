/* Os apps do celular e do computador que têm novidades. */
import { API, didNotLoad } from "../api/server.js";
import { setUsageWhereOpen, setUsageOpen, whenShort } from "../components/ai-usage.js";
import { confirmBox, enableForm, openDialog, requestClose } from "../components/dialog.js";
import { dlgT, oti } from "../components/item-row.js";
import { b64, imageFiles, loadImg, pickFiles, toJpeg } from "../components/photos.js";
import { nothingSearch, searchFor, hasAll } from "../components/search-box.js";
import { fail, toast } from "../components/toast.js";
import { finalizeThen } from "../components/viewer.js";
import { JAN, dialogAdded } from "../core/add-window.js";
import { aiOn, someApp, newsOn } from "../core/state.js";
import { $, $$, cursorNo, ic, int, norm } from "../helpers/format.js";
import { inRequests } from "../shared/request-size.js";
import { draw, html, live, chunks, travar, valorVivo } from "../shared/lit.js";
import { refuse } from "../shared/refuse-field.js";
import { APPS_NONE, APPS_WITHOUT_SENSOR, PC_NONE, appOf, newsSt, pcButtons, putNews, renderNews } from "./research-news.js";
import { newsOv } from "./research.js";
import { loadPeople } from "./settings-integrations.js";
import { joinE, saveNews } from "./settings-news.js";
import { warNoticeOn } from "./settings-options.js";
import { NAME } from "../shared/text-sizes.js";

// Opções › Novidades: logo abaixo de Apps do celular, os apps que o sensor achou, recolhidos em Apps detectados (n), embaixo dos celulares de onde eles
// vêm; de cada app, de quem, quando foi usado e se é acompanhado; sem app, o que fazer
export let appsDetOpen = false, appsInactiveOpen = false, appsDetSearch = "";
export function setAppsDetSearch(v) { return (appsDetSearch = v); }
// Buscar app, pelo nome ou pelo pacote, sem acento; mostra só os que batem (e abre Inativos se um estiver lá)
const appMatches = (a, q) => !q.trim() || hasAll(norm(`${a.nome} ${a.pacote}`), norm(q.trim()));
export function filterAppsDet() {
  const box = $('#view .apps-detail');
  if (!box) return;
  const q = appsDetSearch;
  let n = 0;
  for (const li of $$(".app-detail", box)) { const ok = !q.trim() || hasAll(norm(li.dataset.busca || ""), norm(q.trim())); li.hidden = !ok; n += ok ? 1 : 0; }
  const inat = $(".apps-inactive", box);
  if (inat) {
    const vis = $$(".app-detail:not([hidden])", inat).length;
    inat.hidden = !!q.trim() && !vis;
    if (q.trim() && vis) inat.open = true;
  }
  const nothingVal = $("[data-apps-nada]", box);
  if (nothingVal) nothingVal.hidden = !q.trim() || n > 0;
}
/** De quais celulares vêm os apps: uma chave por sensor que diz o app aberto; o que ninguém escolheu vem como sugestão. */
function sensorsHtml(A) {
  const L = A.da_casa || [];
  if (!L.length) return "";
  return html`<div class="field app-sensors"><span class="lbl">${oti("phone")}De quais celulares vêm os apps</span><ul class="app-detail-l">${L.map((x) => {
    const id = "app-sensor-" + x.entity.replace(/[^a-z0-9]/gi, "-");
    return html`<li class="app-detail"><div class="app-detail-t"><b id="${id}">${x.nome}</b>
        <span class="nm">${x.sumiu ? "O sensor não existe mais. Desligue." : [!x.on && x.sugestao ? "Sugestão" : "", joinE(x.pessoas || []), x.agora || "Sem app agora"].filter(Boolean).join(" · ")}</span></div>
        <label class="switch"><input type="checkbox" role="switch" switch data-input="app-sensor" data-sensor="${x.entity}" aria-labelledby="${id}" .checked=${live(!!x.on)}><span class="track" aria-hidden="true"></span></label></li>`;
  })}</ul></div>`;
}
const phones = () => (newsOv && newsOv.apps && newsOv.apps.da_casa) || [];
export function chosenSensors(sensor, on) {
  const now = phones().filter((x) => x.on).map((x) => x.entity).filter((x) => x !== sensor);
  return on ? [...now, sensor] : now;
}
// Marca já na lista daqui: o segundo celular ligado antes da resposta do primeiro ia sem ele
export async function chooseSensor(sensor, on) {
  const chosen = chosenSensors(sensor, on), mark = (v) => { for (const x of phones()) if (x.entity === sensor) x.on = v; };
  mark(on);
  if (await saveNews({ news_sensores: chosen }, on ? "Celular ligado" : "Celular desligado")) loadAppsDet();
  else { mark(!on); paintAppsDet(); }
}
export function appsDetHtml() {
  const A = newsOv && newsOv.apps;
  if (!A) return html`<p class="help">Procurando os apps dos celulares…</p>`;
  const L = (A.lista || []).toSorted((x, y) => x.nome.localeCompare(y.nome, "pt-BR"));
  if (!L.length) return html`${sensorsHtml(A)}<p class="help">${A.sensores ? APPS_NONE : (A.da_casa || []).length ? "Ligue o seu celular aqui em cima." : APPS_WITHOUT_SENSOR()}</p>${locateBtn()}`;
  // Cada app com a sua chave: desligada, fica fora da pesquisa das novidades (a escolha da pessoa vale sobre a da IA); ligada, é conferido. Um novo
  // vem ligado (a IA ainda vai escolher); um que a IA deixou de fora vem desligado, com o porquê.
  const on = (a) => a.conferir === true || !!a.res || (a.conferir == null && !a.manual);
  const when = (a) => (a.res ? "" : a.conferir == null ? "novo" : a.conferir === false && !a.manual ? "a IA deixou de fora" : "");
  const row = (a) => {
    const id = "app-detail-" + a.pacote.replace(/[^a-z0-9]/gi, "-");
    // O Ver novidades na largura toda, embaixo do nome e da chave (como os outros botões dos apps)
    return html`<li class="app-detail" data-busca="${`${a.nome} ${a.pacote}`}" ?hidden=${live(!appMatches(a, appsDetSearch))}><div class="app-detail-t"><b id="${id}">${a.nome}</b>
        <span class="nm">${[joinE(a.pessoas || []), a.ultimo ? `usado ${whenShort(a.ultimo)}` : a.ia ? "pela IA" : "", when(a)].filter(Boolean).join(" · ")}</span></div>
        <label class="switch"><input type="checkbox" role="switch" switch data-input="app-considerar" data-pkg="${a.pacote}" aria-labelledby="${id}" .checked=${live(!!on(a))}><span class="track" aria-hidden="true"></span></label>
        <div class="app-detail-b"><button type="button" class="btn" data-act="app-open" data-id="${a.pacote}" aria-label="Ver novidades de ${a.nome}">${ic("spark", "sm")}Ver novidades</button>
          <button type="button" class="btn icon" data-act="app-rename" data-id="${a.pacote}" aria-label="Renomear ${a.nome}" title="Renomear">${ic("edit")}</button>
          <button type="button" class="btn icon" data-act="app-del" data-id="${a.pacote}" tabindex="-1" aria-label="Apagar ${a.nome}" title="Apagar">${ic("trash")}</button></div></li>`;
  };
  const actives = L.filter(on), inactives = L.filter((a) => !on(a));
  const search = appsDetSearch.trim(), matches = (a) => appMatches(a, search);
  return html`${sensorsHtml(A)}<details class="news-out apps-detail" ?open=${live(!!appsDetOpen)}><summary>${ic("chev", "sm")}${oti("phone")}Apps detectados (${int(L.length)})</summary>
      ${locateBtn()}
      ${L.length > 6 ? chunks([searchFor({ 'data-input': 'apps-busca' }, "Procurar app", appsDetSearch), nothingSearch("apps-busca", { 'data-apps-nada': '', ...(search && !L.some(matches) ? null : { hidden: true }) })]) : ""}
      ${actives.length ? html`<ul class="app-detail-l" data-results>${actives.map(row)}</ul>` : ""}
      ${inactives.length ? html`<details class="news-out apps-inactive" ?open=${live(!!(appsInactiveOpen || (search && inactives.some(matches))))} ?hidden=${live(!!search && !inactives.some(matches))}><summary>${ic("chev", "sm")}${oti("archive")}Inativos (${int(inactives.length)})</summary>
        <ul class="app-detail-l" data-results>${inactives.map(row)}</ul></details>` : ""}</details>`;
}
// Os apps do computador em Opções: cada um com o Ver novidades, o Renomear e o Apagar; embaixo, o Novo app e o Encontrar com IA. Abertos de início.
let pcDetOpen = true;
export function pcDetHtml() {
  const P = newsOv && newsOv.pc;
  if (!P) return html`<p class="help">Carregando…</p>`;
  const L = (P.lista || []).toSorted((x, y) => x.nome.localeCompare(y.nome, "pt-BR"));
  const row = (a) => html`<li class="app-detail" data-busca="${a.nome}"><div class="app-detail-t"><b>${a.nome}</b><span class="nm">${[a.ia ? "pela IA" : "", newsSt(a.res)].filter(Boolean).join(" · ")}</span></div>
        <div class="app-detail-b"><button type="button" class="btn" data-act="app-open" data-id="${a.pacote}" aria-label="Ver novidades de ${a.nome}">${ic("spark", "sm")}Ver novidades</button>
          <button type="button" class="btn icon" data-act="app-rename" data-id="${a.pacote}" aria-label="Renomear ${a.nome}" title="Renomear">${ic("edit")}</button>
          <button type="button" class="btn icon" data-act="app-del" data-id="${a.pacote}" tabindex="-1" aria-label="Apagar ${a.nome}" title="Apagar">${ic("trash")}</button></div></li>`;
  return html`<details class="news-out apps-detail part-detail" ?open=${live(!!pcDetOpen)}><summary>${ic("chev", "sm")}${oti("monitor")}Seus apps (${int(L.length)})</summary>
      ${L.length ? html`<ul class="app-detail-l">${L.map(row)}</ul>` : html`<p class="help">${PC_NONE}</p>`}${pcButtons(false)}</details>`;
}
// o Novo app: o nome, como na loja do computador
export function openNewPc(cel = false) {
  const entry = openDialog({
    cls: "modal narrow", label: "Novo app",
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT(cel ? "phone" : "monitor", "Novo app")}</h2><button class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <form class="dlg-b" data-pn><div class="form">
          <div class="field"><label for="pn-nome">Nome</label><textarea id="pn-nome" class="input grow" rows="1" name="nome" aria-required="true" maxlength="${NAME}" placeholder="${cel ? "Ex.: Rádio da Cidade" : "Ex.: Editor Fácil"}" autocomplete="off"></textarea>
            <p class="help">A IA confere as novidades deste app junto com as dos outros.</p></div>
          <div class="formerr" data-err hidden></div>
        </div></form>
        <div class="dlg-f"><button type="button" class="btn other" data-outro>${ic("plus")}Adicionar e abrir outro</button><button class="btn primary" data-ok>${ic("plus")}Adicionar</button></div></div>`,
  });
  const form = $("[data-pn]", entry.dlg), err = $("[data-err]", entry.dlg);
  cursorNo(form.nome);
  let isGoing = false;
  // O outro adiciona e deixa a janela limpa (na janela do CorrerIA, o adicionado)
  const go = async (other = false) => {
    if (isGoing) return;
    const name = form.nome.value.trim();
    if (!name) { err.hidden = false; err.textContent = "Escreva o nome do app."; refuse(form.nome); return; }
    isGoing = true;
    try {
      const r = cel ? await API.post("api/news/apps/adicionar", { apps: [{ nome: name }] }) : await API.post("api/news/pc", { nome: name });
      if (cel && !r.adicionados) throw new Error(`${name} já está nos apps do celular.`);
      const wasSaved = r.nome || name;
      delete r.id; delete r.nome; delete r.adicionados;
      putNews(r);
      pcDetOpen = true;
      if (other) {
        paintAppsDet(); renderNews();
        form.nome.value = ""; err.hidden = true;
        dialogAdded(wasSaved);
        toast("Adicionado. Pode adicionar o próximo.");
        return;
      }
      JAN.salvo = wasSaved;
      finalizeThen(entry, () => { paintAppsDet(); renderNews(); toast(`${wasSaved} adicionado`); });
    } catch (e) { err.hidden = false; err.textContent = e.message; }
    finally { isGoing = false; }
  };
  enableForm(entry, form, go);
}
// Renomear um app de Apps detectados (vale na tela, nas buscas da IA e nos avisos); vazio volta ao nome de antes
export function openAppName(a) {
  const entry = openDialog({
    cls: "modal narrow", label: "Renomear app",
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("edit", "Renomear app")}</h2><button class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <form class="dlg-b" data-an><div class="form">
          <div class="field"><label for="an-name">Nome</label><textarea id="an-name" class="input grow" rows="1" name="nome" maxlength="${NAME}" placeholder="${a.nome}" autocomplete="off" .value=${valorVivo(a.nome)}></textarea></div>
          <div class="formerr" data-err hidden></div>
        </div></form>
        <div class="dlg-f"><button class="btn primary" data-ok>${ic("check")}Salvar</button></div></div>`,
  });
  const form = $("[data-an]", entry.dlg), err = $("[data-err]", entry.dlg);
  cursorNo(form.nome, true);
  const go = async () => {
    const name = form.nome.value.trim();
    if (name === a.nome) { requestClose(entry, { force: true }); return; }
    try {
      putNews(await API.put("api/news/app/nome", { pacote: a.pacote, nome: name }));
      const newItem = appOf(a.pacote);
      finalizeThen(entry, () => { paintAppsDet(); renderNews(); toast(`Renomeado: ${newItem ? newItem.nome : name}`); });
    } catch (e) { err.hidden = false; err.textContent = e.message; }
  };
  enableForm(entry, form, go);
}
// Apagar um app de Apps detectados (com o que foi achado dele); volta se for usado de novo no celular
export async function removeApp(a) {
  const ok = await confirmBox({ title: `Apagar ${a.nome}?`, body: a.pc ? "Sai da lista, com as novidades achadas." : "Sai da lista. Volta se for usado de novo no celular.", ok: "Apagar", danger: true });
  if (!ok) return;
  try {
    putNews(await API.del(`api/news/app?pacote=${encodeURIComponent(a.pacote)}`));
    paintAppsDet(); filterAppsDet(); renderNews();
    toast(`${a.nome} apagado`);
  } catch (e) { fail(e); }
}
// Encontrar apps com IA: prints da lista de apps do celular ou os nomes colados; a IA lê, a pessoa marca quais entram em Apps detectados
// (acompanhados). Só com a IA ligada.
const locateBtn = () => (aiOn() ? html`<button type="button" class="btn block app-detail-ai" data-act="apps-ia">${ic("spark")}Encontrar com IA</button>` : "");
export function openAppsFinder(pc = false) {
  const F = { fotos: [], texto: "", step: "entrada", lidos: [], erro: "", lendo: false };
  const route = pc ? "api/news/pc" : "api/news/apps";
  const entry = openDialog({
    cls: "modal", label: "Encontrar com IA",
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("spark", "Encontrar com IA")}</h2><button type="button" class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <div class="dlg-b"><p class="news-of">Apps do ${pc ? "computador" : "celular"}</p><div data-slot="af"></div></div><div class="dlg-f" data-slot="af-f"></div></div>`,
  });
  const dlg = entry.dlg, body = $('[data-slot="af"]', dlg), foot = $('[data-slot="af-f"]', dlg);
  const can = () => F.fotos.length > 0 || F.texto.trim().length > 0;
  function render() {
    if (F.step === "lendo") {
      draw(html`<div class="ai-wait"><span class="spin lg"></span><b>Lendo com IA…</b><span>Pode levar até um minuto.</span></div>`, body);
      draw("", foot);
      return;
    }
    if (F.step === "revisao") {
      const n = F.lidos.filter((x) => x.on).length;
      draw(chunks([F.lidos.length ? html`<ul class="apps-findings">${F.lidos.map((x, i) => html`<li><label class="check${x.ja ? " already" : ""}"><span class="nfce-ck"><input type="checkbox" class="nfce-chk" data-af="${i}" .checked=${live(!!x.on)} ?disabled=${x.ja}><span class="pk" aria-hidden="true">${ic("check", "sm")}</span></span>
            <span><b>${x.nome}</b>${x.ja ? html`<small>${pc ? "já está na lista" : "já está em Apps detectados"}</small>` : x.sistema ? html`<small>do sistema</small>` : ""}</span></label></li>`)}</ul>`
        : html`<p class="muted">A IA não achou apps.</p>`, F.faltou ? html`<p class="formerr">${F.faltou}</p>` : ""]), body);
      draw(html`<button type="button" class="btn" data-af-act="voltar">${ic("back")}Voltar</button>
          <button type="button" class="btn primary" data-af-act="add" ?disabled=${!n}>${ic("plus")}${n === 1 ? "Adicionar 1 app" : n ? `Adicionar ${n} apps` : "Adicionar"}</button>`, foot);
      return;
    }
    draw(html`<div class="form">
          ${F.fotos.length ? html`<div class="af-photos">${F.fotos.map((f, i) => html`<div class="af-photo"><img src="${f}" alt="Print ${i + 1}" loading="lazy" decoding="async"><button type="button" class="btn ghost icon" data-af-rm="${i}" aria-label="Tirar o print ${i + 1}">${ic("close", "sm")}</button></div>`)}</div>` : ""}
          <button type="button" class="btn block" data-af-act="fotos">${ic("image")}Escolher fotos</button>
          <div class="field"><label for="af-txt">${oti("paste")}Colar mensagem</label><textarea id="af-txt" class="input grow" rows="2" data-af-in maxlength="60000" placeholder="${pc ? "Ex.: Editor Fácil, Planilha Lua" : "Ex.: Banco Lua, Mapa Fácil"}" .value=${valorVivo(F.texto)}></textarea></div>
          ${F.erro ? html`<p class="formerr">${F.erro}</p>` : ""}</div>`, body);
    draw(html`<button type="button" class="btn primary" data-af-act="ler" ?disabled=${!can()}>${ic("spark")}Ler com IA</button>`, foot);
  }
  async function addFiles(files) {
    for (const f of imageFiles(files)) {
      let img, url;
      try {
        try { img = await createImageBitmap(f); } catch { url = URL.createObjectURL(f); img = await loadImg(url); }
        F.fotos.push("data:image/jpeg;base64," + await b64(await toJpeg(img, 1600, 0.85)));
      } catch (e) { fail(e); }
      finally { if (url) URL.revokeObjectURL(url); if (img && img.close) img.close(); }
    }
    if (document.contains(dlg)) render();
  }
  async function read() {
    F.erro = ""; F.step = "lendo"; render();
    try {
      const r = { apps: [], faltou: 0, partes: 0 };
      for (const [k, some] of inRequests(F.fotos).entries()) {  // muitos prints: alguns em cada pedido
        const part = await API.post(`${route}/ler`, { fotos: some, texto: k ? "" : F.texto.trim() });
        r.apps.push(...(part.apps || []).filter((x) => !r.apps.some((y) => y.nome === x.nome)));
        r.faltou += part.faltou || 0; r.partes += part.partes || 1;
      }
      F.lidos = r.apps.map((x) => ({ ...x, on: !x.ja && !x.sistema }));
      F.faltou = r.faltou ? `A IA não conseguiu ler ${r.faltou === 1 ? "uma parte" : `${r.faltou} das ${r.partes} partes`}. Adicione estes e leia de novo o que faltou.` : "";
      F.step = "revisao";
    } catch (e) { F.erro = e.message; F.step = "entrada"; }
    if (document.contains(dlg)) render();
  }
  async function add() {
    const esc = F.lidos.filter((x) => x.on).map(({ id, nome: name, pacote: package_ }) => ({ id, nome: name, pacote: package_ }));
    try {
      const r = await API.post(`${route}/adicionar`, { apps: esc });
      const n = r.adicionados || 0;
      delete r.adicionados;
      putNews(r);
      requestClose(entry, { force: true });
      toast(n === 1 ? "1 app adicionado" : `${n} apps adicionados`);
      if (pc) pcDetOpen = true; else appsDetOpen = true;
      paintAppsDet(); renderNews();
    } catch (e) { fail(e); }
  }
  dlg.addEventListener("click", (e) => {
    const t = e.target;
    if (t.closest("[data-x]")) { requestClose(entry, { force: true }); return; }
    const rm = t.closest("[data-af-rm]");
    if (rm) { F.fotos.splice(+rm.dataset.afRm, 1); render(); return; }
    const a = t.closest("[data-af-act]");
    if (!a || a.disabled) return;
    const act = a.dataset.afAct;
    if (act === "fotos") pickFiles((files) => addFiles(files), { multiple: true });
    else if (act === "ler") read();
    else if (act === "voltar") { F.step = "entrada"; render(); }
    else if (act === "add") add();
  });
  dlg.addEventListener("input", (e) => {
    if (e.target.matches("[data-af-in]")) { F.texto = e.target.value; const b = $('[data-af-act="ler"]', dlg); if (b) b.disabled = !can(); }
  });
  dlg.addEventListener("change", (e) => {
    const c = e.target.closest("[data-af]");
    if (c) { F.lidos[+c.dataset.af].on = c.checked; render(); }
  });
  render();
}
// a chave de um app: Acompanhar ou Deixar de fora (a mesma escolha da janela do app em Mais › Novidades)
export async function considerApp(t) {
  const a = ((newsOv && newsOv.apps && newsOv.apps.lista) || []).find((x) => x.pacote === t.dataset.pkg);
  if (!a) return;
  const on = t.checked;
  travar(t);
  try {
    putNews(await API.put("api/news/app", { pacote: a.pacote, acompanhar: on }));
    toast(`${a.nome}: ${on ? "acompanhado" : "deixado de fora"}`);
  } catch (er) { fail(er); }
  paintAppsDet();
}
export function paintAppsDet() {
  const slot = $('#view [data-slot="apps-det"]');
  if (slot) draw(appsDetHtml(), slot);
  const pc = $('#view [data-slot="pc-det"]');
  if (pc) draw(pcDetHtml(), pc);
}
export async function loadAppsDet() {
  if (!someApp()) return;
  try { putNews(await API.get("api/news")); }
  catch (e) { if (!newsOv) { didNotLoad(e, "apps-det", "pc-det"); return; } } // Sem resposta não é «nenhum app»
  paintAppsDet();
}
document.addEventListener("toggle", (e) => {
  if (!e.target.classList) return;
  if (e.target.classList.contains("part-detail")) pcDetOpen = e.target.open;
  else if (e.target.classList.contains("apps-detail")) appsDetOpen = e.target.open;
  else if (e.target.classList.contains("usage-where")) setUsageWhereOpen(e.target.open);
  else if (e.target.classList.contains("usage-last")) setUsageOpen(e.target.open);  // Como o S.usoAberto do CorrerIA
  if (e.target.classList.contains("apps-inactive")) appsInactiveOpen = e.target.open;
}, true);
export async function loadNewsTargets() { if (newsOn() || warNoticeOn()) await loadPeople(); }
