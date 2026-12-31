/* O cupom e a nota fiscal: ler, conferir e adicionar. */
import { API } from "../api/server.js";
import { openCamera, readCodes, readerOf } from "../components/barcode.js";
import { confirmBox, openDialog, ovSync, requestClose } from "../components/dialog.js";
import { foldFields, fieldIcons } from "../components/fields.js";
import { dlgT, oti } from "../components/item-row.js";
import { uploadPhoto } from "../components/photos.js";
import { toast } from "../components/toast.js";
import { finalizeThen, finalizeSwap } from "../components/viewer.js";
import { DURS, durNum, durParts } from "../core/constants.js";
import { refreshAll } from "../core/render.js";
import { dialogAdded } from "../core/add-window.js";
import { D, S, aiOn, consOn, derive, itemsOn, setRev, upsertItem } from "../core/state.js";
import { roomPk } from "../helpers/colors.js";
import { $, ic, icTxt, money, norm, plural } from "../helpers/format.js";
import { followSize } from "../shared/frame-size.js";
import * as icons from "../shared/icon-set.js";
import { attrs, draw, desenhoSvg, asText, html, live, nothing, chunks, valorVivo } from "../shared/lit.js";
import { refuse } from "../shared/refuse-field.js";
import { DIALOG } from "../shared/window-mode.js";
import { invoiceHome, accountsForMethod, durCount, durOf, durFree, durName, durLabel, invoiceExpense, invoiceList, ncmOf, ncmQty, parseManagerAmount, ncmRule, nfRule, hasTxt } from "./fiscal-receipt-parts.js";
import { dismissNote, expenseNote, invoiceQty, invoicesToPost, putNotes, setNotesDialog } from "./home.js";
import { openByCode } from "./item-editor.js";
import { ncmTxt } from "./settings-options.js";
import { NAME } from "../shared/text-sizes.js";

