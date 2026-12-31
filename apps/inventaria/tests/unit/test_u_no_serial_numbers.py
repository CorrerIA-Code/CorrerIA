"""O IMEI, o número de série e o telefone nunca entram, um teste para cada caminho (a nota fiscal, a ficha, o lote, a IA, o CorrerIA e o que os
outros apps leem); o consumível que a casa já tem é renovado em vez de repetido, e a nota sabe o que dela já entrou; o gasto vai uma vez só ao
GerencIA, com o total junto das parcelas, e o erro diz o que fazer. Casa, números e lojas inventados."""
import http.client
import io
import json
import os
import socket
import time
import unittest
import urllib.error
import unittest.mock as mock

from _boot import UnitBase, server as S

from ai import tools_inventaria as F
from shared import nfce
from shared import strip_ids  # noqa: E402

IMEI = "352099001761481"  # inventado, com o dígito verificador certo
ANA = {"id": "person.ana", "nome": "Ana"}
KEY = "42261212345678000190550010000777771000777772"

STRIP = [
    ("CELULAR MOTO G85 PRETO IMEI 352099001761481", "CELULAR MOTO G85 PRETO", ["o IMEI"]),
    ("Celular Moto G85 Preto Imei 352099001761481", "Celular Moto G85 Preto", ["o IMEI"]),
    ("Celular G85 - IMEI1: 352099001761481 / IMEI2: 352099001761499", "Celular G85", ["o IMEI"]),
    ("Celular G85 (IMEI 1: 352099001761481, IMEI 2: 352099001761499) preto", "Celular G85 preto", ["o IMEI"]),
    ("IMEI: 35-209900-176148-1 Celular", "Celular", ["o IMEI"]),
    ("SMARTPHONE A15 128GB 352099001761481", "SMARTPHONE A15 128GB", ["o IMEI"]),
    ("352099001761481 (IMEI) Celular", "Celular", ["o IMEI"]),
    ("Celular IMEI 352099001761481 128 GB azul", "Celular 128 GB azul", ["o IMEI"]),
    ("Celular IMEI 35209900176", "Celular", ["o IMEI"]),
    ("Notebook S/N: 5CG1234XYZ", "Notebook", ["o número de série"]),
    ("Notebook SN 5CG1234XYZ", "Notebook", ["o número de série"]),
    ("TV 50 nº de série 0A1B3CXD500123", "TV 50", ["o número de série"]),
    ("TV 50 polegadas, número de série: ZX-99812-B, na sala", "TV 50 polegadas, na sala", ["o número de série"]),
    ("Furadeira. Num. de serie 123456. Comprada em 2020.", "Furadeira. Comprada em 2020.", ["o número de série"]),
    ("Furadeira azul, série: 9912345", "Furadeira azul", ["o número de série"]),
    ("Serial Number ABC12345 Impressora", "Impressora", ["o número de série"]),
    ("Assistência: telefone (11) 98765-4321", "Assistência", ["o telefone"]),
    ("Falar com a Ana, tel. 11 98765-4321, sobre a garantia", "Falar com a Ana, sobre a garantia", ["o telefone"]),
    ("Loja (11) 3456-7890", "Loja", ["o telefone"]),
    ("WhatsApp: 11987654321", "", ["o telefone"]),
    ("Contato: 0800 123 4567", "", ["o telefone"]),
    ("SAC telefone 0800 123 4567", "SAC", ["o telefone"]),
    ("NOTEBOOK LENOVO S/N PE0ABC12", "NOTEBOOK LENOVO", ["o número de série"]),
    ("NOTEBOOK LENOVO NS PE0ABC12 15 POL", "NOTEBOOK LENOVO 15 POL", ["o número de série"]),
    ("Impressora N/S 1234", "Impressora", ["o número de série"]),
    ("Fone: 34567890 da loja", "da loja", ["o telefone"]),
    ("+55 11 98765-4321", "", ["o telefone"]),
    ("Celular 11 98765-4321", "", ["o telefone"]),
    ("Linha um\nIMEI 352099001761481\nLinha dois", "Linha um\nLinha dois", ["o IMEI"]),
    ("IMEI 352099001761481, série: AB12345, tel 11 98765-4321", "", ["o IMEI", "o número de série", "o telefone"]),
    ("Celular (IMEI 352099001761481).", "Celular.", ["o IMEI"]),
]
STAYS = [
    "Cafe Torrado 500G", "EAN 7891000100103", "NF-e · EAN 7891000200308 · Loja Exemplo · 20/12/2026", "2 UN · R$ 35,80 · EAN 7891000100103",
    "Carro Série 3 320i 2020", "TV Série 8000 55 polegadas", "TV série TU8000", "Relógio Series 8", "Cabo serial RS232 USB",
    "Conversor serial TTL CH340G", "SSD Black SN850X 1TB", "SSD SN 570 500GB", "Fone Tune 510BT", "FONE 2000 4000mAh", "Telefone sem fio TS 5120",
    "TELEFONE 4080050 PRETO", "Celular Moto G85 256GB", "CELULAR 7891234567895", "Capa celular 6,1", "Suporte para telefone 4,7 a 6,5",
    "Rua das Flores, s/n, 12345-000", "Terreno s/n", "35261212345678000195550010000123451234567890",
    "Chave 3526 1212 3456 7800 0195 5500 1000 0123 4512 3456 7890", "Leitor de IMEI", "Bateria 12V 7Ah 2000 ciclos", "Lote 123456789012345",
    "Boleto 34191.79001 01043.510047 91020.150008 5 95810000012345", "Imóvel matrícula 123.456", "Placa ABC1D23", "Notebook 15 3520 i5-1235U",
    "Carregador 20W 5V 3A 9V 2,22A", "Ar 12000 BTUs 220V", "Comprado em 20/12/2026 às 10:30", "Memória 3200 1600 MHz", "Livro 978-85-359-0277-5",
    "Contato magnético para porta 2 unidades", "Controle 4 em 1 (12) 1500-2000 mm", "Relé de contato 2000 4000", "Telefone da loja 0800 123 4567", "", None,
]


