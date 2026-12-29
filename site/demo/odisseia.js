/* O que se muda no OdisseIA da demonstração: os títulos, as categorias e as opções, na memória. As regras inteiras ficam no servidor
   (odisseia/app/title_rules.py); aqui, só o que a tela precisa para responder ao toque. */
(function () {
  const D = window.DEMONSTRACAO, E = D.guardado("api/estado"), NAO = "Na demonstração, isto não é guardado.";
  const agora = () => {
    const d = new Date();
    return new Date(d.getTime() - d.getTimezoneOffset() * 6e4).toISOString().slice(0, 19);
  };
  // os números das fontes são inventados: um link levaria a outra coisa
  for (const t of E.titulos) {
    Object.assign(t, { trailer: "", link: "" });
    if (t.onde) t.onde.link = "";
  }
  const achar = (id) => {
    const t = E.titulos.find((x) => x.id === id);
    if (!t) throw new Error("Esse título não está mais na lista.");
    return t;
  };
  const subir = () => ++E.rev;
  D.le["api/rev"] = () => ({ ...D.guardado("api/rev"), rev: E.rev });

  const ANDAMENTO = ["situacao", "visto_em", "temp", "ep", "cada", "pagina", "paginas_mes", "jogando", "acompanhando", "terminar"];
  const andamento = (t) => D.copia(Object.fromEntries(ANDAMENTO.filter((k) => k in t).map((k) => [k, t[k]])));
  function mudar(t, campos) {
    const c = { ...campos };
    if ("notas" in c) delete c.notas_antes;
    if (c.situacao && c.situacao !== t.situacao) t.visto_em = c.situacao === "visto" ? agora().slice(0, 10) : null;
    if (c.situacao === "visto") Object.assign(t, { jogando: false, acompanhando: false });
    if ("pessoa" in c) delete c.pessoa;
    Object.assign(t, c, { atualizado: agora() });
  }
  /** O episódio depois do último visto, como no regras.seguinte. */
  function seguinte(t) {
    const ts = t.temporadas || [], i = ts.findIndex((s) => s.n === t.temp);
    if (!ts.length) return null;
    if (!t.temp) return [ts[0].n, 1];
    if (i >= 0 && t.ep < ts[i].episodios) return [t.temp, t.ep + 1];
    return i >= 0 && ts[i + 1] ? [ts[i + 1].n, 1] : null;
  }
  const chave = (x) => ["tmdb", "igdb", "ol"].filter((k) => x[k]).map((k) => `${x.tipo}:${x[k]}`)[0];
  const catalogo = () => Object.values(window.GRAVADO.respostas).flatMap((r) => (r.corpo && r.corpo.resultados) || []);
  function novo(x, situacao) {
    const t = { id: `t${Math.random().toString(16).slice(2, 10).padEnd(8, "0")}`, tipo: x.tipo, tmdb: null, nome: x.nome, original: x.original || "", ano: x.ano || null, capa: "",
      sinopse: x.sinopse || "", generos: x.generos || [], situacao, quem: E.eu && E.ajustes.quem ? [E.eu] : [], categoria: x.categoria || "", notas: "", criado: agora(), atualizado: agora(),
      visto_em: situacao === "visto" ? agora().slice(0, 10) : null, trailer: "", link: "", temp: 0, ep: 0, temporadas: [], pagina: 0, jogando: false, acompanhando: false,
      data: x.data || "", colecao: null, plataformas: x.plataformas || [], autores: x.autores || [], paginas: x.paginas || null, duracao: x.duracao || null };
    for (const k of ["tmdb", "igdb", "ol"]) if (x[k]) t[k] = x[k];
    E.titulos.unshift(t);
    for (const r of catalogo()) if (chave(r) && chave(r) === chave(t)) Object.assign(r, { ja: t.id, situacao });
    return t;
  }
  function apagar(ids) {
    const fora = E.titulos.filter((t) => ids.includes(t.id));
    E.titulos = E.titulos.filter((t) => !ids.includes(t.id));
    for (const r of catalogo()) if (ids.includes(r.ja)) Object.assign(r, { ja: null, situacao: null });
    return fora;
  }

  const TITULO = {
    mudar(c) {
      const t = achar(c.id), era = andamento(t);
      mudar(t, c.campos);
      return { titulo: t, concluidos: [], antes: JSON.stringify(era) === JSON.stringify(andamento(t)) ? null : era };
    },
    proximo(c) {
      const t = achar(c.id), era = andamento(t), s = seguinte(t);
      if (!s) throw new Error("Você já viu todos os episódios que saíram.");
      mudar(t, { temp: s[0], ep: s[1] });
      return { titulo: t, concluidos: [], antes: era };
    },
    desfazer(c) {
      const t = achar(c.id);
      Object.assign(t, c.antes || {});
      return { titulo: t, concluidos: [], antes: null };
    },
    adicionar(c) {
      const x = catalogo().find((r) => chave(r) && chave(r) === chave(c));
      if (!x) throw new Error(NAO);
      const ja = E.titulos.find((t) => chave(t) === chave(c));
      return ja ? { titulo: ja, novo: false } : { titulo: novo(x, c.situacao || "quero"), novo: true };
    },
    escrever(c) {
      if (!String(c.nome || "").trim()) throw new Error("Escreva o nome.");
      const lista = (v) => (Array.isArray(v) ? v : String(v || "").split(",")).map((x) => x.trim()).filter(Boolean);
      const dados = { nome: String(c.nome).trim(), ano: +c.ano || null, sinopse: c.sinopse || "", generos: lista(c.generos), autores: lista(c.autores), plataformas: lista(c.plataformas),
        paginas: +c.paginas || null, duracao: +c.duracao || null };
      if (!c.id) return { titulo: novo({ tipo: c.tipo, ...dados }, "quero"), novo: true };
      const t = achar(c.id);
      Object.assign(t, dados, { atualizado: agora() });
      return { titulo: t, novo: false };
    },
    apagar_varios: (c) => ({ apagados: apagar(c.ids) }),
    restaurar(c) {
      E.titulos.unshift(...c.titulos);
      return { titulos: c.titulos };
    },
    lote(c) {
      const antes = {};
      const titulos = c.itens.map((i) => {
        const t = achar(i.id);
        antes[t.id] = andamento(t);
        if (i.antes) Object.assign(t, i.antes);
        else mudar(t, i.campos || {});
        return t;
      });
      return { titulos, antes, concluidos: [] };
    },
  };
  D.grava["api/titulo"] = (c) => {
    if (!TITULO[c.acao]) throw new Error(NAO);
    const r = TITULO[c.acao](c);
    return { ...r, rev: subir() };
  };
  D.grava["api/ajustes"] = (c) => {
    for (const [k, v] of Object.entries(c)) E.ajustes[k] = v && typeof v === "object" && !Array.isArray(v) ? { ...E.ajustes[k], ...v } : v;
    // os Jogos grátis das lojas marcadas, inventados: nada é pedido à GamerPower
    const FREE = [["Farol de Vidro", "steam", "Steam, até 30/12"], ["Trilha dos Pinheiros", "gog", "GOG, até 02/01"], ["Mar de Papel", "itchio", "itch.io"]], on = E.ajustes.free_games ? E.ajustes.free_stores || [] : [];
    E.free = { erro: "", outras: [], itens: FREE.filter(([, store]) => on.includes(store)).map(([nome, , onde], id) => ({ id, nome, onde, link: "https://www.gamerpower.com" })) };
    subir();
    return { ajustes: E.ajustes };
  };
  D.grava["api/categorias"] = (c) => {
    const tipo = c.id ? Object.keys(E.categorias).find((k) => E.categorias[k].some((x) => x.id === c.id)) : c.tipo;
    if (!E.categorias[tipo]) throw new Error(NAO);
    const L = E.categorias[tipo], nome = String(c.nome || "").trim();
    if (c.acao === "nova") L.push({ id: `c${Math.random().toString(16).slice(2, 8)}`, nome, cor: c.cor || "azul" });
    else if (c.acao === "apagar") {
      E.categorias[tipo] = L.filter((x) => x.id !== c.id);
      for (const t of E.titulos) if (t.categoria === c.id) t.categoria = "";
    } else if (c.acao === "ordem") E.categorias[tipo] = (c.ids || []).map((id) => L.find((x) => x.id === id)).filter(Boolean);
    else {
      const x = L.find((k) => k.id === c.id);
      if (!x) throw new Error(NAO);
      Object.assign(x, nome ? { nome } : {}, c.cor ? { cor: c.cor } : {});
    }
    return { categorias: E.categorias, rev: subir() };
  };
  // o Adicionar procura no que a casa inventada conhece
  const semAcento = (t) => String(t || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  D.le["api/busca"] = (rota) => {
    const q = new URLSearchParams(rota.split("?")[1] || ""), t = semAcento(q.get("q") || q.get("texto")), tipo = q.get("tipo"), vistos = new Set();
    const resultados = catalogo().filter((r) => semAcento(r.nome).includes(t) && (!tipo || r.tipo === tipo) && !vistos.has(chave(r)) && vistos.add(chave(r)));
    return { resultados, mais: false };
  };
  D.grava["api/novidades"] = () => D.guardado("api/novidades") || {};
})();
