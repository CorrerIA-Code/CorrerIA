// Os Gráficos: os cartões de cada assunto (quem faz, doses, meses, pontos, atrasadas e cotas) e a tela.
import { html, nothing } from "../../../vendor/lit-all.min.js";
import {
  contaDe, cartoesDoResumo, letrasDaSemana, semanasDasDoses, datasDoTopo, estadoDoDia, textoDoDia, diasEsquecidos, umMuitos,
} from "../../../../rootfs/app/reports/report-texts.js";
import { milhar } from "../../../../rootfs/app/services/kinds.js";
import { plural, colorById, ymd, addDays } from "../../helpers/util.js";
import { altoFechado, deNovo } from "../../shared/search.js";
import { calLabel, calOpcoes, corCal } from "../family/calendar-owners.js";
import { anel } from "../routines/labels.js";
import { semCartoes } from "../../components/card-order-window.js";
import { outroBotao, datasLinha, datasTexto } from "../now/other-number.js";
import { ordemGraficos } from "./card-order.js";
import { aparelho } from "./charts-report.js";

/**
 * Um cartão do Resumo (os Gráficos e o Relatório): o ícone num quadrado e o nome em cima, o número grande embaixo e, num que conta quantos de
 * quantos, o anel dos Remédios de hoje à direita. O anel só com o desenho e a conta embaixo, em palavras («87 de 111 tomados»): «87/111» encostava
 * no traço. sub: uma linha ou uma lista delas. A ordem no HTML é a de antes (o número, o nome).
 */
export const kpiCartao = (icon, ic, valor, rotulo, sub = "", de = null) => {
  const conta = de && de[1] > 0;
  return html`<div class="g-kpi${conta ? " com-anel" : ""}"><span class="g-kpi-ic">${icon(ic)}</span><b>${valor}</b><span class="g-kpi-t">${rotulo}</span>${conta ? html`<span class="g-kpi-anel">${anel(de[0] / de[1], de[0] >= de[1] ? "ok" : "acc")}</span>` : nothing}${[sub].flat().filter(Boolean).map((s) => html`<small>${s}</small>`)}</div>`;
};
// Os mesmos quatro cartões nos Gráficos, no Relatório e no PDF (reports/report-texts.js)
const gNada = (st) => (st.resumo.total ? nothing : html`<p class="g-empty">Nada registrado nesse período.</p>`);
export const gResumo = (icon, st) => html`<div class="g-kpis">${cartoesDoResumo(st.resumo, st.periodo).map((c) => kpiCartao(icon, c.ic, c.valor, c.nome, c.linhas, c.anel))}</div>
  ${gNada(st)}`;
/**
 * Os cartões à vista (ids, na ordem; vistos: o que cada um mostra, do gVistos). Com o Resumo escondido, o que ele diz do período inteiro (o
 * calendário que não respondeu, desde quando conta, «Nada registrado») vai para cima; e, com tudo escondido, a frase dos irmãos. grade: o desenho em
 * volta deles.
 */
export const gVistos = (ids, cartao) => ids.map((id) => cartao[id]()).filter((x) => x !== nothing);
export const gNenhum = (st, vistos) => !vistos.length && !!st.resumo.total;
export function gCartoes(st, ids, vistos, grade) {
  return html`${ids.includes("resumo") ? nothing : html`${(st.notas || []).length ? html`<p class="g-empty g-nota">${st.notas.join(" ")}</p>` : nothing}${gNada(st)}`}
    ${vistos.length ? grade(vistos) : gNenhum(st, vistos) ? semCartoes() : nothing}`;
}

// O mesmo Período nas duas telas, com as mesmas opções e o mesmo desenho
export const PERIODOS = [
  ["semana", "Esta semana"],
  ["7d", "Últimos 7 dias"],
  ["mes", "Este mês"],
  ["mes-passado", "Mês passado"],
  ["30d", "Últimos 30 dias"],
  ["90d", "Últimos 3 meses"],
  ["ano", "Último ano"],
];
const UM_ANO = 365; // o servidor leva até um ano por vez (o rangeFromKey do reports/report.js)

