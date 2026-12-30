// O arquivo dos dados e o que a tela conta dele (igual no ResolvIA, no CronologIA e no MemorIA: tools/iguais.py; a tela é
// o frontend/src/shared/data-notice.js). A família:
//  - o arquivo que não abre fica guardado ao lado (<arquivo>.ilegivel-<data>), e o app volta sozinho à última versão boa e
//    diz a que dia voltou, até alguém tocar em Entendi (também depois de reiniciar: fica no voltou.json);
//  - sem nenhuma versão boa, nada é gravado por cima até alguém restaurar, importar ou começar do zero;
//  - o app só diz que guardou quando guardou: a gravação que falha (o disco cheio) aparece na tela, e o app tenta de novo.
// Com o banco SQLite (shared/database.js), é o mesmo, com o banco no lugar do arquivo: o ruim fica em <app>.db.ruim-<data>, e o banco é refeito
// de uma vez, com os dados bons dentro. O banco que estraga com o app aberto é refeito com o que está na memória: nada se perde.
import fs from "node:fs";
import path from "node:path";

/** De quanto em quanto tempo a gravação que falhou é tentada de novo. */
export const TRY_AGAIN = 30000;
export const DID_NOT_OPEN = "Os dados não abriram. Restaure um backup ou importe um arquivo.";
const FULL = new Set(["ENOSPC", "EDQUOT"]);
const pad = (n) => String(n).padStart(2, "0");
const stamp = (d = new Date()) =>
  `${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}-${pad(d.getHours())}${pad(d.getMinutes())}${pad(d.getSeconds())}`;

/** Quando a versão foi guardada, pelo nome dela (<app>-AAAAMMDD-HHMMSS[mmm]-motivo.json): ISO, ou "". */
export function whenItWas(name) {
  const m = /-(\d{4})(\d{2})(\d{2})-(\d{2})(\d{2})(\d{2})(\d{3})?-/.exec(name || "");
  return m ? new Date(+m[1], +m[2] - 1, +m[3], +m[4], +m[5], +m[6], +(m[7] || 0)).toISOString() : "";
}

/** O que ficou pela metade (o disco encheu no meio) sai; o que não der para apagar fica. */
export function remove(file) {
  try {
    fs.rmSync(file, { force: true });
  } catch {
    /* uma pasta com esse nome, ou sem permissão */
  }
}

/**
 * Pede ao disco para gravar de verdade o arquivo que acabou de ser trocado e a pasta dele, sem segurar o app. Sem isto, uma
 * falta de luz nos segundos seguintes levava a última mudança. No Windows (só os testes), não dá para pedir numa pasta.
 */
export async function noDisco(file, system = process.platform) {
  if (system === "win32") return;
  for (const target of [file, path.dirname(file)]) {
    let f = null;
    try {
      f = await fs.promises.open(target, "r");
      await f.sync();
    } catch {
      /* o arquivo já foi trocado de novo, ou o disco não aceita o pedido: vale a gravação de sempre */
    } finally {
      if (f) await f.close().catch(() => {});
    }
  }
}

export class NoticeData {
  /** file: o arquivo dos dados; banco: o shared/database.js, no app que já guarda nele (o file é o de antes). */
  constructor(file, log, bank = null) {
    this.file = file;
    this.log = log;
    this.banco = bank;
    this.marca = path.join(path.dirname(file), "voltou.json");
    this.ruim = false; // o arquivo que não abre ainda está no lugar…
    this.guardado = false; // …e a cópia dele já está ao lado
    this.naoAbriu = false;
    this.falha = "";
    this.voltou = "";
    this.telas = new Set();
    try {
      const { em: at } = JSON.parse(fs.readFileSync(this.marca, "utf8"));
      if (!Number.isNaN(Date.parse(at))) this.voltou = at;
    } catch {
      /* nenhum recado */
    }
  }

  /** Onde os dados estão: o banco ou, sem ele, o arquivo. */
  get onde() {
    return this.banco ? this.banco.caminho() : this.file;
  }

  get inDatabase() {
    return !!this.banco && this.onde === this.banco.arquivo;
  }

  /**
   * O arquivo existe e não abre (`porque`). `versao`: a versão anterior mais nova que abre ({name, em}; em: de quando ela é, quando o
   * nome não diz), ou null. Devolve se a casa abre com ela (e aí o app grava já por cima do ruim, guardado ao lado).
   */
  broke(why, version) {
    this.ruim = true;
    const { onde: where } = this;
    if (!version) {
      this.naoAbriu = true;
      this.log.warn(`Não consegui ler ${where}: ${why}. Nenhuma versão anterior abre: nada é gravado por cima até restaurar um backup, importar ou começar do zero.`);
      return false;
    }
    this.voltou = whenItWas(version.name) || version.em || new Date().toISOString();
    try {
      fs.writeFileSync(this.marca, JSON.stringify({ em: this.voltou })); // antes de tudo: faltar luz no meio não faz disto uma casa nova
    } catch {
      /* sem o arquivo, o recado vale até reiniciar */
    }
    const name = this._store();
    this.log.warn(
      `Não consegui ler ${where}: ${why}. ${name === null ? "Não deu para guardar uma cópia dele: nada é salvo por cima." : name && `Ele ficou guardado em ${path.basename(name)}.`} Abri a versão anterior ${version.name}.`,
    );
    return true;
  }

