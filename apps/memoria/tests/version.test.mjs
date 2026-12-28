// The version lives only in config.yaml; the build (npm run build) writes it to helpers/version.js and the preview.
import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "./_source.mjs";
import { VERSION } from "../rootfs/app/helpers/version.js";

test("the version of config.yaml is the one of the server and of the preview (run the build after changing it)", () => {
  const yaml = /^version:\s*"?([\d.]+)"?/m.exec(fs.readFileSync(new URL("../config.yaml", import.meta.url), "utf8"))[1];
  assert.equal(VERSION, yaml);
  assert.ok(fs.readFileSync(new URL("../preview/memoria-preview.html", import.meta.url), "utf8").includes(`"${yaml}"`));
  assert.match(fs.readFileSync(new URL("../CHANGELOG.md", import.meta.url), "utf8"), new RegExp(`^## ${yaml.replace(/\./g, "\\.")}$`, "m"));
});
