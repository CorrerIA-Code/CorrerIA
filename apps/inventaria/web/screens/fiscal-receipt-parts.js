/* As contas da nota fiscal: os nomes, o que já há em casa, o gasto e a lista de compras. */
import { API } from "../api/server.js";
import { circleShape } from "../components/fields.js";
import { oti } from "../components/item-row.js";
import { DURS, durNum, durText } from "../core/constants.js";
import { S, consOn, isCons } from "../core/state.js";
import { ic, money, norm, parseMoney, plural } from "../helpers/format.js";
import { attrs, html, live } from "../shared/lit.js";
import { checkList, setListOf } from "./home.js";
import { isNcm, ncmTxt } from "./settings-options.js";

// pelo parseMoney: «1.234» sem a vírgula é mil duzentos e trinta e quatro (ia para o GerencIA como R$ 1,23)
export const parseManagerAmount = (txt) => parseMoney(String(txt || "").replace(/[^\d.,]/g, "")) || 0;
// No Cartão de crédito, só as contas com cartão; no À vista / PIX / Débito, as que aceitam débito (como o cartoes_da_conta do GerencIA: o crédito
// com o «cartao», o débito sem o «debito: false»)
export const accountsForMethod = (accounts, cred) => (accounts || []).filter((c) => (cred ? !!c.cartao : c.debito !== false));
// O Quando repor de cada consumível já vem com a duração do consumível de mesmo nome, se a casa tem um
export const durOf = (name) => { const n = norm(name).trim(); const c = n && (S.items || []).find((x) => isCons(x.room) && norm(x.name).trim() === n && Number(x.dur) > 0); return c ? Number(c.dur) : 0; };
/* O consumível que a casa já tem, pelo código de barras (a nota o deixa nos detalhes) ou pelo mesmo nome; CASA é montado a cada desenho */
const noZero = (e) => String(e || "").replace(/^0+/, "");
export const hasTxt = (it, has) => `Você já tem: renovar${has && norm(has.name).trim() !== norm(it.nome).trim() ? ` ${has.name}` : ""}`;
// O Quando repor de um item: o nome do botão, o Outro (também o de um consumível da casa que não é um dos prontos) e o número escrito vezes a
// unidade (fora de 1 dia a 10 anos, nada)
export const durName = (it) => (durNum(it.dur) ? `Em ${durText(it.dur)}` : "Quando repor");
export const durLabel = (it) => `Quando repor ${it.nome}${durNum(it.dur) ? `: em ${durText(it.dur)}` : ""}`;
export const durFree = (it) => !!it.durOutro || (!!durNum(it.dur) && !DURS.some(([k]) => k === durNum(it.dur)));
export const durCount = (it) => { it.dur = durNum((+it.durN || 0) * (+it.durU || 30)); };
// O Ignorar põe o EAN (ou o nome, sem ele) no Nunca controlar e o item vai para os Ignorados; Consumível ou Item num ignorado tira a regra dele. O
// mesmo casamento do servidor (nfce.ignorado), para marcar na hora os outros da nota
const saN = (x) => norm(x).replace(/[^a-z0-9]+/g, " ").trim();
export function nfRule(it, ruleList) {
  const ncm = String(it.ncm || "").replace(/\D/g, ""), ean = String(it.ean || "").replace(/\D/g, "").replace(/^0+/, "");
  const names = ` ${saN(it.nome)} | ${saN(it.nome_original)}`;
  for (const r of ruleList) {
    if (/^\d{12,14}$/.test(r)) { if (ean && ean === r.replace(/^0+/, "")) return r; }
    else if (/^\d+$/.test(r)) { if (ncm && ncm.startsWith(r)) return r; }
    else if (saN(r) && names.includes(` ${saN(r)}`)) return r;
  }
  return "";
}
// Com o NCM (8 números; só zeros ou só noves é a loja que não tem), o Ignorar pergunta: só este produto ou todo o NCM. O ignorado por um NCM diz
// qual, na linha dele
export const ncmOf = (it) => { const n = String(it.ncm || "").replace(/\D/g, ""); return /^\d{8}$/.test(n) && !/^(0+|9+)$/.test(n) ? n : ""; };
export const ncmRule = (it) => (it.ignorado ? nfRule(it, (S.settings.nfce_ignorar || []).filter(isNcm)) || (isNcm(it.ignorado) ? it.ignorado : "") : "");
export const ncmQty = (r, n) => `NCM ${ncmTxt(r)} · ${plural(n, "item", "itens")}`;

