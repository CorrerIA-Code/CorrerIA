// O relatório das listas, na tela e em PDF.
import { datesInfo } from "../data/store.js";
import { pendingIssues, reportHtml, reportPdf, pdfName } from "../reports/report.js";
import { label } from "../services/repeat-types.js";
import { SEC_HEADERS } from "../shared/http.js";
import { csp } from "../shared/security.js";
import { store, roomsOn, equipsOn, assetsOn, itemsOn, ownerOf } from "../services/context.js";
import { inventaria } from "../services/wiring.js";
import { recurring, dueLists, lookOfLists } from "../services/lists.js";
import { snapshotNow, trendsOf } from "../services/snapshots.js";

/**
 * Mais › Relatório: the open tasks of the marked lists (or of ?lista=), to see, print or save as
 * PDF; tema and cor: the ones of the app. Only what is on: deadlines, repeat, points, rooms, equipment, externo.
 * The lists with the names and the colors of the app (the charts).
 */
export async function buildReport(pick) {
  const app = store.prefs.app;
  const looks = await lookOfLists();
  const lists = [...dueLists()]
    .map(([id, l]) => ({ id, name: (looks.get(id) || {}).name || l.name, color: (looks.get(id) || {}).color || "", owner: ownerOf(l.prefs), hidden: !!l.prefs.hidden, due: app.due_off !== true && !datesInfo(l.prefs, l.features) }))
    .sort((a, b) => Number(a.hidden) - Number(b.hidden) || a.name.localeCompare(b.name, "pt-BR"));
  const rules = Object.values(store.rules || {});
  const repeatOn = app.repeat_on === undefined ? rules.length > 0 : app.repeat_on === true;
  const itemName = (id) => (inventaria.state.itens.find((i) => i.id === id) || {}).nome || "";
  const extra = (listId, i) => {
    const rule = repeatOn ? rules.find((r) => r.entity_id === listId && ((r.uid && r.uid === i.uid) || (!r.uid && r.match === i.summary))) : null;
    // Os nomes e, ao lado, os ids (a mudança em 7 dias de Por cômodo e Por bens vem do histórico, pelos ids)
    const livingRooms = roomsOn() ? store.roomsFor(listId, i.summary).map((id) => [id, inventaria.nameOf(id)]).filter(([, n]) => n) : [];
    const things = itemsOn() ? store.equipsFor(listId, i.summary).map((id) => [id, itemName(id)]).filter(([, n]) => n) : [];
    return {
      // as palavras (rotulo): as fixas (toda segunda, todo dia 5) não têm days, e o relatório não dizia que repetem
      repeat: rule ? label(rule) : "",
      points: app.points_on ? store.pointsFor(listId, i.summary) : 0,
      rooms: livingRooms.map(([, n]) => n),
      roomIds: livingRooms.map(([id]) => id),
      equips: things.map(([, n]) => n),
      equipIds: things.map(([id]) => id),
      external: app.ext_off !== true ? store.externalFor(listId, i.summary) : null,
      photos: store.photosFor(listId, i.summary).length,
    };
  };
  const rep = pendingIssues({ lists, items: recurring.items, pick, now: Date.now(), extra });
  rep.soBens = assetsOn() && !equipsOn(); // Por bens no lugar de Por equipamento
  rep.coresComodos = Object.fromEntries(inventaria.state.comodos.map((c) => [c.id, c.cor])); // as barras de Por cômodo na cor de cada um
  // Os gráficos de tendência, os mesmos dos Gráficos, das listas do relatório
  snapshotNow();
  rep.tend = trendsOf(rep.pick ? [rep.pick] : lists.filter((l) => !l.hidden).map((l) => l.id));
  return rep;
}

export async function handleReport(url, res, pdf = false) {
  store.arquivo.conferir(); // Com os dados que não abriram, os números não são verdade: nem a página nem o PDF
  const rep = await buildReport(url.searchParams.get("lista") || "");
  // Itens=0 deixa de fora a parte de cada lista; a tela manda sempre (o Mostrar itens começa desligado nela), e um link sem ele mostra tudo
  const items = url.searchParams.get("itens") !== "0";
  // A Ordem dos cartões do Relatório, da casa, na página e no PDF
  const { relatorio_ordem: order, relatorio_ocultos: hiddenItems } = store.prefs.app;
  if (pdf) {
    // Baixar PDF: the app Home Assistant on the phone downloads it and opens it (to print or share)
    const file = reportPdf(rep, { cor: url.searchParams.get("cor"), itens: items, ordem: order, ocultos: hiddenItems });
    res.writeHead(200, { "Content-Type": "application/pdf", "Content-Disposition": `attachment; filename="${pdfName(rep)}"`, "Cache-Control": "no-store", "Content-Length": file.length, "X-Content-Type-Options": "nosniff" });
    return res.end(file);
  }
  const themeName = url.searchParams.get("tema");
  const body = Buffer.from(reportHtml(rep, { tema: themeName === "claro" || themeName === "escuro" ? themeName : null, cor: url.searchParams.get("cor"), parte: url.searchParams.get("parte") === "1", itens: items, ordem: order, ocultos: hiddenItems }), "utf8");
  res.writeHead(200, { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store", "Content-Length": body.length, ...SEC_HEADERS, "Content-Security-Policy": csp(body) });
  res.end(body);
}
