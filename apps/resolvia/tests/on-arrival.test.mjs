// Lembrar ao chegar num lugar: quem chega, a que lugar, o que recebe (services/on-arrival.js), o que o app guarda (data/store.js) e o campo da tela
// (frontend/src/components/on-arrival.js). Casa inventada.
import { click, text } from "./_lit.mjs";
import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { OnArrival, personKey, noPerson } from "../rootfs/app/services/on-arrival.js";
import { Remember } from "../rootfs/app/shared/remind.js";
import { Store, placesList } from "../rootfs/app/data/store.js";
import { nothing } from "../frontend/vendor/lit-all.min.js";
import { ArriveMixin } from "../frontend/src/components/on-arrival.js";
import { fakeLog, tmpDir } from "./_helpers.mjs";

const MIN = 60 * 1000;
const PEOPLE_LIST = [
  { id: "person.ana", name: "Ana", user_id: "u-ana", phones: ["mobile_app_celular_da_ana"] },
  { id: "person.beto", name: "Beto", user_id: "u-beto", phones: ["mobile_app_celular_do_beto"] },
  { id: "person.carla", name: "Carla", user_id: null, phones: [] },
];
const zone = (name, passive = false) => ({ state: "0", attributes: { friendly_name: name, passive } });

function home(items = { "zone.mercado": ["Comprar pilhas"] }) {
  const s = { t: new Date(2026, 11, 26, 10, 0).getTime(), foi: [], itens: items, log: fakeLog() };
  const ha = { ready: true, send: async (m) => void s.foi.push(m) };
  s.lembrar = new Remember({
    app: "ResolvIA", ha, dir: tmpDir("rv-chegar-"), icone: "mdi:check", log: s.log, agora: () => s.t, acabou: "Já foi.",
    acha: (k) => (Object.values(s.itens).flat().includes(noPerson(k).slice(10)) ? { nome: noPerson(k).slice(10), mais: "" } : null),
    conclui: async () => {},
  });
  s.c = new OnArrival({ ha, lembrar: s.lembrar, icone: "mdi:map", log: s.log, agora: () => s.t, pessoas: async () => PEOPLE_LIST, url: () => "/app/x", tarefas: (z, name) => (s.para || (() => s.itens[z] || []))(z, name).map((n) => ({ chave: `todo.casa:${n}`, nome: n })) });
  s.c.zona("zone.home", zone("Rua das Flores"));
  s.c.zona("zone.mercado", zone("Mercado"));
  s.c.zona("zone.academia", zone("Academia"));
  s.vai = (state, who = "person.ana") => s.c.pessoa(who, { state: state });
  s.avisos = () => s.foi.map((m) => [m.service, m.service_data.title, m.service_data.message]);
  return s;
}