// o que já há em casa, pelo código de barras e pelo nome (o verCasa lê de novo)
export function invoiceHome() {
  let HOME = { ean: new Map(), nome: new Map() };
  const viewHome = () => {
    HOME = { ean: new Map(), nome: new Map() };
    const usage = S.items.filter((x) => isCons(x.room) && !x.archived);
    const by = (x, name, eans) => {
      for (const e of eans) if (!HOME.ean.has(noZero(e))) HOME.ean.set(noZero(e), x);
      const n = norm(name).trim();
      if (n && !HOME.nome.has(n)) HOME.nome.set(n, x);
    };
    for (const x of usage) by(x, x.name, [...String(x.details || "").matchAll(/\bEAN (\d{8,14})\b/g)].map((m) => m[1]));
    for (const x of usage) for (const y of x.joined || []) by(x, y.name, y.ean || []); // Quem o Juntar pôs nele, depois de quem tem o nome
  };
  const atHome = (it) => (it.ean && HOME.ean.get(noZero(it.ean))) || HOME.nome.get(norm(it.nome).trim()) || null;
  const hasOf = (it) => (it.destino === "consumivel" && consOn() && !it.ignorado && atHome(it)) || null;
  const renewalOf = (it) => (it.renovar !== false ? hasOf(it) : null);
  return { verCasa: viewHome, naCasa: atHome, temDe: hasOf, renovaDe: renewalOf };
}