// ------------------------------------------------------------------ Cupom fiscal (NFC-e / NF-e)
export function openFiscalReceipt(opts = {}) {
  const st = {
    passo: "inicio", url: String(opts.url || "").trim(), chave: "", modelo: "", ocupado: "", erro: "", info: "",
    chrome: { disponivel: false, ligado: false, pronto: false, tela: "" },
    gerencia: { ligado: false, contas: [], categorias: [] }, estadoOk: false,
    soGasto: false, // Uma nota que já entrou aqui e cujo gasto não entrou no GerencIA: só o passo do gasto
    ger: { ativo: false, descricao: "", valor: "", conta: "", categoria: "", cartao: false, parcelas: 1 },
    iaOn: aiOn(), comodos: D.rooms.map((r) => ({ id: r.id, name: r.name })),
    nota: null, itens: [], room: opts.room || (D.rooms[0] ? D.rooms[0].id : ""),
    separa: false, sepOk: false, sepAberto: null, sepTroca: null, // O gasto dividido nas categorias do GerencIA
    listaOn: false, lista: null, // A lista de compras do EconomIA e esta nota
    resultado: null, qrAtivo: false, qrStream: null, qrTimer: null,
    chromeTimer: null, chromeObs: null, pendenteUrl: "", chromeAberto: false,
  };
  const stopQr = () => {
    st.qrAtivo = false;
    if (st.qrTimer) { clearTimeout(st.qrTimer); st.qrTimer = null; }
    if (st.qrStream) { st.qrStream.getTracks().forEach((t) => t.stop()); st.qrStream = null; }
  };
  const stopChrome = () => {
    if (st.chromeTimer) { clearInterval(st.chromeTimer); st.chromeTimer = null; }
    if (st.chromeObs) { st.chromeObs.disconnect(); st.chromeObs = null; }
    if (st.chromeAberto) { st.chromeAberto = false; API.post("api/nfce/restaurar", {}).catch(() => {}); }
  };
  const backToStart = () => {
    stopQr(); stopChrome();
    st.passo = "inicio"; st.erro = ""; st.info = ""; st.ocupado = ""; st.soGasto = false; st.lista = null;
    st.chave = st.modelo = ""; // a chave é de cada nota: a próxima pode vir de um link sem ela
    drawView();
  };
  const stepBack = () => {
    if (st.passo === "financeiro" && !st.soGasto) {
      st.passo = "revisar"; st.erro = ""; st.info = ""; st.ocupado = "";
      drawView();
      return;
    }
    backToStart();
  };
  const entry = openDialog({
    // A janela larga das de adicionar, já ao abrir: o corpo daqui é desenhado depois, sem os campos que o openDialog conta, e a janela fica
    // com a mesma largura em todos os passos
    cls: "modal nfce-modal is-wide", label: "Nota fiscal",
    html: html`<div class="dlg"><div class="dlg-h"><button type="button" class="btn ghost icon nfce-back-h" data-nfce="voltar-passo" aria-label="Voltar" title="Voltar" hidden>${ic("back")}</button><h2>${dlgT("receipt", "Nota fiscal")}</h2><button type="button" class="btn ghost icon" data-nfce="fechar" tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <div class="dlg-b nfce-body"></div><div class="dlg-f nfce-footer"></div></div>`,
    onClose: () => { stopQr(); stopChrome(); setNotesDialog(null); },
    over: () => st.passo !== "inicio",
    backOver: () => stepBack(),
    // O que a pessoa mudou na conferência ou no gasto não some sem perguntar (a nota já está guardada)
    guard: async () => !st.mexeu || !["revisar", "financeiro"].includes(st.passo)
      || confirmBox({ title: "Descartar as mudanças?", body: "O que você mudou nesta nota não foi salvo.", ok: "Descartar", cancel: "Continuar" }),
  });
  const body = $(".nfce-body", entry.dlg);
  const foot = $(".nfce-footer", entry.dlg); // Os botões da revisão, do gasto e do fim, sempre à vista no fim da janela
  const btBackH = $(".nfce-back-h", entry.dlg);

  const { iniciarGerForm: startGerForm, separado: isSeparate, catsGasto: expenseCats, verSeparado: viewSeparately, gruposSep: sepGroups, sepNome: sepName, sepQtd: sepQty, separadoH: isSeparateH, gastoCorpo: expenseBody } = invoiceExpense(st, () => drawView());
  const loadState = async () => {
    try {
      const since = Date.now(), d = await API.get("api/nfce/estado");
      st.chrome = d.chrome || st.chrome;
      st.separa = !!d.separa; // antes do formulário do gasto, que já separa os produtos
      if (d.gerencia && typeof d.gerencia === "object") {
        st.gerencia = d.gerencia;
        if (st.nota) startGerForm();
      }
      putNotes(d.pendentes, since);
      st.iaOn = !!d.ia_on; st.listaOn = !!d.lista_on;
      if (Array.isArray(d.comodos) && d.comodos.length) {
        st.comodos = d.comodos;
        if (!st.room || !st.comodos.some((c) => c.id === st.room)) st.room = st.comodos[0].id;
      }
    } catch {}
    st.estadoOk = true;
    drawView();
  };

  const connectChrome = async () => {
    try {
      const r = await API.post("api/nfce/ligar", {});
      if (!document.contains(entry.dlg)) return; // fechou a janela: ninguém espera mais o Chrome virtual
      st.chrome = { ...st.chrome, ...r };
      if (r.pronto) {
        if (st.pendenteUrl) {
          const u = st.pendenteUrl; st.pendenteUrl = "";
          await API.post("api/nfce/abrir", { url: u }).catch((e) => { st.erro = e.message; });
        }
        drawView(); return;
      }
      if (st.chromeTimer) clearInterval(st.chromeTimer);
      st.chromeTimer = setInterval(async () => {
        try {
          const e2 = await API.get("api/nfce/estado");
          st.chrome = e2.chrome || st.chrome;
          if (st.chrome.pronto) {
            clearInterval(st.chromeTimer); st.chromeTimer = null;
            if (st.pendenteUrl) {
              const u = st.pendenteUrl; st.pendenteUrl = "";
              await API.post("api/nfce/abrir", { url: u }).catch((e) => { st.erro = e.message; });
            }
            drawView();
          }
        } catch {}
      }, 1200);
    } catch (e) {
      st.erro = e.message || "Não consegui ligar o Chrome virtual.";
      st.passo = "inicio";
    }
    drawView();
  };

  // o código lido é o de um produto, e não o da nota: o consumível dele, com a validade e o lote
  const ofProduct = (c) => {
    stopQr();
    if (consOn()) { finalizeSwap(entry, () => openByCode(c)); return; }
    st.erro = "Este código é de um produto, e não de uma nota fiscal."; drawView();
  };
  // guardada: uma das Pendentes de lançamento, que já está no servidor
  const openInChrome = async (raw, stored = false) => {
    const txt = String(raw != null ? raw : st.url || "").trim(), prod = stored ? null : window.gs1.ler(txt);
    st.url = txt; st.erro = ""; st.info = "";
    if (prod) { ofProduct(prod); return; }
    if (!txt) { st.erro = "Cole o link do QR Code ou a chave de 44 caracteres da nota."; drawView(); return; }
    stopQr();
    st.ocupado = stored ? "Abrindo a nota…" : "Abrindo no Chrome virtual…"; drawView();
    try {
      const r = await API.post("api/nfce/abrir", { url: txt });
      if (!document.contains(entry.dlg)) { if (!(r.em_cache && r.nota)) API.post("api/nfce/restaurar", {}).catch(() => {}); return; } // fechou a janela enquanto abria
      st.ocupado = "";
      st.chave = r.chave || st.chave;
      st.modelo = r.modelo || st.modelo;
      if (r.em_cache && r.nota) {
        applyInvoice(r.nota, stored ? "" : "Esta nota já estava guardada.");
        return;
      }
      st.chrome = { ...st.chrome, ...(r.chrome || {}), tela: r.tela || st.chrome.tela };
      st.passo = "chrome";
      st.chromeAberto = true;
      if (r.aguardando) { st.pendenteUrl = r.url || txt; connectChrome(); }
      else { st.chrome.pronto = true; }
    } catch (e) { st.ocupado = ""; st.erro = e.message || "Não consegui abrir a nota."; }
    drawView();
  };

  const startQr = async () => {
    st.erro = ""; st.info = "";
    if (!readCodes()) {
      st.erro = "Este navegador não lê QR Code. Leia com a câmera do celular e cole o link aqui.";
      drawView(); return;
    }
    try {
      const det = await readerOf([...window.gs1.FORMATOS, "itf"]);
      st.qrStream = await openCamera();
      if (!document.contains(entry.dlg)) { stopQr(); return; } // fechou a janela enquanto a câmera abria
      st.qrAtivo = true; drawView();
      const read = async () => {
        if (!st.qrAtivo) return;
        const vid = $("#nfce-qr-vid", entry.dlg);
        if (vid && vid.readyState >= 2) {
          try {
            const codes = (await det.detect(vid)).map((c) => String(c.rawValue || "").trim()).filter(Boolean);
            if (!st.qrAtivo) return;
            if (codes.length) {
              const val = codes.find((t) => !window.gs1.ler(t)); // a nota antes; só com códigos de produto, o consumível
              if (!val) { ofProduct(window.gs1.melhor(codes)); return; }
              stopQr(); st.url = val;
              if (st.chrome.disponivel && st.chrome.ligado && st.chrome.tela) openInChrome(val);
              else drawView();
              return;
            }
          } catch {}
        }
        st.qrTimer = setTimeout(read, 350);
      };
      st.qrTimer = setTimeout(read, 400);
    } catch {
      stopQr();
      st.erro = "Não consegui abrir a câmera. Permita o acesso ou cole o link do QR Code.";
      drawView();
    }
  };

  const { verCasa: viewHome, naCasa: atHome, temDe: hasOf, renovaDe: renewalOf } = invoiceHome();
  const addText = () => {
    const sel = st.itens.filter((i) => i.ok && i.nome.trim()), cons = sel.filter((i) => i.destino === "consumivel");
    const nRen = cons.filter(renewalOf).length, nCons = cons.length - nRen, nIt = sel.length - cons.length;
    return !sel.length ? "Marque os itens"
      : nRen ? (nCons + nIt ? `Adicionar ${nCons + nIt} e renovar ${nRen}` : `Renovar ${plural(nRen, "consumível", "consumíveis")}`)
      : `Adicionar ${[nCons && plural(nCons, "consumível", "consumíveis"), nIt && plural(nIt, "item", "itens")].filter(Boolean).join(" e ")}`;
  };
  // o nome mudou: a linha diz na hora se a casa já tem, sem redesenhar (o cursor fica no campo)
  const checkHas = (idx) => {
    const li = $(`[data-nfce-li="${idx}"]`, body), it = st.itens[idx], c = $(".nfce-has", li), add = $('[data-nfce="salvar"] span', foot);
    if (c) {
      const has = hasOf(it), dur = $(".nfce-dur", li);
      c.hidden = !has; $("span", c).textContent = hasTxt(it, has);
      dur.hidden = !!durNum((renewalOf(it) || {}).dur);
      if (dur.hidden && st.durAberto === idx) { st.durAberto = -1; drawView(); }
    }
    if (add) add.textContent = addText();
  };
  const applyInvoice = (note, infoExtra = "") => {
    st.nota = note; st.mexeu = false;
    // A nota que já entrou aqui diz quando, e nada vem marcado; o que entrou leva o selo
    const already = note.lancado_inventario, alreadyNames = new Set((already && already.linhas) || []);
    viewHome();
    // O que casa com o Nunca controlar (Configurações › Opções › Nota fiscal) vem desmarcado, com o selo
    st.itens = (note.itens || []).map((it) => ({
      ok: !it.ignorado && !already, ignorado: it.ignorado || "", nome: it.nome || "", nome_original: it.nome_original || it.nome || "",
      entrou: alreadyNames.has(it.nome_original || it.nome || ""),
      qtd: it.qtd || 1, un: it.un || "UN", valor: it.preco_total || 0,
      ean: it.ean || "", ean_achado: !!it.ean_achado, ean_fonte: it.ean_fonte || "",
      ia_achado: !!it.ia_achado, cat: it.cat || "", ncm: it.ncm || "", foto: !!it.foto, dur: durOf(it.nome),
      destino: !consOn() ? "item" : !itemsOn() ? "consumivel" : (it.destino === "item" && !atHome(it) ? "item" : "consumivel"),
    }));
    st.soGasto = !!note.falta_gasto;
    st.durAberto = st.ignOps = -1;  // as escolhas abertas eram de uma linha da outra nota
    st.passo = st.soGasto ? "financeiro" : "revisar"; st.erro = ""; st.ocupado = "";
    st.info = st.soGasto || already ? "" : infoExtra || (note.ean_achados ? `${note.ean_achados} ${note.ean_achados === 1 ? "produto identificado" : "produtos identificados"} pelo código de barras.` : "");
    startGerForm();
    drawView();
  };

  const readFile = async (file) => {
    if (!file) return;
    st.erro = ""; st.info = ""; st.ocupado = "Lendo o arquivo…"; drawView();
    try {
      const txt = await file.text();
      const r = await API.post("api/nfce/ler", { conteudo: txt });
      putNotes(r.pendentes);
      applyInvoice(r.nota);
    } catch (e) { st.ocupado = ""; st.erro = e.message || "Não consegui ler este arquivo."; drawView(); }
  };

  const readChrome = async () => {
    st.erro = ""; st.info = ""; st.ocupado = "Lendo a nota…"; drawView();
    try {
      const r = await API.post("api/nfce/ler", { url: st.url });
      putNotes(r.pendentes);
      applyInvoice(r.nota);
    } catch (e) { st.ocupado = ""; st.erro = e.message || "Não consegui ler a nota aberta."; drawView(); }
  };

  const NAMES_PART = 60;
  const completeNames = async () => {
    const idxs = st.itens.reduce((acc, it, i) => { if (it.ok && !it.ean_achado && !it.ia_achado) acc.push(i); return acc; }, []);
    if (!idxs.length) { st.erro = "Marque pelo menos um item pendente para completar."; drawView(); return; }
    st.erro = ""; st.info = "";
    const r = { ean_achados: 0, ia_achados: 0, ean_faltam: 0 };
    try {
      for (let src = 0; src < idxs.length; src += NAMES_PART) { // a nota grande vai em partes, e o que já voltou fica
        const part = idxs.slice(src, src + NAMES_PART);
        st.ocupado = idxs.length > NAMES_PART ? `Identificando nomes completos… ${src} de ${idxs.length}` : "Identificando nomes completos…"; drawView();
        const got = await API.post("api/nfce/identificar", {
          chave: (st.nota && st.nota.chave) || st.chave || "",
          indices: part,
          itens: part.map((i) => st.itens[i]),
        });
        for (const k of Object.keys(r)) r[k] += +got[k] || 0;
        if (Array.isArray(got.itens)) part.forEach((origIdx, pos) => {
          const ret = got.itens[pos], it = st.itens[origIdx];
          if (!ret || !it) return;
          st.itens[origIdx] = {
            ...it,
            nome: ret.nome || it.nome,
            ean: ret.ean || it.ean,
            ean_achado: !!ret.ean_achado,
            ean_fonte: ret.ean_fonte || it.ean_fonte,
            ia_achado: !!ret.ia_achado,
            cat: ret.cat || it.cat,
            foto: !!ret.foto || it.foto, ncm: ret.ncm || it.ncm,
            ignorado: ret.ignorado || "", ok: ret.ignorado && !it.ignorado ? false : it.ok,
            dur: it.dur || durOf(ret.nome || it.nome),
            destino: !consOn() ? "item" : !itemsOn() ? "consumivel" : (ret.destino === "item" ? "item" : ret.destino === "consumivel" ? "consumivel" : it.destino),
          };
        });
      }
      const parts = [];
      if (r.ean_achados) parts.push(`${r.ean_achados} pelo código de barras`);
      if (r.ia_achados) parts.push(`${r.ia_achados} pela IA`);
      st.info = parts.length ? `Nomes completos identificados: ${parts.join(" e ")}.` : "Nenhum nome novo encontrado para completar.";
      if (r.ean_faltam && st.itens.some((i) => !i.ean_achado && !i.ia_achado)) st.info += r.ean_faltam === 1 ? " Falta 1 código de barras: tente de novo em um minuto." : ` Faltam ${r.ean_faltam} códigos de barras: tente de novo em um minuto.`;
      st.ocupado = "";
    } catch (e) { st.ocupado = ""; st.erro = e.message || "Não consegui completar os nomes."; }
    drawView();
  };

  // um número fora da faixa não passa em silêncio: a linha abre no campo dele, com a faixa
  const wrongDur = () => {
    const idx = st.itens.findIndex((i) => i.ok && i.nome.trim() && i.destino === "consumivel" && !i.ignorado && i.durOutro && String(i.durN || "") && !i.dur);
    if (idx < 0) return false;
    st.durAberto = idx; st.ignOps = -1; drawView();
    const c = $(`[data-nfce-durn="${idx}"]`, body);
    $(".err", c.closest(".sub-box")).hidden = false;
    refuse(c);
    return true;
  };

  const proceedFinancial = () => {
    const sel = st.itens.filter((i) => i.ok && i.nome.trim());
    if (!sel.length) { st.erro = "Marque pelo menos um item para continuar."; drawView(); return; }
    const hasItem = sel.some((i) => i.destino === "item");
    if (hasItem && !st.room) { st.erro = "Escolha o cômodo para os itens da casa."; drawView(); return; }
    st.erro = "";
    if (wrongDur()) return;
    st.info = ""; st.passo = "financeiro";
    viewSeparately(); // Os nomes e os códigos podem ter mudado na conferência
    drawView();
  };

  // O gasto que acabou de ir sai do GerencIA, com todas as partes, e a janela volta ao passo dele
  const undoExpense = async () => {
    const r = st.resultado;
    st.desfaz = "indo"; st.erro = ""; drawView();
    try {
      const x = await API.post("api/nfce/gasto/desfazer", { chave: st.nota.chave || st.chave, compra: r.gerencia_compra });
      putNotes(x.pendentes);
      r.gerencia_ok = false;
      if (x.falta) { st.nota.falta_gasto = true; delete st.nota.lancado_gerencia; st.soGasto = true; st.ger.ativo = true; st.passo = "financeiro"; }
      toast("Gasto desfeito no GerencIA");
    } catch (e) { st.erro = e.message || "Não consegui desfazer o gasto."; }
    st.desfaz = "";
    drawView();
  };
  // Os itens já entraram e o gasto não: só ele, de novo
  const postExpense = async () => {
    const value = parseManagerAmount(st.ger.valor);
    if (value <= 0) { st.erro = "Informe o valor da compra para lançar no GerencIA."; drawView(); return; }
    st.erro = ""; st.ocupado = "Lançando no GerencIA…"; drawView();
    try {
      const r = await API.post("api/nfce/gasto", { chave: st.nota.chave || st.chave, gerencia: expenseBody(value) });
      putNotes(r.pendentes);
      if (r.gerencia_ok) { st.resultado = r; st.passo = "feito"; toast("Gasto lançado no GerencIA"); viewList(); }
      else st.erro = r.gerencia_duvida ? r.gerencia_erro : `O gasto não entrou. ${r.gerencia_erro}`;
    } catch (e) { st.erro = e.message || "Não consegui lançar o gasto."; }
    st.ocupado = "";
    drawView();
  };

  const save = async () => {
    if (st.soGasto) { postExpense(); return; }
    const sel = st.itens.filter((i) => i.ok && i.nome.trim());
    if (!sel.length) { st.erro = "Marque pelo menos um item para adicionar."; drawView(); return; }
    const hasItem = sel.some((i) => i.destino === "item");
    if (hasItem && !st.room) { st.erro = "Escolha o cômodo para os itens da casa."; drawView(); return; }
    if (wrongDur()) return;
    const gerActive = !!(st.gerencia.ligado && st.ger.ativo);
    const valGer = gerActive ? parseManagerAmount(st.ger.valor) : 0;
    if (gerActive && valGer <= 0) { st.erro = "Informe o valor da compra para lançar no GerencIA (ou desligue o lançamento)."; drawView(); return; }
    st.erro = ""; st.info = ""; st.ocupado = gerActive ? "Adicionando no InventarIA e lançando no GerencIA…" : "Adicionando no InventarIA…"; drawView();
    // A foto do produto achado pelo código de barras vai junto (uma que não baixar fica de fora, sem parar o resto)
    viewHome();
    const renews = sel.map(renewalOf);  // O que a casa já tem recomeça a contar, em vez de entrar repetido
    const photos = await Promise.all(sel.map(async (i, k) => {
      if (!i.foto || !i.ean || renews[k]) return "";
      try { const r = await fetch(`api/nfce/foto?ean=${encodeURIComponent(i.ean)}`, { credentials: "same-origin" }); if (!r.ok) return ""; return await uploadPhoto(await r.blob()); } catch { return ""; }
    }));
    try {
      const r = await API.post("api/nfce/salvar", {
        emitente: (st.nota && st.nota.emitente) || "",
        data: (st.nota && st.nota.data) || "",
        modelo: (st.nota && st.nota.modelo) || st.modelo || "",
        chave: (st.nota && st.nota.chave) || st.chave || "",
        ja: ((st.nota && st.nota.lancado_inventario) || {}).em || 0,
        room: st.room,
        itens: sel.map((i, k) => ({ nome: i.nome.trim(), nome_original: i.nome_original, qtd: i.qtd, un: i.un, valor: i.valor, destino: i.destino, ean: i.ean, cat: i.cat,
          ...(i.destino === "consumivel" && i.dur ? { dur: i.dur } : {}), ...(renews[k] ? { renovar: renews[k].id } : photos[k] ? { foto: photos[k] } : {}) })),
        gerencia: gerActive ? expenseBody(valGer) : null,
      });
      setRev(r.rev);
      if (Array.isArray(r.rooms)) S.rooms = r.rooms;
      if (Array.isArray(r.items)) r.items.forEach((it) => { S.items.push(it); if (DIALOG) dialogAdded(it.name, it.id); });
      if (Array.isArray(r.mudados)) r.mudados.forEach((it) => { upsertItem(it); if (DIALOG) dialogAdded(it.name, it.id); });
      putNotes(r.pendentes);
      derive(); refreshAll();
      st.ocupado = ""; st.resultado = r; st.passo = "feito";
      const newOnes = [], msg = [];
      if (r.consumiveis) newOnes.push(plural(r.consumiveis, "consumível", "consumíveis"));
      if (r.itens) newOnes.push(plural(r.itens, "item", "itens"));
      if (newOnes.length) msg.push(`Adicionados: ${newOnes.join(" e ")}`);
      if (r.renovados) msg.push(`Renovados: ${newOnes.length ? r.renovados : plural(r.renovados, "consumível", "consumíveis")}`);
      if (r.gerencia_ok) msg.push("Gasto no GerencIA");
      toast(msg.join(". "));
      viewList();
    } catch (e) { st.ocupado = ""; st.erro = e.message || "Não consegui adicionar os itens."; }
    drawView();
  };

  const { verLista: viewList, marcarLista: markList, desfazerLista: undoList, listaH: listH } = invoiceList(st, body, () => drawView());

  // A rolagem da janela fica onde estava, com o elemento do seletor no mesmo lugar da tela
  function renderStopped(sel) {
    const a = $(sel, body), y0 = a ? a.getBoundingClientRect().top : null;
    drawView();
    const b = $(sel, body);
    if (y0 == null || !b) return;
    let sc = body;
    while (sc && sc !== document.body && !(/(auto|scroll)/.test(getComputedStyle(sc).overflowY) && sc.scrollHeight > sc.clientHeight)) sc = sc.parentElement;
    const d = b.getBoundingClientRect().top - y0;
    if (Math.abs(d) < 1) return;
    if (sc && sc !== document.body) sc.scrollTop += d; else window.scrollBy(0, d);
  }
  const ofNcm = (r) => st.itens.filter((i) => nfRule(i, [r])).length;
  async function writeIgnore(itemList) {
    const out = await API.put("api/settings", { nfce_ignorar: itemList });
    S.settings.nfce_ignorar = (out && out.nfce_ignorar) || itemList;
    const ruleList = S.settings.nfce_ignorar;
    st.itens.forEach((i) => { const r = nfRule(i, ruleList); if (r && !i.ignorado) i.ok = false; else if (!r && i.ignorado) i.ok = true; i.ignorado = r; });
  }
  async function nfceIgnoreItem(idx, ncm = "") {
    const it = st.itens[idx];
    if (!it || it.ignorado) return;
    const ean = String(it.ean || "").replace(/\D/g, ""), ruleDef = ncm || (/^\d{12,14}$/.test(ean) ? ean : it.nome.replace(/\s+/g, " ").trim().slice(0, 60));
    if (!ruleDef) return;
    const l = S.settings.nfce_ignorar || [];
    // a linha de baixo fica onde estava (a ignorada vai para o fim, fechada; com ela, as outras que a regra pega)
    const viz = st.itens.map((x, i) => i).filter((i) => i !== idx && !st.itens[i].ignorado && !nfRule(st.itens[i], [ruleDef])), nxt = viz.find((i) => i > idx) ?? viz.reverse().find((i) => i < idx);
    try {
      await writeIgnore(l.some((r) => norm(r) === norm(ruleDef)) ? l : [...l, ruleDef]);
      if (!it.ignorado) { it.ignorado = ruleDef; it.ok = false; }
    } catch (er) { toast(er.message || "Não consegui gravar."); return; }
    st.ignOps = -1;
    if (nxt != null) renderStopped(`[data-nfce-li="${nxt}"]`); else drawView();
    toast(`Nunca controlar: ${ncm ? ncmQty(ncm, ofNcm(ncm)) : it.nome}`);
  }
  async function nfceTrack(idx) {
    const it = st.itens[idx], r = it && it.ignorado;
    if (!r) return;
    const ncm = ncmRule(it), before = st.itens.filter((i) => i.ignorado);
    // Saem todas as regras que pegam o item (a do produto e a do NCM): com uma sobrando, ele voltava ignorado
    try { await writeIgnore((S.settings.nfce_ignorar || []).filter((x) => x !== r && !nfRule(it, [x]))); } catch (er) { toast(er.message || "Não consegui gravar."); return; }
    it.ignorado = ""; it.ok = true;
    drawView();
    const li = $(`[data-nfce-li="${idx}"]`, body);
    if (li) li.scrollIntoView({ block: "nearest" });
    toast(`Voltou a controlar: ${ncm ? ncmQty(ncm, before.filter((i) => !i.ignorado).length) : it.nome}`);
  }
  // as Pendentes de lançamento, no começo; quando mudam, o campo do link fica como está e o grupo aberto continua aberto
  const pendHtml = () => {
    const ns = invoicesToPost();
    return ns.length ? html`<details class="notice-detail nfce-pending">
            <summary>${ic("alert", "sm")}<span class="av-t">Pendentes de lançamento</span><span class="av-n">${plural(ns.length, "nota", "notas")}</span><svg class="av-ch" viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.CHEVRON_DOWN)}</svg></summary>
            <ul class="nfce-pending-l">${ns.map((p) => html`<li class="nfce-pending-i">
              <button type="button" class="nfce-pending-go" data-nfce="abrir-pend" data-v="${p.chave}" ?disabled=${st.ocupado}>
                <span class="nfce-pending-t"><b>${p.emitente}</b><small>${[p.data, invoiceQty(p), p.falta_gasto && expenseNote(p).replace(/^./, (c) => c.toLowerCase())].filter(Boolean).join(" · ")}</small></span>
                <strong class="nfce-pending-v">${money(p.total)}</strong>
              </button>
              <button type="button" class="btn ghost icon nfce-pending-x" data-nfce="disp-pend" data-v="${p.chave}" tabindex="-1" aria-label="Dispensar ${p.emitente}" title="Dispensar">${ic("close", "sm")}</button>
            </li>`)}</ul>
          </details>` : "";
  };
  setNotesDialog(() => {
    if (st.passo === "inicio") drawView();
  });
  function drawView() {
    const errH = st.erro ? html`<div class="nfce-alert error">${ic("alert", "sm")}<span>${st.erro}</span></div>` : "";
    const infoH = st.info ? html`<div class="nfce-alert ok">${ic("check", "sm")}<span>${st.info}</span></div>` : "";
    const canChrome = !!(st.chrome.disponivel && st.chrome.ligado && st.chrome.tela);
    entry.dlg.classList.toggle("wide", st.passo === "chrome" || st.passo === "revisar");
    if (btBackH) btBackH.hidden = st.passo === "inicio";
    if (st.passo === "chrome" || st.passo === "inicio") draw(nothing, foot);
    ovSync();

    if (st.passo === "chrome") {
      let wrap = $(".nfce-chrome-wrap", body);
      const isNfe = st.modelo === "55";
      if (!wrap) {
        draw(html`<div class="nfce-chrome-top">
              <p class="nfce-help">${isNfe
              ? html`Cole a chave no portal, confirme que não é robô, abra <b>Produtos e Serviços</b> e toque em <b>Ler nota aberta</b>.`
              : html`Confirme a tela no Chrome virtual se pedir. Quando os itens aparecerem, toque em <b>Ler nota aberta</b>.`}</p>
              ${st.chave ? html`<div class="nfce-key-row"><input class="input nfce-key" type="text" readonly .value=${valorVivo(st.chave)} aria-label="Chave de acesso da nota"><button type="button" class="btn" data-nfce="copiar-chave">${ic("copy", "sm")}Copiar chave</button></div>` : ""}
              <div class="nfce-actions-top">
                <button type="button" class="btn primary" data-nfce="ler-chrome">${ic("check", "sm")}Ler nota aberta</button>
              </div>
              <div class="nfce-msg"></div>
            </div>
            <div class="nfce-chrome-wrap"></div>`, body);
        wrap = $(".nfce-chrome-wrap", body);
      }
      draw(chunks([errH, st.ocupado ? html`<p class="nfce-busy">${st.ocupado}</p>` : ""]), $(".nfce-msg", body));
      const btRead = $('[data-nfce="ler-chrome"]', body);
      if (btRead) btRead.disabled = !st.chrome.pronto || !!st.ocupado;
      let ifr = $("iframe", wrap);
      if (st.chrome.pronto && st.chrome.tela) {
        if (!ifr) {
          draw(nothing, wrap);
          ifr = document.createElement("iframe");
          ifr.src = `${st.chrome.tela}/chrome/?embed=1`;
          ifr.title = "Chrome virtual: nota fiscal";
          ifr.setAttribute("allow", "autoplay; fullscreen; clipboard-read; clipboard-write");
          wrap.appendChild(ifr);
          st.chromeObs = followSize(ifr, (t) => API.post("api/nfce/tela", t), 350);
        }
      } else if (!$(".nfce-loading", wrap)) {
        draw(html`<div class="nfce-loading"><span class="spin"></span><div><b>Ligando o Chrome virtual…</b><small>Leva alguns segundos na primeira vez.</small></div></div>`, wrap);
      }
      return;
    }

    stopChrome();
    if (st.passo === "inicio") {
      draw(html`${errH}${infoH}
          ${st.qrAtivo ? html`<div class="nfce-qr-box"><video id="nfce-qr-vid" playsinline muted autoplay></video>
            <button type="button" class="btn" data-nfce="qr-parar">${ic("close", "sm")}Fechar câmera</button></div>` : ""}
          <div class="field"><label for="nfce-url">Link do QR Code ou a chave de 44 caracteres da nota</label>
            <input id="nfce-url" class="input" type="text" autocomplete="off" spellcheck="false" placeholder="Cole aqui" .value=${valorVivo(st.url)}></div>
          <div class="nfce-bts" data-choice-grid>
            ${canChrome ? html`<button type="button" class="btn primary nfce-bt-pri" data-nfce="ir-chrome" ?disabled=${st.ocupado}>${ic("external", "sm")}Abrir a nota</button>` : ""}
            <button type="button" class="btn" data-nfce="qr" ?disabled=${st.ocupado}>${ic("scan", "sm")}Ler QR / código de barras</button>
            <label class="btn nfce-file-lbl">${ic("upload", "sm")}Importar XML / HTML<input type="file" id="nfce-file" accept=".xml,.html,.htm,text/xml,application/xml,text/html" hidden></label>
          </div>
          ${canChrome ? "" : html`<p class="nfce-help">Para abrir a nota direto aqui, ligue o <b>CorrerIA</b> em Configurações › Integrações e o <b>Chrome virtual</b> no CorrerIA.</p>`}
          ${st.ocupado ? html`<p class="nfce-busy"><span class="spin"></span>${st.ocupado}</p>` : ""}
          ${pendHtml()}`, body);
      fieldIcons(body);
      if (st.qrAtivo && st.qrStream) {
        const vid = $("#nfce-qr-vid", entry.dlg);
        if (vid && vid.srcObject !== st.qrStream) { vid.srcObject = st.qrStream; vid.play().catch(() => {}); }
      }
      return;
    }

    if (st.passo === "revisar" && st.nota) {
      const n = st.nota, sel = st.itens.filter((i) => i.ok && i.nome.trim()), nIt = sel.filter((i) => i.destino === "item").length;
      const alreadyIn = n.lancado_inventario && !st.soGasto ? new Date(n.lancado_inventario.em * 1000).toLocaleDateString("pt-BR") : "";
      viewHome();
      const g0 = $(".nfce-ign-group", body);  // O Ignorados como a pessoa deixou
      if (g0) st.ignAberto = !g0.classList.contains("shut");
      const nIgn = st.itens.filter((i) => i.ignorado).length;
      // O Quando repor era uma caixa de seleção; o botão, no mesmo lugar, abre as escolhas embaixo da linha (uma de cada vez), com o Outro no fim: o
      // número e a unidade
      const durOps = (it, idx) => {
        const other = durFree(it), [n, unit] = other && it.durOutro ? [it.durN, it.durU] : durParts(it.dur);
        const bt = (a, v, on, iconName, t) => html`<button type="button" class="chip" data-nfce="${a}" data-v="${idx}" data-d="${v}" aria-pressed="${on}">${icTxt(iconName, t)}</button>`;
        return html`<div class="nfce-dur-ops"><div class="chips columns" role="group" aria-label="${`Quando repor ${it.nome}`}">${bt("dur-pronta", "", !other && !it.dur, "close", "Sem duração")}${DURS.map(([d, t]) => bt("dur-pronta", d, !other && Number(it.dur) === d, "calendar", t))}${bt("dur-pronta", "outro", other, "edit", "Outro")}</div>
            ${other ? html`<div class="sub-box duration-other"><div class="sale-price-other"><span aria-hidden="true">Em</span><input type="text" class="input" inputmode="numeric" maxlength="4" autocomplete="off" enterkeyhint="done" data-nfce-durn="${idx}" .value=${valorVivo(n)} placeholder="Ex.: 45" aria-label="Em quanto tempo repor"></div>
              <div class="chips columns" role="group" aria-label="Unidade">${[[1, "dias"], [7, "semanas"], [30, "meses"], [365, "anos"]].map(([k, t]) => bt("dur-un", k, k === +unit, "calendar", t))}</div>
              <p class="err" role="alert" ?hidden=${live(true)}>De 1 dia a 10 anos.</p></div>` : ""}</div>`;
      };
      // As duas escolhas do Ignorar de um item com o NCM, embaixo dos três botões
      const ignOps = (it, idx, ncm) => { const n = ofNcm(ncm);
        return html`<div class="nfce-dur-ops nfce-ign-ops"><div class="pick-grid" role="group" aria-label="${`Ignorar ${it.nome}`}"><button type="button" class="pk" data-nfce="ign-so" data-v="${idx}">${ic("tag", "sm")}<span>Só&nbsp;este&nbsp;produto</span></button><button type="button" class="pk" data-nfce="ign-ncm" data-v="${idx}">${ic("receipt", "sm")}<span>Todo&nbsp;o&nbsp;NCM ${ncmTxt(ncm)}</span></button></div>
            <p class="help">NCM é o código do tipo de produto. Nesta nota, ${n > 1 ? `${n} itens têm esse` : "só este item tem esse"}.</p></div>`; };
      const invoiceRow = (it, idx) => {
        const restock = it.destino === "consumivel" && consOn() && !it.ignorado, has = hasOf(it), ren = renewalOf(it), noRestock = !!durNum((ren || {}).dur);
        const ncm = it.ignorado ? "" : ncmOf(it), caught = ncmRule(it);
        return html`<li class="nfce-li${it.ok ? "" : " off"}${consOn() && itemsOn() ? " three-cols" : ""}" data-nfce-li="${idx}">
            <label class="nfce-ck"><input type="checkbox" class="nfce-chk" data-nfce-chk="${idx}" .checked=${live(!!it.ok)} aria-label="Selecionar ${it.nome}"><span class="pk" aria-hidden="true">${ic("check", "sm")}</span></label>
            <textarea class="input grow nfce-name" rows="1" maxlength="200" enterkeyhint="done" data-nfce-nome="${idx}" aria-label="Nome do item" .value=${valorVivo(it.nome)}></textarea>
            ${/* Logo embaixo do nome. A foto que não baixou some (nada de imagem quebrada); sem ela, o Adicionar também não leva */ ""}
            <span class="nfce-info">${it.foto && it.ean ? html`<img class="nfce-photo" @error=${() => { st.itens[idx].foto = false; drawView(); }} src="api/nfce/foto?ean=${it.ean}" alt="" width="40" height="40" loading="lazy" decoding="async">` : ""}
            <small class="nfce-meta">${String(it.qtd).replace(".", ",")} ${it.un}${it.valor ? ` · ${asText(money(it.valor))}` : ""}${it.ean_achado ? html` · <span class="nfce-tag ean">Código de barras ✓</span>` : it.ia_achado ? html` · <span class="nfce-tag ai-mark">IA ✓</span>` : it.ean ? ` · Código ${asText(it.ean)}` : ""}${it.entrou ? html` · <span class="nfce-tag outside">Já entrou</span>` : ""}${caught ? html` · <span class="nfce-tag outside">NCM ${ncmTxt(caught)}</span>` : ""}</small></span>
            ${/* As duas opções lado a lado, a do item marcada */ ""}
            ${/* O Ignorar ao lado, do mesmo tamanho; marcado, o item está no Nunca controlar */ ""}
            <span class="pick-grid nfce-dest-seg" role="group" aria-label="${`Destino de ${it.nome}`}">${[...(consOn() ? [["consumivel", "drop", "Consumível"]] : []), ...(itemsOn() ? [["item", "package", "Item"]] : []), ["ignorar", "close", "Ignorar"]]
            .map(([d, i2, t]) => { const on = it.ignorado ? d === "ignorar" : d !== "ignorar" && (it.destino === "item" ? "item" : "consumivel") === d;
              return html`<button type="button" class="pk nfce-dest${on ? " on" : ""}" data-nfce="${d === "ignorar" ? "ignorar" : "dest"}" data-v="${idx}" data-d="${d}" aria-pressed="${on}" aria-expanded=${d === "ignorar" && ncm ? st.ignOps === idx : nothing}>${ic(i2, "sm")}<span>${t}</span></button>`; })}</span>
            ${ncm && st.ignOps === idx ? ignOps(it, idx, ncm) : ""}
            ${/* o Quando repor é um botão de escolha como os três de cima, na largura toda deles */
          restock ? html`<div class="pick-grid nfce-sub"><label class="check sw-line nfce-has" ?hidden=${live(!has)}><span .textContent=${live(hasTxt(it, has))}></span><span class="switch"><input type="checkbox" role="switch" switch data-nfce-renovar="${idx}" .checked=${live(it.renovar !== false)}><span class="track" aria-hidden="true"></span></span></label>
            <button type="button" class="pk nfce-dur" data-nfce="dur" data-v="${idx}" aria-expanded="${st.durAberto === idx}" aria-label=${live(durLabel(it))} ?hidden=${live(noRestock)}>${ic("clock", "sm")}<span .textContent=${live(durName(it))}></span>${ic("chev", "sm arrow")}</button></div>` : ""}
            ${st.durAberto === idx && restock && !noRestock ? durOps(it, idx) : ""}
          </li>`;
      };
      const hasPending = st.itens.some((i) => !i.ean_achado && !i.ia_achado);
      const canIdentify = hasPending && (st.iaOn || st.itens.some((i) => i.ean && !i.ean_achado));
      draw(html`${errH}${infoH}
          ${alreadyIn ? html`<div class="nfce-alert">${ic("alert", "sm")}<span>Esta nota já entrou em ${alreadyIn}. Marque só o que faltou.</span></div>` : ""}
          <div class="nfce-summary">
            <div><b>${n.emitente}</b><small>${[n.data, `${st.itens.length} ${st.itens.length === 1 ? "item" : "itens"}`, n.cnpj].filter(Boolean).join(" · ")}</small></div>
            <strong class="nfce-tot">${money(n.total)}</strong>
          </div>
          ${/* O Cômodo em botões (o pick-grid do Catalogar) e ele e os Itens da nota fecham pelo título, com o Abrir tudo e o Fechar tudo no alto */
        nIt > 0 ? html`<div class="field nfce-room"><span class="lbl" id="nfce-room-l">Cômodo para os itens da casa</span>${st.comodos.length
          ? html`<div class="pick-grid" role="group" aria-labelledby="nfce-room-l">${st.comodos.map((c) => { const p = roomPk(c.id); return html`<button type="button" class="pk${c.id === st.room ? " on" : ""}${p.cls}" data-nfce="room" data-v="${c.id}" aria-pressed="${c.id === st.room}" ${attrs(p.attr)}>${p.ico}<span>${c.name}</span></button>`; })}</div>`
          : html`<p class="muted">Nenhum cômodo</p>`}</div>` : ""}
          <div class="field foldable nfce-items" data-val-fixo="${plural(sel.length, "marcado", "marcados")}"><span class="lbl">${oti("package")}Itens da nota</span>
          <div class="nfce-bar">
            <button type="button" class="btn" data-nfce="marcar" data-v="1">${ic("check", "sm")}Marcar todos</button>
            <button type="button" class="btn" data-nfce="marcar" data-v="0">${ic("close", "sm")}Desmarcar todos</button>
            ${consOn() ? html`<button type="button" class="btn" data-nfce="dest-todos" data-v="consumivel">${ic("drop", "sm")}Todos consumíveis</button>` : ""}
            ${itemsOn() ? html`<button type="button" class="btn" data-nfce="dest-todos" data-v="item">${ic("package", "sm")}Todos itens</button>` : ""}
            ${canIdentify ? html`<button type="button" class="btn nfce-id-bt" data-nfce="identificar" ?disabled=${st.ocupado}>${ic("spark", "sm")}Completar nomes</button>` : ""}
          </div>
          ${st.ocupado ? html`<p class="nfce-busy"><span class="spin"></span>${st.ocupado}</p>` : ""}
          <ul class="nfce-list">${st.itens.map((it, idx) => (it.ignorado ? "" : invoiceRow(it, idx)))}</ul>
          ${/* Os do Nunca controlar no fim, num grupo fechado de início; fechado, quantos */
        nIgn ? html`<div class="field foldable nfce-ign-group${st.ignAberto ? "" : " shut"}" data-lembra="nao" data-val-fixo="${nIgn} ${nIgn === 1 ? "item" : "itens"}"><span class="lbl">${oti("ban")}Ignorados</span>
            <ul class="nfce-list">${st.itens.map((it, idx) => (it.ignorado ? invoiceRow(it, idx) : ""))}</ul></div>` : ""}</div>`, body);
      draw(html`<button type="button" class="btn" data-nfce="voltar">${ic("receipt", "sm")}Ler outra nota</button>
            ${st.gerencia.ligado
            ? html`<button type="button" class="btn primary" data-nfce="ir-fin" ?disabled=${!sel.length || st.ocupado}>${ic("chev", "sm")}Prosseguir</button>`
            : html`<button type="button" class="btn primary" data-nfce="salvar" ?disabled=${!sel.length || st.ocupado}>${ic("check", "sm")}<span .textContent=${live(st.ocupado || addText())}></span></button>`}`, foot);
      fieldIcons(body);
      foldFields(entry.dlg);
      return;
    }

    if (st.passo === "financeiro" && st.nota) {
      const n = st.nota, g = st.ger, sel = st.itens.filter((i) => i.ok && i.nome.trim());
      const nCons = sel.filter((i) => i.destino === "consumivel").length, nIt = sel.filter((i) => i.destino === "item").length;
      const partsSel = [];
      if (nCons) partsSel.push(`${nCons} ${nCons === 1 ? "consumível" : "consumíveis"}`);
      if (nIt) partsSel.push(`${nIt} ${nIt === 1 ? "item" : "itens"}`);
      const accounts = st.gerencia.contas || [], cats = expenseCats();
      const valNum = parseManagerAmount(g.valor);
      const pgInvoice = (n.pagamento && n.pagamento.rotulo) || "";
      const alreadyPosted = n.lancado_gerencia && n.lancado_gerencia.resumo;
      // A Conta, a Categoria e as Parcelas em botões (o pick-grid do Cômodo), não em caixa de seleção: com a cor do GerencIA, o pontinho na cor no
      // lugar do ícone e, marcado, o fundo na cor (como as listas do ResolvIA); sem cor, como antes
      const pk = (a, v, on, iconName, txt, color = "") => {
        const c = /^#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?$/.test(String(color || "")) ? color : "";
        return html`<button type="button" class="pk${on ? " on" : ""}${c ? " pk-color" : ""}" data-nfce="${a}" data-v="${v}" aria-pressed="${on}" style=${c ? `--c:${c}` : nothing}>${c ? html`<span class="dot" aria-hidden="true"></span>` : ic(iconName, "sm")}<span>${txt}</span></button>`;
      };
      const grid = (id, labelText, buttons, empty) => html`<div class="field"><span class="lbl" id="${id}-l">${labelText}</span>${buttons.length
        ? html`<div class="pick-grid" role="group" aria-labelledby="${id}-l">${buttons}</div>` : html`<p class="muted">${empty}</p>`}</div>`;
      // O Outro, com a quantidade num campo (de 1 a 120, como o servidor guarda) e quanto fica cada parcela embaixo
      const installmentOther = !!g.parcOutro || Number(g.parcelas) > 12;
      const installmentTxt = (p) => (valNum > 0 && p > 0 ? `${p}x de ${money(valNum / p)}` : "");
      const installmentBtns = [...Array.from({ length: 12 }, (_, k) => k + 1).map((p) =>
        pk("ger-parc", p, !installmentOther && Number(g.parcelas) === p, "receipt", p === 1 ? "1x (à vista)" : (installmentTxt(p) || `${p}x`))),
        pk("ger-parc", "outro", installmentOther, "edit", "Outro")];
      // O campo dos outros (.input, 50 px), sem as setas do navegador, na casa da grade ao lado do Outro (o nome vem do aria-label: o Outro já diz o
      // que é), com o «18x de R$ …» logo embaixo
      const installmentField = installmentOther ? html`<div class="nfce-installment-n"><input id="nfce-gerencia-installment-n" class="input" type="text" inputmode="numeric" pattern="[0-9]*" maxlength="3" autocomplete="off" enterkeyhint="done" aria-label="Quantas parcelas" .value=${valorVivo(String(Number(g.parcelas) || 1))}>
          <small class="muted" id="nfce-gerencia-installment-v" aria-live="polite" .textContent=${live(installmentTxt(Number(g.parcelas) || 1))}></small></div>` : "";
      const txtConfirm = st.soGasto ? "Lançar no GerencIA" : g.ativo ? "Adicionar e lançar no GerencIA" : "Adicionar só no InventarIA";
      draw(html`${errH}${infoH}
          ${st.soGasto ? html`<div class="nfce-alert">${ic("alert", "sm")}<span>Os itens desta nota já entraram no InventarIA. ${n.gasto_duvida ? "Confira no GerencIA se o gasto entrou antes de lançar de novo." : "Falta o gasto no GerencIA."}</span></div>` : ""}
          <div class="nfce-summary">
            <div><b>${n.emitente}</b><small>${[n.data, st.soGasto ? plural(st.itens.length, "item", "itens") : partsSel.join(" e ")].filter(Boolean).join(" · ")}</small></div>
            <strong class="nfce-tot">${money(n.total)}</strong>
          </div>
          <div class="nfce-gerencia${g.ativo ? " on" : ""}">
            <label class="nfce-gerencia-h" for="nfce-gerencia-on">
              <span class="nfce-gerencia-t">${ic("wallet", "sm")}<b>Lançar gasto no GerencIA</b>${alreadyPosted ? html`<span class="nfce-tag ean">Já lançado</span>` : pgInvoice ? html`<span class="nfce-gerencia-sub">${pgInvoice}</span>` : ""}</span>
              <span class="switch" ?hidden=${st.soGasto}><input type="checkbox" role="switch" switch id="nfce-gerencia-on" .checked=${live(!!g.ativo)}><span class="track" aria-hidden="true"></span></span>
            </label>
            ${st.soGasto && !g.ativo ? (st.estadoOk ? html`<p class="nfce-help">O GerencIA não respondeu. Veja se ele e o CorrerIA estão ligados e abra a nota de novo.</p>`
            : html`<p class="nfce-busy"><span class="spin"></span>Buscando as contas do GerencIA…</p>`) : ""}
            ${alreadyPosted && !g.ativo ? html`<p class="nfce-help">Esta nota já foi lançada no GerencIA (${alreadyPosted}). Ligue acima só se quiser lançar de novo.</p>` : ""}
            ${g.ativo ? html`<div class="nfce-gerencia-body">
              <div class="nfce-gerencia-row">
                <div class="field"><label for="nfce-gerencia-desc">Descrição</label><input id="nfce-gerencia-desc" class="input" type="text" maxlength="${NAME}" .value=${valorVivo(g.descricao)}></div>
                <div class="field"><label for="nfce-gerencia-val">Valor (R$)</label><input id="nfce-gerencia-val" class="input" type="text" inputmode="decimal" .value=${valorVivo(g.valor)}></div>
              </div>
              <div class="pick-grid nfce-gerencia-form" role="group" aria-label="Forma de pagamento">
                ${pk("ger-forma", "vista", !g.cartao, "wallet", "À vista / PIX / Débito")}
                ${pk("ger-forma", "credito", g.cartao, "credit-card", "Cartão de crédito")}
              </div>
              ${grid("nfce-ger-conta", g.cartao ? "Cartão" : "Conta / banco", accountsForMethod(accounts, g.cartao).map((c) => pk("ger-conta", c.id, c.id === g.conta, g.cartao ? "receipt" : "wallet", c.nome, c.cor)),
              g.cartao ? "Nenhum cartão de crédito no GerencIA." : "Nenhuma conta para à vista, PIX ou débito no GerencIA.")}
              ${isSeparate() ? isSeparateH(pk) : grid("nfce-ger-cat", "Categoria", cats.map((c) => pk("ger-cat", c.id, c.id === g.categoria, "tag", c.nome, c.cor)), "Sem categoria no GerencIA")}
              ${g.cartao ? grid("nfce-ger-parc", "Parcelas", installmentField ? [...installmentBtns, installmentField] : installmentBtns, "") : ""}
            </div>` : ""}
          </div>
          ${st.ocupado ? html`<p class="nfce-busy"><span class="spin"></span>${st.ocupado}</p>` : ""}`, body);
      draw(html`${st.soGasto ? html`<button type="button" class="btn" data-nfce="disp-gasto" ?disabled=${st.ocupado}>${ic("close", "sm")}Dispensar</button>`
            : html`<button type="button" class="btn" data-nfce="voltar-passo" ?disabled=${st.ocupado}>${ic("back", "sm")}Voltar aos itens</button>`}
            <button type="button" class="btn primary" data-nfce="salvar" ?disabled=${st.ocupado || (st.soGasto && !g.ativo) || (g.ativo && isSeparate() && !st.sepOk)}>${ic("check", "sm")}${st.ocupado || txtConfirm}</button>`, foot);
      fieldIcons(body);
      foldFields(entry.dlg);  // A Conta, a Categoria e as Parcelas fecham pelo título
      return;
    }

    if (st.passo === "feito" && st.resultado) {
      const r = st.resultado, parts = [];
      const nameWith = (st.comodos.find((c) => c.id === st.room) || {}).name || "";
      if (r.consumiveis) parts.push(`${r.consumiveis} ${r.consumiveis === 1 ? "consumível" : "consumíveis"}`);
      if (r.itens) parts.push(`${r.itens} ${r.itens === 1 ? "item" : "itens"}${nameWith ? ` em ${nameWith}` : ""}`);
      const ren = r.renovados ? plural(r.renovados, "consumível", "consumíveis") : "";
      draw(html`${parts.length || ren ? html`<div class="nfce-alert ok">${ic("check", "sm")}<span>${parts.length ? html`Adicionados no InventarIA: <b>${parts.join(" e ")}</b>.` : ""}${ren ? html` Renovados: <b>${ren}</b>.` : ""}</span></div>` : ""}
          ${st.erro ? html`<div class="nfce-alert error">${ic("alert", "sm")}<span>${st.erro}</span></div>` : ""}
          ${r.gerencia_ok ? html`<div class="nfce-alert ok">${ic("wallet", "sm")}<span>Gasto lançado no GerencIA: <b>${r.gerencia_resumo || "Lançado"}</b>.${(r.gerencia_partes || []).length > 1
          ? r.gerencia_partes.map((x) => html`<span class="nfce-sep-gone">${sepName(x.categoria)} <b>${money(x.valor)}</b></span>`) : ""}</span></div>${
          r.gerencia_compra ? html`<button type="button" class="btn nfce-list-bt" data-nfce="gasto-desfazer" ?disabled=${st.desfaz}>${ic("history", "sm")}${st.desfaz ? "Desfazendo…" : "Desfazer o gasto"}</button>` : ""}` : ""}
          ${r.gerencia_erro ? html`<div class="nfce-alert error">${ic("alert", "sm")}<span>${r.gerencia_duvida ? "Os itens entraram." : "Os itens entraram, mas o gasto não."} ${r.gerencia_erro}${
          invoicesToPost().some((p) => p.falta_gasto && p.chave === st.nota.chave) ? " A nota continua em Pendentes de lançamento." : ""}</span></div>` : ""}
          ${listH()}`, body);
      draw(html`<button type="button" class="btn" data-nfce="voltar">${ic("receipt", "sm")}Ler outra nota</button>
            <button type="button" class="btn primary" data-nfce="fechar">${ic("check", "sm")}Concluir</button>`, foot);
    }
  }

  entry.dlg.addEventListener("click", (e) => {
    const b = e.target.closest("[data-nfce]");
    if (!b) return;
    const a = b.dataset.nfce;
    if (a === "fechar") { requestClose(entry); return; }
    if (/^(marcar|dest|dest-todos|dur-pronta|dur-un|room|ger-.+|sep-cat)$/.test(a)) st.mexeu = true;
    if (a === "ir-chrome") { openInChrome(($("#nfce-url", entry.dlg) || {}).value); return; }
    if (a === "abrir-pend") { openInChrome(b.dataset.v, true); return; }
    if (a === "disp-pend") { dismissNote(b.dataset.v); return; }
    if (a === "disp-gasto") { const ch = st.nota.chave || st.chave; finalizeThen(entry, () => dismissNote(ch)); return; }
    if (a === "qr") { startQr(); return; }
    if (a === "qr-parar") { stopQr(); drawView(); return; }
    if (a === "ler-chrome") { readChrome(); return; }
    if (a === "copiar-chave" && st.chave) {
      if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(st.chave).then(() => toast("Chave copiada")).catch(() => toast("Não consegui copiar"));
      return;
    }
    if (a === "identificar") { completeNames(); return; }
    if (a === "ir-fin") { proceedFinancial(); return; }
    if (a === "salvar") { save(); return; }
    if (a === "lista-ver") { viewList(); return; }
    if (a === "lista-comprei") { markList(); return; }
    if (a === "lista-desfazer") { undoList(); return; }
    if (a === "lista-qual") {  // o botão que põe também tira
      const x = st.lista.duvidas[Number(b.dataset.v)];
      x.sel = x.sel === b.dataset.d ? "" : b.dataset.d;
      renderStopped(`[data-nfce="lista-qual"][data-v="${b.dataset.v}"]`);
      return;
    }
    if (a === "voltar-passo") { stepBack(); return; }
    if (a === "voltar") { backToStart(); return; }
    // O que foi tocado fica no mesmo lugar da tela (o Cômodo do alto aparece e some com os itens da casa, e o Quando repor também)
    if (a === "marcar") { const v = b.dataset.v === "1"; st.itens.forEach((i) => { i.ok = v && !i.ignorado; }); renderStopped(".nfce-bar"); return; }
    if (a === "dest-todos") { const v = b.dataset.v === "item" ? "item" : "consumivel"; st.itens.forEach((i) => { i.destino = v; }); renderStopped(".nfce-bar"); return; }
    if (a === "dest") {
      const idx = Number(b.dataset.v), it = st.itens[idx];
      if (!it) return;
      it.destino = b.dataset.d === "item" ? "item" : "consumivel";
      if (st.ignOps === idx) st.ignOps = -1;
      if (it.ignorado) { nfceTrack(idx); return; }  // O botão que põe também tira
      renderStopped(`[data-nfce-li="${idx}"]`);
      return;
    }
    if (a === "dur" || a === "dur-pronta" || a === "dur-un") {  // O Quando repor
      const idx = Number(b.dataset.v), it = st.itens[idx], d = b.dataset.d;
      if (!it) return;
      let focus = ".nfce-dur";
      if (a === "dur") { st.durAberto = st.durAberto === idx ? -1 : idx; st.ignOps = -1; }
      else if (a === "dur-un") { if (!it.durOutro) { it.durOutro = true; it.durN = durParts(it.dur)[0]; } it.durU = Number(d); durCount(it); focus = `[data-nfce="dur-un"][data-d="${d}"]`; }
      else if (d === "outro") { if (!it.durOutro) { [it.durN, it.durU] = durParts(it.dur); it.durOutro = true; } focus = "[data-nfce-durn]"; }
      else { it.dur = Number(d) || 0; it.durOutro = false; st.durAberto = -1; }
      renderStopped(`[data-nfce-li="${idx}"]`);
      $(`[data-nfce-li="${idx}"] ${focus}`, body)?.focus({ preventScroll: true });
      return;
    }
    if (a === "ignorar") {  // Com o NCM, abre as duas escolhas (uma linha aberta de cada vez); sem ele, um toque só
      const idx = Number(b.dataset.v), it = st.itens[idx];
      if (!it || it.ignorado) return;
      if (!ncmOf(it)) { nfceIgnoreItem(idx); return; }
      st.ignOps = st.ignOps === idx ? -1 : idx;
      st.durAberto = -1;
      renderStopped(`[data-nfce-li="${idx}"]`);
      $(`[data-nfce-li="${idx}"] .nfce-dest[data-d="ignorar"]`, body)?.focus({ preventScroll: true });
      return;
    }
    if (a === "ign-so" || a === "ign-ncm") { const idx = Number(b.dataset.v); nfceIgnoreItem(idx, a === "ign-ncm" ? ncmOf(st.itens[idx]) : ""); return; }
    if (a === "gasto-desfazer") { undoExpense(); return; }
    if (a.startsWith("sep-")) { // As categorias do gasto: abre uma por vez, e dentro dela uma troca por vez
      const v = b.dataset.v, ofGroup = () => sepGroups().find((x) => x.cat === st.sepAberto) || { itens: [] };
      const group = () => `[data-nfce="sep-grupo"][data-v="${st.sepAberto}"]`;
      let focus = group();
      if (a === "sep-grupo") {
        st.sepAberto = st.sepAberto === v ? null : v;
        const so = ofGroup().itens;
        st.sepTroca = so.length === 1 ? so[0] : null; // um produto só: as categorias já aparecem
        focus = `[data-nfce="sep-grupo"][data-v="${v}"]`;
      } else if (a === "sep-todos") { st.sepTroca = st.sepTroca === "todos" ? null : "todos"; focus = '[data-nfce="sep-todos"]'; }
      else if (a === "sep-item") { st.sepTroca = st.sepTroca === Number(v) ? null : Number(v); focus = `[data-nfce="sep-item"][data-v="${v}"]`; }
      else {
        (st.sepTroca === "todos" ? ofGroup().itens : [st.sepTroca]).forEach((k) => { st.itens[k].sep = v; st.itens[k].sepEu = true; });
        st.sepTroca = null;
        if (!ofGroup().itens.length) { st.sepAberto = null; focus = `[data-nfce="sep-grupo"][data-v="${v}"]`; }
      }
      renderStopped(focus);
      $(focus, body)?.focus({ preventScroll: true });
      return;
    }
    if (a === "ger-conta") { st.ger.conta = b.dataset.v; drawView(); return; }
    if (a === "ger-cat") { st.ger.categoria = b.dataset.v; drawView(); return; }
    if (a === "ger-parc") {
      if (b.dataset.v === "outro") st.ger.parcOutro = true;  // A quantidade de agora fica no campo, para mudar
      else { st.ger.parcOutro = false; st.ger.parcelas = Math.max(1, Number(b.dataset.v) || 1); }
      drawView(); return;
    }
    if (a === "room") { st.room = b.dataset.v; drawView(); return; }  // O Cômodo em botões
    if (a === "ger-forma") {
      const cred = b.dataset.v === "credito";
      st.ger.cartao = cred;
      if (!cred) { st.ger.parcelas = 1; st.ger.parcOutro = false; }
      const ofMethod = accountsForMethod(st.gerencia.contas, cred);
      if (!ofMethod.some((c) => c.id === st.ger.conta)) st.ger.conta = (ofMethod[0] || {}).id || "";
      drawView();
    }
  });
  entry.dlg.addEventListener("input", (e) => {
    if (e.target.id === "nfce-url") { st.url = e.target.value; return; }
    st.mexeu = true;
    if (e.target.id === "nfce-gerencia-desc") { st.ger.descricao = e.target.value; return; }
    if (e.target.id === "nfce-gerencia-val") {
      st.ger.valor = e.target.value;
      const l = $(".nfce-sep", body); // O total de cada categoria acompanha, sem redesenhar o campo
      if (l) for (const x of sepGroups()) { const b = $(`[data-nfce="sep-grupo"][data-v="${x.cat}"]`, l); $(".val", b).textContent = money(x.cents / 100); $(".nm", b).textContent = sepQty(x); }
      return;
    }
    if (e.target.id === "nfce-gerencia-installment-n") {  // O Outro das Parcelas, sem redesenhar (o cursor fica no campo)
      if (/\D/.test(e.target.value)) e.target.value = e.target.value.replace(/\D+/g, "");  // Só os números
      const n = Math.min(120, Math.max(1, Math.round(Number(e.target.value) || 0)));
      if (!e.target.value.trim() || !Number(e.target.value)) return;
      st.ger.parcelas = n;
      const v = parseManagerAmount(st.ger.valor), out = entry.dlg.querySelector("#nfce-gerencia-installment-v");
      if (out) out.textContent = v > 0 ? `${n}x de ${money(v / n)}` : "";
      return;
    }
    if (e.target.dataset.nfceNome != null) { const i = Number(e.target.dataset.nfceNome), it = st.itens[i]; if (it) { it.nome = e.target.value; checkHas(i); } }
    if (e.target.dataset.nfceDurn != null) {  // O número do Outro, sem redesenhar (o cursor fica no campo)
      const t = e.target, it = st.itens[Number(t.dataset.nfceDurn)], b = $(".nfce-dur", t.closest(".nfce-li"));
      if (/\D/.test(t.value)) t.value = t.value.replace(/\D+/g, "");
      if (!it) return;
      if (!it.durOutro) { it.durOutro = true; it.durU = durParts(it.dur)[1]; }
      it.durN = t.value; durCount(it);
      $("span", b).textContent = durName(it); b.setAttribute("aria-label", durLabel(it));
      $(".err", t.closest(".sub-box")).hidden = true;
      t.removeAttribute("aria-invalid");
    }
  });
  entry.dlg.addEventListener("change", (e) => {
    if (e.target.id === "nfce-file") { const f = e.target.files && e.target.files[0]; e.target.value = ""; if (f) readFile(f); return; }
    if (e.target.id !== "nfce-url") st.mexeu = true;
    if (e.target.id === "nfce-gerencia-on") { st.ger.ativo = e.target.checked; drawView(); return; }
    if (e.target.dataset.nfceChk != null) { const it = st.itens[Number(e.target.dataset.nfceChk)]; if (it) { it.ok = e.target.checked; drawView(); } }
    if (e.target.dataset.nfceLista != null) { const x = st.lista && st.lista.certos[Number(e.target.dataset.nfceLista)]; if (x) { x.on = e.target.checked; drawView(); } }
    if (e.target.dataset.nfceRenovar != null) { const i = Number(e.target.dataset.nfceRenovar), it = st.itens[i]; if (it) { it.renovar = e.target.checked; checkHas(i); } }
    if (e.target.dataset.nfceDurn != null) {  // Fora da faixa, diz qual é
      const it = st.itens[Number(e.target.dataset.nfceDurn)];
      if (it && e.target.value && !it.dur) { $(".err", e.target.closest(".sub-box")).hidden = false; e.target.setAttribute("aria-invalid", "true"); }
    }
  });
  entry.dlg.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && e.target.id === "nfce-url") { e.preventDefault(); openInChrome(e.target.value); }
  });

  drawView();
  loadState();
  if (opts.pend) openInChrome(opts.pend, true);
  else if (st.url) openInChrome(st.url);
}
