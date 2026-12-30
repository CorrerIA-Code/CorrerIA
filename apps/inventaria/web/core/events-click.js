/* O clique em cada botão da tela. */
import { API, again } from "../api/server.js";
import { renderAiPanel } from "../components/ai-card.js";
import { renderUsage, setUsageSel, usageSel } from "../components/ai-usage.js";
import { attachmentDelete, attachmentChoose, attachmentRead, attachmentNotebook } from "../components/attachments.js";
import { calendarCal } from "../components/calendar.js";
import { moveItem } from "../components/choices.js";
import { requestClose } from "../components/dialog.js";
import { DOCS_CARD, returned, markTicket } from "../components/item-row.js";
import { downloadAtTop, imageFiles, pickFiles, uploadPhoto } from "../components/photos.js";
import { searchResearch, startsBatch, forBatch } from "../components/research.js";
import { mergeables, openMerge, selEdit, selEnd, selRender, selStart } from "../components/selection.js";
import { fail, toast } from "../components/toast.js";
import { openViewer } from "../components/viewer.js";
import { loadVoice, renderVoicePanel } from "../components/voice.js";
import { openRecordAt, addWebPhoto } from "../components/web-photos.js";
import { $, $$, LS, MULTI_PICK, foldTop } from "../helpers/format.js";
import { openAddMenu } from "../screens/add-menu.js";
import { createBackup, download, eraseAll, openDeleted, openBackups, openVersions } from "../screens/backups.js";
import { refreshTables } from "../screens/official-tables.js";
import { openCatalog } from "../screens/catalog.js";
import { openCatName } from "../screens/categories.js";
import { openChartOrder } from "../screens/charts.js";
import { openChat } from "../screens/chat.js";
import { confFound, confMark, confNew, confFinish } from "../screens/check-room.js";
import { boughtToday, durStep, openDurationRow } from "../screens/consumable-duration.js";
import { openFiscalReceipt } from "../screens/fiscal-receipt.js";
import { openNew, purchasesBattery, understoodData, dismissNote, didNotOpen } from "../screens/home.js";
import { openIdentify } from "../screens/identify-item.js";
import { openSoldAttachments, openEmailInvoice } from "../screens/invoice-email.js";
import { openEditor } from "../screens/item-editor.js";
import { storeManual, searchItemManual } from "../screens/item-manual.js";
import { openNote, openPanel, showAllNotes, wholeSheet, loadNotes } from "../screens/item-notes.js";
import { storeFound, openPart, paintUses, searchParts } from "../screens/item-parts.js";
import { CAR, loadCar, openRepair } from "../screens/item-repairs.js";
import { IMARKET, INEWS, IPAR, IREC, dismissNews, openAppNews, openNews, parseGroceryValue, useFipe, useValue } from "../screens/item-research.js";
import { deleteItem, galleryHtml } from "../screens/item-sheet.js";
import { SHOPPING, purchaseDo, purchaseRow, loadPurchases } from "../screens/item-shopping.js";
import { TASKS, openTask, completeTask, loadTasks, openNewSheet, openNewResolvia, openNewTask, canOpen } from "../screens/item-tasks.js";
import { openTag } from "../screens/label.js";
import { openTouchTag } from "../screens/touch-tag.js";
import { openWhy, changeTaste, openDislike, removeDisliked } from "../screens/loved-and-hated.js";
import { newsBefore, setNewsBefore } from "../screens/more.js";
import { openAppName, openAppsFinder, openNewPc, removeApp } from "../screens/phone-apps.js";
import { archiveItem, openReplace } from "../screens/replace-item.js";
import { restockSafe, secDownload } from "../screens/report.js";
import { LMAN, openManual } from "../screens/research-manuals.js";
import { LMARKET, dismissMerc, openGrocery } from "../screens/research-market.js";
import { appOf, cancelNewsAll, clearNews, startNewsAll } from "../screens/research-news.js";
import { dismissRec, manAll, marketAll, newsAll, openRec, pairAll } from "../screens/research-recalls.js";
import { LPAR, dismissPar, openPair } from "../screens/research-reviews.js";
import { clearManuals, clearResearch, loadResearch, setResearchTab } from "../screens/research.js";
import { openRoomEdit, openRoomNew } from "../screens/room-forms.js";
import { zoneHere } from "../screens/room.js";
import { openDevices, openSaleChoose, openSaleBy } from "../screens/sales.js";
import { SEL, shortagesOf, filtersOf, filtersVal, moreRows, searchItems, setSEL, searchKind, kinds, updateSearch } from "../screens/search.js";
import { toggleRecallPerson } from "../screens/settings-integrations.js";
import { EACH, newsTestWhy, setEachOther, toggleNewsPerson } from "../screens/settings-news.js";
import { ACCESS, changeAccess, ncmTxt, nfceIgnore, nfceIgnoreAdd, saveLife } from "../screens/settings-options.js";
import { aiStatus, loadDataPanels, memoriaAction, paintVoiceLead, setMoreTab } from "../screens/settings.js";
import { deleteSold, archiveBatch, undoSale, openStopRest, openSold, receiveSale, removeFromSale, removeBatchFromSale } from "../screens/sold.js";
import { copyField } from "../shared/copy-field.js";
import { draw, html, keyed, travar } from "../shared/lit.js";
import { foldSide } from "../shared/side-menu.js";
import { consPeriod, tasteOf, setLovedView } from "./constants.js";
import { setTheme } from "./look.js";
import { refreshAll, renderView } from "./render.js";
import { base, hashOf, inAppNavs, setInAppNavs, sheet } from "./router.js";
import { D, S, assetsId, purchasesPart, consId, derive, isArea, isCons, sparePartsOf, setRev, upsertRoom } from "./state.js";
import { boot } from "./sync.js";

