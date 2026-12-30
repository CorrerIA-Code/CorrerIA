/* Os apps do celular e do computador que têm novidades. */
import { API, naoCarregou } from "../api/server.js";
import { setUsageOndeOpen, setUsageOpen, whenShort } from "../components/ai-usage.js";
import { confirmBox, ligaForm, openDialog, requestClose } from "../components/dialog.js";
import { dlgT, oti } from "../components/item-row.js";
import { b64, imageFiles, loadImg, pickFiles, toJpeg } from "../components/photos.js";
import { buscaNada, procurar, temTudo } from "../components/search-box.js";
import { fail, toast } from "../components/toast.js";
import { finalizeThen } from "../components/viewer.js";
import { JAN, janelaAdicionou } from "../core/add-window.js";
import { aiOn, algumApp, newsOn } from "../core/state.js";
import { $, $$, cursorNo, ic, int, norm } from "../helpers/format.js";
import { desenhar, html, live, pedacos, travar, valorVivo } from "../shared/lit.js";
import { recusar } from "../shared/refuse-field.js";
import { APPS_NENHUM, APPS_SEM_SENSOR, PC_NENHUM, appDe, newsSt, pcBotoes, poeNews, renderNews } from "./research-news.js";
import { newsOv } from "./research.js";
import { loadPeople } from "./settings-integrations.js";
import { joinE } from "./settings-news.js";
import { garAvisoOn } from "./settings-options.js";

