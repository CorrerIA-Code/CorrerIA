// O que o MemorIA pede ao servidor dele (o que é igual nos três apps está no shared/connection.js).
import { ApiBase, appEnv, fileBody, jsonBody, voiceBody, detectDark, parentHass, askFor } from "../shared/connection.js";

export { appEnv, detectDark, parentHass };
export { noSentence } from "../shared/phrases.js";

/** Quem usa administra o Home Assistant (importa, restaura e apaga tudo)? Sem saber quem é, sim: o servidor decide. */
export function manages() {
  const p = parentHass();
  return !(p && p.user && p.user.is_admin === false);
}

/** Live API used by the notebook screens. */
export class Api extends ApiBase {
  /** O Salvar do bloco ou da categoria, da janela que fechou sem ele ter ido. */
  largaSalvar() {
    this.conn.larga(["memoria/block/save", "memoria/category/save"]);
  }

  subscribe(cb) {
    return this.conn.subscribeMessage(cb, { type: "memoria/subscribe" });
  }

  savePage(page) {
    return this.meu("page/save", { page });
  }

  /** Marcar uma caixa da folha: só a linha `n`, que na tela diz `text` (sem a caixa) -> a folha como ficou no servidor. */
  checkLine(id, n, text, done, wasDone = "") {
    return this.meu("page/check", { page_id: id, n, text, done, ...(wasDone ? { foi: wasDone } : {}) });
  }

  // O Gravar conversa: começar -> {id}; o som (PCM) a partir do byte pos -> {tem}; escrever a folha; apagar a gravação
  gravarComecar(blockId) {
    return this.meu("gravar/comecar", { block_id: blockId });
  }

  gravarSom(id, pos, sound) {
    return askFor(`api/gravar?id=${encodeURIComponent(id)}&pos=${pos}`, { headers: { "content-type": "application/octet-stream" }, body: sound, signal: AbortSignal.timeout(20000) });
  }

  gravarEscrever(id) {
    return this.meu("gravar/escrever", { gravacao: id });
  }

  gravarApagar(id) {
    return this.meu("gravar/apagar", { gravacao: id });
  }

  deletePage(id) {
    // "id" is taken by the message id, so the page goes as page_id.
    return this.meu("page/delete", { page_id: id });
  }

  saveBlock(block) {
    return this.meu("block/save", { block });
  }

  /**
   * Marcar no Agora: uma linha (marked: marcar ou desmarcar) para um horário da folha ("AAAA-MM-DDTHH:MM"), sobre as
   * marcas do servidor -> as marcas da folha. Antes ia o conjunto inteiro, e uma marca posta no meio se perdia.
   */
  markLine(id, at, line, marked) {
    return this.meu("marks/save", { page_id: id, at, line, marked });
  }

  /** O Wi-Fi da visita de uma folha ({rede, senha, oculta}; null tira) -> o que ficou. */
  saveWifi(id, wifi) {
    return this.meu("wifi/save", { page_id: id, wifi });
  }

  /** O que há numa foto da folha, corrigido pela pessoa -> a folha. */
  descreveFoto(id, photo, text) {
    return this.meu("page/foto", { page_id: id, foto: photo, texto: text });
  }

  /** O PDF dele, para imprimir. */
  wifiPdfUrl(id) {
    return new URL(`wifi.pdf?folha=${encodeURIComponent(id)}`, location.href).href;
  }

  deleteBlock(id) {
    return this.meu("block/delete", { block_id: id });
  }

  /** O Desfazer do Apagar bloco -> {block, pages, marks}. */
  restoreBlock(id) {
    return this.meu("block/restore", { block_id: id });
  }
  voltaApagado(id) {
    return this.meu("apagados/voltar", { item_id: id });
  }

  /** O ⋯ da folha › Versões desta folha: [{em, text}], e voltar a uma delas -> a folha. */
  versoesDaFolha(id) {
    return this.meu("page/versoes", { page_id: id });
  }
  voltarFolha(id, at) {
    return this.meu("page/voltar", { page_id: id, em: at });
  }