  /** O arquivo ruim, guardado ao lado: uma cópia ou, sem conseguir ler, ele mesmo, movido. O caminho, "" (não há o que guardar) ou null (não deu). */
  _store() {
    const { onde: where, inDatabase } = this;
    if (inDatabase && !fs.existsSync(where)) return ""; // o banco sumiu
    const base = `${where}.${inDatabase ? "ruim" : "ilegivel"}-${stamp()}`;
    let name = base;
    for (let n = 2; fs.existsSync(name); n++) name = `${base}-${n}`;
    try {
      fs.copyFileSync(where, name, fs.constants.COPYFILE_EXCL);
    } catch (e) {
      remove(name); // o disco encheu no meio da cópia
      this.semCopia = e.code;
      if (inDatabase && FULL.has(e.code)) return null; // sem espaço, o banco também não se refaz: ele espera no lugar
      try {
        fs.renameSync(where, name);
        this.ruim = inDatabase; // o banco ainda tem de ser refeito
      } catch {
        return null;
      }
    }
    this.guardado = true;
    return name;
  }

  /**
   * Grava os dados (o objeto; sem o banco, pode ser já o texto) de uma vez e devolve se gravou. Nunca por cima do que não abre sem antes
   * guardar uma cópia; sem nenhuma versão boa, só depois de alguém escolher (trocados).
   */
  gravar(data) {
    if (this.naoAbriu) return false;
    try {
      try {
        this._by(data);
      } catch (err) {
        if (err.code !== "BANCO_RUIM" || this.ruim) throw err;
        this.refazer(err.message);
        this._by(data);
      }
    } catch (err) {
      this._failed(FULL.has(err.code) ? "cheio" : "erro", () => this.log.error(`Não consegui salvar ${this.onde}: ${err.message}. Tento de novo a cada 30 segundos.`));
      return false;
    }
    this.ruim = false;
    this._failed("", () => this.log.info(`${this.onde}: a gravação voltou.`));
    return true;
  }

  /** O banco estragou, mas os dados estão inteiros na memória: na próxima gravação, o ruim fica ao lado, e o banco nasce de novo com eles. */
  refazer(why) {
    this.log.warn(`${this.onde}: ${why}. Faço outro banco com os dados de agora.`);
    Object.assign(this, { ruim: true, guardado: false });
  }

  _by(data) {
    if (this.ruim && !this.guardado && this._store() === null) throw Object.assign(new Error("o arquivo que não abre ainda não foi guardado"), { code: this.semCopia });
    if (this.banco) return this.ruim && this.inDatabase ? this.banco.repor(this.banco.principal, data) : this.banco.gravar(this.banco.principal, data);
    const tmp = `${this.file}.tmp`;
    try {
      fs.writeFileSync(tmp, typeof data === "string" ? data : JSON.stringify(data));
      fs.renameSync(tmp, this.file);
      this._requestDisk();
    } catch (err) {
      remove(tmp);
      throw err;
    }
  }

  /** Um pedido por vez: o que é gravado enquanto o disco trabalha entra num pedido só, no fim. */
  _requestDisk() {
    this.pedir = true;
    if (this.pedindo) return;
    this.pedindo = (async () => {
      while (this.pedir) {
        this.pedir = false;
        await noDisco(this.file);
      }
      this.pedindo = null;
    })();
  }

  _failed(failure, record) {
    if (failure === this.falha) return;
    this.falha = failure;
    record();
    this._say();
  }

  /** Os dados trocados por outros (Importar, Restaurar, Começar do zero): o recado sai, e o app volta a gravar. */
  swappedItems() {
    this.naoAbriu = false;
    this.entendi();
  }

  /** O Entendi do cartão: o recado sai para a casa toda. */
  entendi() {
    this.voltou = "";
    remove(this.marca);
    this._say();
  }

  /** O Exportar e o Criar backup não guardam uma casa vazia no lugar da que não abriu. */
  conferir() {
    if (this.naoAbriu) throw Object.assign(new Error(DID_NOT_OPEN), { code: "nao_abriu" });
  }

  /** Uma tela aberta: ouve o estado ao entrar, se há o que contar, e cada mudança. */
  avisar(ws) {
    this.telas.add(ws);
    ws.on("close", () => this.telas.delete(ws));
    if (this.voltou || this.naoAbriu || this.falha || this.semBanco) ws.send(this._text());
  }

  /** Os dados não passaram para o banco (sem espaço, por exemplo): o app segue nos arquivos de antes, e a aba Dados diz. */
  get semBanco() {
    return !!this.banco && !!this.banco.falhou;
  }

  _text() {
    return JSON.stringify({ type: "dados", voltou: this.voltou, nao_abriu: this.naoAbriu, falha: this.falha, ...(this.semBanco ? { sem_banco: true } : {}) });
  }

  _say() {
    for (const ws of this.telas) ws.send(this._text());
  }
}
