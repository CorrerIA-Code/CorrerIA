"""Nota fiscal (nfce.py), os casos de borda que o test_u_nfce.py não pega: o endereço e a chave que entram, os números
e os nomes do cupom, o pagamento, o XML e o HTML estragados, a verificação da SEFAZ, a SI5 Global e as bases abertas
que falham, e a base local de EAN (o cache). Sem rede: a resposta é trocada por dentro. Lojas, itens e valores
inventados."""
import io
import json
import os
import unittest
import urllib.error


from shared import nfce

with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tables", "receipt-portals.json"), encoding="utf-8") as _f:
    nfce.receipt_portals.use_table(json.load(_f)["data"])

EAN13 = "7891000100103"  # EAN-13 válido
EAN13_B = "7891000053508"  # outro EAN-13 válido


def chave(uf="42", modelo="65"):
    """Uma chave de acesso de 44 dígitos inventada: a UF nos 2 primeiros, o modelo nas posições 21 e 22."""
    c = uf + "2612" + "12345678000190" + modelo + "002000012345" + "1000123456"
    assert len(c) == 44, len(c)
    return c


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


def _erro_http(code):
    return urllib.error.HTTPError("https://exemplo.invalid/", code, "erro", {}, io.BytesIO(b""))


def _abrir_que(*respostas):
    """Um abrir que devolve, a cada chamada, a próxima resposta: um dict (vira JSON), bytes, ou uma exceção."""
    fila = list(respostas)
    chamadas = []

    def abrir(req, timeout=None):
        chamadas.append(req.full_url)
        r = fila.pop(0) if fila else {"status": 0}
        if isinstance(r, BaseException):
            raise r
        return _Resp(r if isinstance(r, bytes) else json.dumps(r).encode("utf-8"))
    abrir.chamadas = chamadas
    return abrir