  /** Integrações › InventarIA: os cômodos e os equipamentos lidos (fresh: lê de novo agora). */
  rooms(fresh = false) {
    return this.call(fresh ? "memoria/rooms/refresh" : "memoria/rooms/get");
  }

  /** De quem é: the people of the house (names) and the person of this login. */
  people() {
    return this.meu("people");
  }

  saveCategory(category) {
    return this.meu("category/save", { category });
  }

  deleteCategory(id) {
    return this.meu("category/delete", { category_id: id });
  }

  /** Gráficos: the history of the server (data/history.js estado). */
  historico() {
    return this.meu("historico");
  }

  /** Gemini Notebook: {conectado, blocos: {id: {estado, texto}}} and «Mandar ao Gemini Notebook» of a block. */
  notebook() {
    return this.meu("notebook");
  }
  notebookMandar(blockId) {
    return this.meu("notebook/mandar", { block_id: blockId });
  }

  /** O que vai num dia do Cardápio da semana (escolha: {page}, {txt} ou null, que tira); devolve o bloco. */
  cardapioDia(blockId, day, choice) {
    return this.meu("cardapio/dia", { block_id: blockId, dia: day, escolha: choice });
  }
  /** Repete a semana do cardápio que começou em day, nos dias livres dos próximos 7: {block, dias: [{dia, nome, oque}]}. */
  cardapioRepetir(blockId, day) {
    return this.meu("cardapio/repetir", { block_id: blockId, de: day });
  }
  /** O que está para vencer nos consumíveis do InventarIA: {itens: [{nome, tambem, vence}]}. */
  cardapioVencendo() {
    return this.meu("cardapio/vencendo");
  }
  /** A lista de compras do EconomIA: o que ele sabe de cada nome, o Pôr na lista e o Desfazer. */
  comprasSaber(names) {
    return this.meu("compras/saber", { nomes: names });
  }
  comprasPor(names) {
    return this.meu("compras/por", { nomes: names });
  }
  comprasTirar(names) {
    return this.meu("compras/tirar", { nomes: names });
  }

  /** Uso da IA: today, 7 days, this month, the days and the last calls (counted by the server). */
  aiUsage() {
    return this.meu("usage");
  }

  /** Falar: raw PCM (16 kHz, 16-bit, mono) -> {text, engine}. */
  voiceText(pcm) {
    return askFor("api/voice", voiceBody(pcm));
  }

  /** Conversa: one turn -> {reply, actions, provider}. With files (the clip), by POST: too big for the WebSocket. */
  chat(messages, context, files = []) {
    if (!files.length) return this.meu("ai/chat", { messages, context });
    return askFor("api/chat", jsonBody({ messages, context, files }));
  }

  /** Mais › Relatório: a page of the server (with Baixar PDF). */
  reportUrl(query) {
    return new URL(`relatorio?${query}`, location.href).href;
  }

  saveSettings(settings) {
    return this.meu("settings/save", settings);
  }

  // ---------- Dados: exports, backups, import, versions

  exportUrl(fmt) {
    return new URL(`api/export/${fmt}`, location.href).href;
  }

  importFile(file) {
    return askFor("api/import", fileBody(file));
  }

  /** Importar arquivos de texto: [{nome, texto}] -> {blocks, pages}. */
  importTexts(texts) {
    return askFor("api/import", { headers: { "content-type": "application/json", "x-file-name": "textos.json" }, body: JSON.stringify({ textos: texts }) });
  }

  eraseAll() {
    return this.meu("data/erase");
  }

  /** A foto de uma folha (um Blob JPEG) -> {id}. */
  mandaFoto(blob) {
    return askFor("api/foto", { headers: { "content-type": "image/jpeg" }, body: blob });
  }

  fotoUrl(id) {
    return `foto/${id}`;
  }

  /** A Receita da internet -> {texto, site, foto: {mime, data} ou null, passos, provider?}. */
  receita(url) {
    return askFor("api/receita", jsonBody({ url }));
  }

  extract(payload) {
    return askFor("api/extract", jsonBody(payload));
  }
}
