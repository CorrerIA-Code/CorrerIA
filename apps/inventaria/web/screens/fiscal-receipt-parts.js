/* As contas da nota fiscal: os nomes, o que já há em casa, o gasto e a lista de compras. */
import { API } from "../api/server.js";
import { circulo } from "../components/fields.js";
import { oti } from "../components/item-row.js";
import { DURS, durNum, durText } from "../core/constants.js";
import { S, consOn, isCons } from "../core/state.js";
import { ic, money, norm, parseMoney, plural } from "../helpers/format.js";
import { attrs, html, live } from "../shared/lit.js";
import { conferirLista, setListaDe } from "./home.js";
import { ehNcm, ncmTxt } from "./settings-options.js";

// pelo parseMoney: «1.234» sem a vírgula é mil duzentos e trinta e quatro (ia para o GerencIA como R$ 1,23)
export const parseValorGer = (txt) => parseMoney(String(txt || "").replace(/[^\d.,]/g, "")) || 0;
// No Cartão de crédito, só as contas com cartão; no À vista / PIX / Débito, as que aceitam débito (como o cartoes_da_conta do GerencIA: o crédito
// com o «cartao», o débito sem o «debito: false»)
export const contasDaForma = (contas, cred) => (contas || []).filter((c) => (cred ? !!c.cartao : c.debito !== false));
// O Quando repor de cada consumível já vem com a duração do consumível de mesmo nome, se a casa tem um
export const durDe = (nome) => { const n = norm(nome).trim(); const c = n && (S.items || []).find((x) => isCons(x.room) && norm(x.name).trim() === n && Number(x.dur) > 0); return c ? Number(c.dur) : 0; };
/* O consumível que a casa já tem, pelo código de barras (a nota o deixa nos detalhes) ou pelo mesmo nome; CASA é montado a cada desenho */
const semZero = (e) => String(e || "").replace(/^0+/, "");
export const temTxt = (it, tem) => `Você já tem: renovar${tem && norm(tem.name).trim() !== norm(it.nome).trim() ? ` ${tem.name}` : ""}`;
// O Quando repor de um item: o nome do botão, o Outro (também o de um consumível da casa que não é um dos prontos) e o número escrito vezes a
// unidade (fora de 1 dia a 10 anos, nada)
export const durNome = (it) => (durNum(it.dur) ? `Em ${durText(it.dur)}` : "Quando repor");
export const durRotulo = (it) => `Quando repor ${it.nome}${durNum(it.dur) ? `: em ${durText(it.dur)}` : ""}`;
export const durLivre = (it) => !!it.durOutro || (!!durNum(it.dur) && !DURS.some(([k]) => k === durNum(it.dur)));
export const durConta = (it) => { it.dur = durNum((+it.durN || 0) * (+it.durU || 30)); };
// O Ignorar põe o EAN (ou o nome, sem ele) no Nunca controlar e o item vai para os Ignorados; Consumível ou Item num ignorado tira a regra dele. O
// mesmo casamento do servidor (nfce.ignorado), para marcar na hora os outros da nota
const saN = (x) => norm(x).replace(/[^a-z0-9]+/g, " ").trim();
export function regraNf(it, regras) {
  const ncm = String(it.ncm || "").replace(/\D/g, ""), ean = String(it.ean || "").replace(/\D/g, "").replace(/^0+/, "");
  const nomes = ` ${saN(it.nome)} | ${saN(it.nome_original)}`;
  for (const r of regras) {
    if (/^\d{12,14}$/.test(r)) { if (ean && ean === r.replace(/^0+/, "")) return r; }
    else if (/^\d+$/.test(r)) { if (ncm && ncm.startsWith(r)) return r; }
    else if (saN(r) && nomes.includes(` ${saN(r)}`)) return r;
  }
  return "";
}
// Com o NCM (8 números; só zeros ou só noves é a loja que não tem), o Ignorar pergunta: só este produto ou todo o NCM. O ignorado por um NCM diz
// qual, na linha dele
export const ncmDe = (it) => { const n = String(it.ncm || "").replace(/\D/g, ""); return /^\d{8}$/.test(n) && !/^(0+|9+)$/.test(n) ? n : ""; };
export const regraNcm = (it) => (it.ignorado ? regraNf(it, (S.settings.nfce_ignorar || []).filter(ehNcm)) || (ehNcm(it.ignorado) ? it.ignorado : "") : "");
export const ncmQtd = (r, n) => `NCM ${ncmTxt(r)} · ${plural(n, "item", "itens")}`;

