/* Pesquisas › Preço de mercado. */
// -- Pesquisas da IA › Preços de mercado: preço médio de venda de usados no Brasil (Eletrônicos, Utilidades e Veículos)
const LMERC = pesqLote({ rota: "api/mercado", ato: "merc", andando: "Pesquisando…", listas: ["merc-list"], pinta: () => renderMercAll(), liga: () => (aiOn() || serpMercOn()) && (itensOn() || bensOn()),
  fez: (sm, nao) => (sm.pesquisados ? `${plural(sm.pesquisados, "item pesquisado", "itens pesquisados")}${nao}.` : "Nenhum item pesquisado."), parou: "Pesquisa parada. Os já pesquisados ficaram salvos." });
function renderMercAll() {
  const sl = $('#view [data-slot="merc-list"]');
  if (!sl || !LMERC.ov) return;
  sl.innerHTML = listaPesq(daPesq(LMERC.ov).sort(feitosAntes).map((g) => linhaItem("merc-open", g, g.r ? `Usado · ${whenShort(g.r.at)}` : "Ainda não pesquisado",
    g.r && g.r.preco_medio ? `<span class="pill">${esc(money(g.r.preco_medio))}</span>` : "")), "Nenhum item em Eletrônicos, Utilidades ou Veículos.");
  aplicarBuscas();
}
function openMerc(it) {
  const aviso = IMERC.desligada();
  if (aviso) { toast(aviso); return; }
  const j = janelaPesq({ titulo: "Preço de mercado", icone: "wallet", slot: "merc", nome: it.name, item: it, procurando: "Pesquisando preço de mercado…", rota: "api/mercado", pedido: () => ({ item: it.id }),
    guardado: IMERC.guardado, achou: (st) => st.mercado || {}, corpo: (m) => [mercBody(m || {}, D.itemById.get(it.id) || it), !!(m && m.preco_medio)], depois: () => leLote(LMERC),
    apagar: () => dismissMerc(it), apagado: "Preço de mercado apagado.",
    async clique(e, { slot, atual, pinta }) {
      if (!e.target.closest("[data-act='merc-usar']")) return;
      const inp = $("[data-merc-val]", slot), v = inp ? parseMercValor(inp.value) : (atual && atual.preco_medio);
      if (!v) { toast("Digite um valor maior que zero."); if (inp) inp.focus(); return; }
      await usarValor(D.itemById.get(it.id) || it, v);
      pinta(atual);
    } });
  j.dlg.addEventListener("keydown", (e) => {
    if (e.key !== "Enter" || !e.target.matches("[data-merc-val]")) return;
    e.preventDefault();
    const btn = $("[data-act='merc-usar']", j.slot);
    if (btn) btn.click();
  });
}
const dismissMerc = (it) => apagaPesq(IMERC, it, { title: "Apagar o preço de mercado?", aviso: "Preço de mercado apagado.", depois: () => { if (LMERC.ov) leLote(LMERC); } });
