/* Os campos das janelas: fechar pelo título, dizer o escolhido e recusar o vazio. */
import { D, S, anxOn, correriaOn, garOn, isCons } from "../core/state.js";
import { $, LS, RS, ic } from "../helpers/format.js";
import { linhasEntre } from "../shared/fixed-lines.js";
import { attrs, buildElement, html, live } from "../shared/lit.js";
import { oti } from "./item-row.js";

// ------------------------------------------------------------------ janelas (dialog) com botão voltar do celular
export const stack = [];
// numa janela, cada campo de escolhas (.field.dobravel) fecha e abre num toque no título, com a seta; fechado, só o título. O aparelho
// lembra os fechados (inv:campos), pelo título.
const camposFechados = () => new Set(LS.get("campos", []));
// e o título de cada campo com o ícone pelas palavras dele, quando não traz o seu (o padrão da família)
const ICONE_CAMPO = [[/^Fotos/, "image"], [/^Nome|^Tarefa|^Título/, "edit"], [/^Detalhes|^Observa/, "report"], [/^Tipo/, "layers"], [/^Categoria/, "grid"],
  [/^Cômodo|^Onde/, "rooms"], [/^Zona/, "pin"], [/^Quantidade/, "layers"], [/^Duração/, "hourglass"], [/^Valor|^Preço/, "wallet"], [/^Código/, "tag"], [/^Lista/, "checks"],
  [/^Prazo|^Data|^Dia da|^Quando|^Garantia|^Validade|^Desde/, "calendar"], [/^Hor/, "clock"], [/^Cor/, "palette"], [/^Mensagem|^Texto/, "chat"], [/^Link|^Endereço|^Página/, "external"],
  [/^Comprei no cartão/, "seguro"], [/^Quem|^Pessoa|^Emprestado/, "user"], [/^Ícone/, "spark"], [/^Opções/, "toggle"], [/^Quantas/, "layers"],
  // O lápis é só de um nome; cada campo, com o ícone do assunto dele
  [/^Quanto\b|^Unidade|^Trocar a cada/, "clock"], [/^No lugar/, "swap"], [/^Conta|^Lançar/, "wallet"], [/^Cartão/, "credit-card"], [/^Parcelas/, "receipt"], [/^Percentual/, "sliders"],
  [/^À venda|^Marca|^Modelo/, "tag"], [/^Gosto/, "heart"], [/^Por quê|^O que é|^Descrição/, "report"], [/^Tabela FIPE/, "car"], [/^Dica/, "spark"], [/^Legenda/, "image"]];