class TestEnderecoEChave(unittest.TestCase):
    def test_ean_de_8_e_12_digitos_e_vazio(self):
        self.assertEqual(nfce.ean_valido("96385074"), "96385074")  # EAN-8
        self.assertEqual(nfce.ean_valido("036000291452"), "036000291452")  # UPC-A
        self.assertEqual(nfce.ean_valido(None), "")
        self.assertEqual(nfce.ean_valido("12345"), "")

    def test_url_segura_recusa_o_que_nao_e_da_internet(self):
        for url, msg in (("ftp://nfce.exemplo.invalid/x", "inválido"), ("https://", "inválido"),
                         ("http://localhost/nfce", "local"), ("https://roteador.local/nfce", "local"),
                         ("https://[::1]/nfce", "local"), ("http://192.168.0.10/nfce", "rede interna"),
                         ("http://10.0.0.1/nfce", "rede interna"), ("http://169.254.1.1/nfce", "rede interna")):
            with self.subTest(url=url), self.assertRaises(ValueError) as cm:
                nfce._url_segura(url)
            self.assertIn(msg, str(cm.exception))
        self.assertEqual(nfce._url_segura("https://8.8.8.8/nfce"), "https://8.8.8.8/nfce")
        self.assertEqual(nfce._url_segura("https://nfce.exemplo.invalid/q?p=1"), "https://nfce.exemplo.invalid/q?p=1")

    def test_a_chave_de_uma_empresa_com_letras_no_cnpj(self):
        def key(modelo="65", cnpj="12ABC34501DE35"):
            base = "42" + "2612" + cnpj + modelo + "002000012345" + "100012345"
            return next(base + str(d) for d in range(10) if nfce.key_digit_ok(base + str(d)))
        k = key()
        self.assertEqual((len(k), nfce.access_key(k), nfce.access_key(k.lower())), (44, k, k))
        self.assertTrue(nfce.key_digit_ok("35080599999090910270550010000000015180051273"), "a do manual da NF-e, só com números")
        espacos = " ".join(k[i:i + 4] for i in range(0, 44, 4))
        self.assertEqual(nfce.access_key(espacos), k)
        self.assertEqual(nfce.normalizar_destino(espacos), {"url": nfce.receipt_portals.of_state("42"), "chave": k, "modelo": "65"})
        self.assertEqual(nfce.normalizar_destino(key("55"))["url"], nfce.receipt_portals.national())
        self.assertEqual(nfce.normalizar_destino(f"https://sat.sef.sc.gov.br/nfce/consulta?p={k}|2|1|1|{'AB12' * 10}")["chave"], k)
        errada = k[:43] + str((int(k[43]) + 1) % 10)
        self.assertEqual(nfce.access_key(errada), "", "com letras, só vale com o dígito certo")
        self.assertRaises(ValueError, nfce.normalizar_destino, errada)
        self.assertEqual(nfce.access_key("PROMOCAO DE NATAL COM 50% EM TODA A LOJA ATE O DIA 31/12/2026 OK"), "")

    def test_normalizar_destino_link_e_chave(self):
        with self.assertRaises(ValueError):
            nfce.normalizar_destino("   ")
        with self.assertRaises(ValueError):
            nfce.normalizar_destino("não é uma nota")
        c65 = chave("42", "65")
        d = nfce.normalizar_destino(f"https://sat.sef.sc.gov.br/nfce/consulta?p={c65}|2|1")
        self.assertEqual((d["chave"], d["modelo"]), (c65, "65"))
        d = nfce.normalizar_destino("https://www.nfe.fazenda.gov.br/portal/consulta.aspx")
        self.assertEqual((d["chave"], d["modelo"]), ("", "55"))
        d = nfce.normalizar_destino("https://nfce.exemplo.invalid/consulta")
        self.assertEqual((d["chave"], d["modelo"]), ("", ""))
        d = nfce.normalizar_destino(" ".join(c65[i:i + 4] for i in range(0, 44, 4)))  # a chave com espaços
        self.assertEqual(d, {"url": nfce.receipt_portals.of_state("42"), "chave": c65, "modelo": "65"})
        d = nfce.normalizar_destino(chave("99", "65"))  # uma UF sem portal: o nacional
        self.assertEqual(d["url"], nfce.receipt_portals.national())
        d = nfce.normalizar_destino(chave("35", "55"))
        self.assertEqual((d["url"], d["modelo"]), (nfce.receipt_portals.national(), "55"))
        self.assertEqual(nfce.access_key("123"), "")