def xml(*products):
    """Uma NF-e inventada com estes produtos (o nome, o código de barras)."""
    dets = "".join(f'<det nItem="{i}"><prod><cProd>{i}</cProd><cEAN>{ean or "SEM GTIN"}</cEAN><xProd>{name}</xProd><NCM>85171300</NCM>'
                   f"<uCom>UN</uCom><qCom>1</qCom><vUnCom>10.00</vUnCom><vProd>10.00</vProd></prod></det>" for i, (name, ean) in enumerate(products, 1))
    return ('<?xml version="1.0" encoding="UTF-8"?><nfeProc xmlns="http://www.portalfiscal.inf.br/nfe" versao="4.00"><NFe>'
            f'<infNFe Id="NFe{KEY}" versao="4.00"><ide><nNF>77777</nNF><serie>1</serie><dhEmi>2026-12-20T10:15:00-03:00</dhEmi></ide>'
            f"<emit><CNPJ>12345678000190</CNPJ><xNome>LOJA DE EXEMPLO</xNome></emit>{dets}"
            f"<total><ICMSTot><vNF>{10 * len(products)}.00</vNF></ICMSTot></total></infNFe></NFe></nfeProc>")


class Screen:
    """O pedido da tela, sem o HTTP: o que foi mandado e o que voltou."""

    headers = {}

    def __init__(self, body=None):
        self.body, self.code, self.data = body or {}, None, None

    def read_body(self):
        return self.body

    def user(self):
        return "Ana"

    def send_json(self, d, code=200):
        self.code, self.data = code, d


class Base(UnitBase):
    def setUp(self):
        super().setUp()
        self.store.settings.update(itens=True, consumiveis=True)

    def ask_for(self, route, body=None, *ids):
        h = Screen(body)
        route(h, *ids, {})
        return h.data

    def consumable(self, item_name, **more):
        area = self.store.create_room({"kind": "consumiveis"})
        return self.store.create_items([{"room": area["id"], "name": item_name, **more}], "Ana")[0]


