// Lembrar ao chegar num lugar: quem chega, a que lugar, o que recebe (services/on-arrival.js), o que o app guarda (data/store.js) e o campo da tela
// (frontend/src/components/on-arrival.js). Casa inventada.
import { click, text } from "./_lit.mjs";
import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { Chegar, chaveDaPessoa, semPessoa } from "../rootfs/app/services/on-arrival.js";
import { Lembrar } from "../rootfs/app/shared/remind.js";
import { Store, lugaresList } from "../rootfs/app/data/store.js";
import { nothing } from "../frontend/vendor/lit-all.min.js";
import { ChegarMixin } from "../frontend/src/components/on-arrival.js";
import { fakeLog, tmpDir } from "./_helpers.mjs";

const MIN = 60 * 1000;
const PESSOAS = [
  { id: "person.ana", name: "Ana", user_id: "u-ana", phones: ["mobile_app_celular_da_ana"] },
  { id: "person.beto", name: "Beto", user_id: "u-beto", phones: ["mobile_app_celular_do_beto"] },
  { id: "person.carla", name: "Carla", user_id: null, phones: [] },
];
const zona = (nome, passive = false) => ({ state: "0", attributes: { friendly_name: nome, passive } });

function casa(itens = { "zone.mercado": ["Comprar pilhas"] }) {
  const s = { t: new Date(2026, 11, 26, 10, 0).getTime(), foi: [], itens, log: fakeLog() };
  const ha = { ready: true, send: async (m) => void s.foi.push(m) };
  s.lembrar = new Lembrar({
    app: "ResolvIA", ha, dir: tmpDir("rv-chegar-"), icone: "mdi:check", log: s.log, agora: () => s.t, acabou: "Já foi.",
    acha: (k) => (Object.values(s.itens).flat().includes(semPessoa(k).slice(10)) ? { nome: semPessoa(k).slice(10), mais: "" } : null),
    conclui: async () => {},
  });
  s.c = new Chegar({ ha, lembrar: s.lembrar, icone: "mdi:map", log: s.log, agora: () => s.t, pessoas: async () => PESSOAS, url: () => "/app/x", tarefas: (z, nome) => (s.para || (() => s.itens[z] || []))(z, nome).map((n) => ({ chave: `todo.casa:${n}`, nome: n })) });
  s.c.zona("zone.home", zona("Rua das Flores"));
  s.c.zona("zone.mercado", zona("Mercado"));
  s.c.zona("zone.academia", zona("Academia"));
  s.vai = (estado, quem = "person.ana") => s.c.pessoa(quem, { state: estado });
  s.avisos = () => s.foi.map((m) => [m.service, m.service_data.title, m.service_data.message]);
  return s;
}

describe("as chegadas", () => {
  it("os lugares: Casa na frente, os outros pelo nome; o passivo e o apagado ficam de fora", () => {
    const { c } = casa();
    c.zona("zone.rua", zona("Rua", true));
    assert.deepEqual(c.lista(), [{ id: "zone.home", nome: "Casa" }, { id: "zone.academia", nome: "Academia" }, { id: "zone.mercado", nome: "Mercado" }]);
    c.zona("zone.academia", null);
    c.zona("zone.sem_nome", { state: "0" });
    assert.deepEqual(c.lista().map((z) => z.nome), ["Casa", "Mercado", "sem_nome"]);
  });

  it("só quem chega: a primeira vez, o mesmo lugar, a saída e o celular sem sinal não contam", () => {
    const s = casa();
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
    const s = casa();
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
    const s = casa();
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
    const muitas = (n) => Array.from({ length: n }, (_, i) => `Item ${i + 1}`);
    const s = casa({ "zone.mercado": muitas(5) });
    assert.equal(await s.c.chegou("person.ana", "zone.mercado"), 5);
    const m = casa({ "zone.mercado": muitas(12) });
    assert.equal(await m.c.chegou("person.ana", "zone.mercado"), 1);
    const { title, message, data } = m.foi[0].service_data;
    assert.equal(title, "ResolvIA · 📍 Mercado: 12 itens");
    assert.deepEqual([message.split("\n").length, message.split("\n")[0], message.split("\n").at(-1)], [11, "• Item 1", "e mais 2"]);
    assert.deepEqual([data.url, data.actions], ["/app/x", undefined]);
    const seis = casa({ "zone.mercado": muitas(6) });
    seis.c.url = () => null;
    await seis.c.chegou("person.ana", "zone.mercado");
    assert.deepEqual([seis.foi[0].service_data.message.split("\n").length, "url" in seis.foi[0].service_data.data], [6, false]);
  });

  it("nada: sem tarefa nesse lugar, sem celular, um lugar ou uma pessoa que saiu; a falha do envio vai ao registro", async () => {
    const s = casa();
    for (const [p, z] of [["person.ana", "zone.academia"], ["person.carla", "zone.mercado"], ["person.ana", "zone.nada"], ["person.zeca", "zone.mercado"]]) assert.equal(await s.c.chegou(p, z), 0);
    assert.equal(s.foi.length, 0);
    s.lembrar.ha = { send: async () => { throw new Error("sem sinal"); } };
    assert.equal(await s.c.chegou("person.ana", "zone.mercado"), 0);
  });

  it("de quem falta: sem celular, sem a localização dele, ou com ela parada", async () => {
    const { c } = casa();
    const pessoa = (id, ...device_trackers) => ({ entity_id: id, state: "home", attributes: { device_trackers } });
    const gps = (id, state = "home", source_type = "gps") => ({ entity_id: id, state, attributes: { source_type } });
    const base = [pessoa("person.ana", "device_tracker.celular_da_ana"), pessoa("person.beto", "device_tracker.celular_do_beto", "device_tracker.roteador")];
    assert.deepEqual(await c.sem([...base, gps("device_tracker.celular_da_ana"), gps("device_tracker.celular_do_beto", "not_home")]), ["Carla"]);
    assert.deepEqual(await c.sem([...base, gps("device_tracker.celular_da_ana", "unknown"), gps("device_tracker.roteador", "home", "router")]), ["Ana", "Beto", "Carla"]);
    assert.deepEqual(await c.sem(null), ["Ana", "Beto", "Carla"]);
  });

  it("a chave leva a pessoa e volta sem ela", () => {
    const k = chaveDaPessoa("todo.casa:u1", "person.ana");
    assert.deepEqual([k, semPessoa(k), semPessoa("todo.casa:u1")], ["todo.casa:u1|person.ana", "todo.casa:u1", "todo.casa:u1"]);
  });
});

