// The phones of a person (shared/phones.js, identical in the ResolvIA): the mobile apps among the devices their person
// tracks in Home Assistant, named after the device (not the tracker), as Home Assistant names the service.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { slug, trackerDevices, trackerPhones, appTitle } from "../rootfs/app/shared/phones.js";

const NOTIFY = new Set(["mobile_app_celular_do_davi", "mobile_app_relogio_davi", "mobile_app_note_davi", "mobile_app_celular_da_aurora"]);
const REG = {
  entities: [
    { ei: "device_tracker.meu_celular", di: "d1" },
    { ei: "device_tracker.relogio", di: "d2" },
    { ei: "device_tracker.note_davi", di: "d3" },
    { ei: "device_tracker.sem_aparelho" },
    { ei: "light.sala", di: "d1" },
  ],
  devices: [
    { id: "d1", name: "Celular do Davi", name_by_user: "Telefone Davi", identifiers: [["mobile_app", "x"]] },
    { id: "d2", name: "Relógio Davi", identifiers: [["mobile_app", "y"]] },
    { id: "d3", name: "note_davi", identifiers: [["mac", "02:00"]] },
  ],
};
const ha = (fail) => ({ send: async (m) => { if (fail) throw new Error("unauthorized"); return m.type === "config/device_registry/list" ? REG.devices : { entities: REG.entities }; } });

describe("phones of a person", () => {
  it("slug: as Home Assistant names a service", () => {
    assert.equal(slug("Relógio Davi"), "relogio_davi");
    assert.equal(slug("  Celular 2 da Aurora! "), "celular_2_da_aurora");
  });
  it("by the device of the tracker: the name the app registered, not the tracker nor the name given in Home Assistant", async () => {
    const devices = await trackerDevices(ha());
    assert.deepEqual([...devices.keys()], ["device_tracker.meu_celular", "device_tracker.relogio", "device_tracker.note_davi", "device_tracker.sem_aparelho"]);
    assert.deepEqual(trackerPhones(["device_tracker.meu_celular", "device_tracker.relogio"], NOTIFY, devices), ["mobile_app_celular_do_davi", "mobile_app_relogio_davi"], "the phone and the watch");
  });
  it("a tracker of another kind (the router) or without a device is no phone, even with a service named like it", async () => {
    const devices = await trackerDevices(ha());
    assert.deepEqual(trackerPhones(["device_tracker.note_davi", "device_tracker.sem_aparelho"], NOTIFY, devices), []);
  });
  it("without the registries, or a tracker not in them: by the tracker's id", async () => {
    assert.equal(await trackerDevices(ha(true)), null);
    assert.deepEqual(trackerPhones(["device_tracker.celular_da_aurora", "device_tracker.meu_celular"], NOTIFY, null), ["mobile_app_celular_da_aurora"]);
    assert.deepEqual(trackerPhones(["device_tracker.celular_da_aurora"], NOTIFY, await trackerDevices(ha())), ["mobile_app_celular_da_aurora"]);
    assert.deepEqual(trackerPhones(null, NOTIFY, null), []);
  });
  it("one phone once, even tracked twice", async () => {
    assert.deepEqual(trackerPhones(["device_tracker.meu_celular", "device_tracker.celular_do_davi"], NOTIFY, await trackerDevices(ha())), ["mobile_app_celular_do_davi"]);
  });
  it("edge cases: empty slug, invalid registry payloads, missing device name/identifiers, and appTitle", async () => {
    assert.equal(slug(""), "");
    assert.equal(slug(null), "");
    assert.equal(await trackerDevices({ send: async () => null }), null);
    assert.equal(await trackerDevices({ send: async (m) => (m.type.includes("entity") ? { entities: [] } : null) }), null);
    const partial = await trackerDevices({
      send: async (m) => (m.type.includes("entity")
        ? { entities: [{ ei: "" }, { ei: "device_tracker.sem_nome", di: "d9" }, { ei: "device_tracker.fantasma", di: "missing" }] }
        : [{ id: "d9" }]),
    });
    assert.deepEqual(partial.get("device_tracker.sem_nome"), { id: "d9", name: "", mobile: false });
    assert.equal(partial.get("device_tracker.fantasma"), null);
    assert.equal(appTitle("CronologIA", ""), "CronologIA");
    assert.equal(appTitle("CronologIA", null), "CronologIA");
    assert.equal(appTitle("CronologIA", "Vence hoje"), "CronologIA · Vence hoje");
    assert.equal(appTitle("CronologIA", "CronologIA · Vence hoje"), "CronologIA · Vence hoje");
  });
});