class TestNumerosNomesEPagamento(unittest.TestCase):
    def test_num_br(self):
        self.assertIsNone(nfce._num_br(""))
        self.assertIsNone(nfce._num_br("R$"))
        self.assertEqual(nfce._num_br("R$ 1.234,56"), 1234.56)
        self.assertEqual(nfce._num_br("12.5"), 12.5)
        self.assertIsNone(nfce._num_br("-"))
        self.assertIsNone(nfce._num_br("1,2,3"))

    def test_limpar_nome(self):
        self.assertEqual(nfce.limpar_nome("   "), "")
        self.assertEqual(nfce.limpar_nome("Café Torrado Exemplo"), "Café Torrado Exemplo")  # já legível
        self.assertEqual(nfce.limpar_nome("12345 678"), "12345 678")  # sem letras
        self.assertEqual(nfce.limpar_nome("CAFE DE 500G PARA TV"), "Cafe de 500G para TV")

    def test_sugerir_destino(self):
        self.assertEqual(nfce.sugerir_destino("DETERGENTE EXEMPLO 500ML", "55"), "consumivel")
        self.assertEqual(nfce.sugerir_destino("PECA EXEMPLO", "55"), "item")
        self.assertEqual(nfce.sugerir_destino("PANELA EXEMPLO 20CM", "65"), "item")
        self.assertEqual(nfce.sugerir_destino("BISCOITO EXEMPLO", "65"), "consumivel")

    def test_pagamento(self):
        P = nfce._normalizar_pagamento
        self.assertEqual(P("17"), {"meio": "pix", "rotulo": "PIX"})
        self.assertEqual(P("Cartão de Crédito", "Mastercard"), {"meio": "credito", "rotulo": "Cartão de crédito (Mastercard)"})
        self.assertEqual(P("Cartao de debito", "06"), {"meio": "debito", "rotulo": "Cartão de débito (Elo)"})
        self.assertEqual(P("Pagamento Instantâneo"), {"meio": "pix", "rotulo": "PIX"})
        self.assertEqual(P("Dinheiro"), {"meio": "dinheiro", "rotulo": "Dinheiro"})
        self.assertEqual(P("Vale Refeição"), {"meio": "vale", "rotulo": "Vale"})
        self.assertEqual(P("Crédito", "99 - Outros"), {"meio": "credito", "rotulo": "Cartão de crédito"})
        self.assertEqual(P("Débito", "7 - Bandeira Exemplo"), {"meio": "debito", "rotulo": "Cartão de débito (Bandeira Exemplo)"})
        self.assertEqual(P("Dinheiro", "Visa"), {"meio": "dinheiro", "rotulo": "Dinheiro"})  # bandeira só no cartão
        self.assertEqual(P(""), {"meio": "", "rotulo": ""})
        self.assertEqual(P("Boleto"), {"meio": "", "rotulo": ""})

    def test_agrupar_e_finalizar(self):
        self.assertIsNone(nfce._finalizar_item("   "))
        it = nfce._finalizar_item("SABAO EXEMPLO", qtd=0, preco_unit=3.5)
        self.assertEqual((it["qtd"], it["preco_total"]), (1, 3.5))
        it = nfce._finalizar_item("QUEIJO EXEMPLO", qtd=0.5, un="kg", preco_total=20)
        self.assertEqual((it["qtd"], it["un"], it["preco_unit"]), (0.5, "KG", 40.0))
        a = nfce._finalizar_item("SUCO EXEMPLO", ean=EAN13, qtd=1, preco_unit=5, preco_total=5)
        b = dict(a)
        kg = nfce._finalizar_item("BANANA EXEMPLO", codigo="77", qtd=1.2, un="KG", preco_unit=6, preco_total=7.2)
        juntos = nfce._agrupar_itens([a, b, kg, dict(kg)])
        self.assertEqual([(x["nome_original"], x["qtd"], x["preco_total"]) for x in juntos],
                         [("SUCO EXEMPLO", 2, 10.0), ("BANANA EXEMPLO", 1.2, 7.2), ("BANANA EXEMPLO", 1.2, 7.2)])


XML_BASE = """<?xml version="1.0" encoding="UTF-8"?>
<nfeProc xmlns="http://www.portalfiscal.inf.br/nfe"><NFe><infNFe Id="NFe{chave}">
  <ide><mod>55</mod><nNF>77</nNF><serie>1</serie><dEmi>2026-11-30</dEmi></ide>
  <emit><CNPJ>123</CNPJ><xNome>LOJA EXEMPLO LTDA</xNome><xFant>LOJA EXEMPLO</xFant></emit>
  {dets}
</infNFe></NFe></nfeProc>"""