describe("o que o ResolvIA guarda", () => {
  it("os lugares de cada tarefa, pelo nome dela: pôr, mudar o nome, tirar, apagar, a lista que troca de id e o arquivo sujo", () => {
    const dir = tmpDir("rv-chegar-st-");
    const st = new Store(dir, fakeLog());
    assert.deepEqual(lugaresList(["zone.a", "zone.a", "person.x", 3, "zone.B"]), ["zone.a"]);
    assert.equal(lugaresList(Array.from({ length: 30 }, (_, i) => `zone.z${i}`)).length, 10);
    st.setChegar("todo.casa", "Comprar pilhas", ["zone.mercado", "zone.home"]);
    assert.deepEqual(st.chegarFor("todo.casa", " comprar  PILHAS"), ["zone.mercado", "zone.home"]);
    st.setChegar("todo.casa", "Comprar pilhas AA", ["zone.mercado"], "Comprar pilhas");
    assert.deepEqual(st.chegar, { "todo.casa": { "comprar pilhas aa": ["zone.mercado"] } });
    st.renameLists({ "todo.casa": "todo.lar" });
    assert.deepEqual(st.chegarFor("todo.lar", "Comprar pilhas AA"), ["zone.mercado"]);
    assert.equal(st.forgetTask("todo.lar", "comprar pilhas aa"), 1);
    assert.deepEqual(st.chegar, {});
    st.setChegar("todo.lar", "Regar", ["zone.home"]);
    st.setChegar("todo.lar", "Regar", []);
    assert.deepEqual(st.chegar, {});
    assert.throws(() => st.setChegar("light.x", "a", []), /to-do/);
    assert.throws(() => st.setChegar("todo.x", " ", []), /name/);
    st.replaceAll({ ...st.data, chegar: { "todo.x": { " Regar ": ["zone.home", "x"], b: [] }, "light.y": { a: ["zone.home"] }, "todo.z": 3 } }, "teste");
    assert.deepEqual(st.chegar, { "todo.x": { regar: ["zone.home"] } });
    assert.equal(st.erase().chegar, 1);
    assert.deepEqual(st.chegar, {});
  });
});

