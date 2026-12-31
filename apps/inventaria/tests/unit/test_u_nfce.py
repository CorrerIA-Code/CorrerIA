"""Cupom fiscal (NFC-e / NF-e) no InventarIA com identificação gratuita por EAN (Open Food/Beauty Facts) e IA."""
import io
import json
import os
import sys
import tempfile
import unittest
import unittest.mock as mock

APP = os.path.join(os.path.dirname(__file__), "..", "..", "app")
if APP not in sys.path:
    sys.path.insert(0, APP)

from _boot import UnitBase, server as S  # noqa: E402 (carrega o app inteiro na ordem certa, também com este arquivo sozinho)
from integrations import barcodes, image_search  # noqa: E402
from shared import nfce  # noqa: E402
from assistant import research  # noqa: E402


XML_WITH_EAN = """<?xml version="1.0" encoding="UTF-8"?>
<nfeProc xmlns="http://www.portalfiscal.inf.br/nfe" versao="4.00">
  <NFe><infNFe Id="NFe42261212345678000190650020000123451000123456" versao="4.00">
    <ide><nNF>12345</nNF><serie>2</serie><dhEmi>2026-12-16T10:15:00-03:00</dhEmi></ide>
    <emit><CNPJ>12345678000190</CNPJ><xNome>MERCADO EXEMPLO LTDA</xNome></emit>
    <det nItem="1"><prod><cProd>10</cProd><cEAN>7891000100103</cEAN><xProd>CAFE TORRADO 500G</xProd><uCom>UN</uCom><qCom>2</qCom><vUnCom>24.50</vUnCom><vProd>49.00</vProd></prod></det>
    <det nItem="2"><prod><cProd>20</cProd><cEAN>SEM GTIN</cEAN><xProd>JARRA DE VIDRO 1L</xProd><uCom>UN</uCom><qCom>1</qCom><vUnCom>32.90</vUnCom><vProd>32.90</vProd></prod></det>
    <total><ICMSTot><vNF>81.90</vNF></ICMSTot></total>
    <pag><detPag><tPag>03</tPag><vPag>81.90</vPag><card><tBand>02</tBand></card></detPag></pag>
  </infNFe></NFe>
</nfeProc>"""


class _FakeResp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


