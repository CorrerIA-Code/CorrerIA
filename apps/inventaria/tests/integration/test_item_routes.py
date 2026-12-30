"""Rotas dos itens pelo HTTP, com o servidor de verdade: POST, PUT e DELETE /api/items e o lote /api/items/batch
(Catalogar foto e Falar). Sucesso, cada erro de validação com o status e a mensagem, item inexistente, conflito entre
aparelhos, corpo que não é JSON, corpo grande demais e campos a mais ignorados."""
import contextlib
import os
import socket
import unittest

from _boot import ServerCase, helpers

JSON = {"Content-Type": "application/json"}
INVALID_VALUE = "Valor inválido. Use só números, como 1200 ou 1.200,50."
OUT_OF_RANGE = "Valor fora do intervalo permitido."
NO_ROOM = "Escolha um cômodo que exista."
PHOTO_GONE = "Uma das fotos não foi encontrada. Envie a foto de novo."


def swap(app, request: bytes, timeout=10) -> tuple[int, bytes]:
    """Manda um pedido HTTP escrito à mão e lê a resposta até o servidor fechar: (status, corpo)."""
    buf = b""
    with socket.create_connection(("127.0.0.1", app.port), timeout=timeout) as s:
        s.sendall(request)
        with contextlib.suppress(ConnectionResetError, socket.timeout):
            while True:
                d = s.recv(65536)
                if not d:
                    break
                buf += d
    head, _, body = buf.partition(b"\r\n\r\n")
    return int(head.split(b" ", 2)[1]), body


class ItemsCase(ServerCase):
    """Cada teste cria os próprios itens e os apaga no fim: o servidor da classe continua com a casa de teste."""

    def new_item(self, headers=None, **fields):
        body = {"room": "varanda", "name": "Item de teste", **fields}
        st, _, out = self.app.post("api/items", body, headers=headers)
        self.assertEqual(st, 201, out)
        self.addCleanup(self.app.delete, f"api/items/{out['item']['id']}")
        return out["item"]

    def item(self, iid):
        return next((i for i in self.app.data()["items"] if i["id"] == iid), None)

    def rev(self):
        return self.app.ok("GET", "api/rev")["rev"]

    def error(self, method, path, body, status, msg):
        st, _, out = self.app.request(method, path, body)
        self.assertEqual((st, out.get("error") if isinstance(out, dict) else out), (status, msg), body)
        return out