describe("o campo da tela", () => {
  const LUGARES = [{ id: "zone.home", nome: "Casa" }, { id: "zone.mercado", nome: "Mercado" }, { id: "zone.academia", nome: "Academia" }];
  function tela({ lugares = LUGARES, sem = ["Carla"], owner = null, admin = true, falha = false } = {}) {
    class Base {
      constructor() {
        Object.assign(this, { pedidos: [], erros: [], _form: { target: "todo.casa", chegar: [] } });
        this.hass = { resolvia: {}, callWS: async (m) => {
          this.pedidos.push(m);
          if (falha) throw new Error("sem rede");
          if (m.type === "resolvia/chegar/sem") return { sem };
          if (m.type === "resolvia/chegar/set") return { chegar: { [m.entity_id]: { [m.summary.toLowerCase()]: m.lugares } }, lugares };
          return { chegar: { "todo.casa": { "comprar pilhas": ["zone.mercado", "zone.saiu"] } }, lugares };
        } };
      }
      requestUpdate() {}
      _setForm(x) { Object.assign(this._form, x); }
      _list() { return { owner }; }
      _administra() { return admin; }
      _showToast(t) { this.erros.push(t); }
    }
    return new (ChegarMixin(Base))();
  }
  const campo = (p) => p._renderChegarField(p._form);
  const toca = (p, nome) => click(campo(p), nome);

  it("um botão para cada lugar; o que põe também tira; quem recebe e de quem falta a localização", async () => {
    const p = tela();
    assert.equal(p._renderChegarField(p._form), nothing, "antes de o servidor dizer os lugares");
    await p._loadChegar();
    assert.equal(text(campo(p)), "Quando chegar em Casa Mercado Academia");
    toca(p, "Mercado");
    assert.deepEqual(p._form.chegar, ["zone.mercado"]);
    assert.match(text(campo(p)), /Academia O aviso vai para o celular de quem chegar\.$/);
    await new Promise((r) => setTimeout(r));
    assert.match(text(campo(p)), /Carla não recebe: falta a localização do celular no Home Assistant\.$/);
    assert.equal(p.pedidos.filter((m) => m.type === "resolvia/chegar/sem").length, 1, "uma pergunta só");
    toca(p, "Mercado");
    assert.deepEqual(p._form.chegar, []);
  });

  it("a lista de uma pessoa: o aviso é só dela", async () => {
    const p = tela({ owner: "Beto", sem: ["Ana", "Carla"] });
    await p._loadChegar();
    p._form.chegar = ["zone.home"];
    campo(p);
    await new Promise((r) => setTimeout(r));
    assert.match(text(campo(p)), /O aviso vai para o celular de Beto\.$/);
    p._semLugar = ["Ana", "Beto"];
    assert.match(text(campo(p)), /Beto não recebe: falta/);
    const todos = tela({ sem: ["Ana", "Carla"] });
    await todos._loadChegar();
    todos._form.chegar = ["zone.home"];
    todos._semLugar = ["Ana", "Carla"];
    assert.match(text(campo(todos)), /Ana e Carla não recebem: falta/);
  });

  it("só a Casa no mapa: quem administra lê onde marcar outros; o lugar que saiu do mapa ainda se tira", async () => {
    const p = tela({ lugares: LUGARES.slice(0, 1) });
    await p._loadChegar();
    assert.match(text(campo(p)), /Marque outros lugares no mapa do Home Assistant, em Configurações › Áreas, etiquetas e zonas\.$/);
    const beto = tela({ lugares: LUGARES.slice(0, 1), admin: false });
    await beto._loadChegar();
    assert.equal(text(campo(beto)), "Quando chegar em Casa");
    beto._form.chegar = ["zone.saiu"];
    toca(beto, "Saiu do mapa");
    assert.deepEqual(beto._form.chegar, []);
  });

  it("a etiqueta da lista diz os lugares que ainda existem", async () => {
    const p = tela();
    await p._loadChegar();
    assert.equal(text(p._renderChegarTag("todo.casa", { summary: "Comprar pilhas" })), "Mercado");
    assert.equal(p._renderChegarTag("todo.casa", { summary: "Outra" }), nothing);
    assert.equal(p._lugaresDizem(["zone.home", "zone.mercado", "zone.academia"]), "Casa, Mercado ou Academia");
  });

  it("salvar: só o que mudou, ou o nome novo; a falha é dita, e sem o servidor nada vai", async () => {
    const p = tela();
    await p._saveTaskChegar("todo.casa", "Regar", { chegar: ["zone.home"], chegarOrig: ["zone.home"] });
    await p._saveTaskChegar("todo.casa", "Regar", {});
    assert.equal(p.pedidos.length, 0);
    await p._saveTaskChegar("todo.casa", "Regar", { chegar: ["zone.home"], chegarOrig: [] });
    await p._saveTaskChegar("todo.casa", "Regar tudo", { chegar: ["zone.home"], chegarOrig: ["zone.home"] }, "Regar");
    assert.deepEqual(p.pedidos.map((m) => [m.summary, m.lugares, m.previous_summary]), [["Regar", ["zone.home"], undefined], ["Regar tudo", ["zone.home"], "Regar"]]);
    assert.deepEqual(p._chegarOf("todo.casa", "Regar tudo"), ["zone.home"]);
    const f = tela({ falha: true });
    await f._loadChegar();
    assert.deepEqual(f._chegar, {});
    await f._loadSemLugar();
    assert.equal(f._semLugar, null);
    await f._setTaskChegar("todo.casa", "Regar", ["zone.home"]);
    assert.match(f.erros.join(" "), /Não consegui guardar o lugar/);
    const demo = tela();
    demo.hass = {};
    await demo._loadChegar();
    await demo._setTaskChegar("todo.casa", "Regar", []);
    assert.equal(demo.pedidos.length, 0);
  });
});
