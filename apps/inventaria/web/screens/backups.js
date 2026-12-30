/* Os backups, as versões anteriores e o Importar. */
import { API, deNovo, loadData, naoVeio } from "../api/server.js";
import { NAO_E_BACKUP, SEM_SHARE } from "../components/ai-usage.js";
import { confirmBox, openDialog, requestClose } from "../components/dialog.js";
import { garBr, stack } from "../components/fields.js";
import { dlgT, oti, semAno } from "../components/item-row.js";
import { nav } from "../components/nav.js";
import { fail, toast } from "../components/toast.js";
import { finalizeThen } from "../components/viewer.js";
import { refreshAll } from "../core/render.js";
import { base } from "../core/router.js";
import { S, setRev } from "../core/state.js";
import { $, $$, ago, ic, parseDate, plural, shortDateTime } from "../helpers/format.js";
import { attrs, clearBusy, desenhar, emTexto, html, markBusy, nothing, renderInto, travar } from "../shared/lit.js";
import { fmtSize, loadDataPanels } from "./settings.js";

// ------------------------------------------------------------------ exportar, backup, histórico, importar
export function download(kind) {
  if (window.INV_EXPORT) { toast(window.INV_EXPORT(kind)); return; }
  const a = document.createElement("a");
  a.href = `api/export.${kind}`;
  a.download = "";
  document.body.append(a);
  a.click();
  a.remove();
  toast(kind === "zip" ? "Preparando o ZIP com as fotos. O download começa em instantes." : "Download iniciado");
}
export async function createBackup(btn) {
  markBusy(btn, html`<span class="spin"></span>Criando`);
  try { const res = await API.post("api/backups"); toast(`Backup salvo: ${res.backup.name}`); loadDataPanels(); }
  catch (e) { fail(e); clearBusy(btn); }
}
// Importar ou restaurar liga a opção do que veio e estava desligado aqui (os consumíveis, a garantia…), e o aviso diz
const toastLigou = (msg, ligou) => toast(ligou ? `${msg}. ${ligou}` : msg, ligou ? { ms: 9000 } : {});
async function restoreBackup(name) {
  // na confirmação, só o Apagar é vermelho
  const ok = await confirmBox({ title: "Restaurar este backup?", body: html`O inventário atual vira o de <b>${name}</b>. Antes, o InventarIA guarda uma cópia do atual.`, ok: "Restaurar" });
  if (!ok) return false;
  try { const res = await API.post("api/backups/restore", { name }); await loadData(); refreshAll(); toastLigou("Backup restaurado", res.ligou); return true; }
  catch (e) { fail(e); return false; }
}
const VERSION_WHY = { auto: "automática", restore: "antes de restaurar", import: "antes de importar", erase: "antes de apagar tudo", "ficou-de-fora": "de quando o InventarIA estava numa versão antiga" };
async function restoreHistory(v) {
  const ok = await confirmBox({ title: "Restaurar esta versão?", body: html`O inventário volta a ser o de <b>${shortDateTime(v.date)}</b>${v.items != null ? `, com ${emTexto(plural(v.items, "item", "itens"))} em ${emTexto(plural(v.rooms || 0, "cômodo", "cômodos"))}` : ""}. Antes, o InventarIA guarda uma cópia do atual.`, ok: "Restaurar" });
  if (!ok) return false;
  try { const res = await API.post("api/history/restore", { name: v.name }); await loadData(); refreshAll(); toastLigou("Versão restaurada", res.ligou); return true; }
  catch (e) { fail(e); return false; }
}
/* As janelas com uma lista e um botão em cada linha (Backups, Versões anteriores e Apagados), com o Tentar de novo.
   o: { titulo, icone, slot, classe, ler() → a lista, vazia(), linha(x) → [em cima, embaixo, a dica], botao(x) → [ícone, nome, rótulo],
   faz(x, botao) → true para fechar } */