describe("as chegadas", () => {
  it("os lugares: Casa na frente, os outros pelo nome; o passivo e o apagado ficam de fora", () => {
    const { c } = home();
    c.zona("zone.rua", zone("Rua", true));
    assert.deepEqual(c.lista(), [{ id: "zone.home", nome: "Casa" }, { id: "zone.academia", nome: "Academia" }, { id: "zone.mercado", nome: "Mercado" }]);
    c.zona("zone.academia", null);
    c.zona("zone.sem_nome", { state: "0" });
    assert.deepEqual(c.lista().map((z) => z.nome), ["Casa", "Mercado", "sem_nome"]);
  });

  it("só quem chega: a primeira vez, o mesmo lugar, a saída e o celular sem sinal não contam", () => {
    const s = home();
    assert.equal(s.vai("Mercado"), null, "o app acabou de abrir: ela já estava lá");
    assert.equal(s.vai("Mercado"), null);
    assert.equal(s.vai("not_home"), null);
    s.t += 60 * MIN;
    assert.equal(s.vai("home"), "zone.home");
    assert.equal(s.vai("unavailable"), null);
    assert.equal(s.vai("home"), null, "o sinal voltou, e ela não saiu de casa");
    assert.equal(s.vai("Mercado"), "zone.mercado");
    assert.equal(s.vai("Rua que não está no mapa"), null);
    assert.equal(s.c.pessoa("person.ana", null), null, "a pessoa apagada no Home Assistant");
    assert.equal(s.vai("Mercado"), null, "de novo a primeira vez");
  });

  it("o sinal que oscila na porta não é outra chegada; 15 minutos fora, é", () => {
    const s = home();
    s.vai("not_home");
    assert.equal(s.vai("Mercado"), "zone.mercado");
    s.vai("not_home");
    s.t += 5 * MIN;
    assert.equal(s.vai("Mercado"), null);
    s.vai("not_home");
    s.t += 15 * MIN;
    assert.equal(s.vai("Mercado"), "zone.mercado");
  });

  it("cada uma que chega recebe o seu, com o lugar no título, Concluir e Mais tarde; de novo, só depois de 1 hora", async () => {
    const s = home();
    assert.equal(await s.c.chegou("person.ana", "zone.mercado"), 1);
    assert.equal(await s.c.chegou("person.beto", "zone.mercado"), 1);
    assert.deepEqual(s.avisos(), [["mobile_app_celular_da_ana", "ResolvIA · 📍 Mercado", "Comprar pilhas"], ["mobile_app_celular_do_beto", "ResolvIA · 📍 Mercado", "Comprar pilhas"]]);
    assert.deepEqual(s.foi[0].service_data.data.actions.map((a) => a.title), ["Concluir", "Mais tarde (1 h)"]);
    assert.notEqual(s.foi[0].service_data.data.tag, s.foi[1].service_data.data.tag);
    assert.equal(await s.c.chegou("person.ana", "zone.mercado"), 0);
    assert.equal(s.log.lines ? s.log.lines.filter((l) => /WARN/i.test(l)).length : 0, 0);
    s.itens = {};
    s.foi.length = 0;
    await s.lembrar.tick();
    assert.deepEqual(s.foi.map((m) => m.service_data.message), ["clear_notification", "clear_notification"], "feita, sai dos dois celulares");
  });

  it("mais de 5: um aviso só, com os nomes; mais de 10, o resto contado", async () => {
    const manyList = (n) => Array.from({ length: n }, (_, i) => `Item ${i + 1}`);
    const s = home({ "zone.mercado": manyList(5) });
    assert.equal(await s.c.chegou("person.ana", "zone.mercado"), 5);
    const m = home({ "zone.mercado": manyList(12) });
    assert.equal(await m.c.chegou("person.ana", "zone.mercado"), 1);
    const { title, message, data } = m.foi[0].service_data;
    assert.equal(title, "ResolvIA · 📍 Mercado: faltam 12");
    assert.deepEqual([message.split("\n").length, message.split("\n")[0], message.split("\n").at(-1)], [11, "• Item 1", "e mais 2"]);
    const eleven = home({ "zone.mercado": manyList(11) });
    await eleven.c.chegou("person.ana", "zone.mercado");
    assert.equal(eleven.foi[0].service_data.message.split("\n").at(-1), "e mais 1", "a que ficou de fora também é contada");
    assert.deepEqual([data.url, data.actions], ["/app/x", undefined]);
    const sixItems = home({ "zone.mercado": manyList(6) });
    sixItems.c.url = () => null;
    await sixItems.c.chegou("person.ana", "zone.mercado");
    assert.deepEqual([sixItems.foi[0].service_data.message.split("\n").length, "url" in sixItems.foi[0].service_data.data], [6, false]);
  });

  it("nada: sem tarefa nesse lugar, sem celular, um lugar ou uma pessoa que saiu; a falha do envio vai ao registro", async () => {
    const s = home();
    for (const [p, z] of [["person.ana", "zone.academia"], ["person.carla", "zone.mercado"], ["person.ana", "zone.nada"], ["person.zeca", "zone.mercado"]]) assert.equal(await s.c.chegou(p, z), 0);
    assert.equal(s.foi.length, 0);
    s.lembrar.ha = { send: async () => { throw new Error("sem sinal"); } };
    assert.equal(await s.c.chegou("person.ana", "zone.mercado"), 0);
  });

  it("a chegada que nenhum celular recebeu sai de novo, de minuto em minuto, por meia hora e enquanto a pessoa está lá", async () => {
    for (const n of [2, 6]) {
      const s = home({ "zone.mercado": Array.from({ length: n }, (_, i) => `Item ${i + 1}`) });
      const phones = { send: s.lembrar.ha.send };
      const down = async () => { throw new Error("sem sinal"); };
      const arrives = async (who) => (s.vai("not_home", who), (s.t += 20 * MIN), s.c.chegou(who, s.vai("Mercado", who)));
      s.lembrar.ha.send = down;
      assert.equal(await arrives("person.ana"), 0);
      s.t += MIN;
      await s.c.tick();
      assert.equal(s.foi.length, 0);
      s.lembrar.ha.send = phones.send;
      s.t += MIN;
      await s.c.tick();
      const count = s.foi.length;
      assert.equal(count, n === 2 ? 2 : 1, "voltou, e o aviso foi");
      await s.c.tick();
      assert.equal(s.foi.length, count, "uma vez só");
      // quem já foi embora, e quem chegou há mais de meia hora
      s.lembrar.ha.send = down;
      await arrives("person.beto");
      s.vai("not_home", "person.beto");
      await arrives("person.ana");
      s.t += 30 * MIN;
      await s.c.tick();
      s.lembrar.ha.send = phones.send;
      await s.c.tick();
      assert.equal(s.foi.length, count);
    }
  });

  it("de quem falta: sem celular, sem a localização dele, ou com ela parada", async () => {
    const { c } = home();
    const person = (id, ...deviceTrackers) => ({ entity_id: id, state: "home", attributes: { device_trackers: deviceTrackers } });
    const gps = (id, state = "home", source_type = "gps") => ({ entity_id: id, state, attributes: { source_type } });
    const base = [person("person.ana", "device_tracker.celular_da_ana"), person("person.beto", "device_tracker.celular_do_beto", "device_tracker.roteador")];
    assert.deepEqual(await c.sem([...base, gps("device_tracker.celular_da_ana"), gps("device_tracker.celular_do_beto", "not_home")]), ["Carla"]);
    assert.deepEqual(await c.sem([...base, gps("device_tracker.celular_da_ana", "unknown"), gps("device_tracker.roteador", "home", "router")]), ["Ana", "Beto", "Carla"]);
    assert.deepEqual(await c.sem(null), ["Ana", "Beto", "Carla"]);
  });

  it("a chave leva a pessoa e volta sem ela", () => {
    const k = personKey("todo.casa:u1", "person.ana");
    assert.deepEqual([k, noPerson(k), noPerson("todo.casa:u1")], ["todo.casa:u1|person.ana", "todo.casa:u1", "todo.casa:u1"]);
  });
});