class TestXml(unittest.TestCase):
    def test_xml_recusado(self):
        for txt, msg in (('<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "b">]><x/>', "declarações"),
                         ("<nfeProc><infNFe>", "Não consegui ler este XML"),
                         ("<?xml version='1.0'?><outra><coisa/></outra>", "não é de uma nota fiscal"),
                         (XML_BASE.format(chave=chave(), dets='<det nItem="1"><imposto/></det>'), "Nenhum item")):
            with self.subTest(msg=msg), self.assertRaises(ValueError) as cm:
                nfce.parse_xml(txt)
            self.assertIn(msg, str(cm.exception))

    def test_xml_sem_total_sem_pagamento_e_com_dEmi(self):
        dets = ('<det nItem="1"><prod><cProd>9</cProd><cEAN></cEAN><xProd>MESA EXEMPLO</xProd><uCom>UN</uCom><qCom>1</qCom>'
                '<vUnCom>300.00</vUnCom><vProd>300.00</vProd></prod></det>'
                '<det nItem="2"><prod><cProd>8</cProd><xProd>CADEIRA EXEMPLO</xProd><qCom>2</qCom><vUnCom>50.00</vUnCom></prod></det>')
        n = nfce.parse_xml(XML_BASE.format(chave=chave("35", "55"), dets=dets))
        self.assertEqual((n["emitente"], n["cnpj"], n["data"], n["modelo"]), ("Loja Exemplo", "123", "30/11/2026", "55"))
        self.assertEqual(n["total"], 400.0, "sem o vNF: a soma dos itens")
        self.assertEqual(n["pagamento"], {"meio": "", "rotulo": ""})
        self.assertEqual([(i["nome"], i["qtd"], i["preco_total"], i["destino"]) for i in n["itens"]],
                         [("Mesa Exemplo", 1, 300.0, "item"), ("Cadeira Exemplo", 2, 100.0, "item")])

    def test_parse_conteudo(self):
        with self.assertRaises(ValueError):
            nfce.parse_conteudo(" ﻿ ")
        dets = '<det nItem="1"><prod><xProd>PANO EXEMPLO</xProd><qCom>1</qCom><vProd>9.90</vProd></prod></det>'
        n = nfce.parse_conteudo("﻿" + XML_BASE.format(chave=chave(), dets=dets))
        self.assertEqual((n["origem"], n["total"]), ("xml", 9.9))


HTML_DANFE = """<html><head><script>var tabResult = 1;</script><style>.x{}</style></head><body>
<div id="u20">MERCADO EXEMPLO</div>
<div>CNPJ: 12.345.678/0001-90</div><div>Emissão: 01/12/2026 10:00</div><div>Número: 321</div><div>Série: 4</div>
<table id="tabResult"><tr id="Item + 1">
  <td><span class="txtTit">CAFE EXEMPLO 500G</span><span class="RCod">(Código: 123 )</span><br>
  <span class="Rqtd">Qtde.: 2</span><span class="RUN">UN: PC</span><span class="RvlUnit">Vl. Unit.: 12,50</span></td>
  <td><span class="valor">25,00</span></td></tr>
  <tr><td><span class="txtTit"></span></td></tr>
</table>
<div class="txtMax">25,00</div>
<div>Forma de pagamento: Cartão de Débito</div>
<span class="chave">{chave_espacos}</span>
</body></html>"""


