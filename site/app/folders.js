// As pastas dos dados, antes de os apps ligarem: uma por app, com o options.json que o Home Assistant poria, a comum (share) e a das fotos.
//   node app/folders.js            (SITE_PASTA, por padrão /dados)
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { APPS } from "./lib/addresses.js";

export function tidy(root) {
  for (const p of ["site", "share", "media", ...APPS.map((a) => a.id)]) fs.mkdirSync(path.join(root, p), { recursive: true });
  for (const a of APPS) {
    const file = path.join(root, a.id, "options.json");
    if (!fs.existsSync(file)) fs.writeFileSync(file, "{}\n");
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) tidy(process.env.SITE_PASTA || "/dados");