class CreateItem(ItemsCase):
    def test_responde_201_so_com_o_item_e_a_revisao(self):
        st, _h, out = self.app.post("api/items", {"room": "varanda", "name": "Rede de descanso"})
        self.addCleanup(self.app.delete, f"api/items/{out['item']['id']}")
        self.assertEqual(st, 201)
        self.assertEqual(set(out), {"item", "rev"})
        self.assertEqual(out["rev"], self.rev())
        self.assertEqual(self.item(out["item"]["id"]), out["item"], "o que volta é o que ficou guardado")

    def test_codigo_e_numero_seguem_o_comodo(self):
        larger = max(i["seq"] for i in self.app.data()["items"] if i["room"] == "lavanderia")
        it = self.new_item(room="lavanderia", name="Varal de chão")
        self.assertEqual((it["seq"], it["id"], it["room"]), (larger + 1, f"lav-{larger + 1:03d}", "lavanderia"))

    def test_campos_que_nao_vieram_ganham_o_padrao(self):
        it = self.new_item(name="Vaso")
        awaited = {"zone": "", "details": "", "cat": "outros", "qty": "1", "value": 0, "photos": [], "checked": False,
                    "flag": None, "approx": True, "source": "manual"}
        self.assertEqual({k: it[k] for k in awaited}, awaited)
        self.assertEqual((it["updatedAt"], it["valueAt"]), (it["createdAt"], it["createdAt"]), "a data do valor é a do cadastro")
        self.assertNotIn("createdBy", it, "sem usuário do Home Assistant, sem autor")
        self.assertNotIn("photoSrc", it)

    def test_textos_sao_aparados(self):
        it = self.new_item(name="  Rede  ", details="  azul  ", zone="  Canto  ", qty="  2  ")
        self.assertEqual((it["name"], it["details"], it["zone"], it["qty"]), ("Rede", "azul", "Canto", "2"))

    def test_valor_em_numero_ou_em_texto_brasileiro_da_o_mesmo(self):
        a = self.new_item(name="A", value=1200.5)
        b = self.new_item(name="B", value="R$ 1.200,50")
        self.assertEqual((a["value"], b["value"]), (1200.5, 1200.5))
        self.assertEqual(self.new_item(name="C", value="1.200")["value"], 1200, "1.200 é mil e duzentos")

    def test_valor_fora_do_intervalo_recusado(self):
        for v in (-1, "-5", 1e9 + 1):
            with self.subTest(valor=v):
                self.error("POST", "api/items", {"room": "varanda", "name": "X", "value": v}, 400, OUT_OF_RANGE)

    def test_valor_de_um_bilhao_exato_aceito(self):
        self.assertEqual(self.new_item(value=1e9)["value"], 1000000000)

    def test_valor_que_nao_e_numero_nem_texto_recusado(self):
        for v in (True, False, [1], {"v": 1}, "12,3,4"):
            with self.subTest(valor=v):
                self.error("POST", "api/items", {"room": "varanda", "name": "X", "value": v}, 400, INVALID_VALUE)

    def test_nome_so_com_espacos_recusado(self):
        self.error("POST", "api/items", {"room": "varanda", "name": "   "}, 400, "Preencha o campo nome.")

    def test_nome_de_200_caracteres_aceito_e_de_201_recusado(self):
        self.assertEqual(len(self.new_item(name="n" * 200)["name"]), 200)
        self.error("POST", "api/items", {"room": "varanda", "name": "n" * 201}, 400, "O campo nome passou do limite de 200 caracteres.")

    def test_detalhes_acima_de_4000_recusados(self):
        self.assertEqual(len(self.new_item(details="d" * 4000)["details"]), 4000)
        self.error("POST", "api/items", {"room": "varanda", "name": "X", "details": "d" * 4001}, 400,
                  "O campo detalhes passou do limite de 4000 caracteres.")

    def test_zona_acima_de_120_recusada(self):
        self.error("POST", "api/items", {"room": "varanda", "name": "X", "zone": "z" * 121}, 400, "O campo zona passou do limite de 120 caracteres.")

    def test_quantidade_acima_de_30_recusada(self):
        self.error("POST", "api/items", {"room": "varanda", "name": "X", "qty": "q" * 31}, 400, "O campo quantidade passou do limite de 30 caracteres.")

    def test_quantidade_vazia_ou_so_espacos_vira_1(self):
        for q in ("", "   ", None):
            with self.subTest(qty=q):
                self.assertEqual(self.new_item(qty=q)["qty"], "1")

    def test_quantidade_em_numero_vira_texto(self):
        self.assertEqual(self.new_item(qty=3)["qty"], "3")

    def test_observacao_vazia_vira_nula_e_longa_recusada(self):
        self.assertIsNone(self.new_item(flag="")["flag"])
        self.assertEqual(self.new_item(flag="Conferir a nota")["flag"], "Conferir a nota")
        self.error("POST", "api/items", {"room": "varanda", "name": "X", "flag": "f" * 201}, 400, "O campo observação passou do limite de 200 caracteres.")

    def test_origem_escolhida_fica_e_longa_recusada(self):
        self.assertEqual(self.new_item(source="voz")["source"], "voz")
        self.error("POST", "api/items", {"room": "varanda", "name": "X", "source": "s" * 41}, 400, "O campo origem passou do limite de 40 caracteres.")

    def test_categoria_so_vale_pelo_id_exato(self):
        self.assertEqual(self.new_item(cat="moveis")["cat"], "moveis")
        for cat in ("MOVEIS", "Móveis", "moveis ", 7):
            with self.subTest(cat=cat):
                self.assertEqual(self.new_item(cat=cat)["cat"], "outros")

    def test_comodo_pelo_id_e_nao_pelo_nome_nem_pelo_codigo(self):
        for room in ("Sala de estar", "SAL", "Sala", None):
            with self.subTest(room=room):
                self.error("POST", "api/items", {"room": room, "name": "X"}, 400, NO_ROOM)

    def test_sem_corpo_pede_o_comodo(self):
        st, _, out = self.app.request("POST", "api/items")
        self.assertEqual((st, out["error"]), (400, NO_ROOM))

    def test_foto_repetida_entra_uma_vez(self):
        self.assertEqual(self.new_item(photos=["sala-1.jpg", "sala-2.jpg", "sala-1.jpg"])["photos"], ["sala-1.jpg", "sala-2.jpg"])

    def test_doze_fotos_aceitas_e_treze_recusadas(self):
        photos = sorted(f for f in os.listdir(self.app.path("data", "photos")) if f.endswith(".jpg"))
        while len(photos) < 13:
            photos.append(self.upload_photo())
        self.assertEqual(len(self.new_item(photos=photos[:12])["photos"]), 12)
        self.error("POST", "api/items", {"room": "varanda", "name": "X", "photos": photos[:13]}, 400, "Use no máximo 12 fotos por item.")

    def test_fotos_que_nao_sao_lista_recusadas(self):
        for photos in ("sala-1.jpg", {"sala-1.jpg": 1}, 3):
            with self.subTest(photos=photos):
                self.error("POST", "api/items", {"room": "varanda", "name": "X", "photos": photos}, 400, "Lista de fotos inválida.")

    def test_foto_com_caminho_ou_que_nao_e_texto_recusada(self):
        for name in ("../inventario.json", "photos/sala-1.jpg", "sala-1.gif", 123, None):
            with self.subTest(foto=name):
                self.error("POST", "api/items", {"room": "varanda", "name": "X", "photos": [name]}, 400, PHOTO_GONE)

    def test_so_a_miniatura_nao_vale_como_foto(self):
        helpers.write_file(self.app.path("data", "thumbs", "so-a-miniatura.jpg"), helpers.jpeg())
        self.error("POST", "api/items", {"room": "varanda", "name": "X", "photos": ["so-a-miniatura.jpg"]}, 400, PHOTO_GONE)

    def test_origem_das_fotos_so_com_endereco_da_internet(self):
        it = self.new_item(photos=["sala-1.jpg"], photoSrc={"sala-1.jpg": "javascript:alert(1)", "sala-2.jpg": "https://loja.exemplo/p"})
        self.assertNotIn("photoSrc", it, "nenhuma origem valeu: o campo nem aparece")
        it = self.new_item(photos=["sala-1.jpg"], photoSrc={"sala-1.jpg": "https://loja.exemplo/p"})
        self.assertEqual(it["photoSrc"], {"sala-1.jpg": "https://loja.exemplo/p"})

    def test_campos_a_mais_sao_ignorados(self):
        it = self.new_item(foo="bar", id="meu-codigo", seq=900, createdAt="2000-01-01T00:00:00-03:00", updatedBy="outro", approx=False,
                       valueAt="2000-01-01", rev=1)
        self.assertNotIn("foo", it)
        self.assertEqual(it["valueAt"], it["createdAt"], "a data do valor não vem do pedido")
        self.assertNotIn("rev", it)
        self.assertNotIn("updatedBy", it)
        self.assertNotEqual(it["id"], "meu-codigo", "só o Desfazer escolhe o código")
        self.assertNotEqual(it["seq"], 900)
        self.assertTrue(it["approx"])
        self.assertNotEqual(it["createdAt"], "2000-01-01T00:00:00-03:00")

    def test_desfazer_exclusao_volta_com_o_mesmo_codigo_numero_e_autor(self):
        _st, _, out = self.app.post("api/items", {"room": "varanda", "name": "Bicicleta de criança", "value": 300}, headers={"X-Remote-User-Name": "ana"})
        it = out["item"]
        self.app.ok("DELETE", f"api/items/{it['id']}")
        back = self.app.ok("POST", "api/items", {**it, "_restore": True}, headers={"X-Remote-User-Name": "bia"})["item"]
        self.addCleanup(self.app.delete, f"api/items/{back['id']}")
        self.assertEqual((back["id"], back["seq"], back["createdAt"], back["createdBy"], back["value"]),
                         (it["id"], it["seq"], it["createdAt"], "ana", 300))
        self.assertNotIn("_restore", back)

    def test_desfazer_mantem_as_datas_do_item(self):
        dates = {"createdAt": "2026-01-10T10:00:00-03:00", "updatedAt": "2026-02-10T10:00:00-03:00", "valueAt": "2026-03-10T10:00:00-03:00",
                 "checkedAt": "2026-04-10T10:00:00-03:00"}
        it = self.new_item(name="Volta como era", checked=True, _restore=True, **dates)
        self.assertEqual({k: it[k] for k in dates}, dates)

    def test_desfazer_de_item_antigo_sem_data_do_valor_usa_a_do_cadastro(self):
        it = self.new_item(name="Antigo", _restore=True, createdAt="2025-05-01T09:00:00-03:00")
        self.assertEqual(it["valueAt"], "2025-05-01T09:00:00-03:00")

    def test_gravado_no_arquivo_antes_de_responder(self):
        it = self.new_item(name="Gravado na hora")
        self.assertIn(it["id"], [i["id"] for i in self.app.stored()["items"]])

    def test_corpo_com_bytes_que_nao_sao_utf8_recusado(self):
        st, _, out = self.app.request("POST", "api/items", raw=b'{"room": "varanda", "name": "\xff\xfe"}', headers=JSON)
        self.assertEqual((st, out["error"]), (400, "Pedido inválido (JSON)."))

    def test_corpo_em_partes_grande_demais_recusado_sem_ler_tudo(self):
        n = len(self.app.stored()["items"])
        st, body = swap(self.app, b"POST /api/items HTTP/1.1\r\nHost: x\r\nContent-Type: application/json\r\nTransfer-Encoding: chunked\r\n\r\n"
                         + b"%x\r\n" % (31 * 1024 * 1024) + b'{"room": "varanda"')
        self.assertEqual(st, 413, "o tamanho anunciado já basta para recusar")
        self.assertIn("Arquivo grande demais.", body.decode())
        self.assertEqual(len(self.app.stored()["items"]), n)

    def test_corpo_em_partes_com_tamanho_que_nao_e_numero_recusado(self):
        st, body = swap(self.app, b"POST /api/items HTTP/1.1\r\nHost: x\r\nContent-Type: application/json\r\nTransfer-Encoding: chunked\r\n\r\n"
                         b"zz\r\n{}\r\n0\r\n\r\n")
        self.assertEqual(st, 400)
        self.assertIn("Pedido inválido.", body.decode())

