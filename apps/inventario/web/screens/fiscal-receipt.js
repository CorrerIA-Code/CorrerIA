/* O cupom e a nota fiscal: ler, conferir e adicionar. */
import { API } from "../api/server.js";
import { abrirCamera, leCodigos, leitorDe } from "../components/barcode.js";
import { confirmBox, openDialog, ovSync, requestClose } from "../components/dialog.js";
import { dobrarCampos, iconesCampos } from "../components/fields.js";
import { dlgT, oti } from "../components/item-row.js";
import { uploadPhoto } from "../components/photos.js";
import { toast } from "../components/toast.js";
import { finalizeThen, finalizeTroca } from "../components/viewer.js";
import { DURS, durNum, durPartes } from "../core/constants.js";
import { refreshAll } from "../core/render.js";
import { janelaAdicionou } from "../core/start.js";
import { D, S, aiOn, consOn, derive, itensOn, setRev, upsertItem } from "../core/state.js";
import { $, esc, ic, icTxt, money, norm, plural, roomPk } from "../helpers/format.js";
import { seguirTamanho } from "../shared/frame-size.js";
import { recusar } from "../shared/refuse-field.js";
import { JANELA } from "../shared/window-mode.js";
import { casaDaNota, contasDaForma, durConta, durDe, durLivre, durNome, durRotulo, gastoDaNota, listaDaNota, ncmDe, ncmQtd, parseValorGer, regraNcm, regraNf, temTxt } from "./fiscal-receipt-parts.js";
import { dispensarNota, notaGasto, notaQtd, notasLancar, poeNotas, setNotasJanela } from "./home.js";
import { abrirPeloCodigo } from "./item-editor.js";
import { ncmTxt } from "./settings-options.js";