// o que já há em casa, pelo código de barras e pelo nome (o verCasa lê de novo)
export function casaDaNota() {
  let CASA = { ean: new Map(), nome: new Map() };
  const verCasa = () => {
    CASA = { ean: new Map(), nome: new Map() };
    const uso = S.items.filter((x) => isCons(x.room) && !x.archived);
    const por = (x, nome, eans) => {
      for (const e of eans) if (!CASA.ean.has(semZero(e))) CASA.ean.set(semZero(e), x);
      const n = norm(nome).trim();
      if (n && !CASA.nome.has(n)) CASA.nome.set(n, x);
    };
    for (const x of uso) por(x, x.name, [...String(x.details || "").matchAll(/\bEAN (\d{8,14})\b/g)].map((m) => m[1]));
    for (const x of uso) for (const y of x.joined || []) por(x, y.name, y.ean || []); // Quem o Juntar pôs nele, depois de quem tem o nome
  };
  const naCasa = (it) => (it.ean && CASA.ean.get(semZero(it.ean))) || CASA.nome.get(norm(it.nome).trim()) || null;
  const temDe = (it) => (it.destino === "consumivel" && consOn() && !it.ignorado && naCasa(it)) || null;
  const renovaDe = (it) => (it.renovar !== false ? temDe(it) : null);
  return { verCasa, naCasa, temDe, renovaDe };
}