const iconeCampo = (t) => (ICONE_CAMPO.find(([re]) => re.test(t)) || [0, "edit"])[1];
// O nome do que se cria ou se edita fica fora das três regras de baixo, mesmo com escolhas ou um texto longo no campo
const nomePrincipal = (l, campo) => /^(nome|item|t[ií]tulo|tarefa|o que foi|descri[cç][aã]o)\b/i.test(l.textContent.trim()) || /-(name|nome)$/.test((campo && campo.id) || "");
// As chaves de uma janela que não são de um campo ficam no campo Opções, o último antes dos botões do pé; fechado, o nome das ligadas
export const campoOpcoes = (...chaves) => { const l = chaves.filter(Boolean); return l.length ? html`<div class="field dobravel" data-f="opcoes" data-vazio="Nenhuma"><span class="lbl">Opções</span>${l}</div>` : ""; };
// O círculo de marcar na ponta esquerda de uma linha (a sugestão do anexo e a lista de compras da nota)
export const circulo = ({ checked, ...pede }) => html`<span class="nfce-ck"><input type="checkbox" class="fcheck nfce-chk" ${attrs(pede)} .checked=${live(!!checked)}><span class="pk" aria-hidden="true">${ic("check", "sm")}</span></span>`;
export function iconesCampos(root) {
  for (const l of root.querySelectorAll(".field > label:not(.sr):not(.switch):not(.chip), .field > .lbl")) {
    if (l.querySelector("svg, input") || !l.textContent.trim()) continue; // Uma chave dentro do campo não é o título dele
    l.prepend(buildElement(oti(iconeCampo(l.textContent.trim()))));
  }
  // os campos de escolhas (as fotos, as listas, o prazo) fecham pelo título
  for (const f of root.querySelectorAll(".field")) {
    const l = f.querySelector(":scope > .lbl");
    // E as opções lado a lado (o Tipo de um bem: Imóvel, Veículo, Outro): e o bloco da Quantidade e do Valor total: e a Cor (as amostras): e o
    // Trazer de mensagem ou foto (.imp-tiles)
    if (l && !nomePrincipal(l) && f.querySelector(":scope > .phs, :scope > .chips, :scope > .pick-grid, :scope > .seg, :scope > .row3, :scope > .swatches, :scope > .imp-tiles, :scope > [data-slot='rphotos']")) f.classList.add("dobravel");
  }
  // na janela do item, o texto longo e as caixas de seleção também fecham pelo título
  for (const f of root.querySelectorAll("form[data-ed-form] .form > .field, form[data-ed-form] .form > .row2 > .field")) {
    const l = f.querySelector(":scope > label:not(.sr)");
    const campo = f.querySelector(":scope > textarea.textarea, :scope > select");
    if (l && campo && !nomePrincipal(l, campo)) { l.classList.add("lbl"); f.classList.add("dobravel"); }
  }
  // Em toda janela, cada campo de uma linha só (o texto, o valor, a caixa de seleção) também fecha pelo título; o nome do que se cria (Nome, Item,
  // Título, Tarefa) não fecha
  for (const f of root.querySelectorAll(".dlg-b .form > .field")) {
    if (f.classList.contains("dobravel") || f.hasAttribute("data-sem-dobra")) continue;
    const l = f.querySelector(":scope > label:not(.sr):not(.switch):not(.chip)");
    const campo = f.querySelector(":scope > textarea, :scope > select, :scope > .money, :scope > input.input:not([type='search'])");
    if (!l || !campo || !l.textContent.trim()) continue;
    if (nomePrincipal(l, campo)) continue;
    l.classList.add("lbl"); f.classList.add("dobravel");
  }

}
export function dobrarCampos(root) {
  const shut = camposFechados();
  for (const f of root.querySelectorAll(".field.dobravel")) {
    const l = f.querySelector(":scope > .lbl, :scope > label");
    if (!l) continue;
    const k = l.textContent.trim();
    // A Observação (data-lembra="nao") começa fechada quando vazia e aberta com texto, sem guardar no aparelho
    if (f.dataset.lembra !== "nao") f.classList.toggle("shut", shut.has(k));
    else if (f.dataset.lembraFeito) continue;
    else f.dataset.lembraFeito = "1";
    l.setAttribute("role", "button");
    l.tabIndex = -1; // Os títulos que fecham ficam fora do Tab
    l.setAttribute("aria-expanded", f.classList.contains("shut") ? "false" : "true");
  }
  valoresCampos(root);
  linhasFixas(root);
}
const linhasFixas = (root) => linhasEntre(root, { forma: ".dlg-b .form", campo: ".field", fecha: ".dobravel", pula: ", .formerr, [hidden]" });
// Fechado, o escolhido ou o escrito vem ao lado do título (o data-val do título, que o CSS desenha), como nos outros apps
const SUB_CAMPO = "small, .sub, .badge, .count, .ajuda";
const textoBotao = (b) => [...b.childNodes].filter((n) => n.nodeType === 3 || (n.nodeType === 1 && !n.matches(SUB_CAMPO) && n.tagName !== "svg"))
  .map((n) => n.textContent).join(" ").replace(/\s+/g, " ").trim();