class TheFilter(unittest.TestCase):
    def test_tira_so_o_numero_da_pessoa(self):
        for text, wants, kinds in STRIP:
            with self.subTest(texto=text):
                self.assertEqual(strip_ids.without_ids(text), (wants, kinds))

    def test_o_resto_fica(self):
        """O código de barras, o modelo, a chave da nota, a medida, a data, o lote e a placa não são o número de ninguém."""
        for text in STAYS:
            with self.subTest(texto=text):
                self.assertEqual(strip_ids.without_ids(text), (text or "", []))

    def test_um_texto_enorme_nao_prende_o_servidor(self):
        t0 = time.time()
        for big in ("Sala, item 12 34 56 celular 1234 tel 12 serie a1b2 " * 400, "1 " * 4000, "a1" * 4000, "série " + "a1-" * 1500):
            strip_ids.without_ids(big)
        self.assertLess(time.time() - t0, 5)

    def test_a_frase(self):
        self.assertEqual(S.removed_sentence([]), "")
        self.assertEqual(S.removed_sentence(["o IMEI"], ["do nome"]), "Tirei o IMEI do nome.")
        self.assertEqual(S.removed_sentence(["o IMEI", "o IMEI", "o telefone"], ["do nome", "dos detalhes", "do nome"]), "Tirei o IMEI e o telefone do nome e dos detalhes.")
        self.assertEqual(S.removed_sentence(["o IMEI", "o número de série", "o telefone"], ["da zona"]), "Tirei o IMEI, o número de série e o telefone da zona.")