/** O nome do período escolhido; no Outro, as datas («1 a 15 de dez»). */
export const nomePeriodo = (f, agora) => (f.periodo === "outro" ? datasTexto(f.inicio, f.fim, agora) : (PERIODOS.find(([k]) => k === f.periodo) || PERIODOS[4])[1]);

/**
 * O Período dos Gráficos e do Relatório, em botões, com o Outro no fim: ele abre com as datas do que está na tela (st, os
 * dados do servidor) e o De e o Até embaixo. f: {periodo, inicio, fim}; upd(patch): o que mudou.
 */
export function periodoField(host, icon, f, st, upd) {
  const outro = f.periodo === "outro";
  const abre = () => {
    const hoje = new Date(host._now || Date.now());
    const p = (st && st.periodo) || { startYmd: ymd(addDays(hoje, -29)), endYmd: ymd(hoje) };
    if (!outro) upd({ periodo: "outro", inicio: p.startYmd, fim: p.endYmd });
  };
  return html`<div class="field per-field" role="group" aria-label="Período">
    <span class="flabel">${icon("calendar-range", "lbl-ic")}Período</span>
    <div class="chip-row">
      ${PERIODOS.map(([k, lbl]) => html`<button type="button" class="pick ${f.periodo === k ? "on" : ""}" aria-pressed=${f.periodo === k ? "true" : "false"} @click=${() => upd({ periodo: k })}>${icon("calendar-range")}<span>${lbl}</span></button>`)}
      ${outroBotao({ on: outro, abre })}
    </div>
    ${outro
      ? datasLinha({ de: f.inicio, ate: f.fim, max: UM_ANO, limite: "Até 1 ano por vez.", semana: host._app ? host._app("week_start", 1) : 1, bid: "per", muda: ({ de, ate }) => upd({ periodo: "outro", inicio: de, fim: ate }) })
      : nothing}
  </div>`;
}

/** O Filtros dos Gráficos fechado ou aberto, guardado no aparelho (na primeira vez, fechado só no celular). */
export const GRAF_FILTROS_FECHADO = "cronologia-graficos-filtros-fechado";
export function grafFiltrosFechado(store = aparelho()) {
  try {
    return altoFechado(JSON.parse((store && store.getItem(GRAF_FILTROS_FECHADO)) || "null"));
  } catch {
    return altoFechado(null);
  }
}
export function grafFiltrosFechar(fechado, host, store = aparelho()) {
  try {
    if (store) store.setItem(GRAF_FILTROS_FECHADO, JSON.stringify(!!fechado));
  } catch {
    // sem o aparelho guardar, vale até sair do app
  }
  if (host && host.requestUpdate) host.requestUpdate();
}

const SINAL_IC = { bom: "circle-check", ruim: "triangle-alert", neutro: "info" };
// A cor da pessoa em Mais › Família, que o servidor põe em cada uma (coresDosNomes do helpers/colors.js)
const corPessoa = (p) => (colorById(p.cor) || { fill: "var(--rv-accent)" }).fill;

// Com muitas colunas, num cartão estreito só cabe o nome de uma sim, uma não (o CSS de .muitas); as datas, antes
const colunas = (nomes) => `${nomes.length > 8 ? " muitas" : ""}${nomes[0].includes("/") ? " datas" : ""}`;

const share = (n, of) => (n && of ? Math.max(1, Math.round((n / of) * 100)) : 0);

