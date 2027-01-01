// As ferramentas dos cômodos e dos equipamentos: conhecer a casa, o lugar de uma tarefa e quem consertou.
import { repairOk, warrantyDays } from "../services/repairs.js";
import { readNow } from "../shared/retry.js";
import { toIsoDay } from "../shared/dates.js";
import { moreDays, fold, line, json, empty, err } from "./tool-values.js";
import { NO_REPAIRS } from "./definitions.js";

const REPAIRS_SHOWN = 60;

export const RoomTools = (Base) => class extends Base {
  /** O cômodo ou o item cadastrado agora no InventarIA não está na última leitura: lê de novo, antes de dizer que não existe. */
  async getToKnow(a, on) {
    try {
      if (on.rooms && a.comodo) this.roomIds(a.comodo);
      if (on.rooms && a.comodos) this.roomIds(a.comodos);
      if (on.equips && a.equipamentos) this.equipIds(a.equipamentos);
    } catch {
      await readNow(this.c.inventaria);
    }
  }

  /** Os nomes dos lugares do mapa; o que saiu de lá não aparece. */
  placeNames(ids) {
    if (!ids.length) return [];
    const allItems = this.c.lugares();
    return ids.map((id) => (allItems.find((z) => z.id === id) || {}).nome).filter(Boolean);
  }

  /** Os lugares do mapa pelos nomes (ou pelos ids). */
  placeIds(v) {
    const allItems = this.c.lugares();
    return this.asList(v).map((s) => {
      const n = fold(s);
      const similars = allItems.filter((z) => n && fold(z.nome).includes(n));
      const z = allItems.find((x) => x.id === s || fold(x.nome) === n) || (similars.length === 1 ? similars[0] : null);
      if (!z) throw err(`Lugar não encontrado: ${line(s, 60)}. Os lugares do mapa: ${allItems.map((x) => x.nome).join(", ") || "nenhum"}. Um novo se marca no Home Assistant, em Configurações › Áreas, etiquetas e zonas.`);
      return z.id;
    });
  }

  /** The rooms of the InventarIA from names or ids ("todos": every room). */
  roomIds(v) {
    const all = this.c.inventaria.state.comodos;
    const names = this.asList(v);
    if (names.length === 1 && fold(names[0]) === "todos") return all.map((c) => c.id);
    return names.map((s) => {
      const n = fold(s);
      const same = all.filter((x) => x.id === s || fold(x.nome) === n);
      const c = same.length ? same : all.filter((x) => fold(x.nome).includes(n));
      if (n && c.length === 1) return c[0].id;
      if (same.length) throw err(`Mais de um cômodo com esse nome: ${same.map((x) => `${x.nome} (${x.id})`).join(", ")}. Mande o id.`);
      if (!c.length && this.c.inventaria.state.erro) throw err(this.c.inventaria.state.erro); // Fechado, o que falta aqui pode existir lá
      throw err(`Cômodo não encontrado: ${line(s, 60)}. Os cômodos: ${all.map((x) => x.nome).join(", ") || "nenhum (veja o InventarIA)"}.`);
    });
  }

  /** The items of the InventarIA from names ("Geladeira" or "Geladeira (Cozinha)") or ids. */
  equipIds(v) {
    const inv = this.c.inventaria;
    const all = inv.state.itens;
    return this.asList(v).map((s) => {
      const n = fold(s);
      const exact = all.filter((x) => x.id === s || fold(inv.itemLabel(x)) === n);
      const same = exact.length ? exact : all.filter((x) => fold(x.nome) === n);
      const hit = same.length ? same : all.filter((x) => n && fold(inv.itemLabel(x)).includes(n));
      if (hit.length === 1) return hit[0].id;
      if (hit.length > 1) throw err(`Mais de um equipamento com esse nome: ${hit.slice(0, 15).map((x) => inv.itemLabel(x)).join("; ")}. Diga qual, com o cômodo entre parênteses.`);
      if (inv.state.erro) throw err(inv.state.erro);
      throw err(`Equipamento não encontrado: ${line(s, 60)}. Use o nome como está no InventarIA (ex.: Geladeira (Cozinha)).`);
    });
  }

  /** Com um item, o cômodo da tarefa é o dele, como na tela: outro, dito aqui, voltava sozinho na leitura seguinte do InventarIA. */
  itemRoom(rooms, equips) {
    const inv = this.c.inventaria;
    const items = equips.map((id) => inv.state.itens.find((i) => i.id === id)).filter((i) => i && inv.nameOf(i.comodo));
    const theirs = new Set(items.map((i) => i.comodo));
    if (!rooms || !items.length || (rooms.length === theirs.size && rooms.every((r) => theirs.has(r)))) return;
    throw err(`O cômodo desta tarefa é o do item dela: ${items.map((i) => inv.itemLabel(i)).join("; ")}. Para mudar, mande também equipamentos: o item certo, ou [] para tirar.`);
  }

  /** A list of names from an array or a text with commas. */
  asList(v) {
    const arr = Array.isArray(v) ? v : String(v).split(",");
    return [...new Set(arr.map((x) => line(x)).filter(Boolean))];
  }

  /** O equipamento do filtro. O id de um que saiu do InventarIA (vendido) não está nos itens lidos, mas continua na tarefa. */
  spokenEquip(v) {
    const id = String(v).trim();
    const usedItems = this.c.store.data.equips || {};
    if (Object.values(usedItems).some((m) => Object.values(m).some((l) => l.includes(id)))) return id;
    return this.equipIds(v)[0];
  }

  /** Quem consertou, sem o telefone. */
  consertos(on, a) {
    if (!on.consertos) throw err(NO_REPAIRS);
    const today = toIsoDay(this.now());
    const q = fold(line(a.texto, 80));
    const names = (c) => c.itens.map((id) => (this.c.inventaria.state.itens.find((i) => i.id === id) || {}).nome).filter(Boolean);
    const itemList = this.c.store.consertos
      .map((c) => ({ nome: c.nome, oque: c.oque, equipamentos: names(c), data: c.data, valor: c.valor, garantia_ate: c.garantia, na_garantia: !!c.garantia && c.garantia >= today, tem_telefone: !!c.fone }))
      .filter((c) => (!q || fold([c.nome, c.oque, ...c.equipamentos].join(" ")).includes(q)) && (a.so_na_garantia !== true || c.na_garantia));
    const older = itemList.length - REPAIRS_SHOWN;
    return json({ hoje: today, total: itemList.length, ...(older > 0 ? { mais_antigos_fora_daqui: older } : {}), consertos: itemList.slice(0, REPAIRS_SHOWN) });
  }

  async storeFix(on, a) {
    if (!on.consertos) throw err(NO_REPAIRS);
    const today = toIsoDay(this.now());
    const data = a.data === undefined ? today : line(a.data, 10);
    const warranty = a.garantia_ate === undefined ? moreDays(data, warrantyDays()) : line(a.garantia_ate, 10) || null;
    const c = repairOk({ nome: a.nome, oque: a.oque, data, valor: a.valor, garantia: warranty });
    if (!c) throw err("Diga o nome de quem fez e a data (AAAA-MM-DD).");
    if (!empty(a.valor) && c.valor === null) throw err("valor: em reais, só o número, com ponto nos centavos (350 ou 1250.90).");
    if (data > today) throw err("A data do conserto não pode ser depois de hoje.");
    if (c.garantia !== warranty) throw err("garantia_ate: AAAA-MM-DD, do dia do conserto em diante.");
    if (on.equips && Array.isArray(a.equipamentos) && a.equipamentos.length) c.itens = this.equipIds(a.equipamentos);
    await this.c.storeRepair(c);
    return `Conserto guardado: ${c.nome}${c.oque ? `, ${c.oque}` : ""}, em ${c.data}${c.garantia ? `, na garantia até ${c.garantia}` : ""}. O telefone, a pessoa põe em Mais › Consertos.`;
  }
};
