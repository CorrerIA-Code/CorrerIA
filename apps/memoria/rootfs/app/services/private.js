// O bloco com a chave Só eu vejo leva em `so` o id do login (do Home Assistant) de quem ligou. Para os outros ele não existe: nem na tela, nem no
// Relatório, nem no Exportar, nem em Dados › Apagados. O CorrerIA, os sensores, a CronologIA, o InventarIA e o Gemini Notebook não veem nenhum
// (`fromOutside`). Os arquivos do app e os backups levam tudo.

const hidden = (b, uid) => !!(b && b.so && b.so !== uid);

/** Os ids dos blocos que o login `uid` não vê ("": quem não é ninguém não vê nenhum deles). */
export const hiddenItems = (data, uid = "") => new Set(data.blocks.filter((b) => hidden(b, uid)).map((b) => b.id));

/** Do mapa por folha (as marcas do Agora, o Wi-Fi da visita), só o destas folhas. */
const ofThe = (mapData, sheets) => Object.fromEntries(sheets.filter((p) => (mapData || {})[p.id]).map((p) => [p.id, mapData[p.id]]));

/** Os dados como o login `uid` os vê; sem nada a esconder, os próprios dados. */
export function seenItems(data, uid = "") {
  const outside = hiddenItems(data, uid);
  if (!outside.size) return data;
  const pages = data.pages.filter((p) => !outside.has(p.block));
  return { ...data, blocks: data.blocks.filter((b) => !outside.has(b.id)), pages, marks: ofThe(data.marks, pages), wifi: ofThe(data.wifi, pages) };
}

/** A folha, o bloco ou o apagado com este id é de um bloco que o login não vê? */
export function concealed(store, id, uid = "") {
  if (!id) return false;
  const { data, guardados: stored } = store;
  const items = stored.itens;
  const p = data.pages.find((x) => x.id === id);
  const g = p ? null : items.find((x) => x.bloco.id === id || x.folhas.some((f) => f.id === id));
  const bid = p ? p.block : g ? g.bloco.id : id;
  // o bloco de agora; apagado, como estava ao ser apagado (a folha apagada antes de a chave ser ligada também some)
  const b = data.blocks.find((x) => x.id === bid) || (items.find((x) => x.tipo === "bloco" && x.bloco.id === bid) || g || {}).bloco;
  return hidden(b, uid);
}

/**
 * O aviso como o login o recebe (null: não recebe). `antes`: como era antes da mudança, {so} do bloco ou {bloco} da folha: quem via e
 * deixou de ver recebe que saiu; quem não via e passou a ver recebe o bloco com as folhas.
 */
export function noticeFor(e, data, uid = "", before = {}) {
  if (e.kind === "block" && before.so && before.so !== uid && !hidden(e.block, uid)) {
    const pages = data.pages.filter((p) => p.block === e.block.id);
    return { kind: "block_restored", block: e.block, pages, marks: ofThe(data.marks, pages), wifi: ofThe(data.wifi, pages) };
  }
  if (e.kind === "gravacoes") return { ...e, gravacoes: e.gravacoes.filter((g) => g.uid === uid) }; // A conversa, só para quem gravou
  // o apagado não está mais nos dados: quem não o via não recebe nem o id dele
  if (/_deleted$/.test(e.kind) && hidden(before, uid)) return null;
  const outside = hiddenItems(data, uid);
  if (!outside.size) return e;
  switch (e.kind) {
    case "block":
      return !outside.has(e.block.id) ? e : before.so ? null : { kind: "block_deleted", id: e.block.id, pages: [] };
    case "block_restored":
      return outside.has(e.block.id) ? null : e;
    case "page":
      return !outside.has(e.page.block) ? e : before.bloco && !outside.has(before.bloco) ? { kind: "page_deleted", id: e.page.id } : null;
    case "marks":
    case "wifi":
      return data.pages.some((p) => p.id === e.id && outside.has(p.block)) ? null : e;
    case "category_deleted":
      return { ...e, blocks: e.blocks.filter((b) => !outside.has(b.id)) };
    case "reset":
      return { ...e, data: seenItems(e.data, uid) };
    default:
      return e;
  }
}

/** A foto com esta marca só está em folhas (de agora, apagadas ou em versões de antes) que o login não vê? A que ninguém usa ainda acabou de ser enviada. */
export function photoConcealed(store, mark, uid = "") {
  const { data, guardados: stored } = store;
  if (![...data.blocks, ...stored.itens.map((x) => x.bloco)].some((b) => hidden(b, uid))) return false;
  const sheets = [...data.pages, ...stored.itens.flatMap((x) => x.folhas)];
  const users = new Set(sheets.filter((p) => p.text.includes(mark)).map((p) => p.id));
  for (const [id, versions] of stored.folhas) if (versions.some((v) => v.text.includes(mark))) users.add(id);
  const known = new Set(sheets.map((p) => p.id));
  return users.size > 0 && ![...users].some((id) => known.has(id) && !concealed(store, id, uid));
}

/** Junta a `outside` os blocos já apagados que eram só de outra pessoa: so, {bloco: login}, é o que o histórico guardou deles. */
function withGone(outside, so, data, uid) {
  const alive = new Set(data.blocks.map((b) => b.id));
  for (const [id, who] of Object.entries(so || {})) if (who !== uid && !alive.has(id)) outside.add(id);
  return outside;
}