class NoPathStores(Base):
    """IN-F01: o celular com o IMEI no nome, por todos os caminhos."""

    def nothing_val(self, *excerpts):
        """Nenhum arquivo da pasta de dados tem estes números."""
        for folder, _, names in os.walk(S.DATA_DIR):
            for n in names:
                with open(os.path.join(folder, n), "rb") as f:
                    raw = f.read()
                for t in excerpts or (IMEI,):
                    self.assertNotIn(t.encode(), raw, f"{n} guardou {t}")

    def test_a_nota_fiscal_lida_e_salva(self):
        r = self.ask_for(S.r_nfce_read, {"conteudo": xml((f"CELULAR MOTO G85 PRETO IMEI {IMEI}", ""), ("CAFE TORRADO 500G", "7891000100103"), (f"IMEI {IMEI}", ""))})
        self.assertEqual([(i["nome"], i["nome_original"]) for i in r["nota"]["itens"]],
                         [("Celular Moto G85 Preto", "CELULAR MOTO G85 PRETO"), ("Cafe Torrado 500G", "CAFE TORRADO 500G"), ("Item da nota", "Item da nota")])
        self.assertEqual(r["tirei"], "Tirei o IMEI do nome.")
        self.assertNotIn("tirei", r["nota"]["itens"][0], "a marca não vai para a tela nem para o arquivo")
        self.nothing_val()
        r = self.ask_for(S.r_nfce_save, {"chave": KEY, "emitente": "Loja de Exemplo", "data": "20/12/2026", "modelo": "55", "room": "sala",
                                         "itens": [{"nome": f"Celular da Ana S/N 5CG1234XYZ {IMEI}", "destino": "item", "valor": 10}]})
        self.assertEqual((r["items"][0]["name"], r["tirei"]), ("Celular da Ana", "Tirei o número de série e o IMEI do nome."), "o que a pessoa escreveu na conferência")
        self.nothing_val(IMEI, "5CG1234XYZ")

    def test_a_nota_guardada_antes_desta_versao(self):
        note = {"chave": KEY, "emitente": "Loja de Exemplo", "data": "20/12/2026", "modelo": "55", "total": 10,
                "itens": [{"nome": f"Celular Imei {IMEI}", "nome_original": f"CELULAR IMEI {IMEI}", "qtd": 1}, {"nome": f"IMEI {IMEI}", "qtd": 1}]}
        S._nfce_cache_write(note)
        read = self.ask_for(S.r_nfce_open, {"url": KEY})["nota"]["itens"]
        self.assertEqual([(i["nome"], i.get("nome_original")) for i in read], [("Celular", "CELULAR"), ("Item da nota", None)])

    def test_o_novo_item_o_lote_e_o_editar(self):
        r = self.ask_for(S.r_item_create, {"room": "sala", "name": f"Celular IMEI {IMEI}", "details": "Comprado em 2026.\nTel. 11 98765-4321", "zone": "Gaveta S/N 5CG1234XYZ",
                                         "flag": "Falar com a loja (11) 3456-7890"})
        it = r["item"]
        self.assertEqual((it["name"], it["details"], it["zone"], it["flag"]), ("Celular", "Comprado em 2026.", "Gaveta", "Falar com a loja"))
        self.assertEqual(r["tirei"], "Tirei o IMEI, o telefone e o número de série do nome, dos detalhes, da zona e da observação.")
        r = self.ask_for(S.r_items_batch, {"items": [{"room": "sala", "name": "Abajur"}, {"room": "sala", "name": f"Tablet {IMEI}"}]})
        self.assertEqual(([i["name"] for i in r["items"]], r["tirei"]), (["Abajur", "Tablet"], "Tirei o IMEI do nome."))
        r = self.ask_for(S.r_item_update, {"name": f"Celular da Ana {IMEI}"}, it["id"])
        self.assertEqual((r["item"]["name"], r["tirei"]), ("Celular da Ana", "Tirei o IMEI do nome."))
        self.assertNotIn("tirei", self.ask_for(S.r_item_update, {"name": "Celular do Beto"}, it["id"]))
        self.ask_for(S.r_items_bulk, {"items": [{"id": it["id"], "zone": "Armário tel 11 98765-4321"}]})
        self.assertEqual(self.item(it["id"])["zone"], "Armário")
        self.nothing_val(IMEI, "98765-4321", "5CG1234XYZ", "3456-7890")

    def test_o_nome_que_era_so_o_numero(self):
        for body, sentence in (({"name": f"IMEI {IMEI}"}, "O nome só tinha o IMEI. Escreva o que é o item."),
                             ({"name": "Tel. 11 98765-4321"}, "O nome só tinha o telefone. Escreva o que é o item.")):
            n = len(self.store.data["items"])
            with self.assertRaises(S.ApiError) as e:
                self.ask_for(S.r_item_create, {"room": "sala", **body})
            self.assertEqual((e.exception.status, e.exception.msg, len(self.store.data["items"])), (400, sentence, n))

    def test_o_que_ja_estava_gravado_fica_ate_alguem_mexer(self):
        it = self.items_in("sala")[0]
        it["details"] = f"IMEI {IMEI}"
        r = self.ask_for(S.r_item_update, {"name": "Outro nome", "details": f"IMEI {IMEI}"}, it["id"])
        self.assertEqual((r["item"]["name"], r["item"]["details"], r.get("tirei")), ("Outro nome", f"IMEI {IMEI}", None), "o formulário manda todos os campos")
        r = self.ask_for(S.r_item_update, {"details": f"IMEI {IMEI}, preto"}, it["id"])
        self.assertEqual((r["item"]["details"], r["tirei"]), ("preto", "Tirei o IMEI dos detalhes."))
        back = self.ask_for(S.r_item_create, {**it, "id": it["id"] + "9", "name": f"Celular {IMEI}", "_restore": True})
        self.assertNotIn("tirei", back, "o Desfazer de apagar põe de volta como estava")

    def test_a_observacao_da_venda_e_o_substituir(self):
        it = self.items_in("sala")[0]
        r = self.ask_for(S.r_item_update, {"sale": {"price": 100, "note": "O Beto quer ver, tel 11 98765-4321"}}, it["id"])
        self.assertEqual((r["item"]["sale"]["note"], r["tirei"]), ("O Beto quer ver", "Tirei o telefone da observação."))
        stale = self.consumable("Creme de exemplo", dur=30)
        r = self.ask_for(S.r_item_substitute, {"name": f"Creme novo {IMEI}", "dur": 30}, stale["id"])
        self.assertEqual(r["tirei"], "Tirei o IMEI do nome.")
        self.nothing_val(IMEI, "98765-4321")

    def test_o_que_a_ia_devolve(self):
        dirty = {"name": f"Celular IMEI {IMEI}", "details": "Preto, S/N 5CG1234XYZ", "zone": "Mesa tel 11 98765-4321", "room": "sala"}
        cleaned = S.clean_ai_items({"items": [dirty, {"name": f"IMEI {IMEI}"}]}, None)
        self.assertEqual([(i["name"], i["details"], i["zone"]) for i in cleaned], [("Celular", "Preto", "Mesa")], "o que era só o número não vira item")
        self.fake_ha().ai_reply = lambda kind, payload: {"items": [dirty]}
        colada = self.ask_for(S.r_ai_text, {"text": f"chegou o celular, IMEI {IMEI}", "mode": "single"})["items"][0]
        self.assertEqual((colada["name"], colada["details"], colada["zone"]), ("Celular", "Preto", "Mesa"), "e o do Colar mensagem")
        p = S.web_product({"produto": {"nome": f"Celular {IMEI}", "detalhes": "128 GB. Tel. 11 98765-4321"}})
        self.assertEqual((p["name"], p["details"]), ("Celular", "128 GB."))
        idt = S.identify_clean({"name": f"Celular {IMEI}", "details": "Preto\nIMEI 352099001761481", "resumo": "O celular S/N 5CG1234XYZ"})
        self.assertNotIn(IMEI, json.dumps(idt))
        self.assertNotIn("5CG1234XYZ", json.dumps(idt))

    def test_o_correria_cadastra_e_edita(self):
        txt = F.call_fn("cadastrar_itens", {"comodo": "sala", "itens": [{"nome": f"Celular IMEI {IMEI}", "detalhes": "S/N 5CG1234XYZ", "observacao": "tel 11 98765-4321"}]}, ANA)
        self.assertIn("Tirei o IMEI, o número de série e o telefone do nome, dos detalhes e da observação.", txt)
        it = self.store.data["items"][-1]
        self.assertEqual((it["name"], it["details"], it.get("flag")), ("Celular", "", None))
        txt = F.call_fn("editar_item", {"id": it["id"], "nome": f"Celular da Ana {IMEI}"}, ANA)
        self.assertIn("Tirei o IMEI do nome.", txt)
        self.assertEqual(self.item(it["id"])["name"], "Celular da Ana")
        txt = F.call_fn("editar_item", {"id": it["id"], "nome": f"Celular da Ana {IMEI}"}, ANA)
        self.assertIn("Nada mudou", txt)
        self.assertIn("Tirei o IMEI do nome.", txt)
        self.nothing_val(IMEI, "5CG1234XYZ", "98765-4321")

    def test_o_que_os_outros_apps_leem(self):
        """O que já estava gravado de antes não sai daqui."""
        it = self.items_in("sala")[0]
        it.update(name=f"Celular IMEI {IMEI}", zone="Gaveta tel 11 98765-4321")
        con = self.consumable("Creme de exemplo", dur=30)
        self.item(con["id"]).update(name=f"Creme {IMEI}", details="Loja (11) 3456-7890", gosto={"v": "amo", "at": S.now_iso()})
        with mock.patch.object(S, "exigir_integracao", create=True):
            for route in (S.r_integration_items, S.r_integration_consumables):
                h = Screen()
                h.headers = {}
                route(h, {})
                txt = json.dumps(h.data, ensure_ascii=False)
                self.assertIn("Celular" if route is S.r_integration_items else "Creme", txt)
                for n in (IMEI, "98765-4321", "3456-7890"):
                    self.assertNotIn(n, txt)


