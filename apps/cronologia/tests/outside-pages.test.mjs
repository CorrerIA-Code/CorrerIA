// As páginas de fora que a tela só abre, da tabela dos endereços: o que entra, o que é recusado e a que saiu do ar.
import assert from "node:assert/strict";
import fs from "node:fs";
import { test } from "node:test";
import { TABLE, checkPages, outsidePage, outsidePages, usePages } from "../rootfs/app/services/outside-pages.js";

const DATA = JSON.parse(fs.readFileSync(new URL(`../../../shared/tables/${TABLE}.json`, import.meta.url), "utf8")).data;

test("a que veio com o módulo", () => {
  checkPages(DATA);
  usePages(DATA);
  assert.equal(outsidePage("esocial"), "https://www.gov.br/esocial/pt-br");
  assert.deepEqual(Object.keys(outsidePages()).sort(), ["esocial", "inmet_page", "ms365_calendar"], "só as daqui vão para a tela");
});

test("no domínio de sempre ou vazia", () => {
  for (const good of ["", "https://www.gov.br/", "https://www.gov.br/outra/pagina.html"]) checkPages({ ...DATA, esocial: good });
  for (const bad of ["http://www.gov.br/x", "https://www.gov.br.exemplo.org/x", "https://maugov.br/x", "https://ana@www.gov.br/x", "https://www.gov.br:8443/x", "javascript:alert(1)", "https://www.gov.br/a b", " ", null, 3, undefined])
    assert.throws(() => checkPages({ ...DATA, esocial: bad }), /esocial/, String(bad));
  for (const bad of [null, [], {}]) assert.throws(() => checkPages(bad));
});

test("a que saiu do ar fica vazia para a tela", () => {
  usePages({ ...DATA, ms365_calendar: "" });
  assert.equal(outsidePage("ms365_calendar"), "");
  usePages(DATA);
});