class TestNfceEan(unittest.TestCase):
    def test_ean_valido_gs1(self):
        self.assertEqual(nfce.valid_ean("7891000100103"), "7891000100103")  # EAN-13 válido
        self.assertEqual(nfce.valid_ean("07891000100103"), "7891000100103")  # GTIN-14 com 0 à esquerda -> EAN-13
        self.assertEqual(nfce.valid_ean("00011210115606"), "0011210115606")  # GTIN-14 UPC -> EAN-13
        self.assertEqual(nfce.valid_ean("7891000100104"), "")  # dígito verificador errado
        self.assertEqual(nfce.valid_ean("0000000000000"), "")
        self.assertEqual(nfce.valid_ean("9600710"), "")  # código interno de 7 dígitos (não é EAN)

    def test_nfce_detalhada_sc_modelo_65_com_gtin14_e_destinatario(self):
        html_sc = """<!DOCTYPE html><html><head><link id="favicon" href="x"></link></head><body>
        <div id="aba_nft_0"><div id="NFe">
          <fieldset><legend>Dados da Nota</legend><table class="box"><tr>
            <td><label>Modelo</label><span>65</span></td>
            <td><label>Série</label><span>25</span></td>
            <td><label>Número</label><span>56520</span></td>
            <td><label>Data de Emissão</label><span>13/12/2026 09:30:23-03:00</span></td>
            <td><label>Valor\xa0Total\xa0da\xa0Nota\xa0Fiscal\xa0</label><span>72,900</span></td>
          </tr></table></fieldset>
          <fieldset><legend>Emitente</legend><table class="box"><tr>
            <td><label>CNPJ</label><span>12.345.678/0001-90</span></td>
            <td><label>Nome / Razão Social</label><span>SUPERMERCADO CENTRAL LTDA</span></td>
          </tr></table></fieldset>
          <fieldset><legend>Destinatário</legend><table class="box"><tr>
            <td><label>CPF</label><span>000.000.000-00</span></td>
            <td><label>Nome / Razão Social</label><span>CARLOS CLIENTE</span></td>
          </tr></table></fieldset>
          <fieldset><table class="box"><tr><td><span>242261<input type="hidden" id="nProt" value="1"></span></td></tr></table></fieldset>
        </div></div>
        <div id="aba_nft_3"><div id="Prod">
          <table class="toggle box"><tr>
            <td class="fixo-prod-serv-descricao"><span>BISC.RECH.CHOC</span></td>
            <td class="fixo-prod-serv-qtd"><span>1,0000</span></td>
            <td class="fixo-prod-serv-uc"><span>UN</span></td>
            <td class="fixo-prod-serv-vb"><span>4,580</span></td>
          </tr></table>
          <table class="toggable box"><tr><td>
            <table class="box"><tr><td><label>Código do Produto</label><span>1731610</span></td><td><label>Código NCM</label><span>19053100</span></td></tr></table><br>
            <table class="box"><tr>
              <td><label>Código EAN Comercial</label><span>07891000100103</span></td>
              <td><label>Valor unitário de comercialização</label><span>4,5800000000</span></td>
            </tr></table>
          </td></tr></table>
          <table class="toggle box"><tr>
            <td class="fixo-prod-serv-descricao"><span>ABOBRINHA ITAL</span></td>
            <td class="fixo-prod-serv-qtd"><span>1,2000</span></td>
            <td class="fixo-prod-serv-uc"><span>KG</span></td>
            <td class="fixo-prod-serv-vb"><span>8,400</span></td>
          </tr></table>
          <table class="toggable box"><tr><td>
            <table class="box"><tr><td><label>Código do Produto</label><span>53384</span></td><td><label>Código\xa0NCM</label><span>0709.93.00</span></td></tr></table><br>
            <table class="box"><tr>
              <td><label>Código EAN Comercial</label><span>SEM GTIN</span></td>
              <td><label>Valor unitário de comercialização</label><span>7,0000000000</span></td>
            </tr></table>
          </td></tr></table>
          <table class="toggle box"><tr>
            <td class="fixo-prod-serv-descricao"><span>JARRA DE VIDRO 1L</span></td>
            <td class="fixo-prod-serv-qtd"><span>1,0000</span></td>
            <td class="fixo-prod-serv-uc"><span>UN</span></td>
            <td class="fixo-prod-serv-vb"><span>59,920</span></td>
          </tr></table>
          <table class="toggable box"><tr><td>
            <table class="box"><tr><td><label>Código do Produto</label><span>99001</span></td></tr></table><br>
            <table class="box"><tr>
              <td><label>Código EAN Comercial</label><span>SEM GTIN</span></td>
              <td><label>Valor unitário de comercialização</label><span>59,9200000000</span></td>
            </tr></table>
          </td></tr></table>
        </div></div></body></html>"""
        note = nfce.parse_content(html_sc, url="https://sat.sef.sc.gov.br/tax.NET/Sat.NFe.Web/Consultas/Nfe_DetalheCert.aspx?rq=abc")
        self.assertEqual(note["modelo"], "65")
        self.assertEqual(note["emitente"], "Supermercado Central Ltda")  # não pega o Destinatário
        self.assertEqual(note["cnpj"], "12.345.678/0001-90")
        self.assertEqual(note["data"], "13/12/2026")
        self.assertEqual(note["numero"], "56520")
        self.assertEqual(note["serie"], "25")
        self.assertEqual(note["total"], 72.90)
        self.assertEqual(len(note["itens"]), 3)
        bisc, abob, jug = note["itens"]
        self.assertEqual((bisc["ean"], bisc["destino"], bisc["preco_unit"]), ("7891000100103", "consumivel", 4.58))
        self.assertEqual((abob["ean"], abob["destino"], abob["qtd"], abob["un"]), ("", "consumivel", 1.2, "KG"))
        self.assertEqual((jug["ean"], jug["destino"]), ("", "item"))
        # A página completa traz o NCM de cada produto (sem ele, o item fica sem), e o Nunca controlar o usa
        self.assertEqual([i.get("ncm") for i in note["itens"]], ["19053100", "07099300", None])
        self.assertEqual(nfce.mark_ignored(note["itens"], ["07099300"]), 1)
        self.assertEqual([i.get("ignorado") for i in note["itens"]], [None, "07099300", None])

    def test_nfe_modelo_55_chave_e_html_portal_nacional(self):
        nfe_key = "42261212345678000190550010000456781000456789"
        target = nfce.normalize_destination(nfe_key)
        self.assertEqual(target["modelo"], "55")
        self.assertEqual(target["chave"], nfe_key)
        self.assertIn("nfe.fazenda.gov.br", target["url"])

        html_nfe = """<html><body>
        <div id="NFe"><label>Chave de Acesso</label><span>4226 1212 3456 7800 0190 5500 1000 0456 7810 0045 6789</span>
        <label>Data de Emissão</label><span>15/12/2026 14:20:00-03:00</span>
        <label>Valor Total da NF-e</label><span>1.589,90</span></div>
        <div id="Emitente"><label>Nome / Razão Social</label><span>LOJA ELETRONICOS EXEMPLO LTDA</span>
        <label>CNPJ</label><span>12.345.678/0001-90</span></div>
        <div id="Prod">
          <table class="toggle box"><tr>
            <td class="fixo-prod-serv-descricao">MONITOR LED 27 POLEGADAS</td>
            <td class="fixo-prod-serv-qtd">1,0000</td>
            <td class="fixo-prod-serv-uc">UN</td>
            <td class="fixo-prod-serv-vb">1.499,90</td>
          </tr></table>
          <table class="toggable box"><tr>
            <td><label>Código do Produto</label><span>MON-27</span></td>
            <td><label>Código NCM</label><span>85285220</span></td>
            <td><label>Código EAN Comercial</label><span>7891000100103</span></td>
            <td><label>Valor unitário de comercialização</label><span>1.499,90</span></td>
          </tr></table>
          <table class="toggle box"><tr>
            <td class="fixo-prod-serv-descricao">CAFE EM GRAOS 1KG</td>
            <td class="fixo-prod-serv-qtd">1,0000</td>
            <td class="fixo-prod-serv-uc">UN</td>
            <td class="fixo-prod-serv-vb">90,00</td>
          </tr></table>
          <table class="toggable box"><tr>
            <td><label>Código do Produto</label><span>CAF-1</span></td>
            <td><label>Código EAN Comercial</label><span>SEM GTIN</span></td>
          </tr></table>
        </div></body></html>"""
        note = nfce.parse_content(html_nfe, url=target["url"])
        self.assertEqual(note["modelo"], "55")
        self.assertEqual(note["emitente"], "Loja Eletronicos Exemplo Ltda")
        self.assertEqual(note["total"], 1589.90)
        self.assertEqual(len(note["itens"]), 2)
        self.assertEqual(note["itens"][0]["destino"], "item")
        self.assertEqual(note["itens"][0]["ean"], "7891000100103")
        self.assertEqual(note["itens"][1]["destino"], "consumivel")
        self.assertEqual([i.get("ncm") for i in note["itens"]], ["85285220", None])

    def test_enriquecer_por_ean_com_cache(self):
        calls = []

        def open_fake(req, timeout=4):
            calls.append(req.full_url)
            return _FakeResp(json.dumps({
                "status": "success",
                "product": {
                    "product_type": "food",
                    "product_name_pt": "Café Torrado e Moído Tradicional",
                    "brands": "Marca Exemplo",
                    "quantity": "500 g",
                    "categories_tags": ["en:coffees"],
                },
            }).encode("utf-8"))

        with tempfile.TemporaryDirectory() as tmp:
            cache = os.path.join(tmp, "ean_cache.json")
            note = nfce.parse_content(XML_WITH_EAN)
            n = barcodes.enrich_by_ean(note["itens"], cache_file=cache, open_=open_fake)
            self.assertEqual(n, 1)
            self.assertEqual(len(calls), 1)
            coffee, jug = note["itens"]
            self.assertEqual(coffee["nome"], "Café Torrado e Moído Tradicional Marca Exemplo 500 g")
            self.assertTrue(coffee["ean_achado"])
            self.assertEqual(coffee["cat"], "c-despensa")
            self.assertFalse(jug.get("ean_achado"))
            self.assertEqual(jug["destino"], "item")

            # segunda vez usa o cache sem chamar a rede de novo
            note2 = nfce.parse_content(XML_WITH_EAN)
            n2 = barcodes.enrich_by_ean(note2["itens"], cache_file=cache, open_=open_fake)
            self.assertEqual((n2, len(calls)), (1, 1))
            self.assertEqual(note2["itens"][0]["nome"], "Café Torrado e Moído Tradicional Marca Exemplo 500 g")