class EditItem(ItemsCase):
    def test_so_muda_o_que_veio(self):
        it = self.new_item(name="Cadeira", details="de ferro", value=120, cat="moveis")
        out = self.app.ok("PUT", f"api/items/{it['id']}", {"details": "de ferro, pintada"})["item"]
        self.assertEqual((out["name"], out["details"], out["value"], out["cat"], out["room"], out["seq"]),
                         ("Cadeira", "de ferro, pintada", 120, "moveis", "varanda", it["seq"]))

    def test_responde_200_com_o_item_e_a_revisao(self):
        it = self.new_item()
        r0 = self.rev()
        st, _, out = self.app.put(f"api/items/{it['id']}", {"name": "Outro nome"})
        self.assertEqual((st, set(out), out["rev"]), (200, {"item", "rev"}, r0 + 1))

    def test_valor_novo_marca_a_data_do_valor(self):
        it = self.new_item(value=100, _restore=True, valueAt="2026-01-01T00:00:00-03:00")
        out = self.app.ok("PUT", f"api/items/{it['id']}", {"value": "150,00"})["item"]
        self.assertEqual(out["value"], 150)
        self.assertTrue(out["valueAt"].startswith(out["updatedAt"][:10]), "a data em que o valor mudou (o GerencIA deprecia daí)")

    def test_mesmo_valor_escrito_de_outro_jeito_nao_mexe_na_data_do_valor(self):
        it = self.new_item(value=1200, _restore=True, valueAt="2026-01-01T00:00:00-03:00")
        out = self.app.ok("PUT", f"api/items/{it['id']}", {"value": "1.200,00", "name": "Renomeado"})["item"]
        self.assertEqual(out["valueAt"], "2026-01-01T00:00:00-03:00")

    def test_erro_de_validacao_nao_muda_nada(self):
        it = self.new_item(name="Mesa", details="de madeira")
        r0 = self.rev()
        for body, msg in (({"details": "mudou", "name": ""}, "Preencha o campo nome."), ({"name": "Mudou", "value": "caro"}, INVALID_VALUE),
                          ({"name": "Mudou", "photos": ["sumiu.jpg"]}, PHOTO_GONE), ({"name": "Mudou", "room": "nao-existe"}, NO_ROOM)):
            with self.subTest(body=body):
                self.error("PUT", f"api/items/{it['id']}", body, 400, msg)
                self.assertEqual(self.item(it["id"]), it, "nada vale pela metade")
        self.assertEqual(self.rev(), r0)

    def test_mover_de_comodo_mantem_o_codigo_e_ganha_numero_novo(self):
        it = self.new_item(name="Escada dobrável")
        larger = max(i["seq"] for i in self.app.data()["items"] if i["room"] == "lavanderia")
        out = self.app.ok("PUT", f"api/items/{it['id']}", {"room": "lavanderia"})["item"]
        self.assertEqual((out["id"], out["room"], out["seq"]), (it["id"], "lavanderia", larger + 1))

    def test_mesmo_comodo_nao_muda_o_numero(self):
        it = self.new_item()
        out = self.app.ok("PUT", f"api/items/{it['id']}", {"room": "varanda", "name": "Mesmo lugar"})["item"]
        self.assertEqual(out["seq"], it["seq"])

    def test_conflito_nao_grava_nem_sobe_a_revisao(self):
        it = self.new_item(name="Original")
        r0 = self.rev()
        st, _, out = self.app.put(f"api/items/{it['id']}", {"name": "Velho", "_base": "2000-01-01T00:00:00-03:00"})
        self.assertEqual(st, 409)
        self.assertEqual(out["error"], "Este item foi alterado em outro aparelho. Confira a versão atual antes de salvar.")
        self.assertEqual(out["item"], it, "a resposta traz a versão atual")
        self.assertEqual((self.item(it["id"])["name"], self.rev()), ("Original", r0))

    def test_base_vazia_nao_confere(self):
        it = self.new_item()
        for base in ("", None):
            with self.subTest(base=base):
                self.assertEqual(self.app.put(f"api/items/{it['id']}", {"name": f"Sem base {base!r}", "_base": base})[0], 200)

    def test_base_nao_fica_guardada_no_item(self):
        it = self.new_item()
        out = self.app.ok("PUT", f"api/items/{it['id']}", {"name": "Com base", "_base": it["updatedAt"]})["item"]
        self.assertNotIn("_base", out)

    def test_campos_a_mais_ignorados_na_edicao(self):
        it = self.new_item(headers={"X-Remote-User-Name": "ana"})
        out = self.app.ok("PUT", f"api/items/{it['id']}", {"id": "outro", "seq": 999, "createdAt": "2000-01-01", "createdBy": "intruso",
                                                           "approx": False, "source": "voz", "foo": 1})["item"]
        self.assertEqual((out["id"], out["seq"], out["createdAt"], out["createdBy"], out["approx"], out["source"]),
                         (it["id"], it["seq"], it["createdAt"], "ana", True, "manual"))
        self.assertNotIn("foo", out)

    def test_quem_editou_fica_e_quem_criou_nao_muda(self):
        it = self.new_item(headers={"X-Remote-User-Name": "ana"})
        out = self.app.ok("PUT", f"api/items/{it['id']}", {"name": "Editado pela Bia"}, headers={"X-Remote-User-Name": "bia"})["item"]
        self.assertEqual((out["createdBy"], out["updatedBy"]), ("ana", "bia"))
        out = self.app.ok("PUT", f"api/items/{it['id']}", {"name": "Editado sem usuário"})["item"]
        self.assertEqual(out["updatedBy"], "bia", "sem usuário, fica quem editou por último")

    def test_conferido_de_novo_nao_troca_a_data(self):
        it = self.new_item()
        first = self.app.ok("PUT", f"api/items/{it['id']}", {"checked": True})["item"]["checkedAt"]
        out = self.app.ok("PUT", f"api/items/{it['id']}", {"checked": True, "name": "Ainda conferido"})["item"]
        self.assertEqual(out["checkedAt"], first)
        self.assertNotIn("checkedAt", self.app.ok("PUT", f"api/items/{it['id']}", {"checked": False})["item"])

    def test_fotos_novas_tiram_a_origem_das_que_sairam(self):
        src = {"sala-1.jpg": "https://loja.exemplo/a", "sala-2.jpg": "https://loja.exemplo/b"}
        it = self.new_item(photos=["sala-1.jpg", "sala-2.jpg"], photoSrc=src)
        self.assertEqual(it["photoSrc"], src)
        out = self.app.ok("PUT", f"api/items/{it['id']}", {"photos": ["sala-2.jpg"]})["item"]
        self.assertEqual(out["photoSrc"], {"sala-2.jpg": "https://loja.exemplo/b"})
        out = self.app.ok("PUT", f"api/items/{it['id']}", {"photos": []})["item"]
        self.assertNotIn("photoSrc", out)

    def test_so_a_origem_usa_as_fotos_que_o_item_ja_tem(self):
        it = self.new_item(photos=["sala-1.jpg"])
        out = self.app.ok("PUT", f"api/items/{it['id']}", {"photoSrc": {"sala-1.jpg": "https://loja.exemplo/a", "sala-3.jpg": "https://x.exemplo"}})["item"]
        self.assertEqual((out["photos"], out["photoSrc"]), (["sala-1.jpg"], {"sala-1.jpg": "https://loja.exemplo/a"}))

    def test_categoria_que_nao_existe_vai_para_outros(self):
        it = self.new_item(cat="moveis")
        self.assertEqual(self.app.ok("PUT", f"api/items/{it['id']}", {"cat": "nao-existe"})["item"]["cat"], "outros")

    def test_quantidade_e_observacao_vazias(self):
        it = self.new_item(qty="2", flag="Ver garantia")
        out = self.app.ok("PUT", f"api/items/{it['id']}", {"qty": "", "flag": ""})["item"]
        self.assertEqual((out["qty"], out["flag"]), ("1", None))

    def test_corpo_vazio_so_regrava(self):
        it = self.new_item(name="Intacto")
        r0 = self.rev()
        out = self.app.ok("PUT", f"api/items/{it['id']}", None)["item"]
        self.assertEqual({k: v for k, v in out.items() if k != "updatedAt"}, {k: v for k, v in it.items() if k != "updatedAt"})
        self.assertEqual(self.rev(), r0 + 1)

    def test_item_inexistente_404_com_mensagem(self):
        self.error("PUT", "api/items/nao-existe-999", {"name": "x"}, 404, "Este item não existe mais. Atualize a página.")

    def test_codigo_com_caracteres_fora_do_padrao_nao_e_rota(self):
        for iid in ("sal.001", "sal%20001", "sal-001/extra"):
            with self.subTest(id=iid):
                self.error("PUT", f"api/items/{iid}", {"name": "x"}, 404, "Endereço não encontrado.")

    def test_corpo_que_nao_e_json_recusado_sem_mudar_nada(self):
        it = self.new_item(name="Firme")
        st, _, out = self.app.request("PUT", f"api/items/{it['id']}", raw=b"name=Mole", headers=JSON)
        self.assertEqual((st, out["error"]), (400, "Pedido inválido (JSON)."))
        self.assertEqual(self.item(it["id"])["name"], "Firme")


