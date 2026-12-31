// O toque de uma etiqueta feito sem internet, que o aplicativo do Android manda depois: até quando ele vale.
import { it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";

it("o CronologIA e o aplicativo do Android guardam o toque pelo mesmo tempo, e ele passa de uma viagem comprida", () => {
  const days = (file, pattern) => {
    const found = pattern.exec(fs.readFileSync(new URL(file, import.meta.url), "utf8"));
    return found && Number(found[1]);
  };
  const here = days("../rootfs/app/routes/tag-touch.js", /MAX_AGE = (\d+) \* 24 \* 60 \* 60 \* 1000/);
  const phone = days("../../../android/phone/src/main/java/br/com/correria/app/TouchQueue.kt", /MAX_AGE = (\d+) \* 24 \* 60 \* 60_000L/);
  assert.deepEqual([here, phone], [90, 90]);
});