// Opções › Novidades: logo abaixo de Apps do celular, os apps que o sensor achou, recolhidos em Apps detectados (n), embaixo dos celulares de onde eles
// vêm; de cada app, de quem, quando foi usado e se é acompanhado; sem app, o que fazer
export let appsDetAberto = false, appsInatAberto = false, appsDetBusca = "";
export function setAppsDetBusca(v) { return (appsDetBusca = v); }
// Buscar app, pelo nome ou pelo pacote, sem acento; mostra só os que batem (e abre Inativos se um estiver lá)
const appBate = (a, q) => !q.trim() || temTudo(norm(`${a.nome} ${a.pacote}`), norm(q.trim()));
export function filtraAppsDet() {
  const box = $('#view .apps-det');
  if (!box) return;
  const q = appsDetBusca;
  let n = 0;
  for (const li of $$(".app-det", box)) { const ok = !q.trim() || temTudo(norm(li.dataset.busca || ""), norm(q.trim())); li.hidden = !ok; n += ok ? 1 : 0; }
  const inat = $(".apps-inativos", box);
  if (inat) {
    const vis = $$(".app-det:not([hidden])", inat).length;
    inat.hidden = !!q.trim() && !vis;
    if (q.trim() && vis) inat.open = true;
  }
  const nada = $("[data-apps-nada]", box);
  if (nada) nada.hidden = !q.trim() || n > 0;
}
/** De quais celulares vêm os apps: uma chave por sensor que diz o app aberto; o que ninguém escolheu vem como sugestão. */
function sensorsHtml(A) {
  const L = A.da_casa || [];
  if (!L.length) return "";
  return html`<div class="field app-sensors"><span class="lbl">${oti("phone")}De quais celulares vêm os apps</span><ul class="app-det-l">${L.map((x) => {
    const id = "app-sensor-" + x.entity.replace(/[^a-z0-9]/gi, "-");
    return html`<li class="app-det"><div class="app-det-t"><b id="${id}">${x.nome}</b>
        <span class="nm">${x.sumiu ? "O sensor não existe mais. Desligue." : [!x.on && x.sugestao ? "Sugestão" : "", joinE(x.pessoas || []), x.agora || "Sem app agora"].filter(Boolean).join(" · ")}</span></div>
        <label class="switch"><input type="checkbox" role="switch" switch data-input="app-sensor" data-sensor="${x.entity}" aria-labelledby="${id}" .checked=${live(!!x.on)}><span class="track" aria-hidden="true"></span></label></li>`;
  })}</ul></div>`;
}
export function chosenSensors(sensor, on) {
  const now = ((newsOv && newsOv.apps && newsOv.apps.da_casa) || []).filter((x) => x.on).map((x) => x.entity).filter((x) => x !== sensor);
  return on ? [...now, sensor] : now;
}
export function appsDetHtml() {
  const A = newsOv && newsOv.apps;
  if (!A) return html`<p class="help">Procurando os apps dos celulares…</p>`;
  const L = (A.lista || []).toSorted((x, y) => x.nome.localeCompare(y.nome, "pt-BR"));
  if (!L.length) return html`${sensorsHtml(A)}<p class="help">${A.sensores ? APPS_NENHUM : (A.da_casa || []).length ? "Ligue o seu celular aqui em cima." : APPS_SEM_SENSOR()}</p>${encontrarBtn()}`;
  // Cada app com a sua chave: desligada, fica fora da pesquisa das novidades (a escolha da pessoa vale sobre a da IA); ligada, é conferido. Um novo
  // vem ligado (a IA ainda vai escolher); um que a IA deixou de fora vem desligado, com o porquê.
  const on = (a) => a.conferir === true || !!a.res || (a.conferir == null && !a.manual);
  const quando = (a) => (a.res ? "" : a.conferir == null ? "novo" : a.conferir === false && !a.manual ? "a IA deixou de fora" : "");
  const row = (a) => {
    const id = "app-det-" + a.pacote.replace(/[^a-z0-9]/gi, "-");
    // O Ver novidades na largura toda, embaixo do nome e da chave (como os outros botões dos apps)
    return html`<li class="app-det" data-busca="${`${a.nome} ${a.pacote}`}" ?hidden=${live(!appBate(a, appsDetBusca))}><div class="app-det-t"><b id="${id}">${a.nome}</b>
        <span class="nm">${[joinE(a.pessoas || []), a.ultimo ? `usado ${whenShort(a.ultimo)}` : a.ia ? "pela IA" : "", quando(a)].filter(Boolean).join(" · ")}</span></div>
        <label class="switch"><input type="checkbox" role="switch" switch data-input="app-considerar" data-pkg="${a.pacote}" aria-labelledby="${id}" .checked=${live(!!on(a))}><span class="track" aria-hidden="true"></span></label>
        <div class="app-det-b"><button type="button" class="btn" data-act="app-open" data-id="${a.pacote}" aria-label="Ver novidades de ${a.nome}">${ic("spark", "sm")}Ver novidades</button>
          <button type="button" class="btn icon" data-act="app-rename" data-id="${a.pacote}" aria-label="Renomear ${a.nome}" title="Renomear">${ic("edit")}</button>
          <button type="button" class="btn icon" data-act="app-del" data-id="${a.pacote}" tabindex="-1" aria-label="Apagar ${a.nome}" title="Apagar">${ic("trash")}</button></div></li>`;
  };
  const ativos = L.filter(on), inativos = L.filter((a) => !on(a));
  const busca = appsDetBusca.trim(), bate = (a) => appBate(a, busca);
  return html`${sensorsHtml(A)}<details class="news-out apps-det" ?open=${live(!!appsDetAberto)}><summary>${ic("chev", "sm")}${oti("phone")}Apps detectados (${int(L.length)})</summary>
      ${encontrarBtn()}
      ${L.length > 6 ? pedacos([procurar({ 'data-input': 'apps-busca' }, "Procurar app", appsDetBusca), buscaNada("apps-busca", { 'data-apps-nada': '', ...(busca && !L.some(bate) ? null : { hidden: true }) })]) : ""}
      ${ativos.length ? html`<ul class="app-det-l" data-resultados>${ativos.map(row)}</ul>` : ""}
      ${inativos.length ? html`<details class="news-out apps-inativos" ?open=${live(!!(appsInatAberto || (busca && inativos.some(bate))))} ?hidden=${live(!!busca && !inativos.some(bate))}><summary>${ic("chev", "sm")}${oti("archive")}Inativos (${int(inativos.length)})</summary>
        <ul class="app-det-l" data-resultados>${inativos.map(row)}</ul></details>` : ""}</details>`;
}
// Os apps do computador em Opções: cada um com o Ver novidades, o Renomear e o Apagar; embaixo, o Novo app e o Encontrar com IA. Abertos de início.
let pcDetAberto = true;
export function pcDetHtml() {
  const P = newsOv && newsOv.pc;
  if (!P) return html`<p class="help">Carregando…</p>`;
  const L = (P.lista || []).toSorted((x, y) => x.nome.localeCompare(y.nome, "pt-BR"));
  const row = (a) => html`<li class="app-det" data-busca="${a.nome}"><div class="app-det-t"><b>${a.nome}</b><span class="nm">${[a.ia ? "pela IA" : "", newsSt(a.res)].filter(Boolean).join(" · ")}</span></div>
        <div class="app-det-b"><button type="button" class="btn" data-act="app-open" data-id="${a.pacote}" aria-label="Ver novidades de ${a.nome}">${ic("spark", "sm")}Ver novidades</button>
          <button type="button" class="btn icon" data-act="app-rename" data-id="${a.pacote}" aria-label="Renomear ${a.nome}" title="Renomear">${ic("edit")}</button>
          <button type="button" class="btn icon" data-act="app-del" data-id="${a.pacote}" tabindex="-1" aria-label="Apagar ${a.nome}" title="Apagar">${ic("trash")}</button></div></li>`;
  return html`<details class="news-out apps-det pc-det" ?open=${live(!!pcDetAberto)}><summary>${ic("chev", "sm")}${oti("monitor")}Seus apps (${int(L.length)})</summary>
      ${L.length ? html`<ul class="app-det-l">${L.map(row)}</ul>` : html`<p class="help">${PC_NENHUM}</p>`}${pcBotoes(false)}</details>`;
}
// o Novo app: o nome, como na loja do computador
export function openPcNovo(cel = false) {
  const entry = openDialog({
    cls: "modal narrow", label: "Novo app",
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT(cel ? "phone" : "monitor", "Novo app")}</h2><button class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <form class="dlg-b" data-pn><div class="form">
          <div class="field"><label for="pn-nome">Nome</label><textarea id="pn-nome" class="input grow" rows="1" name="nome" aria-required="true" maxlength="60" placeholder="${cel ? "Ex.: Rádio da Cidade" : "Ex.: Editor Fácil"}" autocomplete="off"></textarea>
            <p class="help">A IA confere as novidades deste app junto com as dos outros.</p></div>
          <div class="formerr" data-err hidden></div>
        </div></form>
        <div class="dlg-f"><button type="button" class="btn outro" data-outro>${ic("plus")}Adicionar e abrir outro</button><button class="btn primary" data-ok>${ic("plus")}Adicionar</button></div></div>`,
  });
  const form = $("[data-pn]", entry.dlg), err = $("[data-err]", entry.dlg);
  cursorNo(form.nome);
  let indo = false;
  // O outro adiciona e deixa a janela limpa (na janela do CorrerIA, o adicionado)
  const go = async (outro = false) => {
    if (indo) return;
    const nome = form.nome.value.trim();
    if (!nome) { err.hidden = false; err.textContent = "Escreva o nome do app."; recusar(form.nome); return; }
    indo = true;
    try {
      const r = cel ? await API.post("api/news/apps/adicionar", { apps: [{ nome }] }) : await API.post("api/news/pc", { nome });
      if (cel && !r.adicionados) throw new Error(`${nome} já está nos apps do celular.`);
      const salvo = r.nome || nome;
      delete r.id; delete r.nome; delete r.adicionados;
      poeNews(r);
      pcDetAberto = true;
      if (outro) {
        paintAppsDet(); renderNews();
        form.nome.value = ""; err.hidden = true;
        janelaAdicionou(salvo);
        toast("Adicionado. Pode adicionar o próximo.");
        return;
      }
      JAN.salvo = salvo;
      finalizeThen(entry, () => { paintAppsDet(); renderNews(); toast(`${salvo} adicionado`); });
    } catch (e) { err.hidden = false; err.textContent = e.message; }
    finally { indo = false; }
  };
  ligaForm(entry, form, go);
}
// Renomear um app de Apps detectados (vale na tela, nas buscas da IA e nos avisos); vazio volta ao nome de antes
export function openAppName(a) {
  const entry = openDialog({
    cls: "modal narrow", label: "Renomear app",
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("edit", "Renomear app")}</h2><button class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <form class="dlg-b" data-an><div class="form">
          <div class="field"><label for="an-name">Nome</label><textarea id="an-name" class="input grow" rows="1" name="nome" maxlength="60" placeholder="${a.nome}" autocomplete="off" .value=${valorVivo(a.nome)}></textarea></div>
          <div class="formerr" data-err hidden></div>
        </div></form>
        <div class="dlg-f"><button class="btn primary" data-ok>${ic("check")}Salvar</button></div></div>`,
  });
  const form = $("[data-an]", entry.dlg), err = $("[data-err]", entry.dlg);
  cursorNo(form.nome, true);
  const go = async () => {
    const nome = form.nome.value.trim();
    if (nome === a.nome) { requestClose(entry, { force: true }); return; }
    try {
      poeNews(await API.put("api/news/app/nome", { pacote: a.pacote, nome }));
      const novo = appDe(a.pacote);
      finalizeThen(entry, () => { paintAppsDet(); renderNews(); toast(`Renomeado: ${novo ? novo.nome : nome}`); });
    } catch (e) { err.hidden = false; err.textContent = e.message; }
  };
  ligaForm(entry, form, go);
}
// Apagar um app de Apps detectados (com o que foi achado dele); volta se for usado de novo no celular
export async function removeApp(a) {
  const ok = await confirmBox({ title: `Apagar ${a.nome}?`, body: a.pc ? "Sai da lista, com as novidades achadas." : "Sai da lista. Volta se for usado de novo no celular.", ok: "Apagar", danger: true });
  if (!ok) return;
  try {
    poeNews(await API.del(`api/news/app?pacote=${encodeURIComponent(a.pacote)}`));
    paintAppsDet(); filtraAppsDet(); renderNews();
    toast(`${a.nome} apagado`);
  } catch (e) { fail(e); }
}
// Encontrar apps com IA: prints da lista de apps do celular ou os nomes colados; a IA lê, a pessoa marca quais entram em Apps detectados
// (acompanhados). Só com a IA ligada.
const encontrarBtn = () => (aiOn() ? html`<button type="button" class="btn block app-det-ia" data-act="apps-ia">${ic("spark")}Encontrar com IA</button>` : "");
export function openAppsFinder(pc = false) {
  const F = { fotos: [], texto: "", step: "entrada", lidos: [], erro: "", lendo: false };
  const rota = pc ? "api/news/pc" : "api/news/apps";
  const entry = openDialog({
    cls: "modal", label: "Encontrar com IA",
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("spark", "Encontrar com IA")}</h2><button type="button" class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <div class="dlg-b"><p class="news-of">Apps do ${pc ? "computador" : "celular"}</p><div data-slot="af"></div></div><div class="dlg-f" data-slot="af-f"></div></div>`,
  });
  const dlg = entry.dlg, body = $('[data-slot="af"]', dlg), foot = $('[data-slot="af-f"]', dlg);
  const pode = () => F.fotos.length > 0 || F.texto.trim().length > 0;
  function render() {
    if (F.step === "lendo") {
      desenhar(html`<div class="ai-wait"><span class="spin lg"></span><b>Lendo com IA…</b><span>Pode levar até um minuto.</span></div>`, body);
      desenhar("", foot);
      return;
    }
    if (F.step === "revisao") {
      const n = F.lidos.filter((x) => x.on).length;
      desenhar(F.lidos.length ? html`<ul class="apps-achados">${F.lidos.map((x, i) => html`<li><label class="check${x.ja ? " ja" : ""}"><span class="nfce-ck"><input type="checkbox" class="nfce-chk" data-af="${i}" .checked=${live(!!x.on)} ?disabled=${x.ja}><span class="pk" aria-hidden="true">${ic("check", "sm")}</span></span>
            <span><b>${x.nome}</b>${x.ja ? html`<small>${pc ? "já está na lista" : "já está em Apps detectados"}</small>` : x.sistema ? html`<small>do sistema</small>` : ""}</span></label></li>`)}</ul>`
        : html`<p class="muted">A IA não achou apps.</p>`, body);
      desenhar(html`<button type="button" class="btn" data-af-act="voltar">${ic("back")}Voltar</button>
          <button type="button" class="btn primary" data-af-act="add" ?disabled=${!n}>${ic("plus")}${n === 1 ? "Adicionar 1 app" : n ? `Adicionar ${n} apps` : "Adicionar"}</button>`, foot);
      return;
    }
    desenhar(html`<div class="form">
          ${F.fotos.length ? html`<div class="af-fotos">${F.fotos.map((f, i) => html`<div class="af-foto"><img src="${f}" alt="Print ${i + 1}" loading="lazy" decoding="async"><button type="button" class="btn ghost icon" data-af-rm="${i}" aria-label="Tirar o print ${i + 1}">${ic("close", "sm")}</button></div>`)}</div>` : ""}
          <button type="button" class="btn block" data-af-act="fotos" ?disabled=${F.fotos.length >= 6}>${ic("image")}Escolher fotos</button>
          <div class="field"><label for="af-txt">${oti("paste")}Colar mensagem</label><textarea id="af-txt" class="input grow" rows="2" data-af-in maxlength="4000" placeholder="${pc ? "Ex.: Editor Fácil, Planilha Lua" : "Ex.: Banco Lua, Mapa Fácil"}" .value=${valorVivo(F.texto)}></textarea></div>
          ${F.erro ? html`<p class="formerr">${F.erro}</p>` : ""}</div>`, body);
    desenhar(html`<button type="button" class="btn primary" data-af-act="ler" ?disabled=${!pode()}>${ic("spark")}Ler com IA</button>`, foot);
  }
  async function addFiles(files) {
    for (const f of imageFiles(files).slice(0, 6 - F.fotos.length)) {
      let img, url;
      try {
        try { img = await createImageBitmap(f); } catch { url = URL.createObjectURL(f); img = await loadImg(url); }
        F.fotos.push("data:image/jpeg;base64," + await b64(await toJpeg(img, 1600, 0.85)));
      } catch (e) { fail(e); }
      finally { if (url) URL.revokeObjectURL(url); if (img && img.close) img.close(); }
    }
    if (document.contains(dlg)) render();
  }
  async function ler() {
    F.erro = ""; F.step = "lendo"; render();
    try {
      const r = await API.post(`${rota}/ler`, { fotos: F.fotos, texto: F.texto.trim() });
      F.lidos = (r.apps || []).map((x) => ({ ...x, on: !x.ja && !x.sistema }));
      F.step = "revisao";
    } catch (e) { F.erro = e.message; F.step = "entrada"; }
    if (document.contains(dlg)) render();
  }
  async function adicionar() {
    const esc_ = F.lidos.filter((x) => x.on).map(({ id, nome, pacote }) => ({ id, nome, pacote }));
    try {
      const r = await API.post(`${rota}/adicionar`, { apps: esc_ });
      const n = r.adicionados || 0;
      delete r.adicionados;
      poeNews(r);
      requestClose(entry, { force: true });
      toast(n === 1 ? "1 app adicionado" : `${n} apps adicionados`);
      if (pc) pcDetAberto = true; else appsDetAberto = true;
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
    else if (act === "ler") ler();
    else if (act === "voltar") { F.step = "entrada"; render(); }
    else if (act === "add") adicionar();
  });
  dlg.addEventListener("input", (e) => {
    if (e.target.matches("[data-af-in]")) { F.texto = e.target.value; const b = $('[data-af-act="ler"]', dlg); if (b) b.disabled = !pode(); }
  });
  dlg.addEventListener("change", (e) => {
    const c = e.target.closest("[data-af]");
    if (c) { F.lidos[+c.dataset.af].on = c.checked; render(); }
  });
  render();
}
// a chave de um app: Acompanhar ou Deixar de fora (a mesma escolha da janela do app em Mais › Novidades)
export async function considerarApp(t) {
  const a = ((newsOv && newsOv.apps && newsOv.apps.lista) || []).find((x) => x.pacote === t.dataset.pkg);
  if (!a) return;
  const on = t.checked;
  travar(t);
  try {
    poeNews(await API.put("api/news/app", { pacote: a.pacote, acompanhar: on }));
    toast(`${a.nome}: ${on ? "acompanhado" : "deixado de fora"}`);
  } catch (er) { fail(er); }
  paintAppsDet();
}
export function paintAppsDet() {
  const slot = $('#view [data-slot="apps-det"]');
  if (slot) desenhar(appsDetHtml(), slot);
  const pc = $('#view [data-slot="pc-det"]');
  if (pc) desenhar(pcDetHtml(), pc);
}
export async function loadAppsDet() {
  if (!algumApp()) return;
  try { poeNews(await API.get("api/news")); }
  catch (e) { if (!newsOv) { naoCarregou(e, "apps-det", "pc-det"); return; } } // Sem resposta não é «nenhum app»
  paintAppsDet();
}
document.addEventListener("toggle", (e) => {
  if (!e.target.classList) return;
  if (e.target.classList.contains("pc-det")) pcDetAberto = e.target.open;
  else if (e.target.classList.contains("apps-det")) appsDetAberto = e.target.open;
  else if (e.target.classList.contains("uso-onde")) setUsageOndeOpen(e.target.open);
  else if (e.target.classList.contains("uso-ult")) setUsageOpen(e.target.open);  // Como o S.usoAberto do CorrerIA
  if (e.target.classList.contains("apps-inativos")) appsInatAberto = e.target.open;
}, true);
export async function loadNewsTargets() { if (newsOn() || garAvisoOn()) await loadPeople(); }