// ------------------------------------------------------------------ eventos globais
const ONLY_WITH_DATA = ["add-menu", "room-new", "cat-new", "venda-escolher", "odiar-nova", "amar-nova", "voice", "chat", "apagados"]; // Com os dados sem abrir, a frase no lugar da janela
document.addEventListener("click", async (e) => {
  const a = e.target.closest("a[href^='#']");
  if (a && !e.defaultPrevented && !e.metaKey && !e.ctrlKey) setInAppNavs(inAppNavs + 1);
  // O Agrupar por do custo, no lugar (só o cartão do Uso da IA é desenhado de novo)
  const usageBy = e.target.closest("[data-uso-por], [data-uso-dobra]");
  if (usageBy) {
    if (usageBy.dataset.usoPor) LS.set("inv-uso-por", usageBy.dataset.usoPor);
    else LS.set("inv-uso-por-fechado", !(LS.get("inv-uso-por-fechado", false) === true));
    const slot = usageBy.closest('[data-slot="usage"]');
    if (slot) {
      // O Agrupar por fica no mesmo lugar da tela ao trocar, e o botão tocado continua com o foco
      const before = usageBy.closest(".usage-grouping")?.getBoundingClientRect().top, key = usageBy.dataset.usoPor ? `[data-uso-por="${usageBy.dataset.usoPor}"]` : "[data-uso-dobra]";
      renderUsage(slot);
      const after = slot.querySelector(".usage-grouping");
      if (before != null && after) {
        const d = after.getBoundingClientRect().top - before;
        let scroller = after.parentElement;
        while (scroller && !(scroller.scrollHeight > scroller.clientHeight && /auto|scroll/.test(getComputedStyle(scroller).overflowY))) scroller = scroller.parentElement;
        if (Math.abs(d) > 0.5) (scroller || document.scrollingElement || document.documentElement).scrollBy(0, d);
      }
      slot.querySelector(key)?.focus({ preventScroll: true });
    }
    return;
  }
  const bar = e.target.closest("[data-usage-day]");
  if (bar) {
    setUsageSel(bar.dataset.usageDay);
    const slot = bar.closest('[data-slot="usage"]');
    if (slot) { renderUsage(slot); $(`[data-usage-day="${usageSel}"]`, slot)?.focus({ preventScroll: true }); }
    return;
  }
  const b = e.target.closest("[data-act]");
  if (!b) return;
  const act = b.dataset.act;
  const item = b.dataset.id ? D.itemById.get(b.dataset.id) : null;
  if (S.naoAbriu && ONLY_WITH_DATA.includes(act)) { fail(new Error(didNotOpen())); return; }
  switch (act) {
    case "add-menu": openAddMenu(); break;
    case "graf-ordem": openChartOrder(); break; // Gráficos › Ordem dos cartões
    case "nfce-ign-add": nfceIgnoreAdd(); break; // Nota fiscal › Nunca controlar
    case "nfce-ign-x": { const l = (S.settings.nfce_ignorar || []).slice(), r = l.splice(Number(b.dataset.v), 1)[0]; if (r != null) nfceIgnore(l, `Tirado: ${ncmTxt(r)}`); break; }
    case "agora-ordem": openChartOrder("agora"); break; // Agora › Ordem dos cartões
    case "rel-ordem": openChartOrder("relatorio"); break; // Relatório › Ordem dos cartões
    case "mem-add": memoriaAction({ acao: "nova", texto: ($("#mem-texto") || {}).value || "" }, "A IA vai lembrar"); break;
    case "mem-del": memoriaAction({ acao: "apagar", id: b.dataset.mid }, "Apagado da memória"); break;
    case "item-new": openEditor({ room: b.dataset.room || (base.name === "room" ? base.id : base.name === "bens" ? assetsId() : base.name === "cons" ? consId() : null) }); break;
    case "catalog": openCatalog({ room: b.dataset.room || (base.name === "room" ? base.id : null), zone: zoneHere() }); break;
    case "room-new": openRoomNew(); break;
    case "lado-dobrar": foldSide(); break;
    case "cat-new": openCatName(null, b.dataset.kind || ""); break;
    case "cat-open": openCatName(b.dataset.cat); break;
    case "room-edit": openRoomEdit(b.dataset.room); break;
    case "busca-x": { // O X limpa o campo e a lista volta inteira; Um só para toda busca, e o Limpar também
      const inp = b.dataset.campo ? $(`[data-input="${b.dataset.campo}"]`, b.closest("dialog") || document) : $("input", b.parentNode);
      inp.value = ""; inp.focus();
      inp.dispatchEvent(new Event("input", { bubbles: true }));
      break;
    }
    case "room-photo-add": {
      const rid = b.dataset.room;
      pickFiles(async (files) => {
        let n = 0;
        for (const f of imageFiles(files)) {
          try {
            const file = await uploadPhoto(f);
            const res = await API.post(`api/rooms/${encodeURIComponent(rid)}/photos`, { file, label: "" });
            setRev(res.rev); upsertRoom(res.room); n++;
          } catch (er) { fail(er); }
        }
        if (n) { derive(); refreshAll(); toast(n > 1 ? `${n} fotos adicionadas` : "Foto adicionada"); }
      }, { camera: false });
      break;
    }
    case "viewer-room": { const r = D.roomById.get(b.dataset.room); if (r) openViewer({ photos: r.photos, index: +b.dataset.i, roomId: r.id }); break; }
    case "viewer-item": if (item) openViewer({ photos: item.photos.map((f) => ({ file: f, label: item.name })), index: +b.dataset.i }); break;
    case "gal": if (item) { const g = $('[data-slot="gallery"]', sheet ? sheet.dlg : document); if (g) draw(galleryHtml(item, +b.dataset.i), g); } break;
    case "item-edit": if (item) openEditor({ item }); break;
    case "item-identificar": if (item) openIdentify(item); break;
    case "web-photo": if (item) addWebPhoto(item); break;
    case "item-news": if (item) searchResearch(INEWS, item); break;
    case "item-news-del": if (item) dismissNews(item); break;
    case "item-rec": if (item) searchResearch(IREC, item); break;
    case "item-manual": if (item) searchItemManual(item, b.dataset.novo === "1"); break;
    case "item-manual-guardar": if (item && !b.closest("dialog.modal")) storeManual(item, false); break; // na janela dos Manuais, a janela guarda
    case "item-manual-tirar": if (item) storeManual(item, true); break;
    case "recall-pessoa": toggleRecallPerson(b.dataset.id); break;
    case "item-par": if (item) searchResearch(IPAR, item); break;
    case "item-merc": if (item) searchResearch(IMARKET, item); break;
    case "item-rec-del": if (item) dismissRec(item); break;
    case "item-par-del": if (item) dismissPar(item); break;
    case "item-merc-del": if (item) dismissMerc(item); break;
    case "merc-usar":
      if (item && !b.closest("dialog.modal")) {
        const box = b.closest(".market-use-row"), inp = box && $("[data-merc-val]", box);
        const v = inp ? parseGroceryValue(inp.value) : +b.dataset.v;
        if (!v) { toast("Digite um valor maior que zero."); if (inp) inp.focus(); break; }
        useValue(item, v);
      }
      break;
    case "vida-volta": saveLife(b.dataset.v, ""); break;
    case "fipe-usar": if (item) useFipe(item); break;
    case "venda-por": if (item) openSaleBy(item); break;
    case "venda-escolher": openSaleChoose(); break;
    case "aparelhos": openDevices(); break;
    case "venda-tirar": if (item) removeFromSale(item); break;
    case "venda-vendido": if (item) openSold(item); break;
    case "linha-dur": if (item) openDurationRow(item.id); break;
    case "linha-val": if (item) openEditor({ item, foco: "validade" }); break;
    case "dur-mais": case "dur-menos": if (item) durStep(item, act === "dur-mais" ? 1 : -1); break;
    case "vendido-desfazer": undoSale(b.dataset.id); break;
    case "vendido-parar": openStopRest(b.dataset.id); break;
    case "vendido-receber": receiveSale(b.dataset.id); break;
    case "vendido-apagar": deleteSold(b.dataset.id); break;
    case "vendido-anexos": openSoldAttachments(b.dataset.id); break;
    case "anexo-add": attachmentChoose(b.dataset.id); break;
    case "anexo-cam": attachmentChoose(b.dataset.id, true); break;
    case "anexo-mail": openEmailInvoice(b.dataset.id); break;
    case "anexo-apagar": attachmentDelete(b.dataset.id, b.dataset.file); break;
    case "anexo-ler": attachmentRead(b.dataset.id, b.dataset.file); break;
    case "anexo-nb": attachmentNotebook(b.dataset.id, b.dataset.file); break;
    case "vendas-agrupar": LS.set("vendas-agrupar", b.dataset.v); renderView(false); break;
    case "bens-agrupar": LS.set("bens-agrupar", b.dataset.v); renderView(false); break;
    case "item-dup": if (item) openEditor({ dup: item }); break;
    case "anotacao-abrir": openNote(b.dataset.bloco); break;
    case "conserto": if (item) openRepair(item); break;
    case "carro-abrir": if (CAR.st && CAR.st.painel) openPanel(`${CAR.st.painel}/mais/rotinas`); break;
    case "folha-toda": wholeSheet(b); break;
    case "anotacoes-todas": showAllNotes(D.itemById.get(sheet.itemId)); break;
    case "tarefa-nova": if (item) { if (S.resolviaTela) openNewResolvia(item); else openNewTask(item); } break;
    case "folha-nova": if (item && S.memoriaTela) openNewSheet(item); break;
    case "tarefa-concluir": if (item) completeTask(item, +b.dataset.k); break;
    case "tarefa-abrir": { const t = item && TASKS.id === item.id && TASKS.st && TASKS.st.lista ? TASKS.st.lista[+b.dataset.k] : null; if (t && canOpen(t)) openTask(item, t); break; }
    case "copy-field": copyField(b.dataset.target); break;
    case "item-move": if (item) moveItem(item); break;
    case "item-substituir": if (item) openReplace(item); break;
    case "linha-compra": { const what = item || [...purchasesBattery(), ...purchasesPart()].find((p) => p.id === b.dataset.id); if (what) purchaseRow(what, b); break; } // a pilha; A peça
    case "usa-dobra": LS.set("usa-aberto", !LS.get("usa-aberto", false)); paintUses(); break; // O que ele usa
    case "usa-procurar": if (item) searchParts(item, b.dataset.novo === "1"); break;
    case "usa-guardar": if (item) storeFound(item, b); break;
    case "usa-nova": if (item) openPart(item); break;
    case "usa-editar": if (item) openPart(item, sparePartsOf(item).find((p) => p.id === b.dataset.p)); break;
    case "usa-marca": if (item) openEditor({ item, foco: "marca" }); break;
    case "linha-comprei": if (item) boughtToday(item); break;
    case "item-arquivar": if (item) archiveItem(item, true); break;
    case "item-reativar": if (item) archiveItem(item, false); break;
    case "item-devolvido": if (item) returned(item); break;
    case "bilhete": if (item && item.card) markTicket(item); break;
    case "cartao-doc": attachmentChoose(b.dataset.id, false, DOCS_CARD.find((x) => x[0] === b.dataset.v)[2]); break;
    case "item-apagar": if (item) deleteItem(item); break; // Conferir, um que não achou
    case "conf-marca": if (item) confMark(base.id, item.id, b.dataset.v); break;
    case "conf-terminar": confFinish(base.id, b); break;
    case "conf-achei": if (item) confFound(item); break;
    case "conf-nova": confNew(base.id); break;
    case "sheet-close": if (sheet) requestClose(sheet); break;
    case "search-filtros": { // Buscar › Filtros fecha e abre num toque no título (o aparelho lembra), como nos outros apps
      const shut = foldTop("busca-filtros");
      b.setAttribute("aria-expanded", String(!shut));
      const f = $("#view .sfilters"); if (f) f.hidden = shut;
      // Fechado, o que está escolhido ao lado do nome
      const q = (base && base.q) || {}, KINDS = base.name === "itens" ? [] : kinds(), kind = searchKind(q), sp = $("span", b);
      if (sp) draw(html`Filtros${shut ? filtersVal(q, KINDS, kind, filtersOf(kind)) : ""}`, sp);
      break;
    }
    case "cons-agrupar": LS.set("cons-agrupar", b.dataset.v); renderView(false); break;
    case "cons-filtro": LS.set("cons-filtro", b.dataset.v); renderView(false); break;
    case "cons-per": { // O De ou o Até do Outro período: o mês abre embaixo; o dia escolhido filtra na hora
      const slot = $('#view [data-slot="cons-cal"]'), which = b.dataset.v, isOpen = b.getAttribute("aria-expanded") === "true";
      draw(isOpen ? "" : keyed({}, html`<div></div>`), slot);
      $$('#view [data-act="cons-per"]').forEach((x) => x.setAttribute("aria-expanded", String(x === b && !isOpen)));
      if (isOpen) break;
      const cal = calendarCal(slot.firstElementChild, { aoEscolher: (day) => {
        const p = consPeriod();
        p[which] = day;
        if (p.de > p.ate) p[which === "de" ? "ate" : "de"] = day; // o outro lado acompanha
        LS.set("cons-periodo", p);
        renderView(false);
        $(`#consumable-period-${which}`)?.focus({ preventScroll: true });
      } });
      cal.valor = consPeriod()[which];
      cal.abrir();
      break;
    }
    case "cada": { // O A cada das Novidades e dos recalls, e o Itens por mês
      const k = b.dataset.k, free = b.dataset.v === "outro";
      setEachOther(free ? k : "");
      if (!free && +b.dataset.v !== EACH[k].agora()) { EACH[k].salvar(+b.dataset.v); break; }
      EACH[k].pinta();
      if (free) $(`#${k}`)?.focus({ preventScroll: true });
      break;
    }
    case "amados-ver": setLovedView(b.dataset.v); break; // as abas
    case "odiar-nova": openDislike(); break;
    case "amar-nova": openDislike("amados"); break;
    case "gosto-tirar": if (item && tasteOf(item)) changeTaste(item, "", { aviso: `${item.name} saiu dos ${tasteOf(item).v === "amei" ? "amados" : "odiados"}` }); break;
    case "gosto-editar": if (item) openRecordAt(item, "item-gosto"); break; // O lápis dos Gostos
    case "odiado-editar": { const o = (S[b.dataset.inList] || []).find((x) => x.id === b.dataset.id); if (o) openDislike(b.dataset.inList, o); break; }
    case "odiado-tirar": removeDisliked(b.dataset.id, b.dataset.inList === "amados" ? "amados" : "odiados"); break; // E os amados
    case "linha-amei": if (item) changeTaste(item, (tasteOf(item) || {}).v === "amei" ? "" : "amei"); break;
    case "item-gosto": if (item) changeTaste(item, (tasteOf(item) || {}).v === b.dataset.v ? "" : b.dataset.v, { perguntar: true }); break;
    case "gosto-por": if (item) openWhy(item); break;
    case "rep-filtros": { foldTop("rep-filtros"); renderView(false); break; } // O Filtros do Relatório
    case "cons-filtros": { // Os Filtros dos Consumíveis fecham pelo título (o aparelho lembra), com o escolhido ao lado
      foldTop("cons-filtros");
      renderView(false);
      break;
    }
    case "grupo-dobra": { // (Consumíveis); Em todo grupo: fecha e abre pelo título (o aparelho lembra)
      const sec = b.closest(".zone"), ls = sec.dataset.ls, shut = new Set(LS.get(ls, []));
      const close = !sec.classList.contains("folded");
      if (close) shut.add(sec.dataset.zk); else shut.delete(sec.dataset.zk);
      LS.set(ls, [...shut]);
      sec.classList.toggle("folded", close);
      b.setAttribute("aria-expanded", String(!close));
      if (!close) moreRows(); // As linhas do grupo que estava fechado
      break;
    }
    case "agrupar-dobra": foldTop(b.dataset.k); renderView(false); break;
    case "nov-antes": setNewsBefore(!newsBefore); b.parentElement.classList.toggle("is-closed", !newsBefore); b.setAttribute("aria-expanded", String(newsBefore)); break;
    case "busca-agrupar": LS.set("busca-agrupar", b.dataset.v); renderView(false); break;
    case "busca-ordem": updateSearch({ ord: b.dataset.v }); break; // O Ordenar por
    case "comodo-agrupar": LS.set("comodo-agrupar", b.dataset.v); renderView(false); break;
    case "search-falta": { // marca e desmarca uma falta (o updateSearch só redesenha os resultados)
      const on = !b.classList.contains("on"), ks = shortagesOf(base.q).map(([k]) => k).filter((k) => k !== b.dataset.v);
      b.classList.toggle("on", on); b.setAttribute("aria-pressed", String(on));
      updateSearch({ falta: [...ks, ...(on ? [b.dataset.v] : [])].join(",") });
      break;
    }
    case "search-reset": base.q = { q: base.q.q || "", ...(base.name === "itens" ? { tipo: "casa" } : {}) }; renderView(false); try { history.replaceState(history.state, "", hashOf(base)); } catch { /* ok */ } break;
    case "sel-start": selStart(); break;
    case "sel-end": selEnd(); break;
    case "sel-toggle": { const id = b.dataset.id; if (SEL) { if (SEL.has(id)) SEL.delete(id); else SEL.add(id); selRender(); } break; }
    case "compra-fazer": purchaseDo(b); break;
    case "sel-change": if (SEL && SEL.size) selEdit(); break;
    case "sel-juntar": if (mergeables().length) openMerge(mergeables(), b); break;
    case "sel-tirar-venda": if (SEL && SEL.size) removeBatchFromSale([...SEL].map((id) => D.itemById.get(id)).filter((i) => i && i.sale && !isCons(i.room))); break;
    case "sel-arquivar": if (SEL && SEL.size) archiveBatch([...SEL].map((id) => D.itemById.get(id)).filter((i) => i && isCons(i.room) && !i.archived)); break;
    case "sel-venda": if (SEL && SEL.size) openSaleBy([...SEL].map((id) => D.itemById.get(id)).filter((i) => i && !isCons(i.room))); break;
    case "sel-all": if (SEL && base.name === "room") { // Os do cômodo que aparecem (com a busca, os que casam), ou nenhum
      const ids = [...new Set($$("#zones .ilist > li [data-id]").map((x) => x.dataset.id))];
      setSEL(new Set(ids.length && ids.every((id) => SEL.has(id)) ? [] : ids)); selRender();
    } else if (SEL && base.name === "vendas") {
      const ids = [...new Set($$("#view .mscreen.vendas .ilist > li:not([hidden]) [data-id]").filter((x) => !x.closest(".zone[hidden]")).map((x) => x.dataset.id))];
      setSEL(new Set(ids.length && ids.every((id) => SEL.has(id)) ? [] : ids)); selRender();
    } else if (SEL && (base.name === "cons" || base.name === "bens")) { // Nos Consumíveis (e nos Bens), os que aparecem (com a busca, os que casam), ou nenhum
      const ids = [...new Set($$(`#view .mscreen.${base.name} .zone:not([hidden]) .ilist > li:not([hidden]) [data-id]`).map((x) => x.dataset.id))];
      setSEL(new Set(ids.length && ids.every((id) => SEL.has(id)) ? [] : ids)); selRender();
    } else if (SEL) { // todos os da lista (os que já apareceram e os que vêm com Mostrar mais), ou nenhum
      const pd = searchItems(base.q).list.filter((i) => !isArea(i.room) || isCons(i.room)); // De um lado só (a casa ou os consumíveis)
      const ld = SEL.size ? isCons(D.itemById.get([...SEL][0]).room) : pd.length ? isCons(pd[0].room) : false;
      const ids = pd.filter((i) => isCons(i.room) === ld).map((i) => i.id);
      setSEL(new Set(ids.length && ids.every((id) => SEL.has(id)) ? [] : ids)); selRender();
    } break;
    case "export": download(b.dataset.kind); break;
    case "backup-create": createBackup(b); break;
    case "tables-refresh": refreshTables(b); break;
    case "versions": openVersions(); break;
    case "dados-entendi": understoodData(); break;
    case "backups": openBackups(); break;
    case "news-all": if (b.dataset.todos) newsAll(b.dataset.so || ""); else startNewsAll(b.dataset.so || ""); break;
    case "par-todos": pairAll(); break;
    case "merc-todos": marketAll(); break;
    case "man-todos": manAll(); break;
    case "news-cancel": cancelNewsAll(); break;
    case "news-clear": clearNews(b.dataset.so || ""); break;
    case "erase-all": eraseAll(); break;
    case "apagados": openDeleted(); break;
    case "acesso-todos": if (ACCESS.todos !== !!b.dataset.v) changeAccess({ todos: !!b.dataset.v }, b.dataset.v ? "Todos da casa abrem o InventarIA" : "Só quem você escolher abre o InventarIA"); break;
    case "acesso-quem": {
      const u = ACCESS.logins.find((x) => x.id === b.dataset.id);
      if (u && !u.admin) changeAccess({ quem: ACCESS.logins.filter((x) => (x === u ? !x.pode : x.pode) && !x.admin).map((x) => x.id) }, u.pode ? `${u.nome} não abre mais o InventarIA` : `${u.nome} abre o InventarIA`);
      break;
    }
    case "news-pessoa": toggleNewsPerson(b.dataset.id); break;
    case "garantia-pessoa": toggleNewsPerson(b.dataset.id, "garantia"); break;
    case "news-notify-test": case "recall-notify-test": case "garantia-notify-test":
      travar(b);
      API.post(`api/${{ "recall-notify-test": "recall", "garantia-notify-test": "garantias" }[act] || "news"}/notify-test`, { who: "eu" }).then(() => toast("Aviso enviado para o seu celular."), fail).finally(() => { b.disabled = !!newsTestWhy(); });
      break;
    case "nova-ver": openNew(b.dataset.id); break; // Novidades para ler, no Agora
    case "nota-ver": openFiscalReceipt({ pend: b.dataset.id }); break; // e as notas Pendentes de lançamento
    case "nota-dispensar": dismissNote(b.dataset.id); break;
    case "news-open": { const it = D.itemById.get(b.dataset.id); if (it) openNews(it); break; }
    case "rec-open": { const it = D.itemById.get(b.dataset.id); if (it) openRec(it); break; }
    case "par-open": { const it = D.itemById.get(b.dataset.id); if (it) openPair(it); break; }
    case "merc-open": { const it = D.itemById.get(b.dataset.id); if (it) openGrocery(it); break; }
    case "par-faltam": startsBatch(LPAR, null); break;
    case "merc-faltam": startsBatch(LMARKET, null); break;
    case "man-open": { const it = D.itemById.get(b.dataset.id); if (it) openManual(it); break; } // Recalls e Manuais
    case "man-faltam": startsBatch(LMAN, null); break;
    case "man-clear": clearManuals("manual"); break;
    case "recall-clear": clearManuals("recall"); break;
    case "man-cancel": forBatch(LMAN); break;
    case "rec-clear": clearResearch("recursos"); break;
    case "par-clear": clearResearch("pareceres"); break;
    case "merc-clear": clearResearch("mercado"); break;
    case "par-cancel": forBatch(LPAR); break;
    case "merc-cancel": forBatch(LMARKET); break;
    case "pesq-tab": setResearchTab(b.dataset.tab); break;
    case "apps-ia": openAppsFinder(); break;
    case "apps-novo": openNewPc(true); break;
    case "pc-ia": openAppsFinder(true); break;
    case "pc-novo": openNewPc(); break;
    case "app-del": { const a = appOf(b.dataset.id); if (a) removeApp(a); break; }
    case "app-rename": { const a = appOf(b.dataset.id); if (a) openAppName(a); break; }
    case "app-open": { const a = appOf(b.dataset.id); if (a) openAppNews(a); break; }
    case "import-file": { $$("#view .bk-tip").forEach((x) => { x.hidden = false; }); const inp = $("#pick-import"); inp.multiple = MULTI_PICK; inp.click(); break; }
    case "ai-refresh": { const slot = $('#view [data-slot="ai-panel"]'); if (slot) { draw(html`<p class="muted">Verificando…</p>`, slot); renderAiPanel(slot, await aiStatus(true)); paintVoiceLead(); } break; }
    case "theme": setTheme(b.dataset.theme); break;
    case "more-tab": setMoreTab(b.dataset.tab); break;
    case "voice": openCatalog({ room: base.name === "room" ? base.id : null, zone: zoneHere(), voice: true }); break;
    case "chat": openChat(); break;
    case "voice-refresh": { const slot = $('#view [data-slot="voice-panel"]'); if (slot) draw(html`<p class="muted">Verificando…</p>`, slot); await loadVoice(true); if (slot && document.contains(slot)) renderVoicePanel(slot); break; }
    case "etiqueta": openTag(b.dataset.room, b.dataset.zona || ""); break; // IN-R05
    case "touch-tag": openTouchTag(b.dataset.room, b.dataset.zona || ""); break;
    case "rep-pdf":
      if (window.INV_PRINT) { e.preventDefault(); toast(window.INV_PRINT); }
      else if (base.name === "report" && restockSafe()) { e.preventDefault(); secDownload(b.getAttribute("download") || ""); } // A etiqueta também passa por aqui
      else if (downloadAtTop(b.href, b.getAttribute("download") || "")) { e.preventDefault(); toast("Baixando o PDF…"); }
      break;
    case "rep-tipo": LS.set("reportTipo", b.dataset.v); renderView(false); $(`#rep-kind-${b.dataset.v}`)?.focus({ preventScroll: true }); break;
    case "anexo-baixar":
      if (window.INV_EXPORT) { e.preventDefault(); toast(window.INV_EXPORT("anexo")); }
      else if (downloadAtTop(b.href, b.getAttribute("download") || "")) { e.preventDefault(); toast("Baixando…"); }
      break;
    case "retry": case "de-novo": { // O que não carregou, de novo: a tela inteira, um cartão da ficha ou os da tela
      const it = sheet && D.itemById.get(sheet.itemId), src = b.dataset.de;
      again(b);
      if (act === "retry") boot(e.isTrusted);
      else if (src === "tarefas") { TASKS.st = null; loadTasks(it); }
      else if (src === "carro") loadCar(it);
      else if (src === "anotacoes") loadNotes(it);
      else if (src === "compras") { SHOPPING.st = null; loadPurchases(it); }
      else if (base.name === "news") loadResearch();
      else loadDataPanels();
      break;
    }
    default: break;
  }
});