/** O histórico dos Gráficos (History.estado) sem o que foi escrito nos blocos que o login não vê, também nos apagados. */
export function historyFor(whole, data, uid = "") {
  const { so, donos: blockOf, ...rest } = whole;
  const hist = so || blockOf ? rest : whole;
  const outside = withGone(hiddenItems(data, uid), so, data, uid);
  if (!outside.size) return hist;
  const sheets = new Set(data.pages.filter((p) => outside.has(p.block)).map((p) => p.id));
  return {
    ...hist,
    edicoes: hist.edicoes.filter(([, b]) => !outside.has(b)),
    marcas: hist.marcas.filter(([, b]) => !outside.has(b)),
    checks: Object.fromEntries(Object.entries(hist.checks).filter(([k]) => !sheets.has(k.slice(0, k.lastIndexOf(":"))) && !outside.has((blockOf || {})[k]))),
  };
}

/**
 * Dados › Exportar › Baixar banco de dados: filtro(doc, dados) do shared/database.js, com cada documento como o login o vê e sem a senha do Wi-Fi da visita. Os
 * textos de antes só vão os das folhas que ele vê, na casa ou nos apagados.
 */
export function databaseFor(store, uid = "") {
  const { data, guardados: stored } = store;
  const outside = hiddenItems(data, uid);
  for (const { bloco: block } of stored.itens) if (concealed(store, block.id, uid)) outside.add(block.id);
  const pages = [...data.pages, ...stored.itens.flatMap((x) => x.folhas)].filter((p) => !outside.has(p.block));
  const sees = new Set(pages.map((p) => p.id));
  const so = (mapData, isValid) => Object.fromEntries(Object.entries(mapData || {}).filter(isValid));
  const days = (mapData, without) => Object.fromEntries(Object.entries(mapData || {}).map(([day, x]) => [day, without(x)]));
  const how = {
    dados: ({ wifi, ...d }) => seenItems(d, uid),
    apagados: (d) => ({ ...d, itens: d.itens.filter((x) => !outside.has(x.bloco.id)) }),
    folhas_antes: (d) => ({ ...d, folhas: so(d.folhas, ([id]) => sees.has(id)) }),
    historico_edicoes: ({ vistos: _, so: gone, ...d }) => {
      const without = withGone(new Set(outside), gone, data, uid);
      return {
        ...d,
        dias: days(d.dias, (m) => so(m, ([k]) => !without.has(k.split("|")[0]))),
        marcas: days(d.marcas, (l) => l.filter((b) => !without.has(b))),
      };
    },
    historico_checks: (d) => ({ ...d, itens: so(d.itens, ([k]) => sees.has(k.slice(0, k.lastIndexOf(":")))) }),
  };
  return (doc, d) => (how[doc] ? how[doc](d) : d);
}

// o que cada gravação mexe: [folha, bloco]
const TOUCHES = {
  savePage: (p) => [p && p.id, p && p.block],
  keepVersion: (id) => [id],
  saveBlock: (b) => [b && b.id],
  saveMarks: (id) => [id],
  saveWifi: (id) => [id],
  saveFoto: (id) => [id],
  saveCardapio: (id) => [id],
  deletePage: (id) => [id],
  deleteBlock: (id) => [id],
};

/**
 * O armazém para quem é de fora da tela (o CorrerIA, os sensores): os blocos Só eu vejo não existem, para ler nem para gravar. E o Wi-Fi da visita
 * também não, de bloco nenhum: a senha só vai para a tela, o PDF dela e os backups.
 */
export function fromOutside(store) {
  const some = (id) => concealed(store, id);
  return new Proxy(store, {
    get(target, k) {
      if (k === "data") return { ...seenItems(target.data), wifi: {} };
      if (k === "block" || k === "page") return (id) => (some(id) ? undefined : target[k](id));
      const v = target[k];
      if (typeof v !== "function") return v;
      return (...a) => {
        if (TOUCHES[k] && TOUCHES[k](a[0]).some(some)) throw Object.assign(new Error("bloco não existe"), { code: "invalid_format" });
        return v.apply(target, a);
      };
    },
  });
}

/**
 * Trocar tudo (Importar, Restaurar) não apaga nem abre o que é Só eu vejo. O bloco de outra pessoa fica como está agora, com as folhas dele, se o arquivo não
 * o tem ou é de quando ele ainda era de todos. O de quem trocou, e o que já estava nos apagados, voltam como no arquivo, e fechados.
 */
export function withOthers(newItem, current, uid = "", deletedOnes = []) {
  const inFile = new Map(newItem.blocks.map((b) => [b.id, b]));
  const theyStay = current.blocks.filter((b) => hidden(b, uid) && !(inFile.get(b.id) || {}).so);
  const alive = new Set(current.blocks.map((b) => b.id));
  const wasClosed = new Map([...current.blocks, ...deletedOnes.filter((x) => x.tipo === "bloco" && !alive.has(x.bloco.id)).map((x) => x.bloco)].map((b) => [b.id, b.so]));
  const reopened = (b) => !b.so && wasClosed.get(b.id);
  if (!theyStay.length && !newItem.blocks.some(reopened)) return newItem;
  const ids = new Set(theyStay.map((b) => b.id));
  const cats = new Set(newItem.categories.map((c) => c.id));
  const pages = current.pages.filter((p) => ids.has(p.block));
  const closed = new Set(pages.map((p) => p.id));
  const fromFile = newItem.pages.filter((p) => !ids.has(p.block) && !closed.has(p.id));
  return {
    ...newItem,
    blocks: [
      ...newItem.blocks.filter((b) => !ids.has(b.id)).map((b) => (reopened(b) ? { ...b, so: wasClosed.get(b.id) } : b)),
      ...theyStay.map(({ category, ...b }) => (cats.has(category) ? { ...b, category } : b)),
    ],
    pages: [...fromFile, ...pages],
    marks: { ...ofThe(newItem.marks, fromFile), ...ofThe(current.marks, pages) },
    wifi: { ...ofThe(newItem.wifi, fromFile), ...ofThe(current.wifi, pages) },
  };
}
