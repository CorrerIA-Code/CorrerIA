// Mais › Configurações › Dados, in the order of all the apps of the family: Exportar (ZIP, CSV, JSON, .ics),
// Backup na pasta share (share/cronologia), Importar (the app's data or the events of a .ics), Versões
// anteriores, Onde ficam os dados and Começar do zero. Mixed into <cronologia-app>.
import { html, nothing, unsafeSVG } from "../../../vendor/lit-all.min.js";
import { ICONS } from "../../helpers/icons.js";
import { plural, clip, hm, ymd, parseWhen, rruleLabel, freqOf, weekDaysOf, withWeekDays } from "../../helpers/util.js";
import { DataPanelBase } from "../../shared/data-panel.js";
import { dataBR } from "../../../../rootfs/app/services/vacinas-regras.js";

const icon = (name, cls = "") =>
  html`<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name] || ICONS.calendar)}</svg>`;

const lista = (nomes) => nomes.join(", ").replace(/, ([^,]*)$/, " e $1");
const quais = (x) => lista(x.eventos > x.quais.length ? [...x.quais, "outros"] : x.quais);
/** Por que os eventos de um calendário não voltaram (ou não saíram), com o que fazer. */
const PORQUE = {
  sem_calendario: () => "Este calendário não existe mais. Crie um com esse nome no Home Assistant e tente de novo.",
  sem_resposta: () => "O calendário não respondeu. Tente de novo daqui a pouco.",
  so_leitura: () => "O calendário só deixa ler. Libere a edição no Home Assistant e tente de novo.",
  recusou: (x) => `O calendário não aceitou ${quais(x)}. Crie de novo no Adicionar.`,
  limite: () => "O CronologIA traz até 2.000 de cada vez. Faça de novo para trazer o resto.",
  ficou: (x) => `${x.eventos === 1 ? "Continua" : "Continuam"} no calendário: ${quais(x)}. Toque em Apagar tudo de novo.`,
  // o dia mudado, ou o tirado, de uma série que voltou
  dia_igual: (x) => `${x.eventos === 1 ? "Ficou" : "Ficaram"} como nos outros dias: ${quais(x)}. Mude de novo no Calendário.`,
  dia_a_mais: (x) => `${x.eventos === 1 ? "Ficou" : "Ficaram"} a mais: ${quais(x)}. Apague no Calendário.`,
};
export const porque = (x) => (PORQUE[x.motivo] || PORQUE.sem_resposta)(x);
const quantos = (x) => (/^dia_/.test(x.motivo) ? plural(x.eventos, "dia", "dias") : plural(x.eventos, "evento", "eventos"));
const p2 = (n) => String(n).padStart(2, "0");
export const dia = (d) => `${p2(d.getDate())}/${p2(d.getMonth() + 1)}/${d.getFullYear()}`;
/** Quando é um evento: «todo dia às 08:00», «toda semana (ter) às 19:00 até 5/1/2027» ou «24/12/2026 às 15:00». */
export function quando(e, desde = false) {
  const d = parseWhen(e.start);
  const hora = e.start.length > 10 ? ` às ${hm(d)}` : "";
  if (!e.rrule) return dia(d) + hora;
  const regra = freqOf(e.rrule) === "WEEKLY" ? withWeekDays(e.rrule, weekDaysOf(e.rrule, ymd(d))) : e.rrule;
  const nome = rruleLabel(regra.split(";").filter((x) => !/^(UNTIL|COUNT)=/.test(x)).join(";"));
  return `${nome[0].toLowerCase()}${nome.slice(1)}${hora}${desde ? `, desde ${dia(d)}` : ""}${rruleLabel(regra).slice(nome.length)}`;
}
const WHY = {
  "antes-de-importar": "antes de importar",
  "antes-de-restaurar": "antes de restaurar",
  "antes-de-zerar": "antes de começar do zero",
  "ficou-de-fora": "de quando o CronologIA estava numa versão antiga",
};

