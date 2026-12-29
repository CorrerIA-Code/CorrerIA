// As pastas dos dados, antes de os apps ligarem: uma por app, com o options.json que o Home Assistant poria, a comum (share) e a das fotos.
//   node app/folders.js            (SITE_PASTA, por padrão /dados)
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { APPS } from "./lib/addresses.js";

export function arrumar(raiz) {
  for (const p of ["site", "share", "media", ...APPS.map((a) => a.id)]) fs.mkdirSync(path.join(raiz, p), { recursive: true });
  for (const a of APPS) {
    const arq = path.join(raiz, a.id, "options.json");
    if (!fs.existsSync(arq)) fs.writeFileSync(arq, "{}\n");
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) arrumar(process.env.SITE_PASTA || "/dados");