class DeleteItem(ItemsCase):
    def create(self, **fields):
        return self.app.ok("POST", "api/items", {"room": "varanda", "name": "Para excluir", **fields})["item"]

    def test_devolve_o_item_excluido_e_a_revisao(self):
        it = self.create()
        r0 = self.rev()
        st, _, out = self.app.delete(f"api/items/{it['id']}")
        self.assertEqual((st, out["item"], out["rev"]), (200, it, r0 + 1))

    def test_some_dos_dados_e_do_arquivo(self):
        it = self.create()
        self.app.ok("DELETE", f"api/items/{it['id']}")
        self.assertIsNone(self.item(it["id"]))
        self.assertNotIn(it["id"], [i["id"] for i in self.app.stored()["items"]])

    def test_inexistente_404_com_mensagem(self):
        self.error("DELETE", "api/items/nao-existe-999", None, 404, "Este item não existe mais.")

    def test_fotos_ficam_para_o_desfazer(self):
        photo = self.upload_photo()
        it = self.create(photos=[photo])
        self.app.ok("DELETE", f"api/items/{it['id']}")
        self.assertEqual(self.app.get(f"photos/{photo}")[0], 200)
        self.assertEqual(self.app.get(f"thumbs/{photo}")[0], 200)

    def test_corpo_json_e_aceito_e_ignorado(self):
        it = self.create()
        st, _, out = self.app.request("DELETE", f"api/items/{it['id']}", {"motivo": "quebrou"})
        self.assertEqual((st, out["item"]["id"]), (200, it["id"]))

    def test_excluir_nao_mexe_nos_outros_itens_do_comodo(self):
        a, b = self.create(name="Fica"), self.create(name="Sai")
        self.addCleanup(self.app.delete, f"api/items/{a['id']}")
        self.app.ok("DELETE", f"api/items/{b['id']}")
        self.assertEqual(self.item(a["id"]), a)