// parte: a barra na porcentagem dada (a de cada remédio), no lugar de n sobre o maior da lista
function gRow(icon, { name, sub = "", n, max, parte = null, pct = null, tile = "", color = "var(--rv-accent)", tileStyle = "" }) {
  const style = `--c:${color};--ci:${color};--cs:color-mix(in srgb, ${color} 15%, transparent)`;
  // TileStyle, o ícone na cor de quem a linha é (o cômodo), a barra com o sinal (o vermelho das atrasadas)
  return html`<div class="g-row ${tile ? "" : "bare"} ${pct != null ? "with-pct" : ""}" style=${style}>
    ${tile ? (tileStyle ? html`<span class="g-tile" style=${tileStyle}>${icon(tile)}</span>` : html`<span class="g-tile">${icon(tile)}</span>`) : nothing}
    <span class="g-name"><b>${name}</b>${sub ? html`<small>${sub}</small>` : nothing}</span>
    <span class="g-n">${n}</span>
    <span class="g-bar"><i style="width:${parte ?? share(n, max)}%"></i></span>
    ${pct != null ? html`<span class="g-pct">${pct}%</span>` : nothing}
  </div>`;
}

/** A frase de cada gráfico, que diz se a notícia é boa ou ruim. */
function gFrase(icon, x) {
  if (!x || !x.frase) return nothing;
  return html`<p class="g-frase ${x.sinal || "neutro"}">${icon(SINAL_IC[x.sinal] || "info")}<span>${x.frase}</span></p>`;
}

/** Quem faz o quê: cada pessoa (as rotinas e as manutenções) e, embaixo, o período em colunas, por pessoa. */
function gQuemFaz(icon, q) {
  if (q.ainda || !q.pessoas.length) return gFrase(icon, q);
  const max = Math.max(1, ...q.pessoas.map((p) => p.total));
  const somaDe = (b) => Object.values(b.valores).reduce((s, n) => s + n, 0);
  const maxCol = Math.max(1, ...q.serie.map(somaDe));
  const sub = (p) => [p.rotinas ? plural(p.rotinas, "rotina", "rotinas") : "", p.manutencoes ? plural(p.manutencoes, "manutenção", "manutenções") : ""].filter(Boolean).join(" · ");
  return html`${gFrase(icon, q)}
    ${q.pessoas.map((p) => gRow(icon, { name: p.nome, sub: sub(p), n: p.total, max, pct: p.pct, color: corPessoa(p) }))}
    ${q.serie.length > 1
      ? html`<div class="g-cols g-tempo${colunas(q.serie.map((b) => b.rotulo))}" style="--n:${q.serie.length}" role="img" aria-label="Feitos ao longo do período: ${q.serie.map((b) => `${b.rotulo} ${somaDe(b)}`).join(", ")}">
          ${q.serie.map(
            (b) => html`<div class="g-col">
              <b>${somaDe(b) || ""}</b>
              <div class="g-col-track pilha">
                ${q.pessoas.map((p) => (b.valores[p.nome] ? html`<span class="g-col-bar" style="height:${(b.valores[p.nome] / maxCol) * 100}%;background:${corPessoa(p)}" title="${p.nome}: ${b.valores[p.nome]}"></span>` : nothing))}
              </div>
              <span>${b.rotulo}</span>
            </div>`,
          )}
        </div>`
      : nothing}`;
}

const MEIO_ANO = 27; // semanas num pedaço do calendário das doses: com mais, os quadrados somem no celular, e ele se divide
/**
 * O calendário das doses: cada dia um quadrado (no horário, com atraso, esquecida), as semanas em colunas. Diz que dia é cada um: as letras à
 * esquerda, na ordem da opção Semana, e a primeira e a última data em cima. Sem o toque num dia; os das esquecidas ficam por escrito embaixo, como
 * no PDF.
 */
