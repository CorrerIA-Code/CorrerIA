/* O clique em cada botão da tela. */
import { API, deNovo } from "../api/server.js";
import { renderAiPanel } from "../components/ai-card.js";
import { renderUsage, setUsageSel, usageSel } from "../components/ai-usage.js";
import { anexoApagar, anexoEscolher, anexoLer, anexoNotebook } from "../components/attachments.js";
import { calendario } from "../components/calendar.js";
import { moveItem } from "../components/choices.js";
import { requestClose } from "../components/dialog.js";
import { CARTAO_DOCS, devolvido, marcarBilhete } from "../components/item-row.js";
import { baixarNoTopo, imageFiles, pickFiles, uploadPhoto } from "../components/photos.js";
import { buscaPesq, comecaLote, paraLote } from "../components/research.js";
import { juntaveis, openJuntar, selEdit, selEnd, selRender, selStart } from "../components/selection.js";
import { fail, toast } from "../components/toast.js";
import { openViewer } from "../components/viewer.js";
import { loadVoice, renderVoicePanel } from "../components/voice.js";
import { abrirFichaEm, addWebPhoto } from "../components/web-photos.js";
import { $, $$, LS, MULTI_PICK, dobraAlto } from "../helpers/format.js";
import { openAddMenu } from "../screens/add-menu.js";
import { createBackup, download, eraseAll, openApagados, openBackups, openVersions } from "../screens/backups.js";
import { refreshTables } from "../screens/official-tables.js";
import { openCatalog } from "../screens/catalog.js";
import { openCatName } from "../screens/categories.js";
import { abrirOrdemGraficos } from "../screens/charts.js";
import { openChat } from "../screens/chat.js";
import { confAchei, confMarca, confNova, confTerminar } from "../screens/check-room.js";
import { compreiHoje, durPasso, openLinhaDur } from "../screens/consumable-duration.js";
import { openCupomFiscal } from "../screens/fiscal-receipt.js";
import { abrirNova, comprasPilha, dadosEntendi, dispensarNota, naoAbriu } from "../screens/home.js";
import { openIdentificar } from "../screens/identify-item.js";
import { openAnexosVendido, openNotaEmail } from "../screens/invoice-email.js";
import { openEditor } from "../screens/item-editor.js";
import { guardarManual, searchItemManual } from "../screens/item-manual.js";
import { abrirAnotacao, abrirPainel, folhaToda, loadAnotacoes } from "../screens/item-notes.js";
import { guardarAchada, openPeca, paintUsa, procurarPecas } from "../screens/item-parts.js";
import { CARRO, loadCarro, openConserto } from "../screens/item-repairs.js";
import { IMERC, INEWS, IPAR, IREC, dismissNews, openAppNews, openNews, parseMercValor, usarFipe, usarValor } from "../screens/item-research.js";
import { deleteItem, galleryHtml } from "../screens/item-sheet.js";
import { COMPRAS, compraFazer, linhaCompra, loadCompras } from "../screens/item-shopping.js";
import { TAREFAS, abrirTarefa, concluirTarefa, loadTarefas, openNovaFolha, openNovoResolvia, openTarefaNova, podeAbrir } from "../screens/item-tasks.js";
import { openEtiqueta } from "../screens/label.js";
import { openTouchTag } from "../screens/touch-tag.js";
import { abrirPorque, mudarGosto, openOdiar, tirarOdiado } from "../screens/loved-and-hated.js";
import { novAntes, setNovAntes } from "../screens/more.js";
import { openAppName, openAppsFinder, openPcNovo, removeApp } from "../screens/phone-apps.js";
import { arquivarItem, openSubstituir } from "../screens/replace-item.js";
import { repSeguro, segBaixar } from "../screens/report.js";
import { LMAN, openManual } from "../screens/research-manuals.js";
import { LMERC, dismissMerc, openMerc } from "../screens/research-market.js";
import { appDe, cancelNewsAll, clearNews, startNewsAll } from "../screens/research-news.js";
import { dismissRec, manTodos, mercTodos, newsTodos, openRec, parTodos } from "../screens/research-recalls.js";
import { LPAR, dismissPar, openPar } from "../screens/research-reviews.js";
import { clearManuais, clearPesquisa, loadPesq, setPesqTab } from "../screens/research.js";
import { openRoomEdit, openRoomNew } from "../screens/room-forms.js";
import { zonaAqui } from "../screens/room.js";
import { openAparelhos, openVendaEscolher, openVendaPor } from "../screens/sales.js";
import { SEL, faltasDe, filtrosDe, filtrosVal, maisLinhas, searchItems, setSEL, tipoDaBusca, tipos, updateSearch } from "../screens/search.js";
import { toggleRecallPessoa } from "../screens/settings-integrations.js";
import { CADA, newsTestWhy, setCadaOutro, toggleNewsPessoa } from "../screens/settings-news.js";
import { ACESSO, mudaAcesso, ncmTxt, nfceIgnorar, nfceIgnorarAdd, saveLife } from "../screens/settings-options.js";
import { aiStatus, loadDataPanels, memoriaAcao, paintVoiceLead, setMoreTab } from "../screens/settings.js";
import { apagarVendido, arquivarLote, desfazerVenda, openPararResto, openVendido, receberVenda, tirarDaVenda, tirarDaVendaLote } from "../screens/sold.js";
import { copiarCampo } from "../shared/copy-field.js";
import { desenhar, html, keyed, travar } from "../shared/lit.js";
import { dobrarLado } from "../shared/side-menu.js";
import { consPeriodo, gostoDe, setAmadosVer } from "./constants.js";
import { setTheme } from "./look.js";
import { refreshAll, renderView } from "./render.js";
import { base, hashOf, inAppNavs, setInAppNavs, sheet } from "./router.js";
import { D, S, bensId, comprasPeca, consId, derive, isArea, isCons, pecasDe, setRev, upsertRoom } from "./state.js";
import { boot } from "./sync.js";