// ------------------------------------------------------------------ Cupom fiscal (NFC-e / NF-e)
export function openCupomFiscal(opts = {}) {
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
  const pararQr = () => {
    st.qrAtivo = false;
    if (st.qrTimer) { clearTimeout(st.qrTimer); st.qrTimer = null; }
    if (st.qrStream) { st.qrStream.getTracks().forEach((t) => t.stop()); st.qrStream = null; }
  };
  const pararChrome = () => {
    if (st.chromeTimer) { clearInterval(st.chromeTimer); st.chromeTimer = null; }
    if (st.chromeObs) { st.chromeObs.disconnect(); st.chromeObs = null; }
    if (st.chromeAberto) { st.chromeAberto = false; API.post("api/nfce/restaurar", {}).catch(() => {}); }
  };
  const voltarInicio = () => {
    pararQr(); pararChrome();
    st.passo = "inicio"; st.erro = ""; st.info = ""; st.ocupado = ""; st.soGasto = false; st.lista = null;
    st.chave = st.modelo = ""; // a chave é de cada nota: a próxima pode vir de um link sem ela
    pintar();
  };
  const voltarPasso = () => {
    if (st.passo === "financeiro" && !st.soGasto) {
      st.passo = "revisar"; st.erro = ""; st.info = ""; st.ocupado = "";
      pintar();
      return;
    }
    voltarInicio();
  };
  const entry = openDialog({
    // A janela larga das de adicionar (PADROES.md, «Janelas largas»: até 1280 px no computador), já ao abrir: o corpo daqui é desenhado depois, sem
    // os campos que o openDialog conta, e a janela fica com a mesma largura em todos os passos
    cls: "modal nfce-modal larga", label: "Nota fiscal",
    html: `<div class="dlg"><div class="dlg-h"><button type="button" class="btn ghost icon nfce-voltar-h" data-nfce="voltar-passo" aria-label="Voltar" title="Voltar" hidden>${ic("back")}</button><h2>${dlgT("receipt", "Nota fiscal")}</h2><button type="button" class="btn ghost icon" data-nfce="fechar" tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <div class="dlg-b nfce-corpo"></div><div class="dlg-f nfce-pe"></div></div>`,
    onClose: () => { pararQr(); pararChrome(); setNotasJanela(null); },
    over: () => st.passo !== "inicio",
    backOver: () => voltarPasso(),
    // O que a pessoa mudou na conferência ou no gasto não some sem perguntar (a nota já está guardada)
    guard: async () => !st.mexeu || !["revisar", "financeiro"].includes(st.passo)
      || confirmBox({ title: "Descartar as mudanças?", body: "O que você mudou nesta nota não foi salvo.", ok: "Descartar", cancel: "Continuar" }),
  });
  const corpo = $(".nfce-corpo", entry.dlg);
  const pe = $(".nfce-pe", entry.dlg); // Os botões da revisão, do gasto e do fim, sempre à vista no fim da janela
  const btVoltarH = $(".nfce-voltar-h", entry.dlg);

  const { iniciarGerForm, separado, catsGasto, verSeparado, gruposSep, sepNome, sepQtd, separadoH, gastoCorpo } = gastoDaNota(st, () => pintar());
  const carregarEstado = async () => {
    try {
      const desde = Date.now(), d = await API.get("api/nfce/estado");
      st.chrome = d.chrome || st.chrome;
      st.separa = !!d.separa; // antes do formulário do gasto, que já separa os produtos
      if (d.gerencia && typeof d.gerencia === "object") {
        st.gerencia = d.gerencia;
        if (st.nota) iniciarGerForm();
      }
      poeNotas(d.pendentes, desde);
      st.iaOn = !!d.ia_on; st.listaOn = !!d.lista_on;
      if (Array.isArray(d.comodos) && d.comodos.length) {
        st.comodos = d.comodos;
        if (!st.room || !st.comodos.some((c) => c.id === st.room)) st.room = st.comodos[0].id;
      }
    } catch {}
    st.estadoOk = true;
    pintar();
  };

  const ligarChrome = async () => {
    try {
      const r = await API.post("api/nfce/ligar", {});
      if (!document.contains(entry.dlg)) return; // fechou a janela: ninguém espera mais o Chrome virtual
      st.chrome = { ...st.chrome, ...r };
      if (r.pronto) {
        if (st.pendenteUrl) {
          const u = st.pendenteUrl; st.pendenteUrl = "";
          await API.post("api/nfce/abrir", { url: u }).catch((e) => { st.erro = e.message; });
        }
        pintar(); return;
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
            pintar();
          }
        } catch {}
      }, 1200);
    } catch (e) {
      st.erro = e.message || "Não consegui ligar o Chrome virtual.";
      st.passo = "inicio";
    }
    pintar();
  };

  // IN-R46: o código lido é o de um produto, e não o da nota: o consumível dele, com a validade e o lote
  const doProduto = (c) => {
    pararQr();
    if (consOn()) { finalizeTroca(entry, () => abrirPeloCodigo(c)); return; }
    st.erro = "Este código é de um produto, e não de uma nota fiscal."; pintar();
  };
  // guardada: uma das Pendentes de lançamento, que já está no servidor
  const abrirNoChrome = async (raw, guardada = false) => {
    const txt = String(raw != null ? raw : st.url || "").trim(), prod = guardada ? null : window.gs1.ler(txt);
    st.url = txt; st.erro = ""; st.info = "";
    if (prod) { doProduto(prod); return; }
    if (!txt) { st.erro = "Cole o link do QR Code ou os 44 números da nota."; pintar(); return; }
    pararQr();
    st.ocupado = guardada ? "Abrindo a nota…" : "Abrindo no Chrome virtual…"; pintar();
    try {
      const r = await API.post("api/nfce/abrir", { url: txt });
      if (!document.contains(entry.dlg)) { if (!(r.em_cache && r.nota)) API.post("api/nfce/restaurar", {}).catch(() => {}); return; } // fechou a janela enquanto abria
      st.ocupado = "";
      st.chave = r.chave || st.chave;
      st.modelo = r.modelo || st.modelo;
      if (r.em_cache && r.nota) {
        aplicarNota(r.nota, guardada ? "" : "Esta nota já estava guardada.");
        return;
      }
      st.chrome = { ...st.chrome, ...(r.chrome || {}), tela: r.tela || st.chrome.tela };
      st.passo = "chrome";
      st.chromeAberto = true;
      if (r.aguardando) { st.pendenteUrl = r.url || txt; ligarChrome(); }
      else { st.chrome.pronto = true; }
    } catch (e) { st.ocupado = ""; st.erro = e.message || "Não consegui abrir a nota."; }
    pintar();
  };

  const iniciarQr = async () => {
    st.erro = ""; st.info = "";
    if (!leCodigos()) {
      st.erro = "Este navegador não lê QR Code. Leia com a câmera do celular e cole o link aqui.";
      pintar(); return;
    }
    try {
      const det = await leitorDe([...window.gs1.FORMATOS, "itf"]);
      st.qrStream = await abrirCamera();
      if (!document.contains(entry.dlg)) { pararQr(); return; } // fechou a janela enquanto a câmera abria
      st.qrAtivo = true; pintar();
      const ler = async () => {
        if (!st.qrAtivo) return;
        const vid = $("#nfce-qr-vid", entry.dlg);
        if (vid && vid.readyState >= 2) {
          try {
            const cods = (await det.detect(vid)).map((c) => String(c.rawValue || "").trim()).filter(Boolean);
            if (!st.qrAtivo) return;
            if (cods.length) {
              const val = cods.find((t) => !window.gs1.ler(t)); // a nota antes; só com códigos de produto, o consumível
              if (!val) { doProduto(window.gs1.melhor(cods)); return; }
              pararQr(); st.url = val;
              if (st.chrome.disponivel && st.chrome.ligado && st.chrome.tela) abrirNoChrome(val);
              else pintar();
              return;
            }
          } catch {}
        }
        st.qrTimer = setTimeout(ler, 350);
      };
      st.qrTimer = setTimeout(ler, 400);
    } catch {
      pararQr();
      st.erro = "Não consegui abrir a câmera. Permita o acesso ou cole o link do QR Code.";
      pintar();
    }
  };

  const { verCasa, naCasa, temDe, renovaDe } = casaDaNota();
  const textoAdicionar = () => {
    const sel = st.itens.filter((i) => i.ok && i.nome.trim()), cons = sel.filter((i) => i.destino === "consumivel");
    const nRen = cons.filter(renovaDe).length, nCons = cons.length - nRen, nIt = sel.length - cons.length;
    return !sel.length ? "Marque os itens"
      : nRen ? (nCons + nIt ? `Adicionar ${nCons + nIt} e renovar ${nRen}` : `Renovar ${plural(nRen, "consumível", "consumíveis")}`)
      : `Adicionar ${[nCons && plural(nCons, "consumível", "consumíveis"), nIt && plural(nIt, "item", "itens")].filter(Boolean).join(" e ")}`;
  };
  // o nome mudou: a linha diz na hora se a casa já tem, sem redesenhar (o cursor fica no campo)
  const conferirTem = (idx) => {
    const li = $(`[data-nfce-li="${idx}"]`, corpo), it = st.itens[idx], c = $(".nfce-tem", li), add = $('[data-nfce="salvar"] span', pe);
    if (c) {
      const tem = temDe(it), dur = $(".nfce-dur", li);
      c.hidden = !tem; $("span", c).textContent = temTxt(it, tem);
      dur.hidden = !!durNum((renovaDe(it) || {}).dur);
      if (dur.hidden && st.durAberto === idx) { st.durAberto = -1; const o = $(".nfce-dur-ops", li); if (o) o.remove(); }
    }
    if (add) add.textContent = textoAdicionar();
  };
  const aplicarNota = (nota, infoExtra = "") => {
    st.nota = nota; st.mexeu = false;
    // A nota que já entrou aqui diz quando, e nada vem marcado; o que entrou leva o selo
    const ja = nota.lancado_inventario, jaNomes = new Set((ja && ja.linhas) || []);
    verCasa();
    // O que casa com o Nunca controlar (Configurações › Opções › Nota fiscal) vem desmarcado, com o selo
    st.itens = (nota.itens || []).map((it) => ({
      ok: !it.ignorado && !ja, ignorado: it.ignorado || "", nome: it.nome || "", nome_original: it.nome_original || it.nome || "",
      entrou: jaNomes.has(it.nome_original || it.nome || ""),
      qtd: it.qtd || 1, un: it.un || "UN", valor: it.preco_total || 0,
      ean: it.ean || "", ean_achado: !!it.ean_achado, ean_fonte: it.ean_fonte || "",
      ia_achado: !!it.ia_achado, cat: it.cat || "", ncm: it.ncm || "", foto: !!it.foto, dur: durDe(it.nome),
      destino: !consOn() ? "item" : !itensOn() ? "consumivel" : (it.destino === "item" && !naCasa(it) ? "item" : "consumivel"),
    }));
    st.soGasto = !!nota.falta_gasto;
    st.durAberto = st.ignOps = -1;  // as escolhas abertas eram de uma linha da outra nota
    st.passo = st.soGasto ? "financeiro" : "revisar"; st.erro = ""; st.ocupado = "";
    st.info = st.soGasto || ja ? "" : infoExtra || (nota.ean_achados ? `${nota.ean_achados} ${nota.ean_achados === 1 ? "produto identificado" : "produtos identificados"} pelo código de barras.` : "");
    iniciarGerForm();
    pintar();
  };

  const lerArquivo = async (arq) => {
    if (!arq) return;
    st.erro = ""; st.info = ""; st.ocupado = "Lendo o arquivo…"; pintar();
    try {
      const txt = await arq.text();
      const r = await API.post("api/nfce/ler", { conteudo: txt });
      poeNotas(r.pendentes);
      aplicarNota(r.nota);
    } catch (e) { st.ocupado = ""; st.erro = e.message || "Não consegui ler este arquivo."; pintar(); }
  };

  const lerChrome = async () => {
    st.erro = ""; st.info = ""; st.ocupado = "Lendo a nota…"; pintar();
    try {
      const r = await API.post("api/nfce/ler", { url: st.url });
      poeNotas(r.pendentes);
      aplicarNota(r.nota);
    } catch (e) { st.ocupado = ""; st.erro = e.message || "Não consegui ler a nota aberta."; pintar(); }
  };

  const completarNomes = async () => {
    const idxs = st.itens.reduce((acc, it, i) => { if (it.ok && !it.ean_achado && !it.ia_achado) acc.push(i); return acc; }, []);
    if (!idxs.length) { st.erro = "Marque pelo menos um item pendente para completar."; pintar(); return; }
    st.erro = ""; st.info = ""; st.ocupado = "Identificando nomes completos…"; pintar();
    try {
      const r = await API.post("api/nfce/identificar", {
        chave: (st.nota && st.nota.chave) || st.chave || "",
        indices: idxs,
        itens: idxs.map((i) => st.itens[i]),
      });
      if (Array.isArray(r.itens)) {
        idxs.forEach((origIdx, pos) => {
          const ret = r.itens[pos], it = st.itens[origIdx];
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
            dur: it.dur || durDe(ret.nome || it.nome),
            destino: !consOn() ? "item" : !itensOn() ? "consumivel" : (ret.destino === "item" ? "item" : ret.destino === "consumivel" ? "consumivel" : it.destino),
          };
        });
      }
      const partes = [];
      if (r.ean_achados) partes.push(`${r.ean_achados} pelo código de barras`);
      if (r.ia_achados) partes.push(`${r.ia_achados} pela IA`);
      st.info = partes.length ? `Nomes completos identificados: ${partes.join(" e ")}.` : "Nenhum nome novo encontrado para completar.";
      st.ocupado = "";
    } catch (e) { st.ocupado = ""; st.erro = e.message || "Não consegui completar os nomes."; }
    pintar();
  };

  // um número fora da faixa não passa em silêncio: a linha abre no campo dele, com a faixa
  const durErrada = () => {
    const idx = st.itens.findIndex((i) => i.ok && i.nome.trim() && i.destino === "consumivel" && !i.ignorado && i.durOutro && String(i.durN || "") && !i.dur);
    if (idx < 0) return false;
    st.durAberto = idx; st.ignOps = -1; pintar();
    const c = $(`[data-nfce-durn="${idx}"]`, corpo);
    $(".err", c.closest(".sub-box")).hidden = false;
    recusar(c);
    return true;
  };

  const prosseguirFinanceiro = () => {
    const sel = st.itens.filter((i) => i.ok && i.nome.trim());
    if (!sel.length) { st.erro = "Marque pelo menos um item para continuar."; pintar(); return; }
    const temItem = sel.some((i) => i.destino === "item");
    if (temItem && !st.room) { st.erro = "Escolha o cômodo para os itens da casa."; pintar(); return; }
    st.erro = "";
    if (durErrada()) return;
    st.info = ""; st.passo = "financeiro";
    verSeparado(); // Os nomes e os códigos podem ter mudado na conferência
    pintar();
  };

  // O gasto que acabou de ir sai do GerencIA, com todas as partes, e a janela volta ao passo dele
  const desfazerGasto = async () => {
    const r = st.resultado;
    st.desfaz = "indo"; st.erro = ""; pintar();
    try {
      const x = await API.post("api/nfce/gasto/desfazer", { chave: st.nota.chave || st.chave, compra: r.gerencia_compra });
      poeNotas(x.pendentes);
      r.gerencia_ok = false;
      if (x.falta) { st.nota.falta_gasto = true; delete st.nota.lancado_gerencia; st.soGasto = true; st.ger.ativo = true; st.passo = "financeiro"; }
      toast("Gasto desfeito no GerencIA");
    } catch (e) { st.erro = e.message || "Não consegui desfazer o gasto."; }
    st.desfaz = "";
    pintar();
  };
  // Os itens já entraram e o gasto não: só ele, de novo
  const lancarGasto = async () => {
    const valor = parseValorGer(st.ger.valor);
    if (valor <= 0) { st.erro = "Informe o valor da compra para lançar no GerencIA."; pintar(); return; }
    st.erro = ""; st.ocupado = "Lançando no GerencIA…"; pintar();
    try {
      const r = await API.post("api/nfce/gasto", { chave: st.nota.chave || st.chave, gerencia: gastoCorpo(valor) });
      poeNotas(r.pendentes);
      if (r.gerencia_ok) { st.resultado = r; st.passo = "feito"; toast("Gasto lançado no GerencIA"); verLista(); }
      else st.erro = r.gerencia_duvida ? r.gerencia_erro : `O gasto não entrou. ${r.gerencia_erro}`;
    } catch (e) { st.erro = e.message || "Não consegui lançar o gasto."; }
    st.ocupado = "";
    pintar();
  };

  const salvar = async () => {
    if (st.soGasto) { lancarGasto(); return; }
    const sel = st.itens.filter((i) => i.ok && i.nome.trim());
    if (!sel.length) { st.erro = "Marque pelo menos um item para adicionar."; pintar(); return; }
    const temItem = sel.some((i) => i.destino === "item");
    if (temItem && !st.room) { st.erro = "Escolha o cômodo para os itens da casa."; pintar(); return; }
    if (durErrada()) return;
    const gerAtivo = !!(st.gerencia.ligado && st.ger.ativo);
    const valGer = gerAtivo ? parseValorGer(st.ger.valor) : 0;
    if (gerAtivo && valGer <= 0) { st.erro = "Informe o valor da compra para lançar no GerencIA (ou desligue o lançamento)."; pintar(); return; }
    st.erro = ""; st.info = ""; st.ocupado = gerAtivo ? "Adicionando no InventarIA e lançando no GerencIA…" : "Adicionando no InventarIA…"; pintar();
    // A foto do produto achado pelo código de barras vai junto (uma que não baixar fica de fora, sem parar o resto)
    verCasa();
    const renova = sel.map(renovaDe);  // O que a casa já tem recomeça a contar, em vez de entrar repetido
    const fotos = await Promise.all(sel.map(async (i, k) => {
      if (!i.foto || !i.ean || renova[k]) return "";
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
          ...(i.destino === "consumivel" && i.dur ? { dur: i.dur } : {}), ...(renova[k] ? { renovar: renova[k].id } : fotos[k] ? { foto: fotos[k] } : {}) })),
        gerencia: gerAtivo ? gastoCorpo(valGer) : null,
      });
      setRev(r.rev);
      if (Array.isArray(r.rooms)) S.rooms = r.rooms;
      if (Array.isArray(r.items)) r.items.forEach((it) => { S.items.push(it); if (JANELA) janelaAdicionou(it.name, it.id); });
      if (Array.isArray(r.mudados)) r.mudados.forEach((it) => { upsertItem(it); if (JANELA) janelaAdicionou(it.name, it.id); });
      poeNotas(r.pendentes);
      derive(); refreshAll();
      st.ocupado = ""; st.resultado = r; st.passo = "feito";
      const novos = [], msg = [];
      if (r.consumiveis) novos.push(plural(r.consumiveis, "consumível", "consumíveis"));
      if (r.itens) novos.push(plural(r.itens, "item", "itens"));
      if (novos.length) msg.push(`Adicionados: ${novos.join(" e ")}`);
      if (r.renovados) msg.push(`Renovados: ${novos.length ? r.renovados : plural(r.renovados, "consumível", "consumíveis")}`);
      if (r.gerencia_ok) msg.push("Gasto no GerencIA");
      toast(msg.join(". "));
      verLista();
    } catch (e) { st.ocupado = ""; st.erro = e.message || "Não consegui adicionar os itens."; }
    pintar();
  };

  const { verLista, marcarLista, desfazerLista, listaH } = listaDaNota(st, corpo, () => pintar());

  // A rolagem da janela fica onde estava, com o elemento do seletor no mesmo lugar da tela
  function pintarParado(sel) {
    const a = $(sel, corpo), y0 = a ? a.getBoundingClientRect().top : null;
    pintar();
    const b = $(sel, corpo);
    if (y0 == null || !b) return;
    let sc = corpo;
    while (sc && sc !== document.body && !(/(auto|scroll)/.test(getComputedStyle(sc).overflowY) && sc.scrollHeight > sc.clientHeight)) sc = sc.parentElement;
    const d = b.getBoundingClientRect().top - y0;
    if (Math.abs(d) < 1) return;
    if (sc && sc !== document.body) sc.scrollTop += d; else window.scrollBy(0, d);
  }
  const doNcm = (r) => st.itens.filter((i) => regraNf(i, [r])).length;
  async function gravarIgnorar(lista) {
    const out = await API.put("api/settings", { nfce_ignorar: lista });
    S.settings.nfce_ignorar = (out && out.nfce_ignorar) || lista;
    const regras = S.settings.nfce_ignorar;
    st.itens.forEach((i) => { const r = regraNf(i, regras); if (r && !i.ignorado) i.ok = false; else if (!r && i.ignorado) i.ok = true; i.ignorado = r; });
  }
  async function nfceIgnorarItem(idx, ncm = "") {
    const it = st.itens[idx];
    if (!it || it.ignorado) return;
    const ean = String(it.ean || "").replace(/\D/g, ""), regra = ncm || (/^\d{12,14}$/.test(ean) ? ean : it.nome.replace(/\s+/g, " ").trim().slice(0, 60));
    if (!regra) return;
    const l = S.settings.nfce_ignorar || [];
    // a linha de baixo fica onde estava (a ignorada vai para o fim, fechada; com ela, as outras que a regra pega)
    const viz = st.itens.map((x, i) => i).filter((i) => i !== idx && !st.itens[i].ignorado && !regraNf(st.itens[i], [regra])), prox = viz.find((i) => i > idx) ?? viz.reverse().find((i) => i < idx);
    try {
      await gravarIgnorar(l.some((r) => norm(r) === norm(regra)) ? l : [...l, regra]);
      if (!it.ignorado) { it.ignorado = regra; it.ok = false; }
    } catch (er) { toast(er.message || "Não consegui gravar."); return; }
    st.ignOps = -1;
    if (prox != null) pintarParado(`[data-nfce-li="${prox}"]`); else pintar();
    toast(`Nunca controlar: ${ncm ? ncmQtd(ncm, doNcm(ncm)) : it.nome}`);
  }
  async function nfceControlar(idx) {
    const it = st.itens[idx], r = it && it.ignorado;
    if (!r) return;
    const ncm = regraNcm(it), antes = st.itens.filter((i) => i.ignorado);
    // Saem todas as regras que pegam o item (a do produto e a do NCM): com uma sobrando, ele voltava ignorado
    try { await gravarIgnorar((S.settings.nfce_ignorar || []).filter((x) => x !== r && !regraNf(it, [x]))); } catch (er) { toast(er.message || "Não consegui gravar."); return; }
    it.ignorado = ""; it.ok = true;
    pintar();
    const li = $(`[data-nfce-li="${idx}"]`, corpo);
    if (li) li.scrollIntoView({ block: "nearest" });
    toast(`Voltou a controlar: ${ncm ? ncmQtd(ncm, antes.filter((i) => !i.ignorado).length) : it.nome}`);
  }
  // as Pendentes de lançamento, no começo; quando mudam, só elas são redesenhadas (o campo do link fica como está) e o grupo
  // aberto continua aberto
  const pendHtml = () => {
    const ns = notasLancar();
    return ns.length ? `<details class="aviso-det nfce-pend">
            <summary>${ic("alert", "sm")}<span class="av-t">Pendentes de lançamento</span><span class="av-n">${plural(ns.length, "nota", "notas")}</span><svg class="av-ch" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 9l6 6 6-6"/></svg></summary>
            <ul class="nfce-pend-l">${ns.map((p) => `<li class="nfce-pend-i">
              <button type="button" class="nfce-pend-go" data-nfce="abrir-pend" data-v="${esc(p.chave)}"${st.ocupado ? " disabled" : ""}>
                <span class="nfce-pend-t"><b>${esc(p.emitente)}</b><small>${[p.data, notaQtd(p), p.falta_gasto && notaGasto(p).replace(/^./, (c) => c.toLowerCase())].filter(Boolean).map(esc).join(" · ")}</small></span>
                <strong class="nfce-pend-v">${esc(money(p.total))}</strong>
              </button>
              <button type="button" class="btn ghost icon nfce-pend-x" data-nfce="disp-pend" data-v="${esc(p.chave)}" tabindex="-1" aria-label="Dispensar ${esc(p.emitente)}" title="Dispensar">${ic("close", "sm")}</button>
            </li>`).join("")}</ul>
          </details>` : "";
  };
  setNotasJanela(() => {
    if (st.passo !== "inicio") return;
    const velho = $(".nfce-pend", corpo), aberto = !!velho && velho.open;
    if (velho) velho.remove();
    corpo.insertAdjacentHTML("beforeend", pendHtml());
    const novo = $(".nfce-pend", corpo);
    if (novo) novo.open = aberto;
  });
  function pintar() {
    const errH = st.erro ? `<div class="nfce-alert erro">${ic("alert", "sm")}<span>${esc(st.erro)}</span></div>` : "";
    const infoH = st.info ? `<div class="nfce-alert ok">${ic("check", "sm")}<span>${esc(st.info)}</span></div>` : "";
    const podeChrome = !!(st.chrome.disponivel && st.chrome.ligado && st.chrome.tela);
    entry.dlg.classList.toggle("wide", st.passo === "chrome" || st.passo === "revisar");
    if (btVoltarH) btVoltarH.hidden = st.passo === "inicio";
    pe.innerHTML = "";
    ovSync();

    if (st.passo === "chrome") {
      let wrap = $(".nfce-chrome-wrap", corpo);
      const ehNfe = st.modelo === "55";
      if (!wrap) {
        corpo.innerHTML = `<div class="nfce-chrome-topo">
              <p class="nfce-help">${ehNfe
              ? "Cole a chave no portal, confirme que não é robô, abra <b>Produtos e Serviços</b> e toque em <b>Ler nota aberta</b>."
              : "Confirme a tela no Chrome virtual se pedir. Quando os itens aparecerem, toque em <b>Ler nota aberta</b>."}</p>
              ${st.chave ? `<div class="nfce-chave-row"><input class="input nfce-chave" type="text" readonly value="${esc(st.chave)}" aria-label="Chave de acesso da nota"><button type="button" class="btn" data-nfce="copiar-chave">${ic("copy", "sm")}Copiar chave</button></div>` : ""}
              <div class="nfce-acoes-topo">
                <button type="button" class="btn primary" data-nfce="ler-chrome">${ic("check", "sm")}Ler nota aberta</button>
              </div>
              <div class="nfce-msg"></div>
            </div>
            <div class="nfce-chrome-wrap"></div>`;
        wrap = $(".nfce-chrome-wrap", corpo);
      }
      $(".nfce-msg", corpo).innerHTML = errH + (st.ocupado ? `<p class="nfce-busy">${esc(st.ocupado)}</p>` : "");
      const btLer = $('[data-nfce="ler-chrome"]', corpo);
      if (btLer) btLer.disabled = !st.chrome.pronto || !!st.ocupado;
      let ifr = $("iframe", wrap);
      if (st.chrome.pronto && st.chrome.tela) {
        if (!ifr) {
          wrap.innerHTML = "";
          ifr = document.createElement("iframe");
          ifr.src = `${st.chrome.tela}/chrome/?embed=1`;
          ifr.title = "Chrome virtual: nota fiscal";
          ifr.setAttribute("allow", "autoplay; fullscreen; clipboard-read; clipboard-write");
          wrap.appendChild(ifr);
          st.chromeObs = seguirTamanho(ifr, (t) => API.post("api/nfce/tela", t), 350);
        }
      } else if (!$(".nfce-carrega", wrap)) {
        wrap.innerHTML = `<div class="nfce-carrega"><span class="spin"></span><div><b>Ligando o Chrome virtual…</b><small>Leva alguns segundos na primeira vez.</small></div></div>`;
      }
      return;
    }

    pararChrome();
    if (st.passo === "inicio") {
      corpo.innerHTML = `${errH}${infoH}
          ${st.qrAtivo ? `<div class="nfce-qr-box"><video id="nfce-qr-vid" playsinline muted autoplay></video>
            <button type="button" class="btn" data-nfce="qr-parar">${ic("close", "sm")}Fechar câmera</button></div>` : ""}
          <div class="field"><label for="nfce-url">Link do QR Code ou os 44 números da nota</label>
            <input id="nfce-url" class="input" type="text" autocomplete="off" spellcheck="false" placeholder="Cole aqui" value="${esc(st.url)}"></div>
          <div class="nfce-bts" data-sc-grade>
            ${podeChrome ? `<button type="button" class="btn primary nfce-bt-pri" data-nfce="ir-chrome"${st.ocupado ? " disabled" : ""}>${ic("external", "sm")}Abrir a nota</button>` : ""}
            <button type="button" class="btn" data-nfce="qr"${st.ocupado ? " disabled" : ""}>${ic("scan", "sm")}Ler QR / código de barras</button>
            <label class="btn nfce-arq-lbl">${ic("upload", "sm")}Importar XML / HTML<input type="file" id="nfce-arq" accept=".xml,.html,.htm,text/xml,application/xml,text/html" hidden></label>
          </div>
          ${podeChrome ? "" : `<p class="nfce-help">Para abrir a nota direto aqui, ligue o <b>CorrerIA</b> em Configurações › Integrações e o <b>Chrome virtual</b> no CorrerIA.</p>`}
          ${st.ocupado ? `<p class="nfce-busy"><span class="spin"></span>${esc(st.ocupado)}</p>` : ""}
          ${pendHtml()}`;
      iconesCampos(corpo);
      if (st.qrAtivo && st.qrStream) {
        const vid = $("#nfce-qr-vid", entry.dlg);
        if (vid && vid.srcObject !== st.qrStream) { vid.srcObject = st.qrStream; vid.play().catch(() => {}); }
      }
      return;
    }

    if (st.passo === "revisar" && st.nota) {
      const n = st.nota, sel = st.itens.filter((i) => i.ok && i.nome.trim()), nIt = sel.filter((i) => i.destino === "item").length;
      const jaEntrou = n.lancado_inventario && !st.soGasto ? new Date(n.lancado_inventario.em * 1000).toLocaleDateString("pt-BR") : "";
      verCasa();
      const g0 = $(".nfce-ign-grupo", corpo);  // O Ignorados como a pessoa deixou
      if (g0) st.ignAberto = !g0.classList.contains("shut");
      const nIgn = st.itens.filter((i) => i.ignorado).length;
      // O Quando repor era uma caixa de seleção; o botão, no mesmo lugar, abre as escolhas embaixo da linha (uma de cada vez), com o Outro no fim: o
      // número e a unidade
      const durOps = (it, idx) => {
        const outro = durLivre(it), [n, un] = outro && it.durOutro ? [it.durN, it.durU] : durPartes(it.dur);
        const bt = (a, v, on, icone, t) => `<button type="button" class="chip" data-nfce="${a}" data-v="${idx}" data-d="${v}" aria-pressed="${on}">${icTxt(icone, t)}</button>`;
        return `<div class="nfce-dur-ops"><div class="chips colunas" role="group" aria-label="${esc(`Quando repor ${it.nome}`)}">${bt("dur-pronta", "", !outro && !it.dur, "close", "Sem duração")}${DURS.map(([d, t]) => bt("dur-pronta", d, !outro && Number(it.dur) === d, "calendar", t)).join("")}${bt("dur-pronta", "outro", outro, "edit", "Outro")}</div>
            ${outro ? `<div class="sub-box dur-outra"><div class="vp-outro"><span aria-hidden="true">Em</span><input type="text" class="input" inputmode="numeric" maxlength="4" autocomplete="off" enterkeyhint="done" data-nfce-durn="${idx}" value="${esc(n)}" placeholder="Ex.: 45" aria-label="Em quanto tempo repor"></div>
              <div class="chips colunas" role="group" aria-label="Unidade">${[[1, "dias"], [7, "semanas"], [30, "meses"], [365, "anos"]].map(([k, t]) => bt("dur-un", k, k === +un, "calendar", t)).join("")}</div>
              <p class="err" role="alert" hidden>De 1 dia a 10 anos.</p></div>` : ""}</div>`;
      };
      // As duas escolhas do Ignorar de um item com o NCM, embaixo dos três botões
      const ignOps = (it, idx, ncm) => { const n = doNcm(ncm);
        return `<div class="nfce-dur-ops nfce-ign-ops"><div class="pick-grid" role="group" aria-label="${esc(`Ignorar ${it.nome}`)}"><button type="button" class="pk" data-nfce="ign-so" data-v="${idx}">${ic("tag", "sm")}<span>Só&nbsp;este&nbsp;produto</span></button><button type="button" class="pk" data-nfce="ign-ncm" data-v="${idx}">${ic("receipt", "sm")}<span>Todo&nbsp;o&nbsp;NCM ${ncmTxt(ncm)}</span></button></div>
            <p class="help">NCM é o código do tipo de produto. Nesta nota, ${n > 1 ? `${n} itens têm esse` : "só este item tem esse"}.</p></div>`; };
      const linhaNf = (it, idx) => {
        const repor = it.destino === "consumivel" && consOn() && !it.ignorado, tem = temDe(it), ren = renovaDe(it), semRepor = !!durNum((ren || {}).dur);
        const ncm = it.ignorado ? "" : ncmDe(it), pego = regraNcm(it);
        return `<li class="nfce-li${it.ok ? "" : " off"}${consOn() && itensOn() ? " tres" : ""}" data-nfce-li="${idx}">
            <label class="nfce-ck"><input type="checkbox" class="nfce-chk" data-nfce-chk="${idx}"${it.ok ? " checked" : ""} aria-label="Selecionar ${esc(it.nome)}"><span class="pk" aria-hidden="true">${ic("check", "sm")}</span></label>
            <textarea class="input grow nfce-nome" rows="1" maxlength="200" enterkeyhint="done" data-nfce-nome="${idx}" aria-label="Nome do item">${esc(it.nome)}</textarea>
            ${/* Logo embaixo do nome */ ""}
            <span class="nfce-info">${it.foto && it.ean ? `<img class="nfce-foto" src="api/nfce/foto?ean=${esc(it.ean)}" alt="" width="40" height="40" loading="lazy" decoding="async">` : ""}
            <small class="nfce-meta">${esc(String(it.qtd).replace(".", ","))} ${esc(it.un)}${it.valor ? ` · ${esc(money(it.valor))}` : ""}${it.ean_achado ? ` · <span class="nfce-tag ean">Código de barras ✓</span>` : it.ia_achado ? ` · <span class="nfce-tag ia">IA ✓</span>` : it.ean ? ` · Código ${esc(it.ean)}` : ""}${it.entrou ? ` · <span class="nfce-tag fora">Já entrou</span>` : ""}${pego ? ` · <span class="nfce-tag fora">NCM ${esc(ncmTxt(pego))}</span>` : ""}</small></span>
            ${/* As duas opções lado a lado, a do item marcada */ ""}
            ${/* O Ignorar ao lado, do mesmo tamanho; marcado, o item está no Nunca controlar */ ""}
            <span class="pick-grid nfce-dest-seg" role="group" aria-label="${esc(`Destino de ${it.nome}`)}">${[...(consOn() ? [["consumivel", "drop", "Consumível"]] : []), ...(itensOn() ? [["item", "package", "Item"]] : []), ["ignorar", "ban", "Ignorar"]]
            .map(([d, i2, t]) => { const on = it.ignorado ? d === "ignorar" : d !== "ignorar" && (it.destino === "item" ? "item" : "consumivel") === d;
              return `<button type="button" class="pk nfce-dest${on ? " on" : ""}" data-nfce="${d === "ignorar" ? "ignorar" : "dest"}" data-v="${idx}" data-d="${d}" aria-pressed="${on}"${d === "ignorar" && ncm ? ` aria-expanded="${st.ignOps === idx}"` : ""}>${ic(i2, "sm")}<span>${t}</span></button>`; }).join("")}</span>
            ${ncm && st.ignOps === idx ? ignOps(it, idx, ncm) : ""}
            ${/* o Quando repor é um botão de escolha como os três de cima ("devem ficar no mesmo padrão"), na largura toda deles */
          repor ? `<div class="pick-grid nfce-sub"><label class="check sw-linha nfce-tem"${tem ? "" : " hidden"}><span>${esc(temTxt(it, tem))}</span><span class="switch"><input type="checkbox" role="switch" switch data-nfce-renovar="${idx}"${it.renovar !== false ? " checked" : ""}><span class="track" aria-hidden="true"></span></span></label>
            <button type="button" class="pk nfce-dur" data-nfce="dur" data-v="${idx}" aria-expanded="${st.durAberto === idx}" aria-label="${esc(durRotulo(it))}"${semRepor ? " hidden" : ""}>${ic("clock", "sm")}<span>${esc(durNome(it))}</span>${ic("chev", "sm seta")}</button></div>` : ""}
            ${st.durAberto === idx && repor && !semRepor ? durOps(it, idx) : ""}
          </li>`;
      };
      const temPendente = st.itens.some((i) => !i.ean_achado && !i.ia_achado);
      const podeIdentificar = temPendente && (st.iaOn || st.itens.some((i) => i.ean && !i.ean_achado));
      corpo.innerHTML = `${errH}${infoH}
          ${jaEntrou ? `<div class="nfce-alert">${ic("alert", "sm")}<span>Esta nota já entrou em ${jaEntrou}. Marque só o que faltou.</span></div>` : ""}
          <div class="nfce-resumo">
            <div><b>${esc(n.emitente)}</b><small>${[n.data, `${st.itens.length} ${st.itens.length === 1 ? "item" : "itens"}`, n.cnpj].filter(Boolean).map(esc).join(" · ")}</small></div>
            <strong class="nfce-tot">${esc(money(n.total))}</strong>
          </div>
          ${/* O Cômodo em botões (o pick-grid do Catalogar) e ele e os Itens da nota fecham pelo título, com o Abrir tudo e o Fechar tudo no alto */
        nIt > 0 ? `<div class="field nfce-comodo"><span class="lbl" id="nfce-room-l">Cômodo para os itens da casa</span>${st.comodos.length
          ? `<div class="pick-grid" role="group" aria-labelledby="nfce-room-l">${st.comodos.map((c) => { const p = roomPk(c.id); return `<button type="button" class="pk${c.id === st.room ? " on" : ""}${p.cls}" data-nfce="room" data-v="${esc(c.id)}" aria-pressed="${c.id === st.room}"${p.attr}>${p.ico}<span>${esc(c.name)}</span></button>`; }).join("")}</div>`
          : '<p class="muted">Nenhum cômodo</p>'}</div>` : ""}
          <div class="field dobravel nfce-itens" data-val-fixo="${plural(sel.length, "marcado", "marcados")}"><span class="lbl">${oti("package")}Itens da nota</span>
          <div class="nfce-barra">
            <button type="button" class="btn" data-nfce="marcar" data-v="1">${ic("check", "sm")}Marcar todos</button>
            <button type="button" class="btn" data-nfce="marcar" data-v="0">${ic("close", "sm")}Desmarcar todos</button>
            ${consOn() ? `<button type="button" class="btn" data-nfce="dest-todos" data-v="consumivel">${ic("drop", "sm")}Todos consumíveis</button>` : ""}
            ${itensOn() ? `<button type="button" class="btn" data-nfce="dest-todos" data-v="item">${ic("package", "sm")}Todos itens</button>` : ""}
            ${podeIdentificar ? `<button type="button" class="btn nfce-id-bt" data-nfce="identificar"${st.ocupado ? " disabled" : ""}>${ic("spark", "sm")}Completar nomes</button>` : ""}
          </div>
          ${st.ocupado ? `<p class="nfce-busy"><span class="spin"></span>${esc(st.ocupado)}</p>` : ""}
          <ul class="nfce-lista">${st.itens.map((it, idx) => (it.ignorado ? "" : linhaNf(it, idx))).join("")}</ul>
          ${/* Os do Nunca controlar no fim, num grupo fechado de início; fechado, quantos */
        nIgn ? `<div class="field dobravel nfce-ign-grupo${st.ignAberto ? "" : " shut"}" data-lembra="nao" data-val-fixo="${nIgn} ${nIgn === 1 ? "item" : "itens"}"><span class="lbl">${oti("ban")}Ignorados</span>
            <ul class="nfce-lista">${st.itens.map((it, idx) => (it.ignorado ? linhaNf(it, idx) : "")).join("")}</ul></div>` : ""}</div>`;
      pe.innerHTML = `<button type="button" class="btn" data-nfce="voltar">${ic("receipt", "sm")}Ler outra nota</button>
            ${st.gerencia.ligado
            ? `<button type="button" class="btn primary" data-nfce="ir-fin"${!sel.length || st.ocupado ? " disabled" : ""}>${ic("chev", "sm")}Prosseguir</button>`
            : `<button type="button" class="btn primary" data-nfce="salvar"${!sel.length || st.ocupado ? " disabled" : ""}>${ic("check", "sm")}<span>${esc(st.ocupado || textoAdicionar())}</span></button>`}`;
      iconesCampos(corpo);
      dobrarCampos(entry.dlg);
      // A foto que não baixou some (nada de imagem quebrada); sem ela, o Adicionar também não leva
      corpo.querySelectorAll("img.nfce-foto").forEach((im) => {
        const tira = () => { const it = st.itens.find((x) => x.ean && im.src.endsWith(`ean=${encodeURIComponent(x.ean)}`)); if (it) it.foto = false; im.remove(); };
        if (im.complete && !im.naturalWidth) tira(); else im.addEventListener("error", tira, { once: true });
      });
      return;
    }

    if (st.passo === "financeiro" && st.nota) {
      const n = st.nota, g = st.ger, sel = st.itens.filter((i) => i.ok && i.nome.trim());
      const nCons = sel.filter((i) => i.destino === "consumivel").length, nIt = sel.filter((i) => i.destino === "item").length;
      const partesSel = [];
      if (nCons) partesSel.push(`${nCons} ${nCons === 1 ? "consumível" : "consumíveis"}`);
      if (nIt) partesSel.push(`${nIt} ${nIt === 1 ? "item" : "itens"}`);
      const contas = st.gerencia.contas || [], cats = catsGasto();
      const valNum = parseValorGer(g.valor);
      const pagNota = (n.pagamento && n.pagamento.rotulo) || "";
      const jaLanc = n.lancado_gerencia && n.lancado_gerencia.resumo;
      // A Conta, a Categoria e as Parcelas em botões (o pick-grid do Cômodo), não em caixa de seleção: com a cor do GerencIA, o pontinho na cor no
      // lugar do ícone e, marcado, o fundo na cor (como as listas do ResolvIA); sem cor, como antes
      const pk = (a, v, on, icone, txt, cor = "") => {
        const c = /^#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?$/.test(String(cor || "")) ? cor : "";
        return `<button type="button" class="pk${on ? " on" : ""}${c ? " pk-cor" : ""}" data-nfce="${a}" data-v="${esc(v)}" aria-pressed="${on}"${c ? ` style="--c:${c}"` : ""}>${c ? '<span class="dot" aria-hidden="true"></span>' : ic(icone, "sm")}<span>${esc(txt)}</span></button>`;
      };
      const grade = (id, rot, botoes, vazio) => `<div class="field"><span class="lbl" id="${id}-l">${rot}</span>${botoes.length
        ? `<div class="pick-grid" role="group" aria-labelledby="${id}-l">${botoes.join("")}</div>` : `<p class="muted">${vazio}</p>`}</div>`;
      // O Outro, com a quantidade num campo (de 1 a 120, como o servidor guarda) e quanto fica cada parcela embaixo
      const parcOutro = !!g.parcOutro || Number(g.parcelas) > 12;
      const parcTxt = (p) => (valNum > 0 && p > 0 ? `${p}x de ${money(valNum / p)}` : "");
      const parcBts = [...Array.from({ length: 12 }, (_, k) => k + 1).map((p) =>
        pk("ger-parc", p, !parcOutro && Number(g.parcelas) === p, "receipt", p === 1 ? "1x (à vista)" : (parcTxt(p) || `${p}x`))),
        pk("ger-parc", "outro", parcOutro, "edit", "Outro")];
      // O campo dos outros (.input, 50 px), sem as setas do navegador, na casa da grade ao lado do Outro (o nome vem do aria-label: o Outro já diz o
      // que é), com o «18x de R$ …» logo embaixo
      const parcCampo = parcOutro ? `<div class="nfce-parc-n"><input id="nfce-ger-parc-n" class="input" type="text" inputmode="numeric" pattern="[0-9]*" maxlength="3" autocomplete="off" enterkeyhint="done" aria-label="Quantas parcelas" value="${esc(String(Number(g.parcelas) || 1))}">
          <small class="muted" id="nfce-ger-parc-v" aria-live="polite">${esc(parcTxt(Number(g.parcelas) || 1))}</small></div>` : "";
      const txtConfirmar = st.soGasto ? "Lançar no GerencIA" : g.ativo ? "Adicionar e lançar no GerencIA" : "Adicionar só no InventarIA";
      corpo.innerHTML = `${errH}${infoH}
          ${st.soGasto ? `<div class="nfce-alert">${ic("alert", "sm")}<span>Os itens desta nota já entraram no InventarIA. ${n.gasto_duvida ? "Confira no GerencIA se o gasto entrou antes de lançar de novo." : "Falta o gasto no GerencIA."}</span></div>` : ""}
          <div class="nfce-resumo">
            <div><b>${esc(n.emitente)}</b><small>${[n.data, st.soGasto ? plural(st.itens.length, "item", "itens") : partesSel.join(" e ")].filter(Boolean).map(esc).join(" · ")}</small></div>
            <strong class="nfce-tot">${esc(money(n.total))}</strong>
          </div>
          <div class="nfce-ger${g.ativo ? " on" : ""}">
            <label class="nfce-ger-h" for="nfce-ger-on">
              <span class="nfce-ger-t">${ic("wallet", "sm")}<b>Lançar gasto no GerencIA</b>${jaLanc ? `<span class="nfce-tag ean">Já lançado</span>` : pagNota ? `<span class="nfce-ger-sub">${esc(pagNota)}</span>` : ""}</span>
              <span class="switch"${st.soGasto ? " hidden" : ""}><input type="checkbox" role="switch" switch id="nfce-ger-on"${g.ativo ? " checked" : ""}><span class="track" aria-hidden="true"></span></span>
            </label>
            ${st.soGasto && !g.ativo ? (st.estadoOk ? `<p class="nfce-help">O GerencIA não respondeu. Veja se ele e o CorrerIA estão ligados e abra a nota de novo.</p>`
            : `<p class="nfce-busy"><span class="spin"></span>Buscando as contas do GerencIA…</p>`) : ""}
            ${jaLanc && !g.ativo ? `<p class="nfce-help">Esta nota já foi lançada no GerencIA (${esc(jaLanc)}). Ligue acima só se quiser lançar de novo.</p>` : ""}
            ${g.ativo ? `<div class="nfce-ger-body">
              <div class="nfce-ger-row">
                <div class="field"><label for="nfce-ger-desc">Descrição</label><input id="nfce-ger-desc" class="input" type="text" maxlength="120" value="${esc(g.descricao)}"></div>
                <div class="field"><label for="nfce-ger-val">Valor (R$)</label><input id="nfce-ger-val" class="input" type="text" inputmode="decimal" value="${esc(g.valor)}"></div>
              </div>
              <div class="pick-grid nfce-ger-forma" role="group" aria-label="Forma de pagamento">
                ${pk("ger-forma", "vista", !g.cartao, "wallet", "À vista / PIX / Débito")}
                ${pk("ger-forma", "credito", g.cartao, "receipt", "Cartão de crédito")}
              </div>
              ${grade("nfce-ger-conta", g.cartao ? "Cartão" : "Conta / banco", contasDaForma(contas, g.cartao).map((c) => pk("ger-conta", c.id, c.id === g.conta, g.cartao ? "receipt" : "wallet", c.nome, c.cor)),
              g.cartao ? "Nenhum cartão de crédito no GerencIA." : "Nenhuma conta para à vista, PIX ou débito no GerencIA.")}
              ${separado() ? separadoH(pk) : grade("nfce-ger-cat", "Categoria", cats.map((c) => pk("ger-cat", c.id, c.id === g.categoria, "tag", c.nome, c.cor)), "Sem categoria no GerencIA")}
              ${g.cartao ? grade("nfce-ger-parc", "Parcelas", parcCampo ? [...parcBts, parcCampo] : parcBts, "") : ""}
            </div>` : ""}
          </div>
          ${st.ocupado ? `<p class="nfce-busy"><span class="spin"></span>${esc(st.ocupado)}</p>` : ""}`;
      pe.innerHTML = `${st.soGasto ? `<button type="button" class="btn" data-nfce="disp-gasto"${st.ocupado ? " disabled" : ""}>${ic("close", "sm")}Dispensar</button>`
            : `<button type="button" class="btn" data-nfce="voltar-passo"${st.ocupado ? " disabled" : ""}>${ic("back", "sm")}Voltar aos itens</button>`}
            <button type="button" class="btn primary" data-nfce="salvar"${st.ocupado || (st.soGasto && !g.ativo) || (g.ativo && separado() && !st.sepOk) ? " disabled" : ""}>${ic("check", "sm")}${esc(st.ocupado || txtConfirmar)}</button>`;
      iconesCampos(corpo);
      dobrarCampos(entry.dlg);  // A Conta, a Categoria e as Parcelas fecham pelo título
      return;
    }

    if (st.passo === "feito" && st.resultado) {
      const r = st.resultado, partes = [];
      const nomeCom = (st.comodos.find((c) => c.id === st.room) || {}).name || "";
      if (r.consumiveis) partes.push(`${r.consumiveis} ${r.consumiveis === 1 ? "consumível" : "consumíveis"}`);
      if (r.itens) partes.push(`${r.itens} ${r.itens === 1 ? "item" : "itens"}${nomeCom ? ` em ${nomeCom}` : ""}`);
      const ren = r.renovados ? plural(r.renovados, "consumível", "consumíveis") : "";
      corpo.innerHTML = `${partes.length || ren ? `<div class="nfce-alert ok">${ic("check", "sm")}<span>${partes.length ? `Adicionados no InventarIA: <b>${esc(partes.join(" e "))}</b>.` : ""}${ren ? ` Renovados: <b>${ren}</b>.` : ""}</span></div>` : ""}
          ${st.erro ? `<div class="nfce-alert erro">${ic("alert", "sm")}<span>${esc(st.erro)}</span></div>` : ""}
          ${r.gerencia_ok ? `<div class="nfce-alert ok">${ic("wallet", "sm")}<span>Gasto lançado no GerencIA: <b>${esc(r.gerencia_resumo || "Lançado")}</b>.${(r.gerencia_partes || []).length > 1
          ? r.gerencia_partes.map((x) => `<span class="nfce-sep-foi">${esc(sepNome(x.categoria))} <b>${esc(money(x.valor))}</b></span>`).join("") : ""}</span></div>${
          r.gerencia_compra ? `<button type="button" class="btn nfce-lista-bt" data-nfce="gasto-desfazer"${st.desfaz ? " disabled" : ""}>${ic("history", "sm")}${st.desfaz ? "Desfazendo…" : "Desfazer o gasto"}</button>` : ""}` : ""}
          ${r.gerencia_erro ? `<div class="nfce-alert erro">${ic("alert", "sm")}<span>${r.gerencia_duvida ? "Os itens entraram." : "Os itens entraram, mas o gasto não."} ${esc(r.gerencia_erro)}${
          notasLancar().some((p) => p.falta_gasto && p.chave === st.nota.chave) ? " A nota continua em Pendentes de lançamento." : ""}</span></div>` : ""}
          ${listaH()}`;
      pe.innerHTML = `<button type="button" class="btn" data-nfce="voltar">${ic("receipt", "sm")}Ler outra nota</button>
            <button type="button" class="btn primary" data-nfce="fechar">${ic("check", "sm")}Concluir</button>`;
    }
  }

  entry.dlg.addEventListener("click", (e) => {
    const b = e.target.closest("[data-nfce]");
    if (!b) return;
    const a = b.dataset.nfce;
    if (a === "fechar") { requestClose(entry); return; }
    if (/^(marcar|dest|dest-todos|dur-pronta|dur-un|room|ger-.+|sep-cat)$/.test(a)) st.mexeu = true;
    if (a === "ir-chrome") { abrirNoChrome(($("#nfce-url", entry.dlg) || {}).value); return; }
    if (a === "abrir-pend") { abrirNoChrome(b.dataset.v, true); return; }
    if (a === "disp-pend") { dispensarNota(b.dataset.v); return; }
    if (a === "disp-gasto") { const ch = st.nota.chave || st.chave; finalizeThen(entry, () => dispensarNota(ch)); return; }
    if (a === "qr") { iniciarQr(); return; }
    if (a === "qr-parar") { pararQr(); pintar(); return; }
    if (a === "ler-chrome") { lerChrome(); return; }
    if (a === "copiar-chave" && st.chave) {
      if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(st.chave).then(() => toast("Chave copiada")).catch(() => toast("Não consegui copiar"));
      return;
    }
    if (a === "identificar") { completarNomes(); return; }
    if (a === "ir-fin") { prosseguirFinanceiro(); return; }
    if (a === "salvar") { salvar(); return; }
    if (a === "lista-ver") { verLista(); return; }
    if (a === "lista-comprei") { marcarLista(); return; }
    if (a === "lista-desfazer") { desfazerLista(); return; }
    if (a === "lista-qual") {  // o botão que põe também tira
      const x = st.lista.duvidas[Number(b.dataset.v)];
      x.sel = x.sel === b.dataset.d ? "" : b.dataset.d;
      pintarParado(`[data-nfce="lista-qual"][data-v="${b.dataset.v}"]`);
      return;
    }
    if (a === "voltar-passo") { voltarPasso(); return; }
    if (a === "voltar") { voltarInicio(); return; }
    // O que foi tocado fica no mesmo lugar da tela (o Cômodo do alto aparece e some com os itens da casa, e o Quando repor também)
    if (a === "marcar") { const v = b.dataset.v === "1"; st.itens.forEach((i) => { i.ok = v && !i.ignorado; }); pintarParado(".nfce-barra"); return; }
    if (a === "dest-todos") { const v = b.dataset.v === "item" ? "item" : "consumivel"; st.itens.forEach((i) => { i.destino = v; }); pintarParado(".nfce-barra"); return; }
    if (a === "dest") {
      const idx = Number(b.dataset.v), it = st.itens[idx];
      if (!it) return;
      it.destino = b.dataset.d === "item" ? "item" : "consumivel";
      if (st.ignOps === idx) st.ignOps = -1;
      if (it.ignorado) { nfceControlar(idx); return; }  // O botão que põe também tira
      pintarParado(`[data-nfce-li="${idx}"]`);
      return;
    }
    if (a === "dur" || a === "dur-pronta" || a === "dur-un") {  // O Quando repor
      const idx = Number(b.dataset.v), it = st.itens[idx], d = b.dataset.d;
      if (!it) return;
      let foco = ".nfce-dur";
      if (a === "dur") { st.durAberto = st.durAberto === idx ? -1 : idx; st.ignOps = -1; }
      else if (a === "dur-un") { if (!it.durOutro) { it.durOutro = true; it.durN = durPartes(it.dur)[0]; } it.durU = Number(d); durConta(it); foco = `[data-nfce="dur-un"][data-d="${d}"]`; }
      else if (d === "outro") { if (!it.durOutro) { [it.durN, it.durU] = durPartes(it.dur); it.durOutro = true; } foco = "[data-nfce-durn]"; }
      else { it.dur = Number(d) || 0; it.durOutro = false; st.durAberto = -1; }
      pintarParado(`[data-nfce-li="${idx}"]`);
      $(`[data-nfce-li="${idx}"] ${foco}`, corpo)?.focus({ preventScroll: true });
      return;
    }
    if (a === "ignorar") {  // Com o NCM, abre as duas escolhas (uma linha aberta de cada vez); sem ele, um toque só
      const idx = Number(b.dataset.v), it = st.itens[idx];
      if (!it || it.ignorado) return;
      if (!ncmDe(it)) { nfceIgnorarItem(idx); return; }
      st.ignOps = st.ignOps === idx ? -1 : idx;
      st.durAberto = -1;
      pintarParado(`[data-nfce-li="${idx}"]`);
      $(`[data-nfce-li="${idx}"] .nfce-dest[data-d="ignorar"]`, corpo)?.focus({ preventScroll: true });
      return;
    }
    if (a === "ign-so" || a === "ign-ncm") { const idx = Number(b.dataset.v); nfceIgnorarItem(idx, a === "ign-ncm" ? ncmDe(st.itens[idx]) : ""); return; }
    if (a === "gasto-desfazer") { desfazerGasto(); return; }
    if (a.startsWith("sep-")) { // As categorias do gasto: abre uma por vez, e dentro dela uma troca por vez
      const v = b.dataset.v, doGrupo = () => gruposSep().find((x) => x.cat === st.sepAberto) || { itens: [] };
      const grupo = () => `[data-nfce="sep-grupo"][data-v="${st.sepAberto}"]`;
      let foco = grupo();
      if (a === "sep-grupo") {
        st.sepAberto = st.sepAberto === v ? null : v;
        const so = doGrupo().itens;
        st.sepTroca = so.length === 1 ? so[0] : null; // um produto só: as categorias já aparecem
        foco = `[data-nfce="sep-grupo"][data-v="${v}"]`;
      } else if (a === "sep-todos") { st.sepTroca = st.sepTroca === "todos" ? null : "todos"; foco = '[data-nfce="sep-todos"]'; }
      else if (a === "sep-item") { st.sepTroca = st.sepTroca === Number(v) ? null : Number(v); foco = `[data-nfce="sep-item"][data-v="${v}"]`; }
      else {
        (st.sepTroca === "todos" ? doGrupo().itens : [st.sepTroca]).forEach((k) => { st.itens[k].sep = v; st.itens[k].sepEu = true; });
        st.sepTroca = null;
        if (!doGrupo().itens.length) { st.sepAberto = null; foco = `[data-nfce="sep-grupo"][data-v="${v}"]`; }
      }
      pintarParado(foco);
      $(foco, corpo)?.focus({ preventScroll: true });
      return;
    }
    if (a === "ger-conta") { st.ger.conta = b.dataset.v; pintar(); return; }
    if (a === "ger-cat") { st.ger.categoria = b.dataset.v; pintar(); return; }
    if (a === "ger-parc") {
      if (b.dataset.v === "outro") st.ger.parcOutro = true;  // A quantidade de agora fica no campo, para mudar
      else { st.ger.parcOutro = false; st.ger.parcelas = Math.max(1, Number(b.dataset.v) || 1); }
      pintar(); return;
    }
    if (a === "room") { st.room = b.dataset.v; pintar(); return; }  // O Cômodo em botões
    if (a === "ger-forma") {
      const cred = b.dataset.v === "credito";
      st.ger.cartao = cred;
      if (!cred) { st.ger.parcelas = 1; st.ger.parcOutro = false; }
      const daForma = contasDaForma(st.gerencia.contas, cred);
      if (!daForma.some((c) => c.id === st.ger.conta)) st.ger.conta = (daForma[0] || {}).id || "";
      pintar();
    }
  });
  entry.dlg.addEventListener("input", (e) => {
    if (e.target.id === "nfce-url") { st.url = e.target.value; return; }
    st.mexeu = true;
    if (e.target.id === "nfce-ger-desc") { st.ger.descricao = e.target.value; return; }
    if (e.target.id === "nfce-ger-val") {
      st.ger.valor = e.target.value;
      const l = $(".nfce-sep", corpo); // O total de cada categoria acompanha, sem redesenhar o campo
      if (l) for (const x of gruposSep()) { const b = $(`[data-nfce="sep-grupo"][data-v="${x.cat}"]`, l); $(".val", b).textContent = money(x.cents / 100); $(".nm", b).textContent = sepQtd(x); }
      return;
    }
    if (e.target.id === "nfce-ger-parc-n") {  // O Outro das Parcelas, sem redesenhar (o cursor fica no campo)
      if (/\D/.test(e.target.value)) e.target.value = e.target.value.replace(/\D+/g, "");  // Só os números
      const n = Math.min(120, Math.max(1, Math.round(Number(e.target.value) || 0)));
      if (!e.target.value.trim() || !Number(e.target.value)) return;
      st.ger.parcelas = n;
      const v = parseValorGer(st.ger.valor), out = entry.dlg.querySelector("#nfce-ger-parc-v");
      if (out) out.textContent = v > 0 ? `${n}x de ${money(v / n)}` : "";
      return;
    }
    if (e.target.dataset.nfceNome != null) { const i = Number(e.target.dataset.nfceNome), it = st.itens[i]; if (it) { it.nome = e.target.value; conferirTem(i); } }
    if (e.target.dataset.nfceDurn != null) {  // O número do Outro, sem redesenhar (o cursor fica no campo)
      const t = e.target, it = st.itens[Number(t.dataset.nfceDurn)], b = $(".nfce-dur", t.closest(".nfce-li"));
      if (/\D/.test(t.value)) t.value = t.value.replace(/\D+/g, "");
      if (!it) return;
      if (!it.durOutro) { it.durOutro = true; it.durU = durPartes(it.dur)[1]; }
      it.durN = t.value; durConta(it);
      $("span", b).textContent = durNome(it); b.setAttribute("aria-label", durRotulo(it));
      $(".err", t.closest(".sub-box")).hidden = true;
    }
  });
  entry.dlg.addEventListener("change", (e) => {
    if (e.target.id === "nfce-arq") { const f = e.target.files && e.target.files[0]; e.target.value = ""; if (f) lerArquivo(f); return; }
    if (e.target.id !== "nfce-url") st.mexeu = true;
    if (e.target.id === "nfce-ger-on") { st.ger.ativo = e.target.checked; pintar(); return; }
    if (e.target.dataset.nfceChk != null) { const it = st.itens[Number(e.target.dataset.nfceChk)]; if (it) { it.ok = e.target.checked; pintar(); } }
    if (e.target.dataset.nfceLista != null) { const x = st.lista && st.lista.certos[Number(e.target.dataset.nfceLista)]; if (x) { x.on = e.target.checked; pintar(); } }
    if (e.target.dataset.nfceRenovar != null) { const i = Number(e.target.dataset.nfceRenovar), it = st.itens[i]; if (it) { it.renovar = e.target.checked; conferirTem(i); } }
    if (e.target.dataset.nfceDurn != null) {  // Fora da faixa, diz qual é
      const it = st.itens[Number(e.target.dataset.nfceDurn)];
      if (it && e.target.value && !it.dur) { $(".err", e.target.closest(".sub-box")).hidden = false; e.target.setAttribute("aria-invalid", "true"); }
    }
  });
  entry.dlg.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && e.target.id === "nfce-url") { e.preventDefault(); abrirNoChrome(e.target.value); }
  });

  pintar();
  carregarEstado();
  if (opts.pend) abrirNoChrome(opts.pend, true);
  else if (st.url) abrirNoChrome(st.url);
}