function valorCampo(f) {
  if (f.dataset.valFixo) return f.dataset.valFixo;  // O campo diz o que mostrar fechado (o Ignorados: quantos)
  // o bloco com dois campos lado a lado (Valores: a quantidade e o valor): o de cada um, separados
  const lado = [...f.querySelectorAll(":scope > .row3 > .field")];
  if (lado.length) return lado.map(valorCampo).filter(Boolean).join(" · ");
  const meu = (el) => el.closest(".field") === f && !el.closest(".lbl");
  const marcados = [...f.querySelectorAll(".on, .sel, [aria-pressed='true'], [aria-checked='true']")]
    .filter((b) => meu(b) && b.matches("button, .chip, .pk, [role='radio'], [role='checkbox']"))
    .map((b) => textoBotao(b) || b.getAttribute("title") || b.getAttribute("aria-label") || "").filter(Boolean);
  // As escolhas que são um rádio dentro do chip (a Duração estimada); a Outra diz o número e a unidade
  const outra = () => [...f.querySelectorAll(".sub-box input, .sub-box select")]
    .map((c) => (c.tagName === "SELECT" ? (c.selectedOptions[0] || {}).textContent || "" : c.value || "").trim()).filter(Boolean).join(" ");
  for (const c of f.querySelectorAll("input[type='radio']:checked, input[type='checkbox']:checked")) {
    if (!meu(c) || !c.closest("label")) continue;
    const l = c.closest("label");
    marcados.push(c.value === "outra" && outra() ? outra() : ($("b", l) || {}).textContent || textoBotao(l)); // A chave com uma frase embaixo, só o nome
  }
  // O campo pode dizer mais do que o escolhido (o Como ajustar da duração: «Total · até 11/12»), no data-val-mais
  if (marcados.length) return [[...new Set(marcados.filter(Boolean))].join(", "), f.dataset.valMais || ""].filter(Boolean).join(" · ");
  const fotos = [...f.querySelectorAll(".phs img, [data-slot='rphotos'] img")].filter(meu).length;
  if (fotos) return fotos === 1 ? "1 foto" : `${fotos} fotos`;
  const escrito = [...f.querySelectorAll("textarea, input:not([type='checkbox']):not([type='radio']):not([type='file']):not([type='hidden']), select")]
    .filter(meu)
    .map((c) => (c.tagName === "SELECT" ? (c.value ? (c.selectedOptions[0] || {}).textContent || "" : "") : (c.value || "").split("\n")[0]).replace(/\s+/g, " ").trim())
    .filter(Boolean).join(" ");
  // o valor em reais diz que é em reais
  return escrito && f.querySelector(".money") ? RS + escrito : escrito;
}
const CAMPO_FEM = /^(fotos?|categoria|observaç|zona|dica|nota|cor\b|duraç|marca|loja|data|garantia)/i;
// A Garantia até (os itens da casa e os bens): guardada AAAA-MM-DD, escrita DD/MM/AAAA
export const garBr = (iso) => { const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(iso || "")); return m ? `${m[3]}/${m[2]}/${m[1]}` : ""; };
// "" sem nada; null numa data que não existe
export function garIso(br) {
  const t = String(br || "").trim();
  if (!t) return "";
  const m = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec(t);
  if (!m) return null;
  const d = new Date(+m[3], +m[2] - 1, +m[1]);
  return d.getFullYear() === +m[3] && d.getMonth() === +m[2] - 1 && d.getDate() === +m[1] && +m[3] >= 2000 && +m[3] <= 2100 ? `${m[3]}-${m[2]}-${m[1]}` : null;
}
export function diasAte(v) {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(v || ""));
  if (!m) return null;
  const h = new Date();
  return Math.round((new Date(+m[1], +m[2] - 1, +m[3]) - new Date(h.getFullYear(), h.getMonth(), h.getDate())) / 864e5);
}
/* a garantia que o cartão dá a mais (Integrações › GerencIA; vem desligada). O ate é a conta do card_warranty.py, gravada no item. Só com o
   bilhete emitido a garantia do item vai até a do cartão (o garantia_ate do warranty.py) */