function gDoses(icon, d, semana) {
  if (d.ainda || !d.total) return gFrase(icon, d);
  const semanas = semanasDasDoses(d.dias, semana);
  // em partes iguais, para os quadrados terem o mesmo tamanho em todas
  const cada = Math.ceil(semanas.length / Math.ceil(semanas.length / MEIO_ANO));
  const pedacos = [];
  for (let i = 0; i < semanas.length; i += cada) pedacos.push(semanas.slice(i, i + cada));
  const quais = diasEsquecidos(d.dias);
  const pedaco = (ws) => {
    const datas = datasDoTopo(ws);
    return html`<div class="g-dosecal${cada > 20 ? " longo" : ""}" style="--sem:${cada}">
      <span></span>${letrasDaSemana(semana).map((l) => html`<b>${l}</b>`)}
      ${ws.map((w, i) => html`<span class=${i && i === ws.length - 1 ? "fim" : ""}>${datas[i]}</span>${w.map((c) => (c ? html`<i class=${estadoDoDia(c)} title=${textoDoDia(c)}></i>` : html`<i class="fora"></i>`))}`)}
    </div>`;
  };
  return html`${gFrase(icon, d)}
    <div role="img" aria-label="Doses: ${d.t} no horário, ${d.a} com atraso, ${d.p} ${d.p === 1 ? "esquecida" : "esquecidas"}. ${quais}">${pedacos.map(pedaco)}</div>
    ${quais ? html`<p class="g-legenda g-dia">${quais}</p>` : nothing}
    <div class="g-legenda"><span><i class="ok"></i>No horário</span><span><i class="atraso"></i>Com atraso</span><span><i class="esquecida"></i>Esquecida</span></div>`;
}

/** Feito × esperado de cada mês (os 12 últimos): as rotinas e manutenções e, ao lado, os remédios tomados. */
function gMensal(icon, m) {
  if (m.ainda) return gFrase(icon, m);
  const pc = (v) => (v == null ? "—" : `${v}%`);
  return html`${gFrase(icon, m)}
    <div class="g-cols g-meses${colunas(m.meses.map((x) => x.rotulo))}" style="--n:${m.meses.length}" role="img" aria-label="Feito × esperado: ${m.meses.map((x) => `${x.rotulo} ${pc(x.pct)}`).join(", ")}">
      ${m.meses.map(
        (x) => html`<div class="g-col">
          <b>${x.pct == null ? "—" : html`${x.pct}<i>%</i>`}</b>
          <div class="g-col-track duas"><span class="g-col-bar" style="height:${x.pct || 0}%" title="Rotinas e manutenções: ${pc(x.pct)}"></span><span class="g-col-bar rem" style="height:${x.dosesPct || 0}%" title="Remédios: ${pc(x.dosesPct)}"></span></div>
          <span>${x.rotulo}</span>
        </div>`,
      )}
    </div>
    <div class="g-legenda"><span><i class="rot"></i>Rotinas e manutenções</span><span><i class="rem"></i>Remédios tomados</span></div>`;
}

// Os três gráficos do histórico, iguais nos Gráficos e no Relatório (id: cg- ou cr-)
export function gQuemCartao(host, icon, st, pre) {
  if (!st.quemFaz) return nothing;
  return html`<div class="panel g-panel" id="${pre}-quem">
      ${host._secHead("users", "Quem faz o quê", "As rotinas e manutenções marcadas como feitas, por pessoa.")}
      ${gQuemFaz(icon, st.quemFaz)}
    </div>`;
}
export function gDosesCartao(host, icon, st, pre) {
  if (!st.quemFaz || !(st.doses.total || st.doses.ainda)) return nothing;
  return html`<div class="panel g-panel" id="${pre}-doses">
          ${host._secHead("pill", "Doses de remédio", "Cada dia, até ontem: no horário, com atraso ou esquecida.")}
          ${gDoses(icon, st.doses, st.periodo.semana)}
        </div>`;
}
export function gMensalCartao(host, icon, st, pre) {
  if (!st.quemFaz) return nothing;
  return html`<div class="panel g-panel" id="${pre}-mensal">
      ${host._secHead("chart-column", "Feito × esperado por mês", "Os 12 últimos meses.")}
      ${gMensal(icon, st.mensal)}
    </div>`;
}

