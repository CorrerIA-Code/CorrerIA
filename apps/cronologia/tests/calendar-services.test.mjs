// Os nomes de fora que vêm das tabelas: as integrações de calendário, as chamadas de vídeo e as regiões do INMET. Tudo inventado.
import { describe, it, afterEach } from "node:test";
import assert from "node:assert/strict";
import services from "../rootfs/app/tables/calendar-services.json" with { type: "json" };
import regions from "../rootfs/app/tables/weather-regions.json" with { type: "json" };
import { checkServices, platform, platformIcon, useServices, viaInternet } from "../rootfs/app/helpers/calendar-services.js";
import { REGIONS, checkRegions, stateCodeOf, useRegions } from "../rootfs/app/integrations/inmet.js";

const copy = (x) => JSON.parse(JSON.stringify(x));

describe("os nomes da agenda, da tabela", () => {
  afterEach(() => { useServices(services.data); useRegions(regions.data); });
  it("um serviço novo entra pela tabela, sem versão nova do módulo", () => {
    assert.deepEqual([platform("agenda_nova"), platformIcon("agenda_nova"), viaInternet("Sala Vidya (2)")], ["Agenda nova", "calendar", false]);
    const data = copy(services.data);
    data.calendarios.push(["agenda_nova", "Agenda da Ana", "briefcase"]);
    data.videochamadas.push("vidya (2");
    checkServices(data);
    useServices(data);
    assert.deepEqual([platform("agenda_nova"), platformIcon("agenda_nova"), viaInternet("Sala Vidya (2)"), viaInternet("Rua Vidya")], ["Agenda da Ana", "briefcase", true, false]);
  });
  it("uma região com outro nome também", () => {
    const data = copy(regions.data);
    data.regioes.GO = ["Goiás", "Região de Goiânia"];
    checkRegions(data);
    useRegions(data);
    assert.deepEqual([stateCodeOf("Região de Goiânia"), stateCodeOf("Centro Goiano"), REGIONS.GO.length], ["GO", "", 2]);
  });
  it("a tabela quebrada não entra", () => {
    for (const wrong of [null, {}, { calendarios: [["x", "", "y"]], videochamadas: ["zoom"] }, { ...services.data, videochamadas: ["Zoom"] }, { ...services.data, calendarios: [["google", "Google", "<svg>"]] }]) assert.throws(() => checkServices(wrong));
    for (const wrong of [null, {}, { regioes: { GO: ["Goiás", "Sul Goiano"] } }, { regioes: { ...regions.data.regioes, GO: ["Goiás"] } }, { regioes: { ...regions.data.regioes, GO: ["Goiás", "<b>1</b>"] } }]) assert.throws(() => checkRegions(wrong));
  });
});