class _H:
    headers = {}
    def __init__(self, body=None):
        self._c = body or {}
        self.code = None
        self.data = None

    def read_body(self):
        return self._c

    def user(self):
        return "Ana"

    def send_json(self, d, code=200):
        self.code, self.data = code, d

    def admins_only(self, path):  # Aqui, quem pede administra
        pass


def big_note(n):
    return [{"nome": f"Produto {k}", "nome_original": f"PROD {k}", "qtd": 1, "un": "UN", "valor": 2.5, "destino": "consumivel", "cat": "c-despensa"} for k in range(n)]


class TestBigNote(UnitBase):
    """A compra do mês, com mais linhas do que cabiam: tudo entra, e os nomes vão à IA em partes."""

    def test_as_163_linhas_entram(self):
        self.store.settings.update(consumiveis=True)
        h = _H({"emitente": "Mercado Exemplo", "data": "16/12/2026", "chave": "42261212345678000190650020000123451000123456", "itens": big_note(163)})
        S._nfce_cache_write({"chave": h._c["chave"], "itens": h._c["itens"], "emitente": "Mercado Exemplo"})
        S.r_nfce_save(h, {})
        self.assertEqual((h.data["consumiveis"], len(h.data["items"])), (163, 163))
        self.assertEqual(len(S._nfce_cache_read(h._c["chave"])["lancado_inventario"]["linhas"]), 163, "lida de novo, a nota diz que todas entraram")

    def test_os_nomes_vao_a_ia_em_partes(self):
        prompts = []

        def answer(_title, prompt, _entity, timeout):
            prompts.append(prompt)
            rows = [ln.split(":")[0] for ln in prompt.split("Linhas do cupom:\n")[1].splitlines()]
            return json.dumps({"itens": [{"i": int(i), "nome": f"Completo {i}"} for i in rows]})
        h = _H({"itens": big_note(163)})
        with mock.patch.object(S, "ai_enabled", return_value=True), mock.patch.object(S, "chat_entity", return_value="conversation.fake"), \
             mock.patch.object(S, "ai_call_text", side_effect=answer):
            S.r_nfce_identify(h, {})
        self.assertEqual((len(prompts), h.data["ia_achados"], h.data["itens"][162]["nome"]), (3, 163, "Completo 162"))

    def test_a_nota_que_falta_lancar_nunca_sai(self):
        key = lambda k: f"4226121234567800019065002000012345{k:010d}"  # noqa: E731
        keys = [k for k in map(key, range(100000)) if nfce.access_key(k)][:230] or [key(k) for k in range(230)]
        for k in keys:
            S._nfce_cache_write({"chave": k, "itens": big_note(1), "emitente": "Mercado Exemplo"})
        for k in keys[120:]:
            S._nfce_cache_refresh(k, {"dispensada": True})
        S._nfce_cache_write({"chave": keys[0], "itens": big_note(1), "emitente": "Mercado Exemplo"})
        with open(S.NFCE_CACHE_FILE, encoding="utf-8") as f:
            kept = json.load(f)
        self.assertTrue(set(keys[:120]) <= set(kept), "as 120 que esperam ficam")
        self.assertEqual((len(kept), sum(1 for x in kept.values() if (x.get("nota") or {}).get("itens"))), (230, 220), "das resolvidas, só as 100 mais novas ficam com os itens; as outras, com a marca")