class RenewInsteadOfRepeating(Base):
    """IN-F02: o que a casa já tem é renovado, e a nota sabe quando entrou e o quê."""

    def save(self, *items, **more):
        return self.ask_for(S.r_nfce_save, {"chave": KEY, "emitente": "Mercado de Exemplo", "data": "20/12/2026", "modelo": "65", "room": "sala", "itens": list(items), **more})

    def test_o_consumivel_que_ja_existe(self):
        coffee = self.consumable("Café Torrado 500g", dur=30, durAt="2026-01-01T08:00:00")
        salt = self.consumable("Sal de Exemplo")
        n = len(self.store.data["items"])
        r = self.save({"nome": "Cafe Torrado 500G", "destino": "consumivel", "renovar": coffee["id"], "dur": 90},
                        {"nome": "Sal de Exemplo", "destino": "consumivel", "renovar": salt["id"], "dur": 60},
                        {"nome": "Leite de Exemplo", "destino": "consumivel"})
        self.assertEqual((r["renovados"], r["consumiveis"], len(r["items"]), len(self.store.data["items"])), (2, 1, 1, n + 1))
        self.assertEqual(sorted(m["id"] for m in r["mudados"]), sorted([coffee["id"], salt["id"]]))
        new_item = self.item(coffee["id"])
        self.assertEqual((new_item["dur"], new_item["durAt"][:10]), (30, S.now_iso()[:10]), "a duração dele, contando de hoje")
        self.assertEqual(new_item["name"], "Café Torrado 500g", "o nome da casa fica")
        self.assertEqual(self.item(salt["id"])["dur"], 60, "sem duração, vale a que a pessoa escolheu ali")

    def test_a_validade_lida_entre_a_compra_e_a_nota(self):
        """A pessoa guardou a compra, leu o código da embalagem e só depois leu a nota."""
        coffee = self.consumable("Café Torrado 500g", dur=30, validade="2099-10-31", lote="B2")
        for written, stays in (("2026-12-20", True), ("2026-12-19", False)):
            self.item(coffee["id"]).update(validade="2099-10-31", lote="B2", valAt=f"{written}T19:00:00")
            self.save({"nome": "Café", "destino": "consumivel", "renovar": coffee["id"]}, data="20/12/2026 10:15:00")
            self.assertEqual(self.item(coffee["id"]).get("lote"), "B2" if stays else None, written)

    def test_o_que_saiu_nesse_meio_tempo_entra_como_novo(self):
        coffee = self.consumable("Café Torrado 500g", dur=30)
        self.store.delete_item(coffee["id"])
        sofa = self.items_in("sala")[0]
        r = self.save({"nome": "Café", "destino": "consumivel", "renovar": coffee["id"]}, {"nome": "Chá", "destino": "consumivel", "renovar": sofa["id"]},
                        {"nome": "Mel", "destino": "consumivel", "renovar": ["x"]}, {"nome": "Copo", "destino": "item", "renovar": coffee["id"]})
        self.assertEqual((r["renovados"], r["consumiveis"], r["itens"]), (0, 3, 1), "um item da casa não é um consumível para renovar")

    def test_so_renovar_tambem_vale(self):
        coffee = self.consumable("Café Torrado 500g", dur=30)
        r = self.save({"nome": "Café", "destino": "consumivel", "renovar": coffee["id"]})
        self.assertEqual((r["ok"], r["renovados"], r["items"], r["consumiveis"]), (True, 1, [], 0))

    def test_a_mesma_nota_em_dois_celulares(self):
        """As duas telas abertas antes de alguém salvar: a segunda punha os itens (e o gasto) de novo."""
        import threading
        note = xml(("CAFE TORRADO 500G", "7891000100103"), ("LEITE 1L", ""), ("SAL 1KG", ""))
        self.ask_for(S.r_nfce_read, {"conteudo": note})
        coffee, milk = ({"nome": n, "nome_original": o, "destino": "consumivel"} for n, o in (("Café", "CAFE TORRADO 500G"), ("Leite", "LEITE 1L")))
        n, has_left = len(self.store.data["items"]), []

        def plays():
            try:
                self.save(coffee, milk, ja=0, gerencia={"ativo": True, "valor": 30})
                has_left.append("entrou")
            except S.ApiError as e:
                has_left.append((e.status, e.msg))
        with mock.patch.object(S, "correria_chrome_call", return_value={"texto": "ok"}) as do_post:
            ts = [threading.Thread(target=plays) for _ in range(4)]
            [t.start() for t in ts], [t.join() for t in ts]
        already_gone = (409, "Esta nota já entrou por outro aparelho. Abra a nota de novo para ver o que falta.")
        self.assertEqual((sorted(has_left, key=str), len(self.store.data["items"]) - n, do_post.call_count), ([already_gone] * 3 + ["entrou"], 2, 1))
        at = self.ask_for(S.r_nfce_read, {"conteudo": note})["nota"]["lancado_inventario"]["em"]
        self.assertEqual(self.save({"nome": "Sal", "nome_original": "SAL 1KG", "destino": "consumivel"}, ja=0)["consumiveis"], 1, "o que faltava entra, mesmo da tela de antes")
        self.assertEqual(self.save(coffee, ja=at + 60)["consumiveis"], 1, "quem abriu a nota de novo e quis pôr outra vez, põe")
        self.assertEqual(self.save(coffee)["consumiveis"], 1, "a tela de uma versão de antes")

    def test_a_nota_sabe_o_que_ja_entrou(self):
        self.ask_for(S.r_nfce_read, {"conteudo": xml(("CAFE TORRADO 500G", "7891000100103"), ("LEITE 1L", ""), ("SAL 1KG", ""))})
        self.save({"nome": "Café", "nome_original": "CAFE TORRADO 500G", "destino": "consumivel"})
        self.save({"nome": "Leite", "nome_original": "LEITE 1L", "destino": "consumivel"}, {"nome": "Café", "nome_original": "CAFE TORRADO 500G", "destino": "consumivel"})
        note = self.ask_for(S.r_nfce_read, {"conteudo": xml(("CAFE TORRADO 500G", "7891000100103"), ("LEITE 1L", ""), ("SAL 1KG", ""))})["nota"]
        self.assertEqual(sorted(note["lancado_inventario"]["linhas"]), ["CAFE TORRADO 500G", "LEITE 1L"], "somadas, sem repetir")
        self.assertGreater(note["lancado_inventario"]["em"], 0)
        self.assertEqual(self.ask_for(S.r_nfce_open, {"url": KEY})["nota"]["lancado_inventario"], note["lancado_inventario"], "também a nota guardada")


