/* O que se muda no OdisseIA da demonstração: os títulos, as categorias e as opções, na memória. As regras inteiras ficam no servidor
   (odisseia/app/title_rules.py); aqui, só o que a tela precisa para responder ao toque. */
(function () {
  const D = window.DEMONSTRACAO, E = D.guardado("api/estado"), NO = "Na demonstração, isto não é guardado.";
  const now = () => {
    const d = new Date();
    return new Date(d.getTime() - d.getTimezoneOffset() * 6e4).toISOString().slice(0, 19);
  };
  // os números das fontes são inventados: um link levaria a outra coisa
  for (const t of E.titulos) {
    Object.assign(t, { trailer: "", link: "" });
    if (t.onde) t.onde.link = "";
  }
  const find = (id) => {
    const t = E.titulos.find((x) => x.id === id);
    if (!t) throw new Error("Esse título não está mais na lista.");
    return t;
  };
  const doUpload = () => ++E.rev;
  D.le["api/rev"] = () => ({ ...D.guardado("api/rev"), rev: E.rev });

  const PROGRESS = ["situacao", "visto_em", "temp", "ep", "cada", "pagina", "paginas_mes", "jogando", "acompanhando", "terminar"];
  const progress = (t) => D.copia(Object.fromEntries(PROGRESS.filter((k) => k in t).map((k) => [k, t[k]])));
  function doChange(t, fields) {
    const c = { ...fields };
    if ("notas" in c) delete c.notas_antes;
    if (c.situacao && c.situacao !== t.situacao) t.visto_em = c.situacao === "visto" ? now().slice(0, 10) : null;
    if (c.situacao === "visto") Object.assign(t, { jogando: false, acompanhando: false });
    if ("pessoa" in c) delete c.pessoa;
    Object.assign(t, c, { atualizado: now() });
  }
  /** O episódio depois do último visto, como no regras.seguinte. */
  function following(t) {
    const ts = t.temporadas || [], i = ts.findIndex((s) => s.n === t.temp);
    if (!ts.length) return null;
    if (!t.temp) return [ts[0].n, 1];
    if (i >= 0 && t.ep < ts[i].episodios) return [t.temp, t.ep + 1];
    return i >= 0 && ts[i + 1] ? [ts[i + 1].n, 1] : null;
  }
  const key = (x) => ["tmdb", "igdb", "ol"].filter((k) => x[k]).map((k) => `${x.tipo}:${x[k]}`)[0];
  const catalog = () => Object.values(window.GRAVADO.respostas).flatMap((r) => (r.corpo && r.corpo.resultados) || []);
  function newItem(x, situation) {
    const t = { id: `t${Math.random().toString(16).slice(2, 10).padEnd(8, "0")}`, tipo: x.tipo, tmdb: null, nome: x.nome, original: x.original || "", ano: x.ano || null, capa: "",
      sinopse: x.sinopse || "", generos: x.generos || [], situacao: situation, quem: E.eu && E.ajustes.quem ? [E.eu] : [], categoria: x.categoria || "", notas: "", criado: now(), atualizado: now(),
      visto_em: situation === "visto" ? now().slice(0, 10) : null, trailer: "", link: "", temp: 0, ep: 0, temporadas: [], pagina: 0, jogando: false, acompanhando: false,
      data: x.data || "", colecao: null, plataformas: x.plataformas || [], autores: x.autores || [], paginas: x.paginas || null, duracao: x.duracao || null };
    for (const k of ["tmdb", "igdb", "ol"]) if (x[k]) t[k] = x[k];
    E.titulos.unshift(t);
    for (const r of catalog()) if (key(r) && key(r) === key(t)) Object.assign(r, { ja: t.id, situacao: situation });
    return t;
  }
  function delete_(ids) {
    const outside = E.titulos.filter((t) => ids.includes(t.id));
    E.titulos = E.titulos.filter((t) => !ids.includes(t.id));
    for (const r of catalog()) if (ids.includes(r.ja)) Object.assign(r, { ja: null, situacao: null });
    return outside;
  }

  const TITLE = {
    mudar(c) {
      const t = find(c.id), was = progress(t);
      doChange(t, c.campos);
      return { titulo: t, concluidos: [], antes: JSON.stringify(was) === JSON.stringify(progress(t)) ? null : was };
    },
    proximo(c) {
      const t = find(c.id), was = progress(t), s = following(t);
      if (!s) throw new Error("Você já viu todos os episódios que saíram.");
      doChange(t, { temp: s[0], ep: s[1] });
      return { titulo: t, concluidos: [], antes: was };
    },
    desfazer(c) {
      const t = find(c.id);
      Object.assign(t, c.antes || {});
      return { titulo: t, concluidos: [], antes: null };
    },
    adicionar(c) {
      const x = catalog().find((r) => key(r) && key(r) === key(c));
      if (!x) throw new Error(NO);
      const already = E.titulos.find((t) => key(t) === key(c));
      return already ? { titulo: already, novo: false } : { titulo: newItem(x, c.situacao || "quero"), novo: true };
    },
    escrever(c) {
      if (!String(c.nome || "").trim()) throw new Error("Escreva o nome.");
      const itemList = (v) => (Array.isArray(v) ? v : String(v || "").split(",")).map((x) => x.trim()).filter(Boolean);
      const data = { nome: String(c.nome).trim(), ano: +c.ano || null, sinopse: c.sinopse || "", generos: itemList(c.generos), autores: itemList(c.autores), plataformas: itemList(c.plataformas),
        paginas: +c.paginas || null, duracao: +c.duracao || null };
      if (!c.id) return { titulo: newItem({ tipo: c.tipo, ...data }, "quero"), novo: true };
      const t = find(c.id);
      Object.assign(t, data, { atualizado: now() });
      return { titulo: t, novo: false };
    },
    apagar_varios: (c) => ({ apagados: delete_(c.ids) }),
    restaurar(c) {
      E.titulos.unshift(...c.titulos);
      return { titulos: c.titulos };
    },
    lote(c) {
      const before = {};
      const titleList = c.itens.map((i) => {
        const t = find(i.id);
        before[t.id] = progress(t);
        if (i.antes) Object.assign(t, i.antes);
        else doChange(t, i.campos || {});
        return t;
      });
      return { titulos: titleList, antes: before, concluidos: [] };
    },
  };
  D.grava["api/titulo"] = (c) => {
    if (!TITLE[c.acao]) throw new Error(NO);
    const r = TITLE[c.acao](c);
    return { ...r, rev: doUpload() };
  };
  D.grava["api/ajustes"] = (c) => {
    for (const [k, v] of Object.entries(c)) E.ajustes[k] = v && typeof v === "object" && !Array.isArray(v) ? { ...E.ajustes[k], ...v } : v;
    // os Jogos grátis das lojas marcadas, inventados: nada é pedido à GamerPower
    const FREE = [["Farol de Vidro", "steam", "Steam, até 30/12"], ["Trilha dos Pinheiros", "gog", "GOG, até 02/01"], ["Mar de Papel", "itchio", "itch.io"]], on = E.ajustes.free_games ? E.ajustes.free_stores || [] : [];
    E.free = { erro: "", outras: [], itens: FREE.filter(([, store]) => on.includes(store)).map(([name, , where], id) => ({ id, nome: name, onde: where, link: "https://www.gamerpower.com" })) };
    doUpload();
    return { ajustes: E.ajustes };
  };
  D.grava["api/categorias"] = (c) => {
    const kind = c.id ? Object.keys(E.categorias).find((k) => E.categorias[k].some((x) => x.id === c.id)) : c.tipo;
    if (!E.categorias[kind]) throw new Error(NO);
    const L = E.categorias[kind], name = String(c.nome || "").trim();
    if (c.acao === "nova") L.push({ id: `c${Math.random().toString(16).slice(2, 8)}`, nome: name, cor: c.cor || "azul" });
    else if (c.acao === "apagar") {
      E.categorias[kind] = L.filter((x) => x.id !== c.id);
      for (const t of E.titulos) if (t.categoria === c.id) t.categoria = "";
    } else if (c.acao === "ordem") E.categorias[kind] = (c.ids || []).map((id) => L.find((x) => x.id === id)).filter(Boolean);
    else {
      const x = L.find((k) => k.id === c.id);
      if (!x) throw new Error(NO);
      Object.assign(x, name ? { nome: name } : {}, c.cor ? { cor: c.cor } : {});
    }
    return { categorias: E.categorias, rev: doUpload() };
  };
  // o Adicionar procura no que a casa inventada conhece
  const noAccent = (t) => String(t || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  D.le["api/busca"] = (route) => {
    const q = new URLSearchParams(route.split("?")[1] || ""), t = noAccent(q.get("q") || q.get("texto")), kind = q.get("tipo"), seenItems = new Set();
    const results = catalog().filter((r) => noAccent(r.nome).includes(t) && (!kind || r.tipo === kind) && !seenItems.has(key(r)) && seenItems.add(key(r)));
    return { resultados: results, mais: false };
  };
  D.grava["api/novidades"] = () => D.guardado("api/novidades") || {};
})();