class TestHtml(unittest.TestCase):
    def test_danfe_nfce(self):
        c = chave("42", "65")
        html = HTML_DANFE.replace("{chave_espacos}", " ".join(c[i:i + 4] for i in range(0, 44, 4)))
        n = nfce.parse_html(html)
        self.assertEqual((n["origem"], n["modelo"], n["emitente"], n["chave"]), ("html", "65", "Mercado Exemplo", c))
        self.assertEqual((n["cnpj"], n["data"], n["numero"], n["serie"]), ("12.345.678/0001-90", "01/12/2026", "321", "4"))
        self.assertEqual(n["total"], 25.0)
        self.assertEqual(n["pagamento"], {"meio": "debito", "rotulo": "Cartão de débito"})
        self.assertEqual([(i["nome"], i["codigo"], i["qtd"], i["un"], i["preco_unit"]) for i in n["itens"]],
                         [("Cafe Exemplo 500G", "123", 2, "PC", 12.5)])

    def test_danfe_sem_chave_no_html_acha_no_texto_e_na_url(self):
        c = chave("42", "65")
        sem = HTML_DANFE.replace('<span class="chave">{chave_espacos}</span>', "")
        n = nfce.parse_html(sem.replace("<div>Série: 4</div>", f"<div>{' '.join(c[i:i + 4] for i in range(0, 44, 4))}</div>"))
        self.assertEqual(n["chave"], c, "a chave de 11 grupos de 4 no texto")
        n = nfce.parse_html(sem, url=f"https://sat.sef.sc.gov.br/nfce?p={c}")
        self.assertEqual(n["chave"], c, "a chave do endereço")
        sem_total = sem.replace('<div class="txtMax">25,00</div>', "").replace("Forma de pagamento: Cartão de Débito", "")
        n = nfce.parse_html(sem_total)
        self.assertEqual((n["total"], n["chave"], n["pagamento"]["meio"]), (25.0, "", ""))

    def test_pagina_sem_itens(self):
        with self.assertRaises(ValueError):
            nfce.parse_html("   ")
        casos = (("<html><body>Confirme que você não é um robô (reCAPTCHA)</body></html>", "", "ainda pede a verificação"),
                 ("<html><body>Consulta</body></html>", "https://www.nfe.fazenda.gov.br/portal/x", "Produtos e Serviços"),
                 ("<html><body>Dados da NF-e · Produtos e Serviços</body></html>", "", "Produtos e Serviços"),
                 ("<html><body><table id='tabResult'></table>Nada aqui</body></html>", "", "Não achei os itens"))
        for html, url, msg in casos:
            with self.subTest(msg=msg), self.assertRaises(ValueError) as cm:
                nfce.parse_html(html, url=url)
            self.assertIn(msg, str(cm.exception))

    def test_portal_com_os_pares_e_o_ean_tributavel(self):
        c = chave("35", "55")

        def par(lbl, val):
            return f"<td><label>{lbl}</label><span>{val}</span></td>"
        html = f"""<html><body><script>x()</script><br>
        <table>{par('Nome / Razão Social', 'LOJA EXEMPLO SA')}{par('CNPJ', '11.222.333/0001-44')}
        {par('Data de Emissão', '02/12/2026 09:00:00')}{par('Número', '55')}{par('Série', '3')}{par('Modelo', '55')}
        {par('Valor Total da NFe', '1.250,00')}{par('Chave de Acesso', c)}{par('Meio de Pagamento', '03 - Cartão de Crédito')}
        {par('Bandeira da operadora de cartão de crédito e/ou débito', '01 - Visa')}</table>
        <div id="Prod">
          <table class="toggle"><tr><td class="fixo-prod-serv-descricao"><span>FURADEIRA EXEMPLO</span></td>
            <td class="fixo-prod-serv-qtd"><span>1</span></td><td class="fixo-prod-serv-uc"><span>UN</span></td>
            <td class="fixo-prod-serv-vb"><span>1.250,00</span></td></tr></table>
          <table class="toggable"><tr>{par('Código do Produto', 'F-1')}{par('EAN Comercial', 'SEM GTIN')}
            {par('EAN Tributável', EAN13)}{par('Valor unitário de comercialização', '1250,00')}{par('Outro', 'x')}</tr></table>
          <table class="toggle"><tr><td class="fixo-prod-serv-qtd"><span>1</span></td></tr></table>
        </div></body></html>"""
        n = nfce.parse_html(html)
        self.assertEqual((n["modelo"], n["emitente"], n["cnpj"], n["data"], n["numero"], n["serie"]),
                         ("55", "Loja Exemplo Sa", "11.222.333/0001-44", "02/12/2026", "55", "3"))
        self.assertEqual((n["total"], n["chave"]), (1250.0, c))
        self.assertEqual(n["pagamento"], {"meio": "credito", "rotulo": "Cartão de crédito (Visa)"})
        self.assertEqual([(i["nome"], i["codigo"], i["ean"], i["preco_unit"]) for i in n["itens"]],
                         [("Furadeira Exemplo", "F-1", EAN13, 1250.0)])