describe("o que o ResolvIA guarda", () => {
  it("os lugares de cada tarefa, pelo nome dela: pôr, mudar o nome, tirar, apagar, a lista que troca de id e o arquivo sujo", () => {
    const dir = tmpDir("rv-chegar-st-");
    const st = new Store(dir, fakeLog());
    assert.deepEqual(placesList(["zone.a", "zone.a", "person.x", 3, "zone.B"]), ["zone.a"]);
    assert.equal(placesList(Array.from({ length: 30 }, (_, i) => `zone.z${i}`)).length, 30);
    st.setArrive("todo.casa", "Comprar pilhas", ["zone.mercado", "zone.home"]);
    assert.deepEqual(st.arriveFor("todo.casa", " comprar  PILHAS"), ["zone.mercado", "zone.home"]);
    st.setArrive("todo.casa", "Comprar pilhas AA", ["zone.mercado"], "Comprar pilhas");
    assert.deepEqual(st.chegar, { "todo.casa": { "comprar pilhas aa": ["zone.mercado"] } });
    st.renameLists({ "todo.casa": "todo.lar" });
    assert.deepEqual(st.arriveFor("todo.lar", "Comprar pilhas AA"), ["zone.mercado"]);
    assert.equal(st.forgetTask("todo.lar", "comprar pilhas aa"), 1);
    assert.deepEqual(st.chegar, {});
    st.setArrive("todo.lar", "Regar", ["zone.home"]);
    st.setArrive("todo.lar", "Regar", []);
    assert.deepEqual(st.chegar, {});
    assert.throws(() => st.setArrive("light.x", "a", []), /to-do/);
    assert.throws(() => st.setArrive("todo.x", " ", []), /name/);
    st.replaceAll({ ...st.data, chegar: { "todo.x": { " Regar ": ["zone.home", "x"], b: [] }, "light.y": { a: ["zone.home"] }, "todo.z": 3 } }, "teste");
    assert.deepEqual(st.chegar, { "todo.x": { regar: ["zone.home"] } });
    assert.equal(st.erase().chegar, 1);
    assert.deepEqual(st.chegar, {});
  });
});