export const DataMixin = (Base) =>
  class extends DataPanelBase(Base) {
    _dadosUrl(fmt) {
      return this.api.dataUrl && this.api.dataUrl(fmt);
    }
    _exportData(fmt, ev) {
      if (!super._exportData(fmt, ev)) return;
      if (this._semConexao && this._semConexao()) {
        ev.preventDefault();
        this._showToast(`Sem conexão com ${this._semConexao()}. Tente de novo.`);
      } else this._showToast(fmt === "banco" ? "Preparando o banco…" : "Juntando os eventos de todos os calendários…");
    }

    _dadosTextos() {
      return {
        exportar: [
          ["sheet", "Eventos (CSV)", "Abre no Excel e no Google Planilhas, com um evento por linha.", ["csv", "Baixar CSV"]],
          ["calendar", "Agenda (.ics)", "Os eventos dos calendários que você escolher, para abrir no Google Agenda, no Outlook ou no iPhone.", ["", html`<button class="btn outline sm" @click=${() => this._openExport()}>${icon("calendar")}Escolher</button>`]],
          ["braces", "Dados completos (JSON)", "Os ajustes, os remédios, rotinas, contas e manutenções, as marcações e os pontos, para backup ou para outro sistema.", ["json", "Baixar JSON"]],
          ["archive", "Tudo (ZIP)", "Os dados do CronologIA, os eventos de cada calendário em .ics e as planilhas de eventos e pontos num arquivo só. As chaves das Integrações não vão junto.", ["zip", "Baixar ZIP"]],
        ],
        apagados: "Os itens apagados ficam aqui por 30 dias.",
        mais: html`${this._cartaoCopias()}${this._tablesCard()}`,
        importar: {
          id: "importar",
          lead: "Um .zip ou .json exportado pelo CronologIA, ou um .ics com eventos, como um convite ou outra agenda.",
          botoes: html`<button class="btn outline sm" @click=${() => this._pickDataImport()}>${icon("upload")}Escolher arquivo</button>
            <button class="btn outline sm" ?disabled=${!this._writable().length} @click=${() => this._openImport("ics")}>${icon("calendar-plus")}Escolher .ics</button>`,
        },
        onde: { lead: "Os eventos ficam nos calendários. Os backups do Home Assistant guardam os ajustes do CronologIA." },
        zerar: "Apaga os remédios, rotinas, contas e manutenções do CronologIA nos calendários ligados aqui, as marcações e o placar. As configurações ficam. Antes, o CronologIA guarda uma cópia em Versões anteriores.",
        arquivo: ".zip,.json,application/zip,application/json",
      };
    }

    /** O que muda por lei ou pelo governo, e vem de fora sozinho (shared/live-tables.js). Sem nada que use uma tabela, não aparece. */
    _tablesCard() {
      const tables = (this._ix && this._ix().tables) || [];
      if (!tables.length) return nothing;
      const busy = this._dadosIndo === "tables";
      return html`<div class="panel" id="tabelas">
        ${this._secHead("sheet", "Tabelas", "O que muda por decisão do governo. O CronologIA busca a versão nova toda semana.")}
        <ul class="opts">${tables.map((t) => html`<li><div class="ot"><b>${t.nome}</b><span>Conferida em ${dataBR(t.conferida)}. <a class="site" href=${t.fonte} target="_blank" rel="noopener noreferrer">Ver a fonte</a></span></div></li>`)}</ul>
        <div class="btn-row sec-actions"><button class="btn outline sm" ?disabled=${busy} @click=${() => this._refreshTables()}>${icon("rotate-cw")}${busy ? "Buscando…" : "Atualizar agora"}</button></div>
      </div>`;
    }

    async _refreshTables() {
      this._dadosIndo = "tables";
      try {
        const { changed, failed, tables } = await this.api.refreshTables();
        this._home = { ...this._ix(), tables };
        this._showToast(failed ? "Não consegui buscar agora. Continua valendo a tabela que está aqui." : changed.length ? `Tabela nova: ${changed.join(", ")}` : "As tabelas já estão em dia");
      } catch (err) {
        this._showToast(err.message);
      } finally {
        this._dadosIndo = null;
      }
    }

    _confirmErase() {
      return this._confirmReset();
    }

    _backupCriado({ fora = [] }) {
      return fora.length ? `Backup criado sem ${lista(fora)}: ${fora.length === 1 ? "o calendário não respondeu" : "os calendários não responderam"}.` : "Backup criado";
    }

    /** Quem disse, no «Vamos começar», que já tinha os dados: sem backup na pasta, o Importar. */
    _semBackups() {
      if (this._app("de_antes", null) !== "tinha") return super._semBackups();
      return html`<p class="sheet-note top">Nenhum backup na pasta share. Se você tem o arquivo, importe.</p>
        <div class="sheet-actions"><button type="button" class="btn primary" @click=${() => this._go("/config/dados")}>${icon("upload")}Importar backup</button></div>`;
    }

    _oQueTem(v) {
      return `${plural(v.calendars, "agenda", "agendas")} · ${plural(v.points, "ponto", "pontos")}${v.events ? ` · ${plural(v.events, "evento", "eventos")}` : ""} · ${WHY[v.reason] || "automática"}`;
    }

    /** Marca a janela aberta e devolve se ela ainda é a que está aberta: a pessoa pode fechar e abrir outra enquanto o app espera. */
    _destaJanela(changes) {
      const [sheet, vez] = [this._sheet, {}];
      this._setForm({ ...changes, vez });
      return () => this._sheet === sheet && !!this._form && this._form.vez === vez;
    }

    /**
     * O Importar, o Restaurar e o Começar do zero mexem nos calendários e podem demorar: a janela fica aberta dizendo o que faz; no fim, o aviso ou,
     * se algo não voltou (ou não saiu), o que foi e o que fazer. conta: quantos eventos mudaram; onde: de onde vieram. Fechada no meio, o fim não
     * mexe na janela que a pessoa abriu: o que faltou espera ela fechar.
     */
    async _trocaDados(chama, { andando, pronto, titulo, falha = "", arquivo = false, onde = "", conta = (n) => `${plural(n, "evento voltou", "eventos voltaram")} aos calendários` }) {
      const aberta = this._destaJanela({ andando });
      let n;
      try {
        n = (await chama()) || {};
      } catch (err) {
        if (aberta()) this._setForm({ andando: "" });
        // a recusa de quem não administra já é a frase inteira
        this._showToast(falha && !/quem administra/.test(err.message) ? `${falha} ${err.message}` : err.message);
        return;
      }
      this._haptic("success");
      const foram = n.events ? conta(n.events) : "";
      const faltou = n.faltou || n.ficou || [];
      const parecidos = n.parecidos || [];
      let resto = null;
      if (faltou.length) resto = { titulo, texto: foram && `${foram}. O resto, não:`, itens: faltou.map((x) => ({ nome: x.eventos ? `${x.nome} · ${quantos(x)}` : x.nome, porque: porque(x) })), parecidos, onde };
      else if (parecidos.length) resto = { titulo: pronto, texto: foram && `${foram}.`, parecidos, onde };
      else if (arquivo && n.traz_eventos === false) resto = { titulo: pronto, texto: "Este backup é antigo e não traz os remédios, rotinas, contas e manutenções. Os que estão nos calendários continuam lá. Se faltar algum, crie de novo no Adicionar." };
      if (resto && aberta()) return this._openSheet("faltou", resto);
      if (resto && this._sheet) this._showToast(`${pronto}. ${titulo}: feche esta janela para ver.`);
      if (resto) return (this._faltouVer = resto), this._faltouAbre();
      if (aberta()) await this._closeSheet();
      this._showToast(`${pronto}${foram && !n.ficou ? `. ${foram}` : ""}`);
    }

    /** O que faltou com a pergunta já fechada: a lista abre quando não houver outra janela (o updated do app chama). */
    _faltouAbre() {
      if (!this._faltouVer || this._sheet || this._faltouT) return;
      // a janela que fecha às vezes abre outra em seguida: espera um pouco
      this._faltouT = setTimeout(() => {
        this._faltouT = 0;
        if (this._sheet || !this._faltouVer) return;
        const f = this._faltouVer;
        this._faltouVer = null;
        this._openSheet("faltou", f);
      }, 400);
    }

    /** O Adicionar de um que já está no calendário em outro dia ou horário: a pessoa quer os dois. */
    async _porTambem(i) {
      const x = this._form.parecidos[i];
      const muda = (ch) => ({ parecidos: this._form.parecidos.map((y, k) => (k === i ? { ...y, ...ch } : y)) });
      const aberta = this._destaJanela(muda({ estado: "andando", nota: "" }));
      let fim;
      try {
        const r = await this.api.bringEvents([{ entity_id: x.entity_id, name: x.name, events: [x.serie] }]);
        fim = { estado: r.events || r.haviam ? "feito" : "", nota: (r.faltou || []).map(porque).join(" ") };
      } catch (err) {
        fim = { estado: "", nota: err.message };
      }
      this._haptic(fim.estado ? "success" : "warning");
      if (aberta()) this._setForm(muda(fim));
      else this._showToast(fim.nota || `“${clip(x.serie.summary, 40)}” voltou ao calendário`);
    }

    /** O que não voltou aos calendários (ou não saiu deles), com o porquê e o que fazer; e o que já está lá, em outro dia ou horário. */
    _renderFaltou() {
      const f = this._form;
      const la = f.parecidos || [];
      const um = la.length === 1;
      const parado = la.some((x) => x.estado === "andando");
      const doisHorarios = (x) => {
        const iguais = quando(x.serie) === quando(x.la);
        return `${f.onde}: ${quando(x.serie, iguais)}. No calendário: ${quando(x.la, iguais)}.`;
      };
      return html`
        <div class="sheet-head"><h3 class="display">${icon("circle-alert", "sh-ic")}${f.titulo}</h3></div>
        ${f.texto ? html`<p class="confirm-text">${f.texto}</p>` : nothing}
        ${f.itens ? html`<div class="data-list">${f.itens.map((x) => html`<div class="data-item"><div><b>${x.nome}</b><p>${x.porque}</p></div></div>`)}</div>` : nothing}
        ${la.length
          ? html`<p class="confirm-text">${um ? "Este" : "Estes"}${f.itens ? " também" : ""} não ${um ? "voltou: já está no calendário" : "voltaram: já estão nos calendários"} em outro dia ou horário. Se você adicionar, ficam os dois.</p>
              <div class="data-list">
                ${la.map(
                  (x, i) => html`<div class="data-item"><div><b>${x.serie.summary} · ${x.name}</b><p>${x.nota || doisHorarios(x)}</p></div>
                    <button class="btn outline sm" ?disabled=${parado || x.estado === "feito"} @click=${() => this._porTambem(i)}>${icon(x.estado === "feito" ? "check" : "plus")}${{ andando: "Adicionando…", feito: "Adicionado" }[x.estado] || "Adicionar"}</button></div>`,
                )}
              </div>`
          : nothing}
        <div class="sheet-actions"><button class="btn primary" @click=${() => this._closeSheet()}>${icon("check")}Entendi</button></div>
      `;
    }

    _onDataImport(ev) {
      const file = ev.target.files && ev.target.files[0];
      ev.target.value = "";
      if (!file) return;
      this._openSheet("confirm", {
        title: "Importar arquivo?",
        text: `Os ajustes, as pessoas, o placar e as marcações passam a ser os de “${clip(file.name, 40)}”. Os remédios, rotinas, contas e manutenções que faltarem voltam aos calendários. Os outros eventos não mudam. Antes, o CronologIA guarda uma cópia do que existe hoje em Versões anteriores.`,
        label: "Importar",
        run: () => this._trocaDados(() => this.api.importData(file), { andando: "Importando…", pronto: "Dados importados", titulo: "Nem tudo voltou", falha: "Não consegui importar.", arquivo: true, onde: "No arquivo" }),
      });
    }

    _confirmRestoreBackup(b) {
      this._openSheet("confirm", {
        title: "Restaurar este backup?",
        text: `Os dados do CronologIA passam a ser os do backup de ${this._dateTime(b.date)}. Os remédios, rotinas, contas e manutenções que faltarem voltam aos calendários. Os outros eventos não mudam. Antes, o CronologIA guarda uma cópia do que existe hoje.`,
        label: "Restaurar",
        run: () => this._trocaDados(() => this.api.restoreBackup(b.name), { andando: "Restaurando…", pronto: "Backup restaurado", titulo: "Nem tudo voltou", arquivo: true, onde: "No backup" }),
      });
    }

    /**
     * Começar do zero: the app's events in the calendars that are on here (only those, the others stay), the marks and the placar go; a copy stays
     * in Versões anteriores, and restoring it brings the events back.
     */
    _confirmReset() {
      this._openSheet("confirm", {
        title: "Começar do zero?",
        text: "Apaga tudo, menos as configurações: os remédios, rotinas, contas e manutenções do CronologIA nos calendários ligados aqui, as marcações e o placar. Os outros compromissos ficam. Antes, o CronologIA guarda uma cópia em Versões anteriores; restaurar traz os eventos de volta.",
        label: "Apagar tudo",
        danger: true,
        run: () => this._trocaDados(() => this.api.resetData(), { andando: "Apagando…", pronto: "Pronto: começou do zero", titulo: "Nem tudo saiu", falha: "Não consegui apagar.", conta: (n) => `${plural(n, "evento saiu", "eventos saíram")} dos calendários` }),
      });
    }

    _confirmRestoreVersion(v) {
      this._openSheet("confirm", {
        title: "Restaurar esta versão?",
        text: `Os dados do CronologIA voltam a ser os de ${this._dateTime(v.when)}.${v.events ? ` ${plural(v.events, "evento volta", "eventos voltam")} aos calendários.` : ""} Antes, o CronologIA guarda uma cópia do que existe hoje.`,
        label: "Restaurar",
        run: () => this._trocaDados(() => this.api.restoreVersion(v.name), { andando: "Restaurando…", pronto: "Versão restaurada", titulo: "Nem tudo voltou", onde: "Na versão" }),
      });
    }
  };
