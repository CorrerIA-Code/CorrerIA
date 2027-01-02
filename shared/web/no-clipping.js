/* no-clipping.js: igual em todos os apps.
   E: o ícone fica até o fim. Numa fileira de botões (os do mesmo pai) em que um nome não cabe:
   1. o nome vai para a linha de baixo, entre as palavras, com o ícone, na altura de antes;
   2. se ainda não cabe (uma palavra sozinha, ou mais linhas do que a altura), a letra da fileira diminui aos poucos,
   até 80%, e nunca a menos de 12 px (a menor letra da família);
   3. se ainda não cabe, os botões da fileira perdem o ícone, todos juntos (ficam iguais), e a letra volta ao maior
   tamanho que cabe sem ele (a revisão da primeira versão: ficava em 11,2 px, num celular estreito, com lugar para 14);
   só aqui, para não partir uma palavra, ela pode passar dos 12 px, até 80%;
   4. e, se nem assim, a palavra quebra: nunca o «…» nem a letra comida pela borda.
   O nome que cabe mas encosta na borda (menos de 6 px de um lado, ou menos do que o respiro do botão, se for menor)
   também pede ajuda (a revisão da primeira versão: «Ler código de barras», «Recebimento» e «Vegetariano» colados nas
   duas bordas): vai para a linha de baixo ou perde até 10% da letra. Só por encostar, o ícone fica e a palavra não
   quebra. O botão sem borda nem fundo, que é só o texto, não conta.
   Antes disso, as duas colunas: no celular (até 600 px), uma grade de 4 ou mais escolhas com 3 ou mais numa linha em que um nome não cabe
   ou fica colado na borda (menos de 6 px de cada lado) passa a 2 colunas (.choice-two; a última sozinha ocupa a
   linha toda), com o ícone, a letra e a altura de sempre. Com 3 escolhas não: ficariam 2 e 1, de tamanhos diferentes. Só
   numa grade (display grid) ou num grupo de escolhas (role radiogroup ou group), só de botões; as abas ficam como estão.
   Quando a largura muda (a tela girou, o zoom), confere tudo do começo: o botão que voltou a caber volta ao de sempre.
   Quando a tela muda (o app desenhou de novo), só sobe: o botão novo de uma fileira ajudada fica igual aos outros, e a
   fileira que ainda corta passa ao passo seguinte. Assim nada fica indo e voltando.

   Numa linha quando cabe: com 1000 px ou mais, uma grade de escolhas que quebrou em mais de uma linha (até LINE_MAX botões, só botões à vista, sem
   o data-choice-grid) vira uma linha só (.choice-line, com o --choice-n), se nenhum nome corta ou encosta na borda nem um botão fica mais alto; senão, fica
   como estava. A conferida do começo tira e confere de novo.

   A última sozinha: numa grade só de escolhas (não a dos botões de ação, .btn), a que sobra sozinha na última linha ocupa a linha toda (.choice-only), com
   qualquer número de colunas. O CSS de um app só sabe disso quando a grade tem um número certo delas.

   Uso: semCorte.observar(raiz, { botoes }) com a raiz do app (o document ou o shadowRoot); botoes são os seletores dos botões a conferir (de início,
   o SELETOR). semCorte.conferir(raiz) confere tudo na hora (os testes) e devolve quantas fileiras precisaram de ajuda. Um elemento com data-sc-fora
   (o botão ou o que está em volta) fica de fora. */