class Response(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


class ExpenseOnlyOnce(Base):
    """IN-F05, IN-F09 e IN-F10: um pedido só, o total junto e uma frase que diz o que fazer."""

    def setUp(self):
        super().setUp()
        self.info = {"url": "http://correria.test:8099", "ip_url": "http://10.0.0.9:8099"}
        self.requests = []
        for p in (mock.patch.object(S, "correria_chrome_info", lambda: self.info), mock.patch.object(S.CORRERIA, "key", lambda: "k")):
            p.start()
            self.addCleanup(p.stop)

    def correria(self, *responses):
        """O CorrerIA de mentira: cada pedido leva a resposta (ou o erro) da vez."""
        queue = list(responses)

        def open_(req, timeout=None):
            self.requests.append((req.full_url, json.loads(req.data) if req.data else None, timeout))
            r = queue.pop(0)
            if isinstance(r, Exception):
                raise r
            return Response(json.dumps(r).encode())
        return mock.patch("urllib.request.urlopen", open_)

    def post_entry(self, value=250.0, **ger):
        return S._nfce_post_expense({"ativo": True, "valor": value, "conta": "c1", **ger}, "Mercado de Exemplo", "20/12/2026", "65", KEY)

    def test_o_que_chegou_la_nao_vai_de_novo(self):
        for error in (socket.timeout("timed out"), TimeoutError("timed out"), ConnectionResetError("reset"), http.client.RemoteDisconnected("fechou")):
            self.requests.clear()
            with self.subTest(erro=type(error).__name__), self.correria(error, {"ok": True}):
                r = self.post_entry()
                self.assertEqual(len(self.requests), 1, "um pedido só")
                self.assertEqual((r["gerencia_ok"], r["gerencia_duvida"], r["gerencia_erro"]),
                                 (False, True, "O GerencIA não respondeu a tempo. Confira lá se o gasto entrou antes de lançar de novo."))

    def test_o_endereco_que_nem_abriu_vai_pelo_outro(self):
        with self.correria(urllib.error.URLError(socket.gaierror("não resolve")), {"texto": "Lançado."}):
            r = self.post_entry()
        self.assertEqual([p[0] for p in self.requests], ["http://correria.test:8099/api/central/gerencia/lancar", "http://10.0.0.9:8099/api/central/gerencia/lancar"])
        self.assertEqual((r["gerencia_ok"], r["gerencia_resumo"], self.requests[0][2]), (True, "R$ 250,00 · À vista", 20), "espera mais que os 15 s do CorrerIA")

    def test_os_erros_dizem_o_que_fazer(self):
        outside = urllib.error.URLError(ConnectionRefusedError("urlopen error"))
        with self.correria(outside, outside):
            self.assertEqual(self.post_entry(), {"gerencia_ok": False, "gerencia_erro": "O CorrerIA não respondeu. Abra o CorrerIA e lance de novo."})

        def http_error(code, body):
            e = urllib.error.HTTPError("http://x", code, "ruim", {}, io.BytesIO(body))
            self.addCleanup(e.close)
            return e
        with self.correria(http_error(502, json.dumps({"erro": "O GerencIA não respondeu a tempo."}).encode())):
            self.assertIs(self.post_entry()["gerencia_duvida"], True, "o CorrerIA esperou por ele e não ouviu")
        with self.correria(http_error(400, json.dumps({"erro": "Esta conta não existe."}).encode())):
            self.assertEqual(self.post_entry()["gerencia_erro"], "Esta conta não existe.", "o que o GerencIA diz para a pessoa")
        with self.correria(http_error(500, b"<html>Bad Gateway</html>")):
            self.assertEqual(self.post_entry()["gerencia_erro"], "O CorrerIA recusou o pedido. Tente de novo.")
        self.info = None
        self.assertEqual(self.post_entry(), {"gerencia_ok": False, "gerencia_erro": "Ligue o CorrerIA em Configurações › Integrações e lance de novo."})
        self.assertEqual(self.post_entry(value=0)["gerencia_erro"], "Informe um valor maior que zero para lançar no GerencIA.")

    def test_o_chrome_sem_o_texto_tecnico(self):
        for method in ("GET", "POST"):
            with self.correria(socket.timeout("timed out"), socket.timeout("timed out")), self.assertRaises(S.ApiError) as e:
                S.correria_chrome_call(method, "/api/central/chrome/estado")
            self.assertEqual(e.exception.msg, "O CorrerIA não respondeu. Abra o CorrerIA e tente de novo.")
        self.assertEqual(len(self.requests), 3, "a leitura tenta os dois endereços; o que muda algo, só um")

    def test_as_parcelas_levam_o_total(self):
        with self.correria({}, {}, {}):
            self.post_entry(100, cartao=True, parcelas=3)
            self.post_entry(250, cartao=True, parcelas=6)
            self.post_entry(100, cartao=True, parcelas=1)
        self.assertEqual([(p[1]["valor"], p[1].get("parcelas"), p[1].get("valor_total")) for p in self.requests],
                         [(33.33, 3, 100.0), (41.67, 6, 250.0), (100.0, None, None)])


class NameAndNotes(unittest.TestCase):
    def test_as_frases_da_leitura(self):
        for content, sentence in (("<?xml version='1.0'?><outra><coisa/></outra>", "Este XML não é de uma nota fiscal."),
                                ("<?xml version='1.0'?><nfeProc><NFe>", "Não consegui ler este XML. Baixe o arquivo da nota de novo."),
                                ("<?xml version='1.0'?><!DOCTYPE html><html><body><p>Outra página</p></body></html>",
                                 "Não achei os itens na página aberta. Abra a nota no Chrome virtual e espere a lista aparecer.")):
            with self.assertRaises(ValueError) as e:
                nfce.parse_content(content)
            self.assertEqual(str(e.exception), sentence)
        self.assertIn("Nota fiscal", [n[1] for n in S.NEW_ONES], "o nome no + do CorrerIA")


if __name__ == "__main__":
    unittest.main()