export const cartaoOn = () => S.settings.garantia_cartao === true && garOn();
export const vendaOn = () => S.settings.venda_apps === true && correriaOn() && S.venda === true; // Vendeu? O resto vai junto
export const notaOn = () => S.settings.nota_email === true && correriaOn() && anxOn() && (S.nota || {}).meu === true; // a nota no e-mail
export const cartaoDe = (it) => (cartaoOn() && it && it.card && it.card.ate && !isCons(it.room) ? it.card : null);
export const garAte = (it) => { const c = cartaoDe(it); return String((c && c.bilhete ? c.ate : it && it.warranty) || ""); };
export const bilhetesFaltam = () => D.pat.map((it) => [cartaoDe(it) && !it.card.bilhete ? diasAte(it.warranty) : null, it]).filter(([n]) => n !== null && n >= 0)
  .sort((a, b) => a[0] - b[0] || a[1].name.localeCompare(b[1].name, "pt-BR")).map((x) => x[1]);
// quantos dias faltam para a garantia acabar (negativo: acabou); null sem garantia
export const garDias = (it) => (garOn() ? diasAte(garAte(it)) : null);
export const garTxt = (it) => { const n = garDias(it); return n == null ? "" : garBr(garAte(it)) + (n < 0 ? " · acabou" : n === 0 ? " · acaba hoje" : n <= 60 ? ` · ${n === 1 ? "falta 1 dia" : `faltam ${n} dias`}` : ""); };
// o prazo que vale agora no que veio pela internet (a conta do return_period.py, com os dias da mesma tabela): o para devolver, contado do dia em que
// chegou; depois, o para reclamar de defeito, contado da chegada ou do fim da garantia. null sem prazo
export function prazoDe(it) {
  const dia = (v) => { const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(v || "")); return m && new Date(+m[1], +m[2] - 1, +m[3]); };
  const c = garOn() && it ? dia(it.arrived) : null;
  if (!c) return null;
  const g = dia(it.warranty), h = new Date(), hoje = new Date(h.getFullYear(), h.getMonth(), h.getDate());
  for (const [tipo, de, dias] of [["devolver", c, S.prazos.desistir], ["defeito", g && g > c ? g : c, S.prazos.reclamar_duravel]]) {
    const ate = new Date(de.getFullYear(), de.getMonth(), de.getDate() + dias), n = Math.round((ate - hoje) / 864e5);
    if (n >= 0) return { tipo, n, ate: `${ate.getFullYear()}-${String(ate.getMonth() + 1).padStart(2, "0")}-${String(ate.getDate()).padStart(2, "0")}` };
  }
  return null;
}
export const prazoTxt = (p) => garBr(p.ate) + (p.n === 0 ? " · acaba hoje" : p.n <= 60 ? ` · ${p.n === 1 ? "falta 1 dia" : `faltam ${p.n} dias`}` : "");
export function valoresCampos(root) {
  for (const f of root.querySelectorAll(".field.dobravel")) {
    const l = f.querySelector(":scope > .lbl");
    if (!l) continue;
    // Sem nada, «Nenhum» (ou «Nenhuma», de uma palavra feminina; o campo pode dizer outra coisa no data-vazio)
    const t = l.textContent.trim();
    let v = valorCampo(f) || f.dataset.vazio || (/^categoria/i.test(t) ? "Sem categoria" : CAMPO_FEM.test(t) ? "Nenhuma" : "Nenhum");
    if (v.length > 48) v = v.slice(0, 47) + "…";
    if (l.getAttribute("data-val") !== v) l.setAttribute("data-val", v);
  }
}
export function alternarCampo(l) {
  const f = l.closest(".field");
  if (f && f.dataset.lembra === "nao") {
    f.classList.toggle("shut");
    l.setAttribute("aria-expanded", f.classList.contains("shut") ? "false" : "true");
    if (!f.classList.contains("shut")) $("textarea, input", f)?.focus();
    valoresCampos(f);
    return;
  }
  const k = l.textContent.trim(), shut = camposFechados();
  if (shut.has(k)) shut.delete(k); else shut.add(k);
  LS.set("campos", [...shut]);
  dobrarCampos(l.closest("dialog") || document);
}