// o gasto que vai para o GerencIA: st, o estado da janela da nota; pintar, desenha de novo
export function invoiceExpense(st, drawView) {
  const startGerForm = () => {
    const n = st.nota || {}, g = st.gerencia || {};
    const accounts = Array.isArray(g.contas) ? g.contas : [];
    const cats = Array.isArray(g.categorias) ? g.categorias : [];
    const isCred = !!(n.pagamento && n.pagamento.meio === "credito");
    const defaultAccount = (accountsForMethod(accounts, isCred)[0] || {}).id || "";
    const rxCat = (n.modelo || st.modelo) === "55" ? /casa|moradia|compras|eletr|util/i : /supermercado|mercado|alimenta/i;
    const catPad = (cats.find((c) => rxCat.test(c.nome)) || cats[0] || {}).id || "";
    st.ger = {
      ativo: !!(g.ligado && (st.soGasto || (!n.lancado_gerencia && Number(n.total) > 0))),
      descricao: n.emitente || "Compra",
      valor: Number(n.total) > 0 ? Number(n.total).toFixed(2).replace(".", ",") : "",
      conta: defaultAccount,
      categoria: catPad,
      cartao: isCred,
      parcelas: 1,
    };
    if (st.passo === "financeiro") viewSeparately();
  };
  /* Cada produto da nota numa categoria do GerencIA. O servidor sugere (o split_receipt.py): o que a pessoa escolheu antes para o produto, o NCM ou a
     categoria de sempre. Os ignorados também contam: foram pagos. sep: o id da categoria; sepEu: a pessoa escolheu agora. */
  const isSeparate = () => !!(st.separa && st.gerencia.ligado && st.itens.length);
  const expenseCats = () => (st.gerencia.categorias || []).filter((c) => !isSeparate() || c.id !== "c-investimentos");
  const viewSeparately = async () => {
    if (!isSeparate()) return;
    const n = st.nota;
    st.sepOk = false; st.sepAberto = st.sepTroca = null;
    let cats = [];
    try {
      cats = (await API.post("api/nfce/separar", { base: st.ger.categoria, categorias: expenseCats().map((c) => ({ id: c.id, nome: c.nome })),
        itens: st.itens.map((i) => ({ nome: i.nome, nome_original: i.nome_original, ean: i.ean, ncm: i.ncm })) })).cats;
    } catch { /* sem a sugestão, tudo na categoria de sempre */ }
    if (st.nota !== n) return;
    st.itens.forEach((i, k) => { if (!i.sepEu) i.sep = cats[k] || st.ger.categoria; });
    st.sepOk = true;
    if (st.passo === "financeiro") drawView();
  };
  // os produtos de cada categoria e quanto dá: a mesma conta do separada.somar (a soma é sempre o que foi pago)
  const sepGroups = () => {
    const g = new Map(), paid = Math.round(parseManagerAmount(st.ger.valor) * 100);
    st.itens.forEach((i, k) => {
      const cat = i.sep || "", x = g.get(cat) || g.set(cat, { cat, cents: 0, dif: 0, itens: [] }).get(cat);
      x.cents += Math.max(0, Math.round((Number(i.valor) || 0) * 100)); x.itens.push(k);
    });
    const l = [...g.values()], larger = l.reduce((x, y) => (y.cents > x.cents ? y : x));
    let together = l.reduce((s, x) => s + x.cents, 0);
    if (paid) {
      if (larger.cents + paid - together <= 0) { const total = together; l.forEach((x) => { x.cents = Math.floor(x.cents * paid / total); }); together = l.reduce((s, x) => s + x.cents, 0); }
      else larger.dif = paid - together;
      larger.cents += paid - together;
    }
    return l.sort((x, y) => y.cents - x.cents);
  };
  const sepName = (id) => (expenseCats().find((c) => c.id === id) || {}).nome || "Sem categoria";
  const sepColor = (id) => { const c = String((expenseCats().find((x) => x.id === id) || {}).cor || ""); return /^#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?$/.test(c) ? { style: `--c:${c}` } : null; };
  const sepQty = (x) => plural(x.itens.length, "produto", "produtos") + (x.dif ? `, ${x.dif < 0 ? "desconto de" : "mais"} ${money(Math.abs(x.dif) / 100)}` : "");
  // pk: o botão de escolha do passo do gasto (o mesmo da Conta e das Parcelas)
  const isSeparateH = (pk) => {
    if (!st.sepOk) return html`<p class="nfce-busy"><span class="spin"></span>Separando por categoria…</p>`;
    const grid = (current, labelText) => html`<div class="pick-grid" role="group" aria-label="${labelText}">${expenseCats().map((c) => pk("sep-cat", c.id, c.id === current, "tag", c.nome, c.cor))}</div>`;
    const groups = sepGroups(), occup = st.ocupado ? { disabled: true } : null;
    const prod = (k) => { const i = st.itens[k], ab = st.sepTroca === k; return html`<li><button type="button" class="nrow" data-nfce="sep-item" data-v="${k}" aria-expanded="${ab}" ${attrs(occup)}>
          <span class="nb"><b>${i.nome || i.nome_original}</b></span><span class="nfce-sep-v">${money(i.valor || 0)}</span>${ic("chev", "sm arrow")}</button>
          ${ab ? grid(i.sep, `Categoria de ${i.nome || i.nome_original}`) : ""}</li>`; };
    return html`<div class="field foldable" data-val-fixo="${groups.map((x) => sepName(x.cat)).join(", ")}"><span class="lbl" id="nfce-sep-l">Categorias</span>
        <ul class="nlist nfce-sep" aria-labelledby="nfce-sep-l">${groups.map((x) => { const ab = st.sepAberto === x.cat, name = sepName(x.cat), allItems = st.sepTroca === "todos"; return html`<li>
          <button type="button" class="nrow" data-nfce="sep-grupo" data-v="${x.cat}" aria-expanded="${ab}" ${attrs(occup)}><span class="nfce-sep-dot" aria-hidden="true" ${attrs(sepColor(x.cat))}></span>
            <span class="nb"><b>${name}</b><span class="nm" .textContent=${live(sepQty(x))}></span></span><span class="val" .textContent=${live(money(x.cents / 100))}></span>${ic("chev", "sm arrow")}</button>
          ${ab ? html`<div class="sub-box nfce-sep-b">${x.itens.length > 1 ? html`<button type="button" class="btn" data-nfce="sep-todos" aria-expanded="${allItems}" ${attrs(occup)}>${ic("tag", "sm")}Trocar todos</button>
            ${allItems ? grid(x.cat, `Categoria de todos os de ${name}`) : ""}` : ""}<ul class="nlist nfce-sep-l">${x.itens.map(prod)}</ul></div>` : ""}</li>`; })}</ul></div>`;
  };
  const expenseBody = (value) => ({
    ativo: true,
    descricao: String(st.ger.descricao || (st.nota && st.nota.emitente) || "Compra").trim(),
    valor: value,
    conta: st.ger.conta || "",
    categoria: st.ger.categoria || "",
    cartao: !!st.ger.cartao,
    parcelas: st.ger.cartao ? Math.max(1, Number(st.ger.parcelas) || 1) : 1,
    ...(isSeparate() ? { partes: st.itens.map((i) => ({ nome: i.nome, nome_original: i.nome_original, ean: i.ean, valor: i.valor, categoria: i.sep || st.ger.categoria || "", escolha: !!i.sepEu })) } : {}),
  });
  return { iniciarGerForm: startGerForm, separado: isSeparate, catsGasto: expenseCats, verSeparado: viewSeparately, gruposSep: sepGroups, sepNome: sepName, sepQtd: sepQty, separadoH: isSeparateH, gastoCorpo: expenseBody };
}

// a lista de compras do EconomIA e esta nota
export function invoiceList(st, body, drawView) {
  /* Depois do Adicionar, o EconomIA diz quais itens da lista de compras estão na nota. Os certos vêm marcados; os que podem ser, a pessoa escolhe. O
     Marcar como comprados anota lá a compra, o preço, a loja e o dia; o Desfazer volta. Todos os itens da nota contam, também os que não entraram
     aqui. */
  const requestList = async (action, body, phase) => {
    const L = st.lista = { ...(st.lista || {}), fase: phase, erro: "" }, n = st.nota;
    drawView();
    try {
      const r = await API.post("api/nfce/lista", { acao: action, data: n.data || "", ...body });
      if (st.lista !== L) return null;  // já é outra nota
      return r;
    } catch (e) {
      if (st.lista === L) { L.fase = L.certos ? "ver" : "falhou"; L.erro = e.message || "O EconomIA não respondeu."; drawView(); }
      return null;
    }
  };
  const viewList = async () => {
    if (!st.listaOn) return;
    st.lista = null;
    const r = await requestList("ver", { itens: st.itens.map((i) => ({ nome: i.nome, nome_original: i.nome_original, un: i.un })) }, "vendo");
    if (!r) return;
    Object.assign(st.lista, { fase: "ver", certos: r.certos.map((x) => ({ ...x, on: true })), duvidas: r.duvidas.map((x) => ({ ...x, sel: "" })) });
    drawView();
  };
  const markedList = () => (st.lista.certos || []).filter((x) => x.on).flatMap((x) => x.linhas.map((l) => [x.produto, l]))
    .concat((st.lista.duvidas || []).filter((x) => x.sel).map((x) => [x.sel, x.linha]));
  const markList = async () => {
    const r = await requestList("comprei", { loja: st.nota.emitente || "", total: st.nota.total,
      itens: markedList().map(([product, l]) => ({ produto: product, valor: st.itens[l].valor, qtd: st.itens[l].qtd })) }, "pondo");
    if (!r) return;
    Object.assign(st.lista, { fase: "feito", id: r.id, n: r.marcados });
    setListOf(""); checkList();
    drawView();
  };
  const undoList = async () => {
    const L = st.lista, r = await requestList("desfazer", { id: L.id }, "pondo");
    if (!r) return;
    st.lista.fase = "ver";
    setListOf(""); checkList();
    drawView();
  };
  const listH = () => {
    const L = st.lista;
    if (!L) return "";
    if (L.fase === "vendo") return html`<p class="nfce-busy"><span class="spin"></span>Vendo a lista de compras…</p>`;
    if (L.fase === "falhou") return html`<div class="nfce-alert error">${ic("alert", "sm")}<span>Não consegui ver a lista de compras. ${L.erro}</span></div>
        <button type="button" class="btn nfce-list-bt" data-nfce="lista-ver">${ic("refresh", "sm")}Tentar de novo</button>`;
    const error = L.erro ? html`<div class="nfce-alert error">${ic("alert", "sm")}<span>${L.erro}</span></div>` : "";
    if (L.fase === "feito") return html`${error}<div class="nfce-alert ok">${ic("cart", "sm")}<span>Comprado na lista do EconomIA: <b>${plural(L.n, "item", "itens")}</b>.</span></div>
        <button type="button" class="btn nfce-list-bt" data-nfce="lista-desfazer">${ic("undo-2", "sm")}Desfazer</button>`;
    const nc = L.certos.length, nd = L.duvidas.length, sel = new Set(markedList().map(([p]) => p)).size, off = L.fase === "pondo";
    if (!nc && !nd) return "";
    const row = (l) => { const i = st.itens[l]; return [i.nome, `${String(i.qtd).replace(".", ",")} ${i.un}`, i.valor ? money(i.valor) : ""].filter(Boolean).join(" · "); };
    return html`${error}
        ${nc ? html`<div class="field"><span class="lbl">${oti("cart")}${nc === 1 ? "1 item da lista está na nota" : `${nc} itens da lista estão na nota`}</span>
          <ul class="nlist attachment-sug nfce-in-list">${L.certos.map((x, k) => html`<li><label class="nrow">${circleShape({ 'data-nfce-lista': k, checked: !!x.on, disabled: !!off })}
            <span class="attachment-sug-t"><span>${x.produto}</span>${x.linhas.map((l) => html`<small>${row(l)}</small>`)}</span></label></li>`)}</ul></div>` : ""}
        ${nd ? html`<div class="field"><span class="lbl">${oti("checks")}${nd === 1 ? "Qual item da lista é este?" : "Quais itens da lista são estes?"}</span>
          <ul class="nfce-which">${L.duvidas.map((x, k) => html`<li><span class="nfce-choose">${row(x.linha)}</span>
            <div class="pick-grid" role="group" aria-label="${`Item da lista: ${st.itens[x.linha].nome}`}">${x.opcoes.map((o) => html`<button type="button" class="pk${x.sel === o ? " on" : ""}" data-nfce="lista-qual" data-v="${k}" data-d="${o}" aria-pressed="${x.sel === o}" ?disabled=${off}>${ic("cart", "sm")}<span>${o}</span></button>`)}</div></li>`)}</ul></div>` : ""}
        <button type="button" class="btn nfce-list-bt" data-nfce="lista-comprei" ?disabled=${!sel || off}>${ic("cart", "sm")}${sel === 1 ? "Marcar como comprado" : "Marcar como comprados"}</button>`;
  };
  return { verLista: viewList, marcarLista: markList, desfazerLista: undoList, listaH: listH };
}
