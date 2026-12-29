/* Os pedidos ao servidor. */
import { toast } from "../components/toast.js";
import { applyCats } from "../core/constants.js";
import { syncLook } from "../core/look.js";
import { S, derive } from "../core/state.js";
import { $$, ic } from "../helpers/format.js";
import { usaLista, usaPend } from "../screens/home.js";
import { attrs, desenhar, html, markBusy } from "../shared/lit.js";

// ------------------------------------------------------------------ API
/* O que houve e o que fazer, com as mesmas palavras em todos. Onde a tela não carregou, só o começo (o curto), com o Tentar de novo embaixo (o
   naoVeio); na volta, ela carrega sozinha (o conferirVolta) */
const FORA_DO_AR = { rede: [`Sem conexão com o ${globalThis.appsDoSite?.casa().onde || "Home Assistant"}.`, "Tente de novo."], app: ["O InventarIA não respondeu.", "Espere um pouco e tente de novo."] };
export const foraDoAr = (k, status) => Object.assign(new Error(FORA_DO_AR[k].join(" ")), { status, semRede: true, curto: FORA_DO_AR[k][0] });
export const naoVeio = (e, attr = { 'data-act': 'de-novo' }) => html`<div class="nao-veio" role="status" ?data-volta=${e.semRede}><p class="muted">${e.curto || e.message}</p><button type="button" class="btn" ${attrs(attr)}>${ic("refresh")}Tentar de novo</button></div>`;
export const deNovo = (b) => { markBusy(b, html`<span class="spin"></span>Carregando`); };
export const naoCarregou = (e, ...quais) => quais.forEach((k) => $$(`#view [data-slot="${k}"]`).forEach((el) => { desenhar(naoVeio(e), el); }));
export const API = {
  async req(method, path, body) {
    if (window.INV_BACKEND) return window.INV_BACKEND(method, path, body);
    let res;
    try {
      res = await fetch(path, {
        method, cache: "no-store", credentials: "same-origin",
        headers: body !== undefined ? { "Content-Type": "application/json" } : undefined,
        body: body !== undefined ? JSON.stringify(body) : undefined,
      });
    } catch {
      throw foraDoAr("rede", 0);
    }
    let data = null;
    if ((res.headers.get("content-type") || "").includes("json")) { try { data = await res.json(); } catch { data = null; } }
    if (!res.ok) {
      if (!(data && data.error) && [502, 503, 504].includes(res.status)) throw foraDoAr("app", res.status); // o app reiniciando
      const msg = data?.error || (res.status === 401 || res.status === 403
        ? `A sessão do ${globalThis.appsDoSite?.casa().onde || "Home Assistant"} expirou. Recarregue a página.` : `Erro ${res.status} no servidor.`);
      throw Object.assign(new Error(msg), { status: res.status, data });
    }
    if (data === null) throw foraDoAr("app", res.status); // uma página no lugar dos dados: o app reiniciando
    if (data.tirei) toast(data.tirei, { ms: 7000 }); // «Tirei o IMEI do nome.», venha de que tela vier
    return data;
  },
  async raw(method, path, blob) {
    if (window.INV_BACKEND) return window.INV_BACKEND(method, path, blob);
    let res;
    try {
      res = await fetch(path, { method, body: blob, cache: "no-store", credentials: "same-origin", headers: { "Content-Type": "application/octet-stream" } });
    } catch {
      throw Object.assign(new Error("A conexão caiu durante o envio."), { status: 0 });
    }
    let data = null;
    try { data = await res.json(); } catch { data = null; }
    if (!res.ok) throw Object.assign(new Error(data?.error || `Erro ${res.status} no envio.`), { status: res.status, data });
    return data;
  },
  get: (p) => API.req("GET", p),
  post: (p, b = {}) => API.req("POST", p, b),
  put: (p, b = {}) => API.req("PUT", p, b),
  del: (p) => API.req("DELETE", p),
};

export async function loadData() {
  const desde = Date.now(), d = await API.get("api/data");
  Object.assign(S, {
    rooms: d.rooms || [], items: d.items || [], rev: d.rev || 0, updatedAt: d.updatedAt, user: d.user || null,
    version: d.version || "", features: d.features || {}, settings: d.settings || {}, loaded: true, error: null, stale: false,
    correriaUso: d.correria_uso || null, busca: d.busca || null, gerencia: d.gerencia || null, resolvia: d.resolvia === true, resolviaTela: d.resolvia_tela || null, cronologiaTela: d.cronologia_tela || null, carros: new Set(Array.isArray(d.carros) ? d.carros : []), cartoes: Array.isArray(d.cartoes) ? d.cartoes : null, // Null, um GerencIA de antes
    separa: typeof d.separa === "boolean" ? d.separa : null, // O GerencIA recebe a compra dividida em categorias; null, ele não compartilha
     economia: d.economia === true, lista: d.lista === true, // A lista de compras do EconomIA, também sem os consumíveis
    memoria: d.memoria === true, memoriaPainel: d.memoria_painel || null, memoriaTela: d.memoria_tela || null, atalho: d.atalho || null,
    sold: d.sold || [], gerenciaRecebe: d.gerencia_recebe === true, venda: d.venda === true, nota: d.nota || {}, // O Gmail no CorrerIA; Vendas; O CorrerIA sabe procurar o que era do vendido
    motivos: d.motivos || {}, // Por que o que depende de outro app não aparece (valor_hoje, receber, compras)
    notebook: d.notebook || { conectado: false, envios: {} }, // O Mandar ao Gemini Notebook dos anexos
    odiados: Array.isArray(d.odiados) ? d.odiados : [], // As marcas e os produtos odiados
    amados: Array.isArray(d.amados) ? d.amados : [], // E os amados de fora do inventário (do EconomIA)
    naoAbriu: d.nao_abriu === true, voltou: d.voltou || "", // O arquivo dos dados que estragou
    semBanco: d.sem_banco === true, // Os dados não passaram para o banco
    prazos: d.prazos || {}, // Os dias do Devolver
    vida: d.vida || {}, // Quantos anos dura cada tipo, antes do que a casa mudou
    lentNames: Array.isArray(d.lentNames) ? d.lentNames : [], // Os últimos nomes do Emprestado para
    apis: d.apis || null, // As chaves do SerpApi e do Google Cloud Vision
  });
  applyCats(d.cats, d.consCats || null);
  derive();
  usaLista(d.na_lista, desde, d.na_lista_todos); // Quem já está na lista de compras, do que o EconomIA disse por último
  usaPend("novas", d.novas, desde); // e as novidades que ninguém leu
  usaPend("notas", d.notas, desde); // e as notas fiscais por lançar
  syncLook();
}
