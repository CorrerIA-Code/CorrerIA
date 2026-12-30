// O dia em AAAA-MM-DD e de volta (shared/dates.js).
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { fromIsoDay, toIsoDay } from "../rootfs/app/shared/dates.js";

describe("the day in ISO format", () => {
  it("is the day of the house, not of London", () => {
    assert.equal(toIsoDay(new Date(2026, 0, 5, 0, 0, 1)), "2026-01-05");
    assert.equal(toIsoDay(new Date(2026, 11, 31, 23, 59, 59).getTime()), "2026-12-31", "também dos milissegundos");
  });

  it("goes back to midnight of that day", () => {
    for (const day of ["2026-01-05", "2024-02-29"]) {
      assert.equal(toIsoDay(fromIsoDay(day)), day);
      assert.equal(fromIsoDay(day).getHours(), 0);
      assert.equal(toIsoDay(fromIsoDay(`${day}T10:20:00`)), day, "com a hora depois");
    }
    for (const bad of ["", "x", null]) assert.ok(Number.isNaN(fromIsoDay(bad).getTime()));
  });
});