async function janelaLista(o) {
  const nota = (t) => html`<p class="muted" style="margin:0">${t}</p>`;
  const entry = openDialog({
    cls: "modal narrow", label: o.titulo,
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT(o.icone, o.titulo)}</h2><button type="button" class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <div class="dlg-b" data-slot="${o.slot}" ${renderInto(nota("Carregando…"))}></div></div>`,
  });
  const slot = $(`[data-slot="${o.slot}"]`, entry.dlg);
  let list = [];
  const carregar = async () => { try { // Também pelo Tentar de novo
    list = await o.ler();
    desenhar(list.length ? html`<ul class="opts bk-lista${o.classe || ""}">${list.map((x, i) => {
      const [cima, baixo, dica] = o.linha(x), [icone, nome, rotulo] = o.botao(x);
      return html`<li><div class="ot"><b>${cima}</b><span title=${dica || nothing}>${baixo}</span></div>
          <div class="oa"><button type="button" class="btn sm" aria-label=${rotulo || nothing} ${attrs({ [`data-${o.marca}`]: i })}>${ic(icone, "sm")}${nome}</button></div></li>`;
    })}</ul>` : nota(o.vazia()), slot);
  } catch (e) { desenhar(naoVeio(e, { 'data-de-novo': '' }), slot); } };
  entry.dlg.addEventListener("click", async (e) => {
    if (e.target.closest("[data-x]")) { requestClose(entry, { force: true }); return; }
    const dn = e.target.closest("[data-de-novo]");
    if (dn) { deNovo(dn); carregar(); return; }
    const b = e.target.closest(`[data-${o.marca}]`), x = b && list[+b.getAttribute(`data-${o.marca}`)];
    if (x && await o.faz(x, b, slot, carregar)) requestClose(entry, { force: true });
  });
  await carregar();
}
const RESTAURAR = () => ["archive-restore", "Restaurar"];
// Ver backups: cada um com a data, o tamanho e o Restaurar
export function openBackups() {
  let fora = false;
  return janelaLista({ titulo: "Backups", icone: "archive", slot: "bks", marca: "bk", botao: RESTAURAR,
    async ler() { const b = await API.get("api/backups"); fora = b.available === false; return fora ? [] : (b.backups || []).slice(0, 10); },
    vazia: () => (fora ? SEM_SHARE() : `Nenhum backup. ${S.naoAbriu ? "Importe um arquivo em Mais › Configurações › Dados." : "Toque em Criar backup."}`),
    linha: (x) => [shortDateTime(x.date), `${fmtSize(x.size)} · ${x.name}`, x.name], faz: (x) => restoreBackup(x.name) });
}
// Versões anteriores, como no ResolvIA: o botão abre a lista, e cada versão tem o Restaurar
export function openVersions() {
  return janelaLista({ titulo: "Versões anteriores", icone: "archive-restore", slot: "versions", classe: " versions", marca: "ver", botao: RESTAURAR,
    ler: async () => (await API.get("api/history")).history || [],
    vazia: () => "Nenhuma versão anterior. A primeira aparece depois que você mudar alguma coisa.",
    linha: (v) => [shortDateTime(v.date), [Date.now() - parseDate(v.date) < 7 * 864e5 && ago(v.date), v.items != null && plural(v.items, "item", "itens"), VERSION_WHY[v.reason] || "automática"].filter(Boolean).join(" · ")],
    faz: (v) => restoreHistory(v) });
}
// Ver apagados, como no ResolvIA e no MemorIA: o que saiu nos últimos 30 dias, cada um com o Trazer de volta (o servidor devolve como era, com as
// fotos, os anexos, o gosto e as datas)
const APAGADO_IC = { vendido: "tag", comodo: "rooms", bens: "home", consumiveis: "drop" };
export function openApagados() {
  return janelaLista({ titulo: "Apagados", icone: "rotate-ccw", slot: "apagados", classe: " apagados", marca: "volta", botao: (x) => ["rotate-ccw", "Trazer de volta", `Trazer de volta: ${x.nome}`],
    ler: async () => (await API.get("api/apagados")).apagados || [], vazia: () => "Nada apagado nos últimos 30 dias.",
    linha: (x) => [html`${oti(APAGADO_IC[x.tipo] || APAGADO_IC[x.area] || "package")}<span>${x.nome}</span>`,
      [{ comodo: "Cômodo", vendido: "Vendidos" }[x.tipo] || x.comodo, `${x.junto ? "juntado" : "apagado"} em ${semAno(garBr(x.em))}`].filter(Boolean).join(" · ")],
    async faz(x, b, slot, carregar) {
      $$("[data-volta]", slot).forEach((o) => { travar(o); });
      markBusy(b, html`<span class="spin"></span>Trazendo`);
      try {
        const r = await API.post("api/apagados/volta", { id: x.id });
        await loadData(); refreshAll();
        toastLigou(`De volta em ${r.onde}`, r.ligou);
      } catch (er) { fail(er); }
      await carregar();
    } });
}
$("#pick-import").addEventListener("change", (e) => {
  const files = [...e.target.files];
  e.target.value = "";
  if (files.length) importFiles(files);
});
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const mb = (n) => (n / 1048576).toLocaleString("pt-BR", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
// Importa um backup (.zip ou .json). Aceita vários arquivos de uma vez: um backup dividido em partes,
// em que só uma parte tem o inventario.json e as outras trazem fotos.
async function importFiles(files) {
  files = files.filter(Boolean).sort((a, b) => (a.name || "").localeCompare(b.name || "", "pt-BR", { numeric: true }));
  const bad = files.find((f) => !(/\.(zip|json)$/i.test(f.name || "") || /zip|json/.test(f.type || "")));
  // O texto da família; com vários arquivos, o nome do que não serve no lugar do «Este arquivo»
  if (bad) { fail(new Error(files.length > 1 ? NAO_E_BACKUP.replace("Este arquivo", bad.name || "Um dos arquivos") : NAO_E_BACKUP)); return; }
  const many = files.length > 1;
  const total = files.reduce((n, f) => n + f.size, 0) || 1;
  let cancelled = false, done = false, uid = null, lock = null;
  let confirmed = !(S.items.length || S.rooms.length);
  const result = { replaced: false, items: 0, rooms: 0, photos: 0 };
  const stop = () => Object.assign(new Error("cancelado"), { cancelled: true });
  const entry = openDialog({
    cls: "modal narrow", label: "Importando inventário",
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("upload", `Importando inventário`)}</h2></div>
        <div class="dlg-b"><p class="env-nome"><b data-name>${many ? plural(files.length, "arquivo", "arquivos") : files[0].name}</b></p>
          <div class="prog" role="progressbar" aria-label="Progresso do envio" aria-valuemin="0" aria-valuemax="100" aria-valuenow="0"><i></i></div>
          <p class="muted env-st" data-st>Preparando o envio…</p>
          <p class="muted env-dica">Deixe esta tela aberta até terminar.</p></div>
        <div class="dlg-f"><button type="button" class="btn" data-x>${ic("close")}Cancelar</button></div></div>`,
    guard: async () => {
      if (done) return true;
      const ok = await confirmBox({
        title: "Cancelar a importação?",
        body: many ? "O envio para no ponto em que está. Os arquivos que já terminaram continuam importados." : "O envio para no ponto em que está e nada muda no inventário.",
        ok: "Cancelar importação", cancel: "Continuar", danger: true,
      });
      if (ok) cancelled = true;
      return ok;
    },
  });
  const dlg = entry.dlg;
  const st = $("[data-st]", dlg), bar = $(".prog", dlg), xbtn = $("[data-x]", dlg), nameEl = $("[data-name]", dlg);
  const setProg = (p) => { bar.firstElementChild.style.width = `${Math.min(100, p * 100).toFixed(1)}%`; bar.setAttribute("aria-valuenow", String(Math.round(p * 100))); };
  xbtn.addEventListener("click", () => requestClose(entry));
  try { lock = navigator.wakeLock ? await navigator.wakeLock.request("screen") : null; } catch { lock = null; }
  try {
    let sent = 0;
    for (const [k, file] of files.entries()) {
      const label = many ? `Arquivo ${k + 1} de ${files.length}: ` : "";
      nameEl.textContent = file.name;
      const start = await API.post("api/upload", { name: file.name, size: file.size });
      uid = start.id;
      let off = 0;
      while (off < file.size) {
        if (cancelled) throw stop();
        const part = file.slice(off, Math.min(file.size, off + start.chunk));
        for (let tries = 0; ; tries++) {
          try { const r = await API.raw("PUT", `api/upload/${uid}?offset=${off}`, part); off = r.received; break; }
          catch (e) {
            if (e.status === 409 && e.data && e.data.received != null) { off = e.data.received; break; }
            if (tries >= 3 || (e.status >= 400 && e.status < 500)) throw e;
            st.textContent = "A conexão oscilou. Tentando de novo…";
            await sleep(1500 * (tries + 1));
          }
        }
        setProg((sent + off) / total);
        st.textContent = `${label}enviando ${mb(off)} de ${mb(file.size)} MB`;
      }
      sent += file.size;
      if (cancelled) throw stop();
      const info = await API.get(`api/upload/${uid}`);
      if (info.hasData && !confirmed) {
        const ok = await confirmBox({
          title: "Trocar o inventário atual?",
          body: html`O inventário de agora (${plural(S.items.length, "item", "itens")}) vira o de <b>${file.name}</b> (${plural(info.items, "item", "itens")} em ${plural(info.rooms, "cômodo", "cômodos")}). Antes, o InventarIA guarda uma cópia do atual.`,
          ok: "Trocar inventário", cancel: "Cancelar", danger: true,
        });
        if (!ok) { cancelled = true; throw stop(); }
        confirmed = true;
      }
      st.textContent = `${label}${info.hasData ? "restaurando itens e fotos…" : "guardando as fotos…"}`;
      travar(xbtn);
      const res = await API.post(`api/upload/${uid}/restore`);
      uid = null;
      xbtn.disabled = false;
      result.photos += res.photosAdded || 0;
      if (res.replaced) result.replaced = true;
      if (res.ligou) result.ligou = res.ligou;
      result.items = res.items;
      result.rooms = res.rooms;
    }
    done = true;
    await loadData();
    // fecha e só depois vai para o Início: o voltar do histórico da janela desfazia a ida
    finalizeThen(entry, () => { if (base.name !== "home") nav("#/"); else refreshAll(); });
    if (result.replaced) toastLigou(`Inventário importado: ${plural(result.items, "item", "itens")} em ${plural(result.rooms, "cômodo", "cômodos")}${result.photos ? `, ${plural(result.photos, "foto", "fotos")}` : ""}`, result.ligou);
    else toast(result.photos ? `${plural(result.photos, "foto adicionada", "fotos adicionadas")} ao inventário` : "As fotos desse arquivo já estavam no inventário.");
  } catch (e) {
    done = true;
    if (uid) API.del(`api/upload/${uid}`).catch(() => {});
    if (stack.includes(entry)) requestClose(entry, { force: true });
    const partial = result.replaced || result.photos > 0;
    if (partial) { try { await loadData(); refreshAll(); } catch { /* ok */ } }
    if (e.cancelled || cancelled) toast(partial ? "Importação interrompida. O que já tinha chegado ficou salvo." : "Importação cancelada. Nada mudou no inventário.");
    else fail(e);
  } finally {
    try { if (lock) await lock.release(); } catch { /* ok */ }
  }
}
// Configurações > Dados > Começar do zero: apaga os cômodos, os bens e os itens, só depois de confirmar; o servidor guarda
// antes uma versão (Versões anteriores). As categorias e as opções continuam.
export async function eraseAll() {
  // tudo o que está gravado, inclusive os bens com Usar bens desligado
  const bensIds = new Set(S.rooms.filter((r) => r.kind === "bens").map((r) => r.id)), consIds = new Set(S.rooms.filter((r) => r.kind === "consumiveis").map((r) => r.id));
  const nb = S.items.filter((i) => bensIds.has(i.room)).length, nc = S.items.filter((i) => consIds.has(i.room)).length, ni = S.items.length - nb - nc, nr = S.rooms.length - bensIds.size - consIds.size;
  const parts = [nr && plural(nr, "cômodo", "cômodos"), ni && plural(ni, "item", "itens"), nb && plural(nb, "bem", "bens"), nc && plural(nc, "consumível", "consumíveis")].filter(Boolean);
  const ok = await confirmBox({ title: "Apagar tudo?",
    body: `${parts.length ? `Saem ${parts.length > 1 ? `${parts.slice(0, -1).join(", ")} e ${parts[parts.length - 1]}` : parts[0]}. ` : ""}As categorias e as opções continuam, e uma cópia fica em Versões anteriores.`,
    ok: "Apagar tudo", danger: true });
  if (!ok) return;
  try {
    const r = await API.post("api/erase", { confirm: true });
    setRev(r.rev);
    await loadData();
    refreshAll();
    toast("Tudo apagado. Uma cópia ficou em Versões anteriores.");
  } catch (e) { fail(e); }
}
