/* gs1.js: igual no InventarIA e no EconomIA. O código novo das embalagens: um QR Code ou um quadradinho (DataMatrix)
   que leva o EAN, a validade e o lote. window.gs1:

     gs1.ler(texto)      {ean, validade, lote, serie}, ou null quando o texto não é um código de produto. Entende o endereço
                         (GS1 Digital Link, https://…/01/{GTIN}/10/{lote}?17=AAMMDD), o texto corrido do DataMatrix e do GS1-128
                         (com o separador), o escrito com parênteses, (01)…(17)…(10)…, e o EAN de sempre.
     gs1.melhor(textos)  de vários códigos na mesma imagem, o que diz mais (com a validade, antes); null se nenhum é de produto.
     gs1.FORMATOS        os formatos para pedir ao leitor do navegador (BarcodeDetector).

   ean: 13 ou 8 dígitos (14 numa caixa fechada), com o dígito verificador conferido. validade: AAAA-MM-DD, ou "". */
(function(){
  var GS = String.fromCharCode(29);  // o separador dos campos de tamanho livre
  // os campos de tamanho fixo, pelos dois primeiros números: o tamanho, com o próprio identificador
  var RECURRINGS = {'00': 20, '01': 16, '02': 16, '03': 16, '04': 18, '11': 8, '12': 8, '13': 8, '14': 8, '15': 8, '16': 8, '17': 8, '18': 8, '19': 8, '20': 4,
    '31': 10, '32': 10, '33': 10, '34': 10, '35': 10, '36': 10, '41': 16};

  // quantos números tem o identificador que começa com estes dois
  function idSize(p){
    if (/^(0[0-4]|1[0-9]|2[0-2]|30|37|9[0-9])$/.test(p)) return 2;
    if (/^(23|24|25|40|41|42|71)$/.test(p)) return 3;
    return /^(3[1-69]|43|7[0-7]|8[0-2])$/.test(p) ? 4 : 0;
  }
  function checks(e){
    var s = 0, i, k;
    for (i = e.length - 2, k = 0; i >= 0; i--, k++) s += Number(e[i]) * (k % 2 === 0 ? 3 : 1);
    return (10 - s % 10) % 10 === Number(e[e.length - 1]);
  }
  /* o GTIN de 14 como os apps guardam: o EAN de 13 sem o zero da frente, o de 8 sem os seis; o de 12 (UPC-A) com um zero */
  function eanOf(g){
    g = String(g || '');
    if (!/^(\d{8}|\d{12,14})$/.test(g) || /^0+$/.test(g) || !checks(g)) return '';
    if (g.length === 12) g = '0' + g;
    if (g.length === 14 && g.slice(0, 6) === '000000') return g.slice(6);
    return g.length === 14 && g[0] === '0' ? g.slice(1) : g;
  }
  /* AAMMDD → AAAA-MM-DD; o dia 00 é o último do mês. O século é o que deixa a data a menos de 50 anos de hoje */
  function dateOf(v, today){
    var m = /^(\d\d)(\d\d)(\d\d)/.exec(v || '');
    if (!m || +m[2] < 1 || +m[2] > 12) return '';
    var thisItem = (today || new Date()).getFullYear(), year = thisItem - thisItem % 100 + +m[1];
    if (year - thisItem > 50) year -= 100; else if (year - thisItem < -49) year += 100;
    var last = new Date(year, +m[2], 0).getDate(), day = +m[3] || last;
    return day > last ? '' : year + '-' + m[2] + '-' + ('0' + day).slice(-2);
  }
  function assemble(ids, today){
    var ean = eanOf(ids['01'] || ids['02']);
    if (!ean) return null;
    // a validade; sem ela, o consumir de preferência até
    return {ean: ean, validade: dateOf(ids['17'], today) || dateOf(ids['7003'], today) || dateOf(ids['15'], today), lote: ids['10'] || '', serie: ids['21'] || ''};
  }
  function loose(t){ try { return decodeURIComponent(t.replace(/\+/g, '%20')); } catch { return t; } }
  function fromAddress(t, today){
    var parts = t.split('#')[0].split('?'), path = parts[0].replace(/^https?:\/\/[^/]*/i, '').split('/').filter(Boolean).map(loose), ids = {}, i;
    // o /01/ pode vir depois de outros pedaços do endereço
    for (i = 0; i < path.length - 1 && !(path[i] === '01' && /^\d{8,14}$/.test(path[i + 1])); i++);
    if (i >= path.length - 1) return null;
    for (; i < path.length - 1; i += 2) ids[path[i]] = path[i + 1];
    parts.slice(1).join('?').split(/[&;]/).forEach(function(q){ var c = q.indexOf('='); if (c > 0) ids[loose(q.slice(0, c))] = loose(q.slice(c + 1)); });
    return assemble(ids, today);
  }
  function ofText(t, today){
    var ids = {}, m, re = /\((\d{2,4})\)([^(]*)/g;
    if (t[0] === '('){
      while ((m = re.exec(t))) ids[m[1]] = m[2].trim();
      return assemble(ids, today);
    }
    while (t){
      if (t[0] === GS){ t = t.slice(1); continue; }
      var n = idSize(t.slice(0, 2)), recurring = RECURRINGS[t.slice(0, 2)], sep = t.indexOf(GS), end = recurring || (sep < 0 ? t.length : sep);
      if (!n || t.length < end || end <= n) return null;  // não é GS1, ou veio cortado
      ids[t.slice(0, n)] = t.slice(n, end);
      t = t.slice(end);
    }
    return assemble(ids, today);
  }
  function read(text, today){
    var t = String(text == null ? '' : text).trim().replace(/^\](d2|C1|Q3|e0|J1)/, '');
    if (!t) return null;
    if (/^https?:\/\//i.test(t)) return fromAddress(t, today);
    var ean = eanOf(t.replace(/[\s.-]/g, ''));
    if (ean) return {ean: ean, validade: '', lote: '', serie: ''};
    return /^\(01\)|^\(02\)|^\x1d?0[12]\d{14}/.test(t) ? ofText(t, today) : null;
  }
  function best(texts, today){
    var weight = function(c){ return (c.validade ? 2 : 0) + (c.lote ? 1 : 0); };
    return (texts || []).map(function(t){ return read(t, today); }).filter(Boolean).sort(function(a, b){ return weight(b) - weight(a); })[0] || null;
  }
  window.gs1 = {ler: read, melhor: best, FORMATOS: ['ean_13', 'ean_8', 'upc_a', 'qr_code', 'data_matrix', 'code_128']};
})();