class Batch(ItemsCase):
    def batch(self, body, headers=None):
        st, _, out = self.app.post("api/items/batch", body, headers=headers)
        if st == 201:
            for it in out["items"]:
                self.addCleanup(self.app.delete, f"api/items/{it['id']}")
        return st, out

    def test_numeros_seguidos_e_codigos_unicos(self):
        larger = max(i["seq"] for i in self.app.data()["items"] if i["room"] == "escritorio")
        st, out = self.batch({"items": [{"room": "escritorio", "name": n} for n in ("Grampeador", "Régua", "Estojo")]})
        self.assertEqual(st, 201)
        self.assertEqual([i["seq"] for i in out["items"]], [larger + 1, larger + 2, larger + 3])
        self.assertEqual([i["id"] for i in out["items"]], [f"esc-{larger + n:03d}" for n in (1, 2, 3)])

    def test_grava_uma_vez_so(self):
        r0 = self.rev()
        st, out = self.batch({"items": [{"room": "cozinha", "name": "Garfo"}, {"room": "cozinha", "name": "Faca"}]})
        self.assertEqual((st, out["rev"], self.rev()), (201, r0 + 1, r0 + 1))

    def test_responde_itens_revisao_e_comodos(self):
        _st, out = self.batch({"items": [{"room": "cozinha", "name": "Colher"}]})
        self.assertEqual(set(out), {"items", "rev", "rooms"})
        self.assertEqual([r["id"] for r in out["rooms"]], [r["id"] for r in self.app.data()["rooms"]])

    def test_lote_de_60_aceito(self):
        st, out = self.batch({"items": [{"room": "quarto", "name": f"Livro {n}"} for n in range(60)]})
        self.assertEqual((st, len(out["items"])), (201, 60))

    def test_sem_itens_mensagem(self):
        for body in ({}, {"items": []}, {"items": None}, {"items": {"room": "sala"}}):
            with self.subTest(body=body):
                self.error("POST", "api/items/batch", body, 400, "Envie de 1 a 60 itens.")

    def test_item_ruim_traz_a_mensagem_dele_e_nada_entra(self):
        r0 = self.rev()
        self.error("POST", "api/items/batch", {"items": [{"room": "cozinha", "name": "Bom"}, {"room": "cozinha", "name": "Ruim", "value": "caro"}]},
                  400, INVALID_VALUE)
        self.assertEqual(self.rev(), r0)
        self.assertFalse(any(i["name"] == "Bom" for i in self.app.data()["items"]))

    def test_foto_do_comodo_que_nao_existe_e_ignorada(self):
        before = next(r for r in self.app.data()["rooms"] if r["id"] == "cozinha")["photos"]
        st, out = self.batch({"items": [{"room": "cozinha", "name": "Pano"}], "roomPhoto": {"room": "cozinha", "file": "nao-existe.jpg", "label": "x"}})
        self.assertEqual(st, 201)
        self.assertEqual(next(r for r in out["rooms"] if r["id"] == "cozinha")["photos"], before)

    def test_foto_que_o_comodo_ja_tem_nao_repete(self):
        before = next(r for r in self.app.data()["rooms"] if r["id"] == "cozinha")["photos"]
        _st, out = self.batch({"items": [{"room": "cozinha", "name": "Pote"}], "roomPhoto": {"room": "cozinha", "file": before[0]["file"], "label": "Outra legenda"}})
        self.assertEqual(next(r for r in out["rooms"] if r["id"] == "cozinha")["photos"], before)

    def test_foto_para_comodo_inexistente_e_ignorada(self):
        st, _out = self.batch({"items": [{"room": "cozinha", "name": "Bule"}], "roomPhoto": {"room": "nao-existe", "file": "sala-1.jpg"}})
        self.assertEqual(st, 201)

    def test_foto_vai_para_o_comodo_indicado_com_a_legenda(self):
        photo = self.upload_photo()
        _st, out = self.batch({"items": [{"room": "sala", "name": "Abajur"}], "roomPhoto": {"room": "varanda", "file": photo, "label": "Canto da rede"}})
        self.addCleanup(self.app.put, "api/rooms/varanda", {"photos": [{"file": "varanda-1.jpg", "label": "Mesinha e bicicleta"}]})
        balcony = next(r for r in out["rooms"] if r["id"] == "varanda")
        self.assertEqual(balcony["photos"][-1], {"file": photo, "label": "Canto da rede"})
        self.assertFalse(any(p["file"] == photo for r in out["rooms"] if r["id"] == "sala" for p in r["photos"]))

    def test_quem_cadastrou_vale_para_todos(self):
        _st, out = self.batch({"items": [{"room": "sala", "name": "A"}, {"room": "quarto", "name": "B"}]}, headers={"X-Remote-User-Display-Name": "Carla"})
        self.assertEqual([(i["createdBy"], i["updatedBy"]) for i in out["items"]], [("Carla", "Carla")] * 2)

    def test_lote_nao_escolhe_codigo_nem_com_restore(self):
        st, out = self.batch({"items": [{"room": "sala", "name": "A", "id": "codigo-meu", "seq": 500, "_restore": True}]})
        self.assertEqual(st, 201)
        self.assertNotEqual((out["items"][0]["id"], out["items"][0]["seq"]), ("codigo-meu", 500))

    def test_foto_do_comodo_ruim_nao_deixa_itens_pela_metade(self):
        n, r0 = len(self.app.data()["items"]), self.rev()
        for room_photo in ({"room": "cozinha", "file": "sala-2.jpg", "label": "x" * 161}, "sala-2.jpg"):
            with self.subTest(roomPhoto=str(room_photo)[:30]):
                st, _, out = self.app.post("api/items/batch", {"items": [{"room": "cozinha", "name": "Fantasma"}], "roomPhoto": room_photo})
                self.assertGreaterEqual(st, 400, out)
                self.assertEqual(len(self.app.data()["items"]), n, "nada do lote fica, nem na memória")
        self.app.ok("PUT", "api/settings", {"zones": False})
        self.assertEqual((len(self.app.stored()["items"]), self.rev()), (n, r0), "nem numa gravação seguinte")

    def test_item_que_nao_e_objeto_recusado(self):
        n = len(self.app.data()["items"])
        for items in ([1], [{"room": "cozinha", "name": "Bom"}, "Ruim"], [None]):
            with self.subTest(itens=items):
                self.error("POST", "api/items/batch", {"items": items}, 400, "Item inválido.")
        self.assertEqual(len(self.app.data()["items"]), n)



class SeveralAtOnce(ItemsCase):
    """POST /api/items/bulk (Buscar › Selecionar): o cômodo, a categoria ou a zona de vários itens, tudo ou nada."""

    def test_muda_e_desfaz(self):
        rev = self.app.data()["rev"]
        out = self.app.ok("POST", "api/items/bulk", {"items": [{"id": "sal-001", "cat": "moveis"}, {"id": "sal-002", "room": "varanda", "zone": ""}]})
        self.assertGreater(out["rev"], rev)
        self.assertEqual([(i["id"], i["cat"] if i["id"] == "sal-001" else i["room"]) for i in out["items"]], [("sal-001", "moveis"), ("sal-002", "varanda")])
        st, _, err = self.app.post("api/items/bulk", {"items": [{"id": "sal-001", "cat": "outros"}, {"id": "nao-existe"}]})
        self.assertEqual((st, err.get("error")), (404, "Um dos itens não existe mais. Atualize a página."))
        self.assertEqual(next(i for i in self.app.data()["items"] if i["id"] == "sal-001")["cat"], "moveis", "nada mudou")
        self.assertEqual(self.app.post("api/items/bulk", {"items": []})[0], 400)


if __name__ == "__main__":
    unittest.main()