(function () {
  "use strict";
  if (typeof window === "undefined" || window.semCorte) return;
  var SELECTOR = ".seg > button, .btn, .chip, .pick, .pk, .choice";
  var MIN = 0.8, STEP = 0.05;
  var SMALLER = 12; // a menor letra, enquanto há outro jeito (o ícone que sai)
  var CLASSES = ["choice-no-ic", "choice-wrap", "choice-part"];
  var LINE_AVG = "(min-width: 1000px)", LINE_MAX = 8;
  var SLACK = 6; // o mínimo de cada lado entre o nome e a borda
  var MIN_TOUCH = 0.9; // a letra que o nome encostado (que não corta) pode perder
  var ACTION = ".btn, .ghost, .ic-btn"; // os botões de ação: a grade deles é a de cada app
  var CSS = ".choice-line { grid-template-columns: repeat(var(--choice-n), minmax(0, 1fr)) !important; }\n"
    + ".choice-two { display: grid !important; grid-template-columns: repeat(2, minmax(0, 1fr)) !important; height: auto !important; }\n"
    + ".choice-two[hidden] { display: none !important; }\n" // a fileira que se fecha é a mesma que já estava em duas colunas
    + ".choice-two > * { grid-column: auto !important; min-height: var(--choice-h, 0) !important; }\n"
    + ".choice-two > :last-child:nth-child(odd) { grid-column: 1 / -1 !important; }\n"
    + ".choice-only { grid-column: 1 / -1 !important; }\n"
    + ".choice-no-ic > svg, .choice-no-ic > .ic, .choice-no-ic > span > svg { display: none !important; }\n"
    // sem a transição: com ela (também a de 0,01 ms do «reduzir movimento»), a conferida media o tamanho de antes
    + ".choice-wrap { white-space: normal !important; height: auto !important; text-overflow: clip !important; line-height: 1.15 !important; transition: none !important; }\n"
    + ".choice-wrap * { white-space: normal !important; text-overflow: clip !important; transition: none !important; }\n"
    // o nome que passa uma fração de pixel do lugar dele não perde a ponta da última letra (a foto redonda continua cortada)
    + ".choice-wrap :not(svg, svg *, img):not(:has(img, svg)) { overflow: visible !important; }\n"
    + ".choice-part, .choice-part * { overflow-wrap: anywhere !important; word-break: break-word !important; }\n"
    + ".choice-measure::before { display: none !important; }\n";
  var ests = new WeakMap(); // a raiz → { botoes, pedido, tudo, mo, folha, tag, largura } (também a conferida sem observar)
  var roots = new WeakSet(); // as raízes observadas
  var state = new WeakMap(); // o botão → { n: o passo (1 a 4), k: a letra, letra: a de antes, antes: o estilo de antes, alto: a altura de antes }

  function hasText(b) { return !!(b.textContent || "").trim(); }

  // numa lista comprida, o que está longe da tela não é montado (content-visibility: auto), e medir um botão de lá obriga o
  // navegador a montar o pedaço dele: 2.500 ofertas paravam o EconomIA por mais de um minuto. A conferida deixa para quando
  // ele chegar perto; o que está numa tela escondida também espera. vistos: o elemento → está longe? (de cima para baixo:
  // perguntar o estilo de dentro também monta)
  function far(b, seenItems) {
    var c = [], p;
    for (p = b; p && p.nodeType === 1; p = p.parentNode) {
      if (seenItems.has(p)) {
        if (seenItems.get(p)) return true;
        break;
      }
      c.push(p);
    }
    for (var i = c.length - 1; i >= 0; i--) {
      var s = getComputedStyle(c[i]), l = s.display === "none";
      if (!l && s.contentVisibility === "auto") {
        var r = c[i].getBoundingClientRect(), h = window.innerHeight || 0;
        l = r.bottom < -h || r.top > 2 * h;
      }
      seenItems.set(c[i], l);
      if (l) return true;
    }
    return false;
  }

  // o «…» aparece com uma fração de pixel a mais, que o scrollWidth arredonda («Catego…» com 59,4 px de texto em 59)
  function ellipsis(e) {
    if (!e.ownerDocument || !e.ownerDocument.createRange) return false;
    var s = getComputedStyle(e);
    if (s.textOverflow !== "ellipsis" || s.overflowX === "visible" || s.whiteSpace === "normal" || /flex|grid/.test(String(s.display))) return false;
    var r = e.ownerDocument.createRange();
    r.selectNodeContents(e);
    if (!r.getBoundingClientRect) return false;
    var sides = ["paddingLeft", "paddingRight", "borderLeftWidth", "borderRightWidth"].reduce(function (t, k) { return t + (parseFloat(s[k]) || 0); }, 0);
    return r.getBoundingClientRect().width > e.getBoundingClientRect().width - sides + 0.05;
  }

  // o que passa da borda do botão. A área do toque (o ::before solto em volta de um botão pequeno) também passa, e não é
  // texto: com ela, mede de novo sem ela
  function leftover(b) {
    function passes() { return b.scrollWidth > b.clientWidth + 1 || b.scrollHeight > b.clientHeight + 2; }
    if (!passes()) return false;
    if (getComputedStyle(b, "::before").position !== "absolute") return true;
    b.classList.add("choice-measure");
    var r = passes();
    b.classList.remove("choice-measure");
    return r;
  }

  // o nome passa da borda do botão (ou de uma parte dele que corta, como o «…»)? Na linha de baixo, também quando o nome
  // pede mais linhas do que cabem na altura de antes (o botão cresceria)
  function cuts(b) {
    if (!b.getClientRects().length) return false; // escondido
    if (leftover(b) || ellipsis(b)) return true;
    var e = state.get(b);
    if (e && e.alto && b.classList.contains("choice-wrap") && b.offsetHeight > e.alto + 1) return true;
    var inside = b.querySelectorAll("*");
    for (var i = 0; i < inside.length; i++) {
      var e = inside[i];
      if (e.closest("svg") || e.closest("[data-sc-fora]")) continue;
      var cw = e.clientWidth;
      if (cw && (e.scrollWidth > cw + 1 || ellipsis(e))) return true;
    }
    return false;
  }

  function blank(c) { return !c || c === "transparent" || /^rgba\(.*,\s*0\)$/.test(c) || /\/\s*0\)$/.test(c); }
  // a borda ou o fundo que dá para ver: sem eles, o botão é só o texto e não há onde encostar
  function hasBorder(s) {
    if (parseFloat(s.borderLeftWidth) > 0 && s.borderLeftStyle !== "none" && !blank(s.borderLeftColor)) return true;
    return !blank(s.backgroundColor) || (!!s.backgroundImage && s.backgroundImage !== "none");
  }
  // onde começa e onde acaba o que está escrito no botão: as linhas do texto e o ícone, não as caixas em volta deles; o que
  // é posto por cima (absolute) não conta
  function writtenText(b) {
    var r = b.ownerDocument.createRange(), left = Infinity, dir = -Infinity;
    function total(q) {
      for (var i = 0; i < q.length; i++) {
        if (!(q[i].width > 0)) continue;
        left = Math.min(left, q[i].left);
        dir = Math.max(dir, q[i].right);
      }
    }
    function advances(p) {
      for (var n = p.firstChild; n; n = n.nextSibling) {
        if (n.nodeType === 3) {
          if (!String(n.nodeValue || "").trim() || !r.getClientRects) continue;
          r.selectNodeContents(n);
          total(r.getClientRects());
        } else if (n.nodeType === 1) {
          var s = getComputedStyle(n);
          if (s.display === "none" || s.visibility === "hidden" || /absolute|fixed/.test(String(s.position))) continue;
          if (!n.firstChild || String(n.localName).toLowerCase() === "svg") total([n.getBoundingClientRect()]);
          else advances(n);
        }
      }
    }
    advances(b);
    return dir > left ? [left, dir] : null;
  }
  // o nome cabe, mas está colado na borda? O respiro do próprio botão vale quando é menor do que a folga
  function touchesEdge(b) {
    if (!b.getClientRects().length || !b.ownerDocument || !b.ownerDocument.createRange) return false;
    var s = getComputedStyle(b);
    if (!hasBorder(s)) return false;
    var e = writtenText(b);
    if (!e) return false;
    var c = b.getBoundingClientRect();
    var left = Math.min(SLACK, (parseFloat(s.paddingLeft) || 0) + (parseFloat(s.borderLeftWidth) || 0));
    var dir = Math.min(SLACK, (parseFloat(s.paddingRight) || 0) + (parseFloat(s.borderRightWidth) || 0));
    return e[0] - c.left < left - 0.5 || c.right - e[1] < dir - 0.5;
  }

  function stash(b, e) {
    if (!e.antes) e.antes = ["font-size", "min-height"].map(function (k) { return [k, b.style.getPropertyValue(k), b.style.getPropertyPriority(k)]; });
  }

  // o botão volta ao de sempre
  function clear(b) {
    var e = state.get(b);
    if (!e) return;
    CLASSES.forEach(function (c) { if (b.classList.contains(c)) b.classList.remove(c); });
    if (e.antes) e.antes.forEach(function (a) {
      if (a[1]) b.style.setProperty(a[0], a[1], a[2]);
      else b.style.removeProperty(a[0]);
    });
    state.delete(b);
  }

  // põe o botão no passo n (com a letra k no passo 3 em diante): só o que falta; h0 é a altura de antes, medida pelo
  // aplicar antes de a fileira mudar
  function by(b, n, k, h0) {
    var e = state.get(b);
    if (!e) {
      e = { n: 0, k: 1, letra: 0, antes: null };
      state.set(b, e);
    }
    if (n >= 1 && !b.classList.contains("choice-wrap")) {
      stash(b, e);
      var h = h0 || b.offsetHeight;
      if (h) {
        b.style.setProperty("min-height", h + "px", "important");
        e.alto = h;
      }
      b.classList.add("choice-wrap");
    }
    if (n >= 2 && e.k !== k) {
      stash(b, e);
      if (!e.letra) e.letra = parseFloat(getComputedStyle(b).fontSize) || 0;
      if (e.letra) b.style.setProperty("font-size", (e.letra * k).toFixed(2) + "px", "important");
      e.k = k;
    }
    if (n >= 3 && !b.classList.contains("choice-no-ic")) b.classList.add("choice-no-ic");
    if (n >= 4 && !b.classList.contains("choice-part")) b.classList.add("choice-part");
    if (n > e.n) e.n = n;
  }

  // as alturas de antes, todas medidas antes de mudar um botão: numa fileira esticada, o primeiro que vai para a linha de
  // baixo cresce os outros, e o seguinte guardava a altura já crescida (a fileira ficava presa nela e perdia o ícone e a
  // palavra à toa)
  function apply(f, n, k) {
    var hs = f.map(function (b) { return n >= 1 && !b.classList.contains("choice-wrap") ? b.offsetHeight : 0; });
    f.forEach(function (b, i) { by(b, n, k, hs[i]); });
  }
  function someOne(f) { return f.some(cuts); }
  function pasted(f) { return f.some(touchesEdge); }

  // ------------------------------------------------------------------ numa linha quando cabe
  function big() { return typeof window.matchMedia === "function" && window.matchMedia(LINE_AVG).matches; }
  function removeRow(p) {
    p.classList.remove("choice-line");
    p.style.removeProperty("--choice-n");
  }
  function high(f) { return Math.max.apply(null, f.map(function (b) { return b.offsetHeight; })); }
  // a fileira pode ir para uma linha só: a tela grande, uma grade só de botões à vista, de 2 a LINE_MAX
  function canRow(p, f) {
    if (!big() || f.length < 2 || f.length > LINE_MAX || !p.classList || p.hasAttribute("data-choice-grid")) return false;
    var vis = Array.prototype.filter.call(p.children, function (c) { return c.getClientRects().length; });
    if (vis.length !== f.length || vis.some(function (c) { return f.indexOf(c) < 0; })) return false;
    var d = getComputedStyle(p).display;
    return d === "grid" || d === "inline-grid";
  }
  /* a fileira está (ou ficou) numa linha só? Já numa linha: continua enquanto pode e nada corta. Senão, tenta só quando
     ela quebrou em mais de uma linha, e volta se um nome corta ou encosta na borda ou um botão fica mais alto. */
  function row(p, f) {
    var already = p.classList && p.classList.contains("choice-line");
    if (!canRow(p, f)) {
      if (already) removeRow(p);
      return false;
    }
    if (already) {
      p.style.setProperty("--choice-n", String(f.length));
      if (!someOne(f) && !pasted(f)) return true;
      removeRow(p);
      return false;
    }
    var tops = {};
    f.forEach(function (b) { tops[Math.round(b.getBoundingClientRect().top)] = 1; });
    if (Object.keys(tops).length < 2) return false;
    var before = high(f);
    p.style.setProperty("--choice-n", String(f.length));
    // a que ocupava a linha toda (.choice-only) mede como as outras: com ela, uma linha que não cabe parecia caber
    f.forEach(function (b) { b.classList.remove("choice-only"); });
    p.classList.add("choice-line");
    if (!someOne(f) && !pasted(f) && high(f) <= before + 1) return true;
    removeRow(p);
    return false;
  }

  // ------------------------------------------------------------------ as duas colunas
  // o nome fica colado na borda? (o que está dentro do botão, com o ícone, mais a folga dos dois lados não cabe)
  function cramped(b) {
    if (!b.getClientRects().length || !b.ownerDocument || !b.ownerDocument.createRange) return false;
    var r = b.ownerDocument.createRange();
    r.selectNodeContents(b);
    var w = r.getBoundingClientRect().width;
    return w > 0 && w + 2 * SLACK > b.getBoundingClientRect().width + 0.5;
  }
  function removeTwo(p) { p.classList.remove("choice-two"); p.style.removeProperty("--choice-h"); }
  // a fileira pode ir para duas colunas: 3 ou mais botões numa linha só, numa grade ou num grupo de escolhas, só de botões
  function canTwo(p, f) {
    if (f.length < 4 || !p.classList || p.classList.contains("choice-line") || p.hasAttribute("data-choice-grid")) return false;
    var role = p.getAttribute("role") || "";
    if (role === "tablist") return false;
    var d = getComputedStyle(p).display;
    if (!(d === "grid" || d === "inline-grid" || ((d === "flex" || d === "inline-flex") && (role === "radiogroup" || role === "group")))) return false;
    var vis = Array.prototype.filter.call(p.children, function (c) { return c.getClientRects().length; });
    if (vis.length !== f.length || vis.some(function (c) { return f.indexOf(c) < 0; })) return false;
    var t0 = Math.round(f[0].getBoundingClientRect().top), togetherList = 0;
    f.forEach(function (b) { if (Math.abs(Math.round(b.getBoundingClientRect().top) - t0) <= 1) togetherList++; });
    return togetherList >= 3;
  }
  function twoOf(p, f) {
    if (p.classList && p.classList.contains("choice-two")) return true;
    if (window.innerWidth > 600) return false; // no computador há lugar: só o nome comprido vai para a linha de baixo, e os outros ficam como estavam
    if (!canTwo(p, f) || !f.some(function (b) { return cuts(b) || cramped(b); })) return false;
    var h = Math.round(f[0].getBoundingClientRect().height);
    if (h >= 30) p.style.setProperty("--choice-h", h + "px");
    p.classList.add("choice-two");
    return true;
  }

  // ------------------------------------------------------------------ a última sozinha
  // a grade só de escolhas à vista, com 2 ou mais numa linha: a que ficou sozinha na última linha vai até a borda. A classe
  // fica enquanto os botões à vista são os mesmos (a largura que muda confere do começo)
  var sos = new WeakMap(); // o pai → quantos botões à vista na última conferida
  function onItsOwn(p, f) {
    var vis = f.filter(function (b) { return b.getClientRects().length; }), last = vis[vis.length - 1];
    if (last && sos.get(p) === vis.length && last.classList.contains("choice-only")) return;
    f.forEach(function (b) { if (b.classList.contains("choice-only")) b.classList.remove("choice-only"); });
    if (vis.length < 3 || !p.classList || p.hasAttribute("data-choice-grid") || p.getAttribute("role") === "tablist") return;
    if (p.classList.contains("choice-line") || p.classList.contains("choice-two") || f.some(function (b) { return b.matches(ACTION); })) return;
    var d = getComputedStyle(p).display;
    if (d !== "grid" && d !== "inline-grid") return;
    if (Array.prototype.some.call(p.children, function (c) { return c.getClientRects().length && vis.indexOf(c) < 0; })) return;
    var y = vis.map(function (b) { return Math.round(b.getBoundingClientRect().top); }), end = y[y.length - 1];
    if (Math.abs(y[1] - y[0]) > 1 || Math.abs(y[y.length - 2] - end) <= 1) return;
    last.classList.add("choice-only");
    sos.set(p, vis.length);
  }

  // o mínimo da letra da fileira com o ícone: 80%, e nunca a menos de MENOR px no botão de letra menor
  function minimum(f) {
    var px = Math.min.apply(null, f.map(function (b) { var e = state.get(b); return (e && e.letra) || parseFloat(getComputedStyle(b).fontSize) || Infinity; }));
    return Math.min(1, Math.max(MIN, SMALLER / px));
  }

  // a fileira sobe de passo até nenhum botão cortar (ou até o último): a linha de baixo, a letra até 80% ou 12 px, sem o
  // ícone (a letra recomeça do tamanho de sempre e desce só até caber) e a palavra que quebra. A que só encosta na borda para
  // na letra de 90%
  function doUpload(f, n, k) {
    var withIcon = minimum(f);
    apply(f, n, k);
    while (n < 4 && (someOne(f) || (k - STEP >= Math.max(MIN_TOUCH, withIcon) - 1e-9 && pasted(f)))) {
      var floorGround = n < 3 ? withIcon : MIN;
      if (n === 1) {
        n = 2;
        if (k === 1) k = Math.max(1 - STEP, floorGround);
      } else if (k > floorGround + 1e-9) k = Math.max(Math.round((k - STEP) * 100) / 100, floorGround);
      else if (n === 2) {
        n = 3;
        k = 1;
      } else n = 4;
      apply(f, n, k);
    }
  }

  function estOf(root) {
    var est = ests.get(root);
    if (!est) {
      est = { botoes: SELECTOR, pedido: false, tudo: true, mo: null, folha: null, tag: null, largura: -1 };
      ests.set(root, est);
    }
    return est;
  }

  function style(root, est) {
    if (root.nodeType !== 9 && "adoptedStyleSheets" in root && typeof CSSStyleSheet === "function") {
      if (est.folha && root.adoptedStyleSheets.indexOf(est.folha) >= 0) return;
      try {
        var f = est.folha || new CSSStyleSheet();
        if (!est.folha) f.replaceSync(CSS);
        est.folha = f;
        root.adoptedStyleSheets = root.adoptedStyleSheets.concat([f]);
        return;
      } catch {
        est.folha = null; // sem as folhas de estilo de construir: a <style> de sempre
      }
    }
    var where = root.nodeType === 9 ? root.head || root.documentElement : root;
    if (est.tag && est.tag.parentNode === where) return;
    var doc = root.nodeType === 9 ? root : root.ownerDocument || document;
    est.tag = doc.createElement("style");
    est.tag.setAttribute("data-semcorte", "");
    est.tag.textContent = CSS;
    where.appendChild(est.tag);
  }

  /* confere a raiz. tudo: do começo (a largura mudou); sem ele, só sobe. Devolve quantas fileiras estão ajudadas. */
  function check(root, everything) {
    if (everything === undefined) everything = true;
    var est = estOf(root);
    style(root, est);
    if (everything) {
      Array.prototype.forEach.call(root.querySelectorAll(".choice-line"), removeRow);
      Array.prototype.forEach.call(root.querySelectorAll(".choice-two"), removeTwo);
      Array.prototype.forEach.call(root.querySelectorAll(".choice-only"), function (b) { b.classList.remove("choice-only"); });
    }
    var lanes = new Map(), seenItems = new Map(); // os botões com o mesmo pai; o que está longe
    Array.prototype.forEach.call(root.querySelectorAll(est.botoes), function (b) {
      if (b.closest("[data-sc-fora]") || !hasText(b)) return clear(b);
      if (everything) clear(b);
      if (far(b, seenItems)) return;
      var p = b.parentNode;
      if (!lanes.has(p)) lanes.set(p, []);
      lanes.get(p).push(b);
    });
    var helped = 0;
    lanes.forEach(function (f, p) {
      var n = 0, k = 1;
      f.forEach(function (b) {
        var e = state.get(b);
        if (e && e.n > n) n = e.n;
        if (e && e.k < k) k = e.k;
      });
      if (!n && row(p, f)) return;
      var inTwo = !n && twoOf(p, f);
      onItsOwn(p, f);
      if (n) doUpload(f, n, k);
      else if (someOne(f) || (!inTwo && pasted(f))) doUpload(f, 1, 1);
      else {
        if (inTwo) helped++;
        return;
      }
      helped++;
    });
    if (est.mo) est.mo.takeRecords(); // o que mudou aqui não pede outra conferida
    return helped;
  }

  function watch(root, opc) {
    if (!root || roots.has(root)) return;
    var est = estOf(root);
    if (opc && opc.botoes) est.botoes = opc.botoes;
    roots.add(root);
    var board = window.requestAnimationFrame ? function (f) { window.requestAnimationFrame(f); } : function (f) { setTimeout(f, 16); };
    function schedule(everything) {
      if (everything) est.tudo = true;
      if (est.pedido) return;
      est.pedido = true;
      board(function () {
        var t = est.tudo;
        est.pedido = false;
        est.tudo = false;
        // a conta que dá erro (uma página que troca o getComputedStyle): nada escapa, e a próxima mudança confere tudo de novo
        try { check(root, t); } catch { est.tudo = true; }
      });
    }
    if (typeof MutationObserver === "function") {
      est.mo = new MutationObserver(function () { schedule(false); });
      est.mo.observe(root, { subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ["class", "hidden", "open", "aria-pressed", "aria-expanded"] });
    }
    // o pedaço da lista que chegou perto da tela
    if (root.addEventListener) root.addEventListener("contentvisibilityautostatechange", function (e) { if (!e.skipped) schedule(false); }, true);
    var target = root.host || root.documentElement;
    if (typeof ResizeObserver === "function" && target) {
      new ResizeObserver(function (es) {
        var w = Math.round(es[0].contentRect.width);
        if (w !== est.largura) {
          est.largura = w;
          schedule(true);
        }
      }).observe(target);
    }
    var doc = root.nodeType === 9 ? root : root.ownerDocument;
    if (doc && doc.fonts && doc.fonts.ready) doc.fonts.ready.then(function () { schedule(true); }, function () {});
    // o peso da letra que só esta tela usa chega depois (o WebKit, e qualquer um com a rede lenta): a largura dos nomes muda
    if (doc && doc.fonts && doc.fonts.addEventListener) doc.fonts.addEventListener("loadingdone", function () { schedule(true); });
    schedule(true);
  }

  window.semCorte = { observar: watch, conferir: check, corta: cuts, encosta: touchesEdge, SELETOR: SELECTOR };
})();