describe("o campo da tela", () => {
  const ALL_PLACES = [{ id: "zone.home", nome: "Casa" }, { id: "zone.mercado", nome: "Mercado" }, { id: "zone.academia", nome: "Academia" }];
  function screen({ lugares: places = ALL_PLACES, sem: without = ["Carla"], owner = null, admin = true, falha: failure = false } = {}) {
    class Base {
      constructor() {
        Object.assign(this, { pedidos: [], erros: [], _form: { target: "todo.casa", chegar: [] } });
        this.hass = { resolvia: {}, callWS: async (m) => {
          this.pedidos.push(m);
          if (failure) throw new Error("sem rede");
          if (m.type === "resolvia/chegar/sem") return { sem: without };
          if (m.type === "resolvia/chegar/set") return { chegar: { [m.entity_id]: { [m.summary.toLowerCase()]: m.lugares } }, lugares: places };
          return { chegar: { "todo.casa": { "comprar pilhas": ["zone.mercado", "zone.saiu"] } }, lugares: places };
        } };
      }
      requestUpdate() {}
      _setForm(x) { Object.assign(this._form, x); }
      _list() { return { owner }; }
      _manages() { return admin; }
      _showToast(t) { this.erros.push(t); }
    }
    return new (ArriveMixin(Base))();
  }
  const field = (p) => p._renderArriveField(p._form);
  const plays = (p, name) => click(field(p), name);

  it("um botão para cada lugar; o que põe também tira; quem recebe e de quem falta a localização", async () => {
    const p = screen();
    assert.equal(p._renderArriveField(p._form), nothing, "antes de o servidor dizer os lugares");
    await p._loadArrive();
    assert.equal(text(field(p)), "Quando chegar em Casa Mercado Academia");
    plays(p, "Mercado");
    assert.deepEqual(p._form.chegar, ["zone.mercado"]);
    assert.match(text(field(p)), /Academia O aviso vai para o celular de quem chegar\.$/);
    await new Promise((r) => setTimeout(r));
    assert.match(text(field(p)), /Carla não recebe: falta a localização do celular no Home Assistant\.$/);
    assert.equal(p.pedidos.filter((m) => m.type === "resolvia/chegar/sem").length, 1, "uma pergunta só");
    plays(p, "Mercado");
    assert.deepEqual(p._form.chegar, []);
  });

  it("a lista de uma pessoa: o aviso é só dela", async () => {
    const p = screen({ owner: "Beto", sem: ["Ana", "Carla"] });
    await p._loadArrive();
    p._form.chegar = ["zone.home"];
    field(p);
    await new Promise((r) => setTimeout(r));
    assert.match(text(field(p)), /O aviso vai para o celular de Beto\.$/);
    p._semLugar = ["Ana", "Beto"];
    assert.match(text(field(p)), /Beto não recebe: falta/);
    const allItems = screen({ sem: ["Ana", "Carla"] });
    await allItems._loadArrive();
    allItems._form.chegar = ["zone.home"];
    allItems._semLugar = ["Ana", "Carla"];
    assert.match(text(field(allItems)), /Ana e Carla não recebem: falta/);
  });

  it("só a Casa no mapa: quem administra lê onde marcar outros; o lugar que saiu do mapa ainda se tira", async () => {
    const p = screen({ lugares: ALL_PLACES.slice(0, 1) });
    await p._loadArrive();
    assert.match(text(field(p)), /Marque outros lugares no mapa do Home Assistant, em Configurações › Áreas, etiquetas e zonas\.$/);
    const beto = screen({ lugares: ALL_PLACES.slice(0, 1), admin: false });
    await beto._loadArrive();
    assert.equal(text(field(beto)), "Quando chegar em Casa");
    beto._form.chegar = ["zone.saiu"];
    plays(beto, "Saiu do mapa");
    assert.deepEqual(beto._form.chegar, []);
  });

  it("a etiqueta da lista diz os lugares que ainda existem", async () => {
    const p = screen();
    await p._loadArrive();
    assert.equal(text(p._renderArriveTag("todo.casa", { summary: "Comprar pilhas" })), "Mercado");
    assert.equal(p._renderArriveTag("todo.casa", { summary: "Outra" }), nothing);
    assert.equal(p._placesSay(["zone.home", "zone.mercado", "zone.academia"]), "Casa, Mercado ou Academia");
  });

  it("salvar: só o que mudou, ou o nome novo; a falha é dita, e sem o servidor nada vai", async () => {
    const p = screen();
    await p._saveTaskArrive("todo.casa", "Regar", { chegar: ["zone.home"], chegarOrig: ["zone.home"] });
    await p._saveTaskArrive("todo.casa", "Regar", {});
    assert.equal(p.pedidos.length, 0);
    await p._saveTaskArrive("todo.casa", "Regar", { chegar: ["zone.home"], chegarOrig: [] });
    await p._saveTaskArrive("todo.casa", "Regar tudo", { chegar: ["zone.home"], chegarOrig: ["zone.home"] }, "Regar");
    assert.deepEqual(p.pedidos.map((m) => [m.summary, m.lugares, m.previous_summary]), [["Regar", ["zone.home"], undefined], ["Regar tudo", ["zone.home"], "Regar"]]);
    assert.deepEqual(p._arriveOf("todo.casa", "Regar tudo"), ["zone.home"]);
    const f = screen({ falha: true });
    await f._loadArrive();
    assert.deepEqual(f._chegar, {});
    await f._loadUnplaced();
    assert.equal(f._semLugar, null);
    await f._setTaskArrive("todo.casa", "Regar", ["zone.home"]);
    assert.match(f.erros.join(" "), /Não consegui guardar o lugar/);
    const demo = screen();
    demo.hass = {};
    await demo._loadArrive();
    await demo._setTaskArrive("todo.casa", "Regar", []);
    assert.equal(demo.pedidos.length, 0);
  });
});