/** Pontos por pessoa, igual nos Gráficos e no Relatório (id: cg- ou cr-), cada uma na cor dela. */
export function gPontosCartao(host, icon, st, pre) {
  if (!st.pontos.length) return nothing;
  const max = Math.max(1, ...st.pontos.map((p) => p.pontos));
  return html`<div class="panel g-panel" id="${pre}-pontos">
    ${host._secHead("trophy", "Pontos por pessoa", `${umMuitos(st.resumo.pontosTotal, "ponto", "pontos")} no período.`)}
    ${gFrase(icon, st.pontosFrase)}
    ${st.pontos.map((p) => gRow(icon, { name: p.nome, n: milhar(p.pontos), parte: share(p.pontos, max), tile: "trophy", color: corPessoa(p) }))}
  </div>`;
}

/**
 * Rotinas atrasadas por cômodo, no lugar do Por cômodo (que só contava), igual nos Gráficos e no Relatório (id: cg- ou cr-): as atrasadas de agora
 * (reports/report.js, atrasadasPorComodo), a frase que diz por onde começar e as barras em vermelho. Sem cômodo nas rotinas, nada. Sem o Ver no
 * Agora.
 */
export function gAtrasadas(host, icon, st, pre) {
  const a = st.atrasadas;
  if (!a) return nothing;
  const max = Math.max(1, ...a.comodos.map((c) => c.total));
  const qual = (c) => [c.rotinas ? plural(c.rotinas, "rotina", "rotinas") : "", c.manutencoes ? plural(c.manutencoes, "manutenção", "manutenções") : ""].filter(Boolean).join(" · ");
  return html`<div class="panel g-panel" id="${pre}-atrasadas">
    ${host._secHead("door-open", "Rotinas atrasadas por cômodo", "Agora: as rotinas atrasadas e as manutenções vencidas.")}
    ${gFrase(icon, a)}
    ${a.comodos.map((c) => gRow(icon, { name: c.nome, sub: qual(c), n: c.total, max, tile: c.sem ? "house" : "door-open", color: "#FF5A4F", tileStyle: !c.sem && typeof host._comodoCor === "function" ? host._comodoCor(c.nome) : "" }))}
  </div>`;
}

/** Cotas das integrações nos Gráficos (AirLabs), no padrão de barras do CorrerIA. */
function gCotasCartao(host) {
  const v = host._voos;
  if (!v || !v.tem_chave) return nothing;
  const c = v.cota || {};
  const known = Number(c.limite) > 0; // o limite só se sabe depois da primeira resposta da AirLabs
  const u = Math.max(0, Number(c.usadas) || 0);
  const lim = known ? Number(c.limite) : 1;
  const r = Math.max(0, Number(c.restam != null ? c.restam : lim - u) || 0);
  const pct = Math.min(100, Math.round((u * 100) / lim));
  const alerta = known && (pct >= 80 || r === 0);
  const sub = alerta ? "1 perto do limite neste mês." : "1 integração configurada neste mês.";
  return html`<div class="panel g-panel" id="cg-cotas">
    ${host._secHead("gauge", "Cotas das integrações", sub)}
    <ul class="vis-bar">
      <li class=${alerta ? "atrasado" : ""}>
        <div class="vis-b-l"><span>Voos (AirLabs)</span><b>${known ? `${u.toLocaleString("pt-BR")}/${lim.toLocaleString("pt-BR")}` : "Ligado"}</b></div>
        <span class="vis-b-t"><i style="width:${pct}%"></i></span>
        <small>${known ? `restam ${r.toLocaleString("pt-BR")} ${r === 1 ? "consulta" : "consultas"} no mês` : "Toque em Testar em Configurações › Integrações para ver o limite."}</small>
      </li>
    </ul>
  </div>`;
}

/**
 * O De quem é em botões na tela, no lugar da caixa Calendário: Todos e, depois, cada calendário, as pessoas primeiro, com o nome da pessoa vinculada
 * (o mesmo do De quem da janela, o calOpcoes) e a cor do calendário dela (as pessoas ainda não têm cor própria na CronologIA: quando tiverem, a
 * troca é aqui, no colorVars do botão). O filtro continua sendo o id do calendário. Só nos Gráficos.
 */