// ------------------------------------------------------------------ eventos globais
const SO_COM_DADOS = ["add-menu", "room-new", "cat-new", "venda-escolher", "odiar-nova", "amar-nova", "voice", "chat", "apagados"]; // Com os dados sem abrir, a frase no lugar da janela
document.addEventListener("click", async (e) => {
  const a = e.target.closest("a[href^='#']");
  if (a && !e.defaultPrevented && !e.metaKey && !e.ctrlKey) setInAppNavs(inAppNavs + 1);
  // O Agrupar por do custo, no lugar (só o cartão do Uso da IA é desenhado de novo)
  const usoPor = e.target.closest("[data-uso-por], [data-uso-dobra]");
  if (usoPor) {
    if (usoPor.dataset.usoPor) LS.set("inv-uso-por", usoPor.dataset.usoPor);
    else LS.set("inv-uso-por-fechado", !(LS.get("inv-uso-por-fechado", false) === true));
    const slot = usoPor.closest('[data-slot="usage"]');
    if (slot) {
      // O Agrupar por fica no mesmo lugar da tela ao trocar, e o botão tocado continua com o foco
      const antes = usoPor.closest(".uso-agrupar")?.getBoundingClientRect().top, chave = usoPor.dataset.usoPor ? `[data-uso-por="${usoPor.dataset.usoPor}"]` : "[data-uso-dobra]";
      renderUsage(slot);
      const depois = slot.querySelector(".uso-agrupar");
      if (antes != null && depois) {
        const d = depois.getBoundingClientRect().top - antes;
        let rol = depois.parentElement;
        while (rol && !(rol.scrollHeight > rol.clientHeight && /auto|scroll/.test(getComputedStyle(rol).overflowY))) rol = rol.parentElement;
        if (Math.abs(d) > 0.5) (rol || document.scrollingElement || document.documentElement).scrollBy(0, d);
      }
      slot.querySelector(chave)?.focus({ preventScroll: true });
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
  if (S.naoAbriu && SO_COM_DADOS.includes(act)) { fail(new Error(naoAbriu())); return; }
  switch (act) {
    case "add-menu": openAddMenu(); break;
    case "graf-ordem": abrirOrdemGraficos(); break; // Gráficos › Ordem dos cartões
    case "nfce-ign-add": nfceIgnorarAdd(); break; // Nota fiscal › Nunca controlar
    case "nfce-ign-x": { const l = (S.settings.nfce_ignorar || []).slice(), r = l.splice(Number(b.dataset.v), 1)[0]; if (r != null) nfceIgnorar(l, `Tirado: ${ncmTxt(r)}`); break; }
    case "agora-ordem": abrirOrdemGraficos("agora"); break; // Agora › Ordem dos cartões
    case "rel-ordem": abrirOrdemGraficos("relatorio"); break; // Relatório › Ordem dos cartões
    case "mem-add": memoriaAcao({ acao: "nova", texto: ($("#mem-texto") || {}).value || "" }, "A IA vai lembrar"); break;
    case "mem-del": memoriaAcao({ acao: "apagar", id: b.dataset.mid }, "Apagado da memória"); break;
    case "item-new": openEditor({ room: b.dataset.room || (base.name === "room" ? base.id : base.name === "bens" ? bensId() : base.name === "cons" ? consId() : null) }); break;
    case "catalog": openCatalog({ room: b.dataset.room || (base.name === "room" ? base.id : null), zone: zonaAqui() }); break;
    case "room-new": openRoomNew(); break;
    case "lado-dobrar": dobrarLado(); break;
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
    case "gal": if (item) { const g = $('[data-slot="gallery"]', sheet ? sheet.dlg : document); if (g) desenhar(galleryHtml(item, +b.dataset.i), g); } break;
    case "item-edit": if (item) openEditor({ item }); break;
    case "item-identificar": if (item) openIdentificar(item); break;
    case "web-photo": if (item) addWebPhoto(item); break;
    case "item-news": if (item) buscaPesq(INEWS, item); break;
    case "item-news-del": if (item) dismissNews(item); break;
    case "item-rec": if (item) buscaPesq(IREC, item); break;
    case "item-manual": if (item) searchItemManual(item, b.dataset.novo === "1"); break;
    case "item-manual-guardar": if (item && !b.closest("dialog.modal")) guardarManual(item, false); break; // na janela dos Manuais, a janela guarda
    case "item-manual-tirar": if (item) guardarManual(item, true); break;
    case "recall-pessoa": toggleRecallPessoa(b.dataset.id); break;
    case "item-par": if (item) buscaPesq(IPAR, item); break;
    case "item-merc": if (item) buscaPesq(IMERC, item); break;
    case "item-rec-del": if (item) dismissRec(item); break;
    case "item-par-del": if (item) dismissPar(item); break;
    case "item-merc-del": if (item) dismissMerc(item); break;
    case "merc-usar":
      if (item && !b.closest("dialog.modal")) {
        const box = b.closest(".merc-usar-row"), inp = box && $("[data-merc-val]", box);
        const v = inp ? parseMercValor(inp.value) : +b.dataset.v;
        if (!v) { toast("Digite um valor maior que zero."); if (inp) inp.focus(); break; }
        usarValor(item, v);
      }
      break;
    case "vida-volta": saveLife(b.dataset.v, ""); break;
    case "fipe-usar": if (item) usarFipe(item); break;
    case "venda-por": if (item) openVendaPor(item); break;
    case "venda-escolher": openVendaEscolher(); break;
    case "aparelhos": openAparelhos(); break;
    case "venda-tirar": if (item) tirarDaVenda(item); break;
    case "venda-vendido": if (item) openVendido(item); break;
    case "linha-dur": if (item) openLinhaDur(item.id); break;
    case "linha-val": if (item) openEditor({ item, foco: "validade" }); break;
    case "dur-mais": case "dur-menos": if (item) durPasso(item, act === "dur-mais" ? 1 : -1); break;
    case "vendido-desfazer": desfazerVenda(b.dataset.id); break;
    case "vendido-parar": openPararResto(b.dataset.id); break;
    case "vendido-receber": receberVenda(b.dataset.id); break;
    case "vendido-apagar": apagarVendido(b.dataset.id); break;
    case "vendido-anexos": openAnexosVendido(b.dataset.id); break;
    case "anexo-add": anexoEscolher(b.dataset.id); break;
    case "anexo-cam": anexoEscolher(b.dataset.id, true); break;
    case "anexo-mail": openNotaEmail(b.dataset.id); break;
    case "anexo-apagar": anexoApagar(b.dataset.id, b.dataset.file); break;
    case "anexo-ler": anexoLer(b.dataset.id, b.dataset.file); break;
    case "anexo-nb": anexoNotebook(b.dataset.id, b.dataset.file); break;
    case "vendas-agrupar": LS.set("vendas-agrupar", b.dataset.v); renderView(false); break;
    case "bens-agrupar": LS.set("bens-agrupar", b.dataset.v); renderView(false); break;
    case "item-dup": if (item) openEditor({ dup: item }); break;
    case "anotacao-abrir": abrirAnotacao(b.dataset.bloco); break;
    case "conserto": if (item) openConserto(item); break;
    case "carro-abrir": if (CARRO.st && CARRO.st.painel) abrirPainel(`${CARRO.st.painel}/mais/rotinas`); break;
    case "folha-toda": folhaToda(b); break;
    case "tarefa-nova": if (item) { if (S.resolviaTela) openNovoResolvia(item); else openTarefaNova(item); } break;
    case "folha-nova": if (item && S.memoriaTela) openNovaFolha(item); break;
    case "tarefa-concluir": if (item) concluirTarefa(item, +b.dataset.k); break;
    case "tarefa-abrir": { const t = item && TAREFAS.id === item.id && TAREFAS.st && TAREFAS.st.lista ? TAREFAS.st.lista[+b.dataset.k] : null; if (t && podeAbrir(t)) abrirTarefa(item, t); break; }
    case "copy-field": copiarCampo(b.dataset.target); break;
    case "item-move": if (item) moveItem(item); break;
    case "item-substituir": if (item) openSubstituir(item); break;
    case "linha-compra": { const oque = item || [...comprasPilha(), ...comprasPeca()].find((p) => p.id === b.dataset.id); if (oque) linhaCompra(oque, b); break; } // a pilha; A peça
    case "usa-dobra": LS.set("usa-aberto", !LS.get("usa-aberto", false)); paintUsa(); break; // O que ele usa
    case "usa-procurar": if (item) procurarPecas(item, b.dataset.novo === "1"); break;
    case "usa-guardar": if (item) guardarAchada(item, b); break;
    case "usa-nova": if (item) openPeca(item); break;
    case "usa-editar": if (item) openPeca(item, pecasDe(item).find((p) => p.id === b.dataset.p)); break;
    case "usa-marca": if (item) openEditor({ item, foco: "marca" }); break;
    case "linha-comprei": if (item) compreiHoje(item); break;
    case "item-arquivar": if (item) arquivarItem(item, true); break;
    case "item-reativar": if (item) arquivarItem(item, false); break;
    case "item-devolvido": if (item) devolvido(item); break;
    case "bilhete": if (item && item.card) marcarBilhete(item); break;
    case "cartao-doc": anexoEscolher(b.dataset.id, false, CARTAO_DOCS.find((x) => x[0] === b.dataset.v)[2]); break;
    case "item-apagar": if (item) deleteItem(item); break; // Conferir, um que não achou
    case "conf-marca": if (item) confMarca(base.id, item.id, b.dataset.v); break;
    case "conf-terminar": confTerminar(base.id, b); break;
    case "conf-achei": if (item) confAchei(item); break;
    case "conf-nova": confNova(base.id); break;
    case "sheet-close": if (sheet) requestClose(sheet); break;
    case "search-filtros": { // Buscar › Filtros fecha e abre num toque no título (o aparelho lembra), como nos outros apps
      const shut = dobraAlto("busca-filtros");
      b.setAttribute("aria-expanded", String(!shut));
      const f = $("#view .sfilters"); if (f) f.hidden = shut;
      // Fechado, o que está escolhido ao lado do nome
      const q = (base && base.q) || {}, TIPOS = base.name === "itens" ? [] : tipos(), tipo = tipoDaBusca(q), sp = $("span", b);
      if (sp) desenhar(html`Filtros${shut ? filtrosVal(q, TIPOS, tipo, filtrosDe(tipo)) : ""}`, sp);
      break;
    }
    case "cons-agrupar": LS.set("cons-agrupar", b.dataset.v); renderView(false); break;
    case "cons-filtro": LS.set("cons-filtro", b.dataset.v); renderView(false); break;
    case "cons-per": { // O De ou o Até do Outro período: o mês abre embaixo; o dia escolhido filtra na hora
      const slot = $('#view [data-slot="cons-cal"]'), qual = b.dataset.v, aberto = b.getAttribute("aria-expanded") === "true";
      desenhar(aberto ? "" : keyed({}, html`<div></div>`), slot);
      $$('#view [data-act="cons-per"]').forEach((x) => x.setAttribute("aria-expanded", String(x === b && !aberto)));
      if (aberto) break;
      const cal = calendario(slot.firstElementChild, { aoEscolher: (dia) => {
        const p = consPeriodo();
        p[qual] = dia;
        if (p.de > p.ate) p[qual === "de" ? "ate" : "de"] = dia; // o outro lado acompanha
        LS.set("cons-periodo", p);
        renderView(false);
        $(`#cons-per-${qual}`)?.focus({ preventScroll: true });
      } });
      cal.valor = consPeriodo()[qual];
      cal.abrir();
      break;
    }
    case "cada": { // O A cada das Novidades e dos recalls, e o Itens por mês
      const k = b.dataset.k, livre = b.dataset.v === "outro";
      setCadaOutro(livre ? k : "");
      if (!livre && +b.dataset.v !== CADA[k].agora()) { CADA[k].salvar(+b.dataset.v); break; }
      CADA[k].pinta();
      if (livre) $(`#${k}`)?.focus({ preventScroll: true });
      break;
    }
    case "amados-ver": setAmadosVer(b.dataset.v); break; // as abas
    case "odiar-nova": openOdiar(); break;
    case "amar-nova": openOdiar("amados"); break;
    case "gosto-tirar": if (item && gostoDe(item)) mudarGosto(item, "", { aviso: `${item.name} saiu dos ${gostoDe(item).v === "amei" ? "amados" : "odiados"}` }); break;
    case "gosto-editar": if (item) abrirFichaEm(item, "item-gosto"); break; // O lápis dos Gostos
    case "odiado-editar": { const o = (S[b.dataset.lista] || []).find((x) => x.id === b.dataset.id); if (o) openOdiar(b.dataset.lista, o); break; }
    case "odiado-tirar": tirarOdiado(b.dataset.id, b.dataset.lista === "amados" ? "amados" : "odiados"); break; // E os amados
    case "linha-amei": if (item) mudarGosto(item, (gostoDe(item) || {}).v === "amei" ? "" : "amei"); break;
    case "item-gosto": if (item) mudarGosto(item, (gostoDe(item) || {}).v === b.dataset.v ? "" : b.dataset.v, { perguntar: true }); break;
    case "gosto-por": if (item) abrirPorque(item); break;
    case "rep-filtros": { dobraAlto("rep-filtros"); renderView(false); break; } // O Filtros do Relatório
    case "cons-filtros": { // Os Filtros dos Consumíveis fecham pelo título (o aparelho lembra), com o escolhido ao lado
      dobraAlto("cons-filtros");
      renderView(false);
      break;
    }
    case "grupo-dobra": { // (Consumíveis); Em todo grupo: fecha e abre pelo título (o aparelho lembra)
      const sec = b.closest(".zone"), ls = sec.dataset.ls, shut = new Set(LS.get(ls, []));
      const fechar = !sec.classList.contains("fechada");
      if (fechar) shut.add(sec.dataset.zk); else shut.delete(sec.dataset.zk);
      LS.set(ls, [...shut]);
      sec.classList.toggle("fechada", fechar);
      b.setAttribute("aria-expanded", String(!fechar));
      if (!fechar) maisLinhas(); // As linhas do grupo que estava fechado
      break;
    }
    case "agrupar-dobra": dobraAlto(b.dataset.k); renderView(false); break;
    case "nov-antes": setNovAntes(!novAntes); b.parentElement.classList.toggle("fechado", !novAntes); b.setAttribute("aria-expanded", String(novAntes)); break;
    case "busca-agrupar": LS.set("busca-agrupar", b.dataset.v); renderView(false); break;
    case "busca-ordem": updateSearch({ ord: b.dataset.v }); break; // O Ordenar por
    case "comodo-agrupar": LS.set("comodo-agrupar", b.dataset.v); renderView(false); break;
    case "search-falta": { // marca e desmarca uma falta (o updateSearch só redesenha os resultados)
      const on = !b.classList.contains("on"), ks = faltasDe(base.q).map(([k]) => k).filter((k) => k !== b.dataset.v);
      b.classList.toggle("on", on); b.setAttribute("aria-pressed", String(on));
      updateSearch({ falta: [...ks, ...(on ? [b.dataset.v] : [])].join(",") });
      break;
    }
    case "search-reset": base.q = { q: base.q.q || "", ...(base.name === "itens" ? { tipo: "casa" } : {}) }; renderView(false); try { history.replaceState(history.state, "", hashOf(base)); } catch { /* ok */ } break;
    case "sel-start": selStart(); break;
    case "sel-end": selEnd(); break;
    case "sel-toggle": { const id = b.dataset.id; if (SEL) { if (SEL.has(id)) SEL.delete(id); else SEL.add(id); selRender(); } break; }
    case "compra-fazer": compraFazer(b); break;
    case "sel-change": if (SEL && SEL.size) selEdit(); break;
    case "sel-juntar": if (juntaveis().length) openJuntar(juntaveis(), b); break;
    case "sel-tirar-venda": if (SEL && SEL.size) tirarDaVendaLote([...SEL].map((id) => D.itemById.get(id)).filter((i) => i && i.sale && !isCons(i.room))); break;
    case "sel-arquivar": if (SEL && SEL.size) arquivarLote([...SEL].map((id) => D.itemById.get(id)).filter((i) => i && isCons(i.room) && !i.archived)); break;
    case "sel-venda": if (SEL && SEL.size) openVendaPor([...SEL].map((id) => D.itemById.get(id)).filter((i) => i && !isCons(i.room))); break;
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
    case "dados-entendi": dadosEntendi(); break;
    case "backups": openBackups(); break;
    case "news-all": if (b.dataset.todos) newsTodos(b.dataset.so || ""); else startNewsAll(b.dataset.so || ""); break;
    case "par-todos": parTodos(); break;
    case "merc-todos": mercTodos(); break;
    case "man-todos": manTodos(); break;
    case "news-cancel": cancelNewsAll(); break;
    case "news-clear": clearNews(b.dataset.so || ""); break;
    case "erase-all": eraseAll(); break;
    case "apagados": openApagados(); break;
    case "acesso-todos": if (ACESSO.todos !== !!b.dataset.v) mudaAcesso({ todos: !!b.dataset.v }, b.dataset.v ? "Todos da casa abrem o InventarIA" : "Só quem você escolher abre o InventarIA"); break;
    case "acesso-quem": {
      const u = ACESSO.logins.find((x) => x.id === b.dataset.id);
      if (u && !u.admin) mudaAcesso({ quem: ACESSO.logins.filter((x) => (x === u ? !x.pode : x.pode) && !x.admin).map((x) => x.id) }, u.pode ? `${u.nome} não abre mais o InventarIA` : `${u.nome} abre o InventarIA`);
      break;
    }
    case "news-pessoa": toggleNewsPessoa(b.dataset.id); break;
    case "garantia-pessoa": toggleNewsPessoa(b.dataset.id, "garantia"); break;
    case "news-notify-test": case "recall-notify-test": case "garantia-notify-test":
      travar(b);
      API.post(`api/${{ "recall-notify-test": "recall", "garantia-notify-test": "garantias" }[act] || "news"}/notify-test`, { who: "eu" }).then(() => toast("Aviso enviado para o seu celular."), fail).finally(() => { b.disabled = !!newsTestWhy(); });
      break;
    case "nova-ver": abrirNova(b.dataset.id); break; // Novidades para ler, no Agora
    case "nota-ver": openCupomFiscal({ pend: b.dataset.id }); break; // e as notas Pendentes de lançamento
    case "nota-dispensar": dispensarNota(b.dataset.id); break;
    case "news-open": { const it = D.itemById.get(b.dataset.id); if (it) openNews(it); break; }
    case "rec-open": { const it = D.itemById.get(b.dataset.id); if (it) openRec(it); break; }
    case "par-open": { const it = D.itemById.get(b.dataset.id); if (it) openPar(it); break; }
    case "merc-open": { const it = D.itemById.get(b.dataset.id); if (it) openMerc(it); break; }
    case "par-faltam": comecaLote(LPAR, null); break;
    case "merc-faltam": comecaLote(LMERC, null); break;
    case "man-open": { const it = D.itemById.get(b.dataset.id); if (it) openManual(it); break; } // Recalls e Manuais
    case "man-faltam": comecaLote(LMAN, null); break;
    case "man-clear": clearManuais("manual"); break;
    case "recall-clear": clearManuais("recall"); break;
    case "man-cancel": paraLote(LMAN); break;
    case "rec-clear": clearPesquisa("recursos"); break;
    case "par-clear": clearPesquisa("pareceres"); break;
    case "merc-clear": clearPesquisa("mercado"); break;
    case "par-cancel": paraLote(LPAR); break;
    case "merc-cancel": paraLote(LMERC); break;
    case "pesq-tab": setPesqTab(b.dataset.tab); break;
    case "apps-ia": openAppsFinder(); break;
    case "apps-novo": openPcNovo(true); break;
    case "pc-ia": openAppsFinder(true); break;
    case "pc-novo": openPcNovo(); break;
    case "app-del": { const a = appDe(b.dataset.id); if (a) removeApp(a); break; }
    case "app-rename": { const a = appDe(b.dataset.id); if (a) openAppName(a); break; }
    case "app-open": { const a = appDe(b.dataset.id); if (a) openAppNews(a); break; }
    case "import-file": { $$("#view .bk-dica").forEach((x) => { x.hidden = false; }); const inp = $("#pick-import"); inp.multiple = MULTI_PICK; inp.click(); break; }
    case "ai-refresh": { const slot = $('#view [data-slot="ai-panel"]'); if (slot) { desenhar(html`<p class="muted">Verificando…</p>`, slot); renderAiPanel(slot, await aiStatus(true)); paintVoiceLead(); } break; }
    case "theme": setTheme(b.dataset.theme); break;
    case "more-tab": setMoreTab(b.dataset.tab); break;
    case "voice": openCatalog({ room: base.name === "room" ? base.id : null, zone: zonaAqui(), voice: true }); break;
    case "chat": openChat(); break;
    case "voice-refresh": { const slot = $('#view [data-slot="voice-panel"]'); if (slot) desenhar(html`<p class="muted">Verificando…</p>`, slot); await loadVoice(true); if (slot && document.contains(slot)) renderVoicePanel(slot); break; }
    case "etiqueta": openEtiqueta(b.dataset.room, b.dataset.zona || ""); break; // IN-R05
    case "touch-tag": openTouchTag(b.dataset.room, b.dataset.zona || ""); break;
    case "rep-pdf":
      if (window.INV_PRINT) { e.preventDefault(); toast(window.INV_PRINT); }
      else if (base.name === "report" && repSeguro()) { e.preventDefault(); segBaixar(b.getAttribute("download") || ""); } // A etiqueta também passa por aqui
      else if (baixarNoTopo(b.href, b.getAttribute("download") || "")) { e.preventDefault(); toast("Baixando o PDF…"); }
      break;
    case "rep-tipo": LS.set("reportTipo", b.dataset.v); renderView(false); $(`#rep-tipo-${b.dataset.v}`)?.focus({ preventScroll: true }); break;
    case "anexo-baixar":
      if (window.INV_EXPORT) { e.preventDefault(); toast(window.INV_EXPORT("anexo")); }
      else if (baixarNoTopo(b.href, b.getAttribute("download") || "")) { e.preventDefault(); toast("Baixando…"); }
      break;
    case "retry": case "de-novo": { // O que não carregou, de novo: a tela inteira, um cartão da ficha ou os da tela
      const it = sheet && D.itemById.get(sheet.itemId), de = b.dataset.de;
      deNovo(b);
      if (act === "retry") boot(e.isTrusted);
      else if (de === "tarefas") { TAREFAS.st = null; loadTarefas(it); }
      else if (de === "carro") loadCarro(it);
      else if (de === "anotacoes") loadAnotacoes(it);
      else if (de === "compras") { COMPRAS.st = null; loadCompras(it); }
      else if (base.name === "news") loadPesq();
      else loadDataPanels();
      break;
    }
    default: break;
  }
});
