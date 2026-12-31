// A conferência dos endereços da service-addresses.json (shared/node/table-addresses.js): só https e só do domínio de sempre.
import { it } from "node:test";
import assert from "node:assert/strict";
import bundled from "../rootfs/app/tables/service-addresses.json" with { type: "json" };
import { ADDRESS } from "../rootfs/app/integrations/civil-defense.js";
import { addresses } from "../rootfs/app/shared/key-domains.js";
import { checkAddresses } from "../rootfs/app/shared/table-addresses.js";

const DOMAIN = addresses(ADDRESS)[ADDRESS];

it("o endereço da tabela só vale no domínio de sempre", () => {
  checkAddresses(bundled.data, { [ADDRESS]: DOMAIN });
  checkAddresses({ x: "https://mdr.gov.br/a" }, { x: DOMAIN });
  for (const wrong of [undefined, "", 3, "http://idapfile.mdr.gov.br/a", "https://mdr.gov.br.exemplo.com/a", "https://exemplomdr.gov.br/a", "https://ana@mdr.gov.br/a", "https://mdr.gov.br:8443/a", "https://mdr.gov.br/a?x=1", "https://mdr.gov.br/a#x", "https://mdr.gov.br/a/", "javascript:alert(1)"])
    assert.throws(() => checkAddresses({ x: wrong }, { x: DOMAIN }), /o endereço x/, String(wrong));
  assert.throws(() => checkAddresses(null, { x: DOMAIN }));
});