class TestNfceServer(UnitBase):
    def test_rotas_nfce_e_novos_no_servidor(self):
        self.store.settings.update(itens=True, consumiveis=True, ai=True)
        kinds = [x["tipo"] for x in S.correria_new()]
        self.assertIn("cupom", kinds)

        h_est = _H()
        S.r_nfce_state(h_est, {})
        self.assertEqual(h_est.code, 200)
        self.assertTrue(h_est.data["cons_on"])
        self.assertGreaterEqual(len(h_est.data["comodos"]), 1)

        living_room = next(r for r in self.store.data["rooms"] if not r.get("kind"))
        h = _H({
            "emitente": "Mercado Exemplo",
            "data": "16/12/2026",
            "room": living_room["id"],
            "itens": [
                {"nome": "Café Torrado 500 g", "qtd": 2, "un": "UN", "valor": 49.0, "destino": "consumivel", "ean": "7891000100103", "cat": "c-despensa"},
                {"nome": "Jarra de vidro 1L", "qtd": 1, "un": "UN", "valor": 32.9, "destino": "item", "cat": "cozinha"},
            ],
        })
        S.r_nfce_save(h, {})
        self.assertEqual(h.code, 201)
        self.assertEqual((h.data["consumiveis"], h.data["itens"]), (1, 1))
        names = [i["name"] for i in h.data["items"]]
        self.assertEqual(names, ["Café Torrado 500 g", "Jarra de vidro 1L"])
        self.assertIn("EAN 7891000100103", h.data["items"][0]["details"])

    def test_ler_xml_e_identificar_com_ia(self):
        self.store.settings.update(itens=True, consumiveis=True, ai=True)
        h_read = _H({"conteudo": XML_WITH_EAN})
        with mock.patch.object(barcodes, "enrich_by_ean", side_effect=AssertionError("não deve consultar EAN ao abrir a nota")):
            S.r_nfce_read(h_read, {})
        self.assertEqual(h_read.code, 200)
        note = h_read.data["nota"]
        self.assertEqual(len(note["itens"]), 2)
        self.assertEqual(note["itens"][0]["ean"], "7891000100103")
        self.assertFalse(note["itens"][0].get("ean_achado"))
        self.assertEqual(note["ean_achados"], 0)

        # nota recém-lida (ainda não salva) aparece em pendentes de lançamento
        h_est = _H()
        S.r_nfce_state(h_est, {})
        self.assertEqual(len(h_est.data["pendentes"]), 1)
        self.assertEqual(h_est.data["pendentes"][0]["chave"], "42261212345678000190650020000123451000123456")

        # a nota lida fica salva no backup interno pela chave de 44 dígitos:
        # abrir de novo com a mesma chave (ou QR) volta direto sem chamar o Chrome virtual / SEFAZ
        h_ab = _H({"url": "https://sat.sef.sc.gov.br/nfce/consulta?p=42261212345678000190650020000123451000123456|2|1|1|ABC"})
        with mock.patch.object(S, "correria_chrome_call", side_effect=AssertionError("não deve abrir Chrome quando a chave já está no backup")):
            S.r_nfce_open(h_ab, {})
        self.assertEqual(h_ab.code, 200)
        self.assertTrue(h_ab.data["em_cache"])
        self.assertEqual(len(h_ab.data["nota"]["itens"]), 2)
        self.assertEqual(h_ab.data["nota"]["itens"][0]["ean"], "7891000100103")
        self.assertEqual(h_ab.data["nota"]["pagamento"], {"meio": "credito", "rotulo": "Cartão de crédito (Mastercard)"})

        # salvar lançando também no GerencIA (parcelado em 2x) e marcando chave como já lançada
        living_room = next(r for r in self.store.data["rooms"] if not r.get("kind"))
        sent = []
        def _fake_correria(method, route, body=None, timeout=15):
            sent.append((method, route, body))
            return {"ok": True, "texto": "Lançado no GerencIA."}

        h_sv = _H({
            "emitente": "Mercado Exemplo Ltda",
            "data": "16/12/2026",
            "modelo": "65",
            "chave": "42261212345678000190650020000123451000123456",
            "room": living_room["id"],
            "itens": [{"nome": "Café Torrado", "qtd": 1, "un": "UN", "valor": 81.90, "destino": "consumivel"}],
            "gerencia": {"ativo": True, "descricao": "Mercado Exemplo", "valor": 81.90, "conta": "k-azul", "categoria": "c-merc", "cartao": True, "parcelas": 2},
        })
        with mock.patch.object(S, "correria_chrome_call", side_effect=_fake_correria):
            S.r_nfce_save(h_sv, {})
        self.assertEqual(h_sv.code, 201)
        self.assertTrue(h_sv.data["gerencia_ok"])
        self.assertEqual(h_sv.data["pendentes"], [])  # já lançada: saiu de pendentes
        self.assertEqual(sent[0][1], "/api/central/gerencia/lancar")
        self.assertEqual(sent[0][2]["valor"], 40.95)  # 81.90 / 2 parcelas
        self.assertEqual(sent[0][2]["data"], "2026-12-16")
        self.assertEqual(sent[0][2]["parcelas"], 2)
        self.assertTrue(sent[0][2]["cartao"])

        # reabrir a mesma nota do backup já avisa que foi lançada no GerencIA
        h_ab2 = _H({"url": "42261212345678000190650020000123451000123456"})
        S.r_nfce_open(h_ab2, {})
        self.assertTrue(h_ab2.data["em_cache"])
        self.assertIn("lancado_gerencia", h_ab2.data["nota"])

        h_id = _H({"chave": "42261212345678000190650020000123451000123456", "indices": [1], "itens": [{"nome": "JARRA DE VIDRO 1L", "codigo": "20", "ean": "", "destino": "item"}]})
        with mock.patch.object(S, "ai_enabled", return_value=True), \
             mock.patch.object(S, "chat_entity", return_value="conversation.fake"), \
             mock.patch.object(S, "ai_call_text", return_value='{"itens":[{"i":0,"nome":"Jarra de Vidro Temperado 1L","cat":"cozinha","destino":"item"}]}'):
            S.r_nfce_identify(h_id, {})
        self.assertEqual(h_id.code, 200)
        self.assertEqual(h_id.data["ia_achados"], 1)
        self.assertEqual(h_id.data["itens"][0]["nome"], "Jarra de Vidro Temperado 1L")
        self.assertTrue(h_id.data["itens"][0]["ia_achado"])

        # reabrir a nota do backup já traz o nome completado pela IA (sem precisar pesquisar de novo)
        h_ab3 = _H({"url": "42261212345678000190650020000123451000123456"})
        S.r_nfce_open(h_ab3, {})
        self.assertEqual(h_ab3.data["nota"]["itens"][1]["nome"], "Jarra de Vidro Temperado 1L")
        self.assertTrue(h_ab3.data["nota"]["itens"][1]["ia_achado"])

        # se o EAN já estiver salvo no ean_cache.json local, apply_ean_cache já preenche sem rede
        with open(S.EAN_CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump({"7891000100103": {"em": int(barcodes.time.time()), "info": {"nome": "Café Torrado Especial 500g", "fonte": "Open Food Facts", "categoria": "c-despensa"}}}, f)
        h_ab4 = _H({"url": "42261212345678000190650020000123451000123456"})
        S.r_nfce_open(h_ab4, {})
        self.assertEqual(h_ab4.data["nota"]["itens"][0]["nome"], "Café Torrado Especial 500g")
        self.assertTrue(h_ab4.data["nota"]["itens"][0]["ean_achado"])

    def test_si5_global_e_open_products_pet_facts(self):
        # Open Products Facts e Open Pet Food Facts estao nas bases abertas
        source_names = list(barcodes.open_facts.BASES.values())
        self.assertIn("Open Products Facts", source_names)
        self.assertIn("Open Pet Food Facts", source_names)
        self.assertEqual(barcodes._off_category([], "Open Pet Food Facts"), "c-pets")

        # query_si5 parseia produto, marca, categoria e NCM
        class _Resp:
            def __init__(self, payload):
                self._b = json.dumps(payload).encode("utf-8")
            def read(self, *_):
                return self._b
            def __enter__(self):
                return self
            def __exit__(self, *_):
                return False

        calls = []
        def _open_si5(req, timeout=5):
            calls.append((req.full_url, req.get_header("Authorization")))
            return _Resp({"gtin": "7891000100103", "produto": "Leite Condensado Moça 395g", "marca": "Nestlé", "categoria": "ALIMENTOS", "ncm": "04029900"})

        res = barcodes.query_si5("7891000100103", "tok_si5_123", open_=_open_si5)
        self.assertEqual(res["fonte"], "SI5 Global")
        self.assertIn("Nestlé", res["nome"])
        self.assertEqual(res["categoria"], "c-despensa")
        self.assertEqual(res["ncm"], "04029900")
        self.assertEqual(calls[0][1], "Bearer tok_si5_123")

        # integracoes PUT/GET/testar + cotas para CorrerIA
        h_put = _H({"si5": {"key": "tok_si5_123"}})
        S.r_integrations_put(h_put, {})
        self.assertEqual(h_put.code, 200)
        self.assertTrue(h_put.data["si5"]["tem_chave"])

        self.assertNotIn("cota", h_put.data["si5"], "antes da primeira resposta, nenhum número")

        def answer(*_, quota=None, **__):
            quota(30, 29, False)
            return res
        with mock.patch.object(barcodes, "query_si5", side_effect=answer):
            h_tst = _H({"servico": "si5"})
            S.r_integrations_test(h_tst, {})
        self.assertTrue(h_tst.data["ok"])
        self.assertEqual(h_tst.data["cota"]["usadas"], 1)
        self.assertEqual(h_tst.data["cota"]["restam"], 29)

        from ai import tools_inventaria as F
        quote = json.loads(research._quotas())
        si5_cot = [a for a in quote["apis"] if "SI5 Global" in a["nome"]]
        self.assertEqual(len(si5_cot), 1)
        self.assertEqual(si5_cot[0]["periodo"], "dia")
        self.assertEqual((si5_cot[0]["usadas"], si5_cot[0]["limite"], si5_cot[0]["real"]), (1, 30, True))

        # outro plano, outro dia e o fim das consultas
        images = image_search
        images._si5_keep_quota(5000, 4000, False)
        self.assertEqual(images.si5_quota(), {"usadas": 1000, "limite": 5000, "restam": 4000})
        images._si5_keep_quota(None, None, False)
        self.assertEqual(images.si5_quota()["restam"], 4000, "a resposta sem os cabeçalhos não muda nada")
        with mock.patch.object(barcodes, "query_si5", return_value=res) as asked:
            images._si5_keep_quota(None, 0, True)
            self.assertEqual((images.si5_query("7891000100103"), images.si5_quota()["restam"], asked.call_count), (None, 0, 0), "ela disse que acabou: até o outro dia, não se pergunta")
            with mock.patch.object(images, "_current_day", return_value="2099-01-02"):
                self.assertEqual((images.si5_query("7891000100103"), images.si5_quota()), (res, {"usadas": 0, "limite": 5000, "restam": 5000}))

        # apagar chave
        h_del = _H({"si5": None})
        S.r_integrations_put(h_del, {})
        self.assertFalse(h_del.data["si5"]["tem_chave"])

    def test_integracao_ean_usa_cache_e_si5(self):
        # GET /api/integracao/ean/<codigo> aproveita cache local + Open Facts + SI5 Global
        with mock.patch.object(barcodes, "query_ean", return_value={"nome": "Sabonete Liquido Exemplo 250 ml", "marca": "Marca Exemplo", "quantidade": "250 ml", "categoria": "c-higiene", "fonte": "SI5 Global"}) as m_cons:
            h1 = _H()
            S.r_integration_ean(h1, "7891000100103", {})
            self.assertEqual(h1.code, 200)
            self.assertTrue(h1.data["ok"])
            self.assertEqual(h1.data["ean"], "7891000100103")
            self.assertEqual(h1.data["nome"], "Sabonete Liquido Exemplo 250 ml")
            self.assertEqual(h1.data["fonte"], "SI5 Global")
            self.assertEqual(m_cons.call_count, 1)

            # segunda chamada vem do cache local sem consultar a rede de novo
            h2 = _H()
            S.r_integration_ean(h2, "7891000100103", {})
            self.assertEqual(h2.code, 200)
            self.assertTrue(h2.data["ok"])
            self.assertEqual(h2.data["nome"], "Sabonete Liquido Exemplo 250 ml")
            self.assertEqual(m_cons.call_count, 1)

        with self.assertRaises(S.ApiError) as ctx:
            S.r_integration_ean(_H(), "7891000100104", {})
        self.assertEqual(ctx.exception.status, 400)


if __name__ == "__main__":
    unittest.main()