// o gasto que vai para o GerencIA: st, o estado da janela da nota; pintar, desenha de novo
export function gastoDaNota(st, pintar) {
  const iniciarGerForm = () => {
    const n = st.nota || {}, g = st.gerencia || {};
    const contas = Array.isArray(g.contas) ? g.contas : [];
    const cats = Array.isArray(g.categorias) ? g.categorias : [];
    const ehCred = !!(n.pagamento && n.pagamento.meio === "credito");
    const contaPad = (contasDaForma(contas, ehCred)[0] || {}).id || "";
    const rxCat = (n.modelo || st.modelo) === "55" ? /casa|moradia|compras|eletr|util/i : /supermercado|mercado|alimenta/i;
    const catPad = (cats.find((c) => rxCat.test(c.nome)) || cats[0] || {}).id || "";
    st.ger = {
      ativo: !!(g.ligado && (st.soGasto || (!n.lancado_gerencia && Number(n.total) > 0))),
      descricao: n.emitente || "Compra",
      valor: Number(n.total) > 0 ? Number(n.total).toFixed(2).replace(".", ",") : "",
      conta: contaPad,
      categoria: catPad,
      cartao: ehCred,
      parcelas: 1,
    };
    if (st.passo === "financeiro") verSeparado();
  };
  /* Cada produto da nota numa categoria do GerencIA. O servidor sugere (o split_receipt.py): o que a pessoa escolheu antes para o produto, o NCM ou a
     categoria de sempre. Os ignorados também contam: foram pagos. sep: o id da categoria; sepEu: a pessoa escolheu agora. */
  const separado = () => !!(st.separa && st.gerencia.ligado && st.itens.length);
  const catsGasto = () => (st.gerencia.categorias || []).filter((c) => !separado() || c.id !== "c-investimentos");
  const verSeparado = async () => {
    if (!separado()) return;
    const n = st.nota;
    st.sepOk = false; st.sepAberto = st.sepTroca = null;
    let cats = [];
    try {
      cats = (await API.post("api/nfce/separar", { base: st.ger.categoria, categorias: catsGasto().map((c) => ({ id: c.id, nome: c.nome })),
        itens: st.itens.map((i) => ({ nome: i.nome, nome_original: i.nome_original, ean: i.ean, ncm: i.ncm })) })).cats;
    } catch { /* sem a sugestão, tudo na categoria de sempre */ }
    if (st.nota !== n) return;
    st.itens.forEach((i, k) => { if (!i.sepEu) i.sep = cats[k] || st.ger.categoria; });
    st.sepOk = true;
    if (st.passo === "financeiro") pintar();
  };
  // os produtos de cada categoria e quanto dá: a mesma conta do separada.somar (a soma é sempre o que foi pago)
  const gruposSep = () => {
    const g = new Map(), pago = Math.round(parseValorGer(st.ger.valor) * 100);
    st.itens.forEach((i, k) => {
      const cat = i.sep || "", x = g.get(cat) || g.set(cat, { cat, cents: 0, dif: 0, itens: [] }).get(cat);
      x.cents += Math.max(0, Math.round((Number(i.valor) || 0) * 100)); x.itens.push(k);
    });
    const l = [...g.values()], maior = l.reduce((x, y) => (y.cents > x.cents ? y : x));
    let junto = l.reduce((s, x) => s + x.cents, 0);
    if (pago) {
      if (maior.cents + pago - junto <= 0) { const soma = junto; l.forEach((x) => { x.cents = Math.floor(x.cents * pago / soma); }); junto = l.reduce((s, x) => s + x.cents, 0); }
      else maior.dif = pago - junto;
      maior.cents += pago - junto;
    }
    return l.sort((x, y) => y.cents - x.cents);
  };
  const sepNome = (id) => (catsGasto().find((c) => c.id === id) || {}).nome || "Sem categoria";
  const sepCor = (id) => { const c = String((catsGasto().find((x) => x.id === id) || {}).cor || ""); return /^#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?$/.test(c) ? { style: `--c:${c}` } : null; };
  const sepQtd = (x) => plural(x.itens.length, "produto", "produtos") + (x.dif ? `, ${x.dif < 0 ? "desconto de" : "mais"} ${money(Math.abs(x.dif) / 100)}` : "");
  // pk: o botão de escolha do passo do gasto (o mesmo da Conta e das Parcelas)
  const separadoH = (pk) => {
    if (!st.sepOk) return html`<p class="nfce-busy"><span class="spin"></span>Separando por categoria…</p>`;
    const grade = (atual, rot) => html`<div class="pick-grid" role="group" aria-label="${rot}">${catsGasto().map((c) => pk("sep-cat", c.id, c.id === atual, "tag", c.nome, c.cor))}</div>`;
    const grupos = gruposSep(), ocup = st.ocupado ? { disabled: true } : null;
    const prod = (k) => { const i = st.itens[k], ab = st.sepTroca === k; return html`<li><button type="button" class="nrow" data-nfce="sep-item" data-v="${k}" aria-expanded="${ab}" ${attrs(ocup)}>
          <span class="nb"><b>${i.nome || i.nome_original}</b></span><span class="nfce-sep-v">${money(i.valor || 0)}</span>${ic("chev", "sm seta")}</button>
          ${ab ? grade(i.sep, `Categoria de ${i.nome || i.nome_original}`) : ""}</li>`; };
    return html`<div class="field dobravel" data-val-fixo="${grupos.map((x) => sepNome(x.cat)).join(", ")}"><span class="lbl" id="nfce-sep-l">Categorias</span>
        <ul class="nlist nfce-sep" aria-labelledby="nfce-sep-l">${grupos.map((x) => { const ab = st.sepAberto === x.cat, nome = sepNome(x.cat), todos = st.sepTroca === "todos"; return html`<li>
          <button type="button" class="nrow" data-nfce="sep-grupo" data-v="${x.cat}" aria-expanded="${ab}" ${attrs(ocup)}><span class="nfce-sep-dot" aria-hidden="true" ${attrs(sepCor(x.cat))}></span>
            <span class="nb"><b>${nome}</b><span class="nm" .textContent=${live(sepQtd(x))}></span></span><span class="val" .textContent=${live(money(x.cents / 100))}></span>${ic("chev", "sm seta")}</button>
          ${ab ? html`<div class="sub-box nfce-sep-b">${x.itens.length > 1 ? html`<button type="button" class="btn" data-nfce="sep-todos" aria-expanded="${todos}" ${attrs(ocup)}>${ic("tag", "sm")}Trocar todos</button>
            ${todos ? grade(x.cat, `Categoria de todos os de ${nome}`) : ""}` : ""}<ul class="nlist nfce-sep-l">${x.itens.map(prod)}</ul></div>` : ""}</li>`; })}</ul></div>`;
  };
  const gastoCorpo = (valor) => ({
    ativo: true,
    descricao: String(st.ger.descricao || (st.nota && st.nota.emitente) || "Compra").trim(),
    valor,
    conta: st.ger.conta || "",
    categoria: st.ger.categoria || "",
    cartao: !!st.ger.cartao,
    parcelas: st.ger.cartao ? Math.max(1, Number(st.ger.parcelas) || 1) : 1,
    ...(separado() ? { partes: st.itens.map((i) => ({ nome: i.nome, nome_original: i.nome_original, ean: i.ean, valor: i.valor, categoria: i.sep || st.ger.categoria || "", escolha: !!i.sepEu })) } : {}),
  });
  return { iniciarGerForm, separado, catsGasto, verSeparado, gruposSep, sepNome, sepQtd, separadoH, gastoCorpo };
}

// a lista de compras do EconomIA e esta nota
export function listaDaNota(st, corpo, pintar) {
  /* Depois do Adicionar, o EconomIA diz quais itens da lista de compras estão na nota. Os certos vêm marcados; os que podem ser, a pessoa escolhe. O
     Marcar como comprados anota lá a compra, o preço, a loja e o dia; o Desfazer volta. Todos os itens da nota contam, também os que não entraram
     aqui. */
  const pedirLista = async (acao, corpo, fase) => {
    const L = st.lista = { ...(st.lista || {}), fase, erro: "" }, n = st.nota;
    pintar();
    try {
      const r = await API.post("api/nfce/lista", { acao, data: n.data || "", ...corpo });
      if (st.lista !== L) return null;  // já é outra nota
      return r;
    } catch (e) {
      if (st.lista === L) { L.fase = L.certos ? "ver" : "falhou"; L.erro = e.message || "O EconomIA não respondeu."; pintar(); }
      return null;
    }
  };
  const verLista = async () => {
    if (!st.listaOn) return;
    st.lista = null;
    const r = await pedirLista("ver", { itens: st.itens.map((i) => ({ nome: i.nome, nome_original: i.nome_original, un: i.un })) }, "vendo");
    if (!r) return;
    Object.assign(st.lista, { fase: "ver", certos: r.certos.map((x) => ({ ...x, on: true })), duvidas: r.duvidas.map((x) => ({ ...x, sel: "" })) });
    pintar();
  };
  const listaMarcados = () => (st.lista.certos || []).filter((x) => x.on).flatMap((x) => x.linhas.map((l) => [x.produto, l]))
    .concat((st.lista.duvidas || []).filter((x) => x.sel).map((x) => [x.sel, x.linha]));
  const marcarLista = async () => {
    const r = await pedirLista("comprei", { loja: st.nota.emitente || "", total: st.nota.total,
      itens: listaMarcados().map(([produto, l]) => ({ produto, valor: st.itens[l].valor, qtd: st.itens[l].qtd })) }, "pondo");
    if (!r) return;
    Object.assign(st.lista, { fase: "feito", id: r.id, n: r.marcados });
    setListaDe(""); conferirLista();
    pintar();
  };
  const desfazerLista = async () => {
    const L = st.lista, r = await pedirLista("desfazer", { id: L.id }, "pondo");
    if (!r) return;
    st.lista.fase = "ver";
    setListaDe(""); conferirLista();
    pintar();
  };
  const listaH = () => {
    const L = st.lista;
    if (!L) return "";
    if (L.fase === "vendo") return html`<p class="nfce-busy"><span class="spin"></span>Vendo a lista de compras…</p>`;
    if (L.fase === "falhou") return html`<div class="nfce-alert erro">${ic("alert", "sm")}<span>Não consegui ver a lista de compras. ${L.erro}</span></div>
        <button type="button" class="btn nfce-lista-bt" data-nfce="lista-ver">${ic("refresh", "sm")}Tentar de novo</button>`;
    const erro = L.erro ? html`<div class="nfce-alert erro">${ic("alert", "sm")}<span>${L.erro}</span></div>` : "";
    if (L.fase === "feito") return html`${erro}<div class="nfce-alert ok">${ic("cart", "sm")}<span>Comprado na lista do EconomIA: <b>${plural(L.n, "item", "itens")}</b>.</span></div>
        <button type="button" class="btn nfce-lista-bt" data-nfce="lista-desfazer">${ic("history", "sm")}Desfazer</button>`;
    const nc = L.certos.length, nd = L.duvidas.length, sel = new Set(listaMarcados().map(([p]) => p)).size, off = L.fase === "pondo";
    if (!nc && !nd) return "";
    const linha = (l) => { const i = st.itens[l]; return [i.nome, `${String(i.qtd).replace(".", ",")} ${i.un}`, i.valor ? money(i.valor) : ""].filter(Boolean).join(" · "); };
    return html`${erro}
        ${nc ? html`<div class="field"><span class="lbl">${oti("cart")}${nc === 1 ? "1 item da lista está na nota" : `${nc} itens da lista estão na nota`}</span>
          <ul class="nlist anx-sug nfce-na-lista">${L.certos.map((x, k) => html`<li><label class="nrow">${circulo({ 'data-nfce-lista': k, checked: !!x.on, disabled: !!off })}
            <span class="anx-sug-t"><span>${x.produto}</span>${x.linhas.map((l) => html`<small>${linha(l)}</small>`)}</span></label></li>`)}</ul></div>` : ""}
        ${nd ? html`<div class="field"><span class="lbl">${oti("checks")}${nd === 1 ? "Qual item da lista é este?" : "Quais itens da lista são estes?"}</span>
          <ul class="nfce-quais">${L.duvidas.map((x, k) => html`<li><span class="nfce-qual">${linha(x.linha)}</span>
            <div class="pick-grid" role="group" aria-label="${`Item da lista: ${st.itens[x.linha].nome}`}">${x.opcoes.map((o) => html`<button type="button" class="pk${x.sel === o ? " on" : ""}" data-nfce="lista-qual" data-v="${k}" data-d="${o}" aria-pressed="${x.sel === o}" ?disabled=${off}>${ic("cart", "sm")}<span>${o}</span></button>`)}</div></li>`)}</ul></div>` : ""}
        <button type="button" class="btn nfce-lista-bt" data-nfce="lista-comprei" ?disabled=${!sel || off}>${ic("cart", "sm")}${sel === 1 ? "Marcar como comprado" : "Marcar como comprados"}</button>`;
  };
  return { verLista, marcarLista, desfazerLista, listaH };
}
