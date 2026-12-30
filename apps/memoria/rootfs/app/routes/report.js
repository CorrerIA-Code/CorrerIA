// O relatório dos blocos e o Wi-Fi da visita, em PDF.
import { DID_NOT_OPEN } from "../shared/data-notice.js";
import { historyFor, seenItems } from "../services/private.js";
import { annotations, reportHtml, reportPdf, pdfName, emojisOf } from "../reports/report.js";
import { wifiPdf } from "../reports/wifi-pdf.js";
import { download, SEC_HEADERS } from "../shared/http.js";
import { csp } from "../shared/security.js";
import { store, historyLog, emojis, photos } from "../services/context.js";

export function handleReport(url, res, pdf, uid) {
  // Like the Exportar, never the report of an empty house in the place of the one that did not open
  if (store.arquivo.naoAbriu) return res.writeHead(502, { "Content-Type": "text/plain; charset=utf-8", "Cache-Control": "no-store", ...SEC_HEADERS }).end(DID_NOT_OPEN);
  const rep = annotations(seenItems(store.data, uid), { categoria: url.searchParams.get("categoria") || "", bloco: url.searchParams.get("bloco") || "", hist: historyFor(historyLog.estado(), store.data, uid), ordem: url.searchParams.has("ordem") ? url.searchParams.get("ordem").split(",") : null });
  const color = url.searchParams.get("cor");
  const need = emojisOf(rep);
  if (pdf) {
    const file = reportPdf(rep, { cor: color, emojis: emojis.load(need), foto: (id) => photos.toPdf(id) });
    res.writeHead(200, { "Content-Type": "application/pdf", "Content-Disposition": `attachment; filename="${pdfName(rep)}"`, "Cache-Control": "no-store", "Content-Length": file.length, "X-Content-Type-Options": "nosniff" });
    return res.end(file);
  }
  const themeName = url.searchParams.get("tema");
  const body = Buffer.from(reportHtml(rep, { tema: themeName === "claro" || themeName === "escuro" ? themeName : null, cor: color, faltam: emojis.missing(need), parte: url.searchParams.get("parte") === "1" }), "utf8");
  res.writeHead(200, { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store", "Content-Length": body.length, ...SEC_HEADERS, "Content-Security-Policy": csp(body) });
  res.end(body);
}

/** GET /wifi.pdf?folha=<id>: o Imprimir do Wi-Fi da visita. */
export function handleWifiPdf(url, res, uid) {
  const { wifi: allItems } = seenItems(store.data, uid);
  const id = url.searchParams.get("folha") || "";
  if (!Object.hasOwn(allItems, id)) return res.writeHead(404, { "Content-Type": "text/plain; charset=utf-8", "Cache-Control": "no-store", ...SEC_HEADERS }).end("Esta folha não tem Wi-Fi.");
  download(res, wifiPdf(allItems[id]), "application/pdf", "wifi-da-visita.pdf");
}