export function deQuemField(host, icon, cals, sel, set) {
  const on = (x) => (x ? "true" : "false");
  return html`<div class="field quem-field" role="group" aria-label="De quem é">
    <span class="flabel">${icon("user-round", "lbl-ic")}De quem é</span>
    <div class="chip-row">
      <button type="button" class="pick ${sel ? "" : "on"}" aria-pressed=${on(!sel)} @click=${() => set("")}>${icon("users")}<span>Todos</span></button>
      ${calOpcoes(host, cals).lista.map(({ c, label }) => html`<button type="button" class="pick list ${sel === c.id ? "on" : ""}" style=${corCal(host, c)} aria-pressed=${on(sel === c.id)} @click=${() => set(c.id)}><span class="dot"></span><span>${label}</span></button>`)}
    </div>
  </div>`;
}

export function renderCronologiaGraficos(host, icon) {
  const f = { periodo: host._grafPeriodo || "30d", inicio: host._grafInicio || "", fim: host._grafFim || "" };
  const cal = host._grafCal || "";
  const cals = (host._cals ? host._cals() : []).filter((c) => !c.hidden);
  const st = host._grafData;
  const busy = !!host._grafBusy;
  const err = host._grafErr || "";

  const filtrou = () => {
    host._loadGrafRel("graf", true);
    host.requestUpdate();
  };
  const setPeriodo = ({ periodo, inicio = "", fim = "" }) => {
    Object.assign(host, { _grafPeriodo: periodo, _grafInicio: inicio, _grafFim: fim });
    filtrou();
  };
  const setCal = (c) => {
    host._grafCal = c;
    filtrou();
  };

  const shut = grafFiltrosFechado();
  const nomePer = nomePeriodo(f, new Date(host._now || Date.now()));
  const calSel = cals.find((c) => c.id === cal);
  const valFiltros = cals.length > 1 ? `${nomePer}, ${calSel ? calLabel(host, calSel) : "Todos"}` : nomePer; // O nome da pessoa

  const status = st && !busy ? { text: `${umMuitos(st.resumo.total, "registro", "registros")} · ${st.periodoLabel || `${st.periodo.startBr} a ${st.periodo.endBr}`}` } : null;

  let body;
  if (err) {
    body = deNovo(err, () => host._loadGrafRel("graf", true));
  } else if (!st) {
    // O esqueleto só na primeira vez; ao filtrar, os gráficos de antes ficam (.lendo) até os novos chegarem
    body = html`<p class="sr-only">Carregando gráficos…</p>
      <div class="g-grid skeleton" aria-busy="true" aria-hidden="true">
        <div class="panel g-panel g-full"><div class="g-kpis"><div class="skel-kpi"></div><div class="skel-kpi"></div><div class="skel-kpi"></div><div class="skel-kpi"></div></div></div>
        <div class="panel g-panel"><div class="skel-bar" style="width:45%"></div><div class="skel-bar" style="width:92%"></div><div class="skel-bar" style="width:74%"></div></div>
        <div class="panel g-panel"><div class="skel-bar" style="width:52%"></div><div class="skel-bar" style="width:88%"></div><div class="skel-bar" style="width:66%"></div></div>
      </div>`;
  } else if (!st.resumo.total && host._casaNova && host._casaNova(new Date(host._now || Date.now()))) {
    // Na casa nova, a frase e o botão que resolve, no lugar dos cartões zerados
    body = html`<div class="panel g-panel g-full" id="cg-vazio">
      <div class="empty"><div class="em-icon">${icon("chart-column")}</div><h3>Nada para mostrar ainda</h3><p>Os gráficos aparecem com a primeira rotina ou o primeiro evento.</p></div>
      <div class="comeco-acts"><button type="button" class="btn nova" @click=${() => host._openKindForm({ kind: "rotina" })}>${icon("plus")}Nova rotina</button></div>
    </div>`;
  } else {
    // Na ordem e sem os escondidos da Ordem dos cartões (cada um segue a regra dele quando não tem o que mostrar no período)
    const ajuste = (k) => (host._app ? host._app(k, null) : null);
    const ocultos = new Set(ajuste("charts_hidden") || []);
    const cartao = {
      resumo: () => html`<div class="panel g-panel g-full" id="cg-resumo">
        ${host._secHead("chart-column", "Resumo", [`${st.periodo.startBr} a ${st.periodo.endBr}${(st.notas || []).length ? "." : ""}`, ...(st.notas || [])].join(" "))}
        ${gResumo(icon, st)}
      </div>`,
      quem: () => gQuemCartao(host, icon, st, "cg"),
      doses: () => gDosesCartao(host, icon, st, "cg"),
      mensal: () => gMensalCartao(host, icon, st, "cg"),
      pontos: () =>
        gPontosCartao(host, icon, st, "cg"),
      atrasadas: () => gAtrasadas(host, icon, st, "cg"),
      remedios: () =>
        st.remedios.length
        ? html`<div class="panel g-panel" id="cg-remedios">
            ${host._secHead("pill", "Remédios", `Doses tomadas sobre as previstas${st.periodo.listas ? `, desde ${st.periodo.listas}` : ""}.`)}
            ${st.remedios.map((m) => gRow(icon, { name: m.nome, sub: m.quem || m.dose, n: m.previstas ? `${m.tomadas}/${m.previstas}` : contaDe(0, 0, 0, m.porVir), parte: m.pct || 0, pct: m.pct, tile: "pill", color: m.pct == null ? "var(--rv-muted)" : m.pct >= 80 ? "#4ED3A6" : "#FF5A4F" }))}
          </div>`
        : nothing,
      cotas: () => gCotasCartao(host),
    };
    const ids = ordemGraficos(ajuste("charts_order")).filter((id) => !ocultos.has(id));
    body = gCartoes(st, ids, gVistos(ids, cartao), (vistos) => html`<div class="g-grid${busy ? " lendo" : ""}" aria-busy=${busy ? "true" : "false"}>${vistos}</div>`);
  }

  return html`<section class="page">
    ${host._renderHead("Gráficos", status, nothing, !host._desk)}
    <div class="dobrar-linha"><button type="button" class="dobrar-tudo" data-cabecas=".panel.dobra > .fold-head" data-escopo=".page" data-min="1" hidden></button></div>
    ${/* O cartão do alto das listas (.panel.alto-lista, o do Agrupar por das Rotinas), com a linha Filtros de 40 px que fecha e abre (GRAF_FILTROS_FECHADO
   no aparelho); fechado, o período e o calendário ao lado */ ""}
    <div class="panel alto-lista g-filtros" id="cg-filtros">
      <div class="agrupar ${shut ? "fechado" : ""}">
        <button type="button" class="agrupar-l filtros-l" id="cg-filtros-l" tabindex="-1" aria-expanded=${shut ? "false" : "true"} @click=${() => grafFiltrosFechar(!shut, host)}>${icon("sliders-horizontal", "lbl-ic")}<span>Filtros</span>${shut ? html`<span class="agrupar-val">· ${valFiltros}</span>` : nothing}${icon("chevron-down", "seta")}</button>
        ${shut
          ? nothing
          : html`${periodoField(host, icon, f, st, setPeriodo)}
              ${cals.length > 1 ? deQuemField(host, icon, cals, cal, setCal) : nothing}`}
      </div>
    </div>
    ${body}
    ${/* No fim da aba, como na Agora */ ""}
    ${st && !err ? html`<button class="add-line now-order" @click=${() => host._openSheet("graficos")}>${icon("sliders-horizontal")}Ordem dos cartões</button>` : nothing}
  </section>`;
}
