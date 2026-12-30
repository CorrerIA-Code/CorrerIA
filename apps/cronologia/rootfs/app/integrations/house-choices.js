// O que a casa escolheu no CorrerIA e vale aqui também: o Não avisar entre (share/correria/casa.json, sem segredo). Lido de novo quando o arquivo muda.
import fs from "node:fs";
import path from "node:path";

export class HouseChoices {
  constructor(shareDir) {
    this.file = path.join(shareDir, "correria", "casa.json");
    this.when = 0;
    this.data = {};
  }

  read() {
    try {
      const { mtimeMs: when } = fs.statSync(this.file);
      if (when !== this.when) {
        const data = JSON.parse(fs.readFileSync(this.file, "utf8"));
        this.data = data && typeof data === "object" ? data : {};
        this.when = when;
      }
    } catch {
      this.data = {}; // sem o CorrerIA, ou com o arquivo pela metade: vale o daqui
      this.when = 0;
    }
    return this.data;
  }
}
