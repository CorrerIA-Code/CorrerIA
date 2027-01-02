// As folhas e os blocos.
import { expiringIn } from "../integrations/expiring.js";
import { store } from "../services/context.js";
import { inventaria, broadcast } from "../services/wiring.js";
import { toScreen, screenEquips } from "../integrations/inventory-screen.js";

/** As folhas: escrever, marcar, voltar uma versão, a foto e o Wi-Fi. */
export const pageRoutes = {
  "memoria/page/save"(id, type, msg) {
    return this.saveSheet(id, (msg.page || {}).id, () => store.savePage(msg.page));
  },

  // Marcar uma caixa da folha, fora da escrita: só a linha
  "memoria/page/check"(id, type, msg) {
    const pageId = String(msg.page_id || "");
    return this.saveSheet(id, pageId, () => store.checkLine(pageId, msg.n, msg.text, msg.done !== false, String(msg.foi || "")));
  },

  "memoria/page/delete"(id, type, msg) {
    const pageId = String(msg.page_id || "");
    const { so } = store.block((store.page(pageId) || {}).block) || {};
    if (store.deletePage(pageId)) broadcast({ kind: "page_deleted", id: pageId }, { so });
    return this.result(id);
  },

  // O ⋯ da folha › Versões desta folha
  "memoria/page/versoes"(id, type, msg) {
    return this.result(id, store.versoesDaFolha(String(msg.page_id || "")));
  },

  "memoria/page/voltar"(id, type, msg) {
    const pageId = String(msg.page_id || "");
    return this.saveSheet(id, pageId, () => store.voltarFolha(pageId, msg.em));
  },

  "memoria/marks/save"(id, type, msg) {
    const pageId = String(msg.page_id || "");
    // a tela manda a linha que mudou (line, marked); o conjunto inteiro (lines) fica para uma tela de antes
    const marks = "line" in msg ? store.markLine(pageId, msg.at, msg.line, msg.marked !== false) : store.saveMarks(pageId, msg.at, msg.lines);
    this.result(id, marks);
    return broadcast({ kind: "marks", id: pageId, marks });
  },

  // O ⋯ da folha › Wi-Fi da visita (sem wifi: tira). O segredo não passa pelo registro nem por mais nada
  "memoria/wifi/save"(id, type, msg) {
    const pageId = String(msg.page_id || "");
    const wifi = store.saveWifi(pageId, msg.wifi || null);
    this.result(id, wifi);
    return broadcast({ kind: "wifi", id: pageId, wifi });
  },

  // A foto da folha › Corrigir o que a IA escreveu sobre ela
  "memoria/page/foto"(id, type, msg) {
    const pageId = String(msg.page_id || "");
    return this.saveSheet(id, pageId, () => store.saveFoto(pageId, String(msg.foto || ""), msg.texto));
  },
};

/** Os blocos, as categorias e o cardápio. */
export const blockRoutes = {
  "memoria/block/save"(id, type, msg) {
    const current = msg.block && store.data.blocks.find((b) => b.id === msg.block.id);
    if (current && Array.isArray(msg.block.equips)) msg.block.equips = screenEquips(msg.block.equips, current.equips);
    const so = current && current.so;
    const block = store.saveBlock(this.mineOnly(msg.block, current));
    this.result(id, toScreen(block));
    return broadcast({ kind: "block", block }, { so });
  },

  // O Cardápio da semana: o que vai num dia (page, txt ou nada, que tira)
  "memoria/cardapio/dia"(id, type, msg) {
    const block = store.saveCardapio(String(msg.block_id || ""), String(msg.dia || ""), msg.escolha);
    this.result(id, toScreen(block));
    return broadcast({ kind: "block", block });
  },

  // Repetir uma semana que já passou (de: o primeiro dia dela), nos dias livres dos próximos 7
  "memoria/cardapio/repetir"(id, type, msg) {
    const { block, dias: days } = store.repeatCardapio(String(msg.block_id || ""), String(msg.de || ""));
    this.result(id, { block: toScreen(block), dias: days });
    return days.length ? broadcast({ kind: "block", block }) : undefined;
  },

  // O Usar antes de vencer: o que vence nos próximos dias nos consumíveis do InventarIA
  async "memoria/cardapio/vencendo"(id) {
    return this.result(id, { itens: expiringIn(await inventaria.consumiveis(), new Date()) });
  },

  "memoria/block/delete"(id, type, msg) {
    const blockId = String(msg.block_id || "");
    const { so } = store.block(blockId) || {};
    const pages = store.deleteBlock(blockId);
    this.result(id, { pages });
    return broadcast({ kind: "block_deleted", id: blockId, pages }, { so });
  },

  // O Desfazer do Apagar bloco (o bloco, as folhas e as marcas do Agora)
  "memoria/block/restore"(id, type, msg) {
    const back = store.restaurar(String(msg.block_id || ""));
    this.result(id, back);
    return broadcast({ kind: "block_restored", ...back });
  },

  "memoria/category/save"(id, type, msg) {
    const category = store.saveCategory(msg.category);
    this.result(id, category);
    return broadcast({ kind: "category", category });
  },

  "memoria/category/delete"(id, type, msg) {
    const catId = String(msg.category_id || "");
    // Em algum bloco, ela fica inativa (o evento category, com o inactive); em nenhum, sai de vez
    const r = store.removeCategory(catId);
    if (r.inativa) {
      this.result(id, { inativa: true, category: r.category, blocks: [] });
      return broadcast({ kind: "category", category: r.category });
    }
    this.result(id, { blocks: r.blocks });
    return broadcast({ kind: "category_deleted", id: catId, blocks: r.blocks });
  },
};
