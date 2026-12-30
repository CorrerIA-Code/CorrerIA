/**
 * O **Onde** do Ajustes do bloco, como na CronologIA e no ResolvIA: Nenhum, Casa ou Bens. A área Bens do InventarIA (a casa, o carro) não é um
 * cômodo da casa: Casa mostra os cômodos e os equipamentos da casa; Bens, só os bens. Nenhum vem primeiro e é onde um bloco novo começa (sem cômodo
 * nem equipamento). Sem a área Bens, não há o que escolher ("casa").
 *
 *   whereOf({rooms, items, sel, eqs, where})  {bensId, now, bens, rooms, items}: o que está escolhido (o where do
 *                                            formulário ou, sem ele, o que o bloco tem) e os cômodos e os itens à vista
 *   whereGoes(to, {bensId, items, eqs})        o que o formulário recebe ao trocar: os equipamentos do lado novo ficam,
 *                                            e os cômodos: o da área Bens em Bens, nenhum nos outros
 *
 */
export function whereOf({ rooms = [], items = [], sel = [], eqs: equips = [], where = "" } = {}) {
  const assetsId = (rooms.find((c) => c.tipo === "bens") || {}).id || null;
  const roomOf = (id) => (items.find((i) => i.id === id) || {}).roomId;
  const now = !assetsId
    ? "casa"
    : where || (sel.includes(assetsId) || equips.some((id) => roomOf(id) === assetsId) ? "bens" : sel.length || equips.length ? "casa" : "nenhum");
  const assets = now === "bens";
  return {
    bensId: assetsId,
    now,
    bens: assets,
    rooms: now === "casa" ? rooms.filter((c) => c.id !== assetsId) : [],
    items: now === "nenhum" ? [] : assetsId ? items.filter((i) => (i.roomId === assetsId) === assets) : items,
  };
}

export function whereGoes(to, { bensId: assetsId = null, items = [], eqs: equips = [] } = {}) {
  const keep = to === "nenhum" ? [] : equips.filter((id) => ((items.find((x) => x.id === id) || {}).roomId === assetsId) === (to === "bens"));
  return { where: to, equips: keep, eqQ: "", eqAdding: false, rooms: to === "bens" && assetsId ? [assetsId] : [] };
}
