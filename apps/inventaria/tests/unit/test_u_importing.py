"""Importar: abrir o arquivo enviado, ver o que tem nele, extrair as fotos com segurança, restaurar e os envios em partes.

_open_zip, inspect_file (zip com e sem inventario.json, json solto, arquivo que não é nem um nem outro, json inválido,
inventário sem cômodos), _zip_inventory, _media_entries, _extract_media (../, caminhos absolutos, nomes estranhos,
arquivos que não são imagem, repetidos, limites de tamanho), restore_zip (troca tudo ou só acrescenta as fotos de uma
parte, fotos novas contadas) e upload_paths, upload_meta, cleanup_uploads, drop_upload e as rotas do envio em partes.
"""
import io
import json
import os
import shutil
import time
import unittest
import zipfile
import unittest.mock as mock

from _boot import UnitBase, helpers, server as S

UID = "0123456789abcdef"


class Response:
    """Um pedido de mentira para chamar as funções das rotas direto; guarda o que seria enviado ao navegador."""
    submit = S.Handler.submit
    send_bytes = S.Handler.send_bytes
    send_json = S.Handler.send_json

    def __init__(self, body=None, command="POST"):
        self.body, self.command = body or {}, command
        self.status, self.headers, self.wfile = None, {}, io.BytesIO()

    def read_body(self):
        return self.body

    def send_response(self, status):
        self.status = status

    def send_header(self, k, v):
        self.headers[k] = v

    def end_headers(self):
        pass

    def json(self):
        return json.loads(self.wfile.getvalue())


class FakeInfo:
    """Uma entrada de .zip só com nome e tamanho (para os limites de tamanho, sem gravar gigabytes)."""

    def __init__(self, name, dimension):
        self.filename, self.file_size = name, dimension

    def is_dir(self):
        return False


class FakeZip:
    def __init__(self, infos):
        self.infos, self.open_items = infos, []

    def infolist(self):
        return self.infos

    def open(self, info):
        self.open_items.append(info.filename)
        return io.BytesIO(b"\xff\xd8 foto pequena")


class FailingZip(FakeZip):
    """Abrir a entrada grava o .tmp e falha no meio, como o zipfile com senha ou com um método que ele não lê."""

    def __init__(self, infos, error):
        super().__init__(infos)
        self.error = error

    def open(self, info):
        error = self.error

        class Breaker(io.BytesIO):
            def read(self, *a):
                raise error
        return Breaker()


def file(name, content) -> str:
    return helpers.write_file(os.path.join(S.TMP_DIR, name), content)


def inventory_json(**do_change) -> str:
    d = helpers.fixture_data()
    d.update(do_change)
    return json.dumps(d)


def little(n_rooms=1) -> dict:
    """Um inventário pequeno, de outra casa inventada."""
    rooms = [{"id": f"r{n}", "name": f"Cômodo {n}"} for n in range(1, n_rooms + 1)]
    return {"rooms": rooms, "items": [{"id": "i1", "room": "r1", "name": "Banqueta"}] if rooms else []}


class ZipBase(UnitBase):
    def zip(self, files) -> zipfile.ZipFile:
        z = zipfile.ZipFile(io.BytesIO(helpers.zip_bytes(files)))
        self.addCleanup(z.close)
        return z

    def inputs(self, files):
        return [(kind, name) for _, kind, name in S._media_entries(self.zip(files))]


class OpenZip(UnitBase):
    def test_abre_um_zip_valido(self):
        p = file("a.zip", helpers.zip_bytes({"inventario.json": "{}", "photos/a.jpg": helpers.jpeg()}))
        with S._open_zip(p) as z:
            self.assertEqual(sorted(z.namelist()), ["inventario.json", "photos/a.jpg"])

    def test_arquivo_que_nao_e_zip(self):
        self.assertApiError(400, S._open_zip, file("b.zip", "só texto"), msg_part="incompleto ou não é um backup")

    def test_arquivo_vazio(self):
        self.assertApiError(400, S._open_zip, file("c.zip", b""), msg_part="incompleto ou não é um backup")


class WhatFileContains(UnitBase):
    def test_json_que_nao_e_inventario(self):
        for content in ('{"nome": "lista de compras"}', "[]", '"texto"', '{"rooms": [], "items": "nada"}'):
            with self.subTest(conteudo=content):
                self.assertApiError(400, S.inspect_file, file("x.json", content), msg_part="não é um backup do InventarIA")

    def test_inventario_sem_comodos_em_json(self):
        p = file("vazio.json", json.dumps({"rooms": [], "items": []}))
        self.assertEqual(S.inspect_file(p), {"kind": "json", "hasData": True, "items": 0, "rooms": 0, "photos": 0})

    def test_inventario_sem_comodos_em_zip(self):
        p = file("vazio.zip", helpers.zip_bytes({"inventario.json": json.dumps({"rooms": [], "items": []}), "photos/a.jpg": helpers.jpeg()}))
        self.assertEqual(S.inspect_file(p), {"kind": "backup", "hasData": True, "items": 0, "rooms": 0, "photos": 1})

    def test_zip_sem_o_fim_e_incompleto(self):
        """Começa como .zip (PK), mas o fim não veio: o texto da família pede para baixar de novo."""
        integer = helpers.zip_bytes({"inventario.json": json.dumps(little()), "photos/a.jpg": helpers.jpeg()})
        p = file("cortado.zip", integer[: len(integer) // 2])
        self.assertEqual(self.assertApiError(400, S.inspect_file, p).msg, S.INCOMPLETE)

    def test_foto_jpg_nao_e_backup(self):
        self.assertApiError(400, S.inspect_file, file("foto.jpg", helpers.jpeg()), msg_part="não é um backup do InventarIA")

    def test_texto_qualquer_nao_e_backup(self):
        self.assertApiError(400, S.inspect_file, file("notas.txt", "lista de compras: pão, leite"), msg_part="não é um backup do InventarIA")

    def test_arquivo_vazio_nao_e_backup(self):
        self.assertApiError(400, S.inspect_file, file("vazio.json", b""), msg_part="não é um backup do InventarIA")

    def test_json_em_latin1_e_recusado(self):
        content = '{"rooms": [{"id": "esc", "name": "Escritório"}], "items": []}'.encode("latin-1")
        self.assertApiError(400, S.inspect_file, file("latin.json", content), msg_part="não é um backup do InventarIA")

    def test_zip_com_nome_de_json_e_reconhecido_pelo_conteudo(self):
        p = file("backup.json", helpers.zip_bytes({"inventario.json": inventory_json()}))
        self.assertEqual(S.inspect_file(p)["kind"], "backup", "vale o que tem dentro, não o nome")

    def test_inventario_so_na_pasta_macosx_nao_conta(self):
        p = file("mac.zip", helpers.zip_bytes({"__MACOSX/inventario.json": inventory_json(), "LEIA-ME.txt": "x"}))
        self.assertApiError(400, S.inspect_file, p, msg_part="não é um backup do InventarIA")

    def test_imagens_fora_das_pastas_do_app_nao_contam(self):
        p = file("soltas.zip", helpers.zip_bytes({"x.jpg": helpers.jpeg(), "fotos/y.jpg": helpers.jpeg(), "photos/sub/z.jpg": helpers.jpeg()}))
        self.assertApiError(400, S.inspect_file, p, msg_part="não é um backup do InventarIA")

    def test_conta_so_as_fotos_com_nome_aceito(self):
        files = {f"photos/{n}": helpers.jpeg() for n in ("a.jpg", "b.png", "c.webp", "d.jpeg", "e.gif", "f g.jpg", ".h.jpg", "i.txt")}
        self.assertEqual(S.inspect_file(file("p.zip", helpers.zip_bytes(files)))["photos"], 4)

    def test_parte_so_de_fotos_conta_as_fotos_e_nao_as_miniaturas(self):
        files = {"photos/a.jpg": helpers.jpeg(), "photos/b.jpg": helpers.jpeg(), "thumbs/a.jpg": helpers.jpeg(), "thumbs/b.jpg": helpers.jpeg()}
        self.assertEqual(S.inspect_file(file("p2.zip", helpers.zip_bytes(files))),
                         {"kind": "photos", "hasData": False, "items": 0, "rooms": 0, "photos": 2})

    def test_olhar_o_arquivo_nao_muda_nada(self):
        rev = self.store.data["rev"]
        p = file("olhar.zip", helpers.zip_bytes({"inventario.json": json.dumps(little()), "photos/olhada.jpg": helpers.jpeg()}))
        self.assertEqual(S.inspect_file(p)["rooms"], 1)
        self.assertEqual(self.store.data["rev"], rev)
        self.assertEqual(len(self.store.data["rooms"]), 6)
        self.assertFalse(S.photo_exists("olhada.jpg"), "a foto só entra ao restaurar")
        self.assertEqual(os.listdir(S.SHARE_DIR), [], "nem cópia de segurança")

    def test_inventario_dentro_do_zip_que_nao_e_inventario(self):
        p = file("lista.zip", helpers.zip_bytes({"inventario.json": "[1, 2]"}))
        self.assertApiError(400, S.inspect_file, p, msg_part="não é um backup do InventarIA")

    def test_inventario_com_bom_dentro_do_zip_e_aceito(self):
        p = file("bom.zip", helpers.zip_bytes({"inventario.json": "﻿" + inventory_json()}))
        self.assertEqual(S.inspect_file(p), {"kind": "backup", "hasData": True, "items": 38, "rooms": 6, "photos": 0})


class InventoryInZip(ZipBase):
    def test_sem_inventario_devolve_none(self):
        self.assertIsNone(S._zip_inventory(self.zip({"photos/a.jpg": helpers.jpeg()})))

    def test_usa_o_inventario_mais_perto_da_raiz(self):
        z = self.zip({"a/b/inventario.json": json.dumps(little(3)), "inventario.json": json.dumps(little(2)), "a/inventario.json": json.dumps(little(1))})
        self.assertEqual(len(S._zip_inventory(z)["rooms"]), 2)

    def test_ignora_a_copia_do_macosx(self):
        z = self.zip({"__MACOSX/inventario.json": "lixo do Finder", "backup/inventario.json": json.dumps(little(2))})
        self.assertEqual(len(S._zip_inventory(z)["rooms"]), 2)

    def test_o_que_cresce_demais_ao_abrir_nao_e_lido(self):
        """Poucos KB que viram muitos MB ao abrir enchiam a memória."""
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("inventario.json", json.dumps(little(2)) + " " * (3 * 1024 * 1024))
        self.assertLess(len(buf.getvalue()), 20000)
        with zipfile.ZipFile(buf) as z:
            with mock.patch.object(S, "MAX_INVENTORY", 2 * 1024 * 1024), mock.patch.object(z, "read", side_effect=AssertionError("leu")):
                self.assertApiError(400, S._zip_inventory, z, msg_part="O inventário do arquivo passa de 2 MB, o máximo para importar.")
            self.assertEqual(len(S._zip_inventory(z)["rooms"]), 2, "dentro do limite, entra")

    def test_nomes_parecidos_nao_contam(self):
        z = self.zip({"meu-inventario.json": json.dumps(little()), "inventario.json.bak": json.dumps(little()), "inventario.JSON": json.dumps(little())})
        self.assertIsNone(S._zip_inventory(z))

    def test_texto_que_nao_e_utf8_e_corrompido(self):
        z = self.zip({"inventario.json": '{"rooms": [{"id": "s", "name": "Escritório"}], "items": []}'.encode("latin-1")})
        self.assertApiError(400, S._zip_inventory, z, msg_part="danificado")

    def test_zip_com_senha_ou_compactado_de_outro_jeito(self):
        """Os textos da família; o zipfile pede a senha com RuntimeError e não lê o método com NotImplementedError."""
        for error, text in ((RuntimeError("senha"), S.WITH_PASSWORD), (NotImplementedError("método"), S.COMPRESSED)):
            z = self.zip({"inventario.json": json.dumps(little())})
            with self.subTest(erro=type(error).__name__), mock.patch.object(z, "read", side_effect=error):
                self.assertEqual(self.assertApiError(400, S._zip_inventory, z).msg, text)

    def test_completa_o_formato_antigo(self):
        old = {"rooms": [{"id": "sala", "name": "Sala", "photos": ["s.jpg"]}],
                  "items": [{"id": "i1", "room": "sala", "name": "Poltrona", "photo": "p.jpg"}, {"id": "i2", "room": "sala", "name": "Pufe"}]}
        d = S._zip_inventory(self.zip({"inventario.json": json.dumps(old)}))
        living_room = d["rooms"][0]
        self.assertEqual((living_room["code"], living_room["cover"], living_room["photos"]), ("SAL", 0, [{"file": "s.jpg", "label": ""}]))
        self.assertEqual(d["items"][0]["photos"], ["p.jpg"])
        self.assertNotIn("photo", d["items"][0])
        self.assertEqual(d["items"][1]["photos"], [])


class ZipPhotos(ZipBase):
    def test_acha_fotos_e_miniaturas_em_qualquer_nivel(self):
        files = {"photos/a.jpg": b"1", "x/y/thumbs/a.jpg": b"2", "backup/photos/b.png": b"3", "inventario.json": "{}"}
        self.assertEqual(sorted(self.inputs(files)), [("photos", "a.jpg"), ("photos", "b.png"), ("thumbs", "a.jpg")])

    def test_pula_pastas_e_a_pasta_macosx(self):
        z = zipfile.ZipFile(io.BytesIO(helpers.zip_bytes({"photos/": b"", "photos/ok.jpg": b"1", "__MACOSX/photos/ok.jpg": b"lixo",
                                                          "__MACOSX/photos/._ok.jpg": b"lixo"})))
        self.addCleanup(z.close)
        self.assertEqual([(i.filename, kind, name) for i, kind, name in S._media_entries(z)], [("photos/ok.jpg", "photos", "ok.jpg")])

    def test_so_vale_a_pasta_logo_acima_do_arquivo(self):
        files = {"photos/sub/a.jpg": b"1", "a.jpg": b"2", "Photos/b.jpg": b"3", "fotos/c.jpg": b"4", "photos.jpg": b"5", "thumbs2/d.jpg": b"6"}
        self.assertEqual(self.inputs(files), [])

    def test_aceita_jpg_jpeg_png_e_webp(self):
        files = {f"photos/{n}": b"1" for n in ("a.jpg", "b.jpeg", "c.png", "d.webp")}
        self.assertEqual(sorted(n for _, n in self.inputs(files)), ["a.jpg", "b.jpeg", "c.png", "d.webp"])

    def test_recusa_o_que_nao_e_foto(self):
        files = {f"photos/{n}": b"1" for n in ("e.gif", "f.svg", "g.html", "h.txt", "sem-extensao", "j.jpg.exe", "k.heic", "l.js")}
        self.assertEqual(self.inputs(files), [])

    def test_recusa_nomes_estranhos(self):
        names = ("foto com espaço.jpg", "fotó.jpg", ".oculta.jpg", "-traco.jpg", "_baixo.jpg", "a" * 152 + ".jpg", "..jpg", "a;b.jpg", "a$b.jpg")
        self.assertEqual(self.inputs({f"photos/{n}": b"1" for n in names}), [])


class ExtractPhotos(ZipBase):
    def all_files(self):
        root = os.path.dirname(S.DATA_DIR)
        return {os.path.join(d, n) for d, _, ns in os.walk(root) for n in ns}

    def test_grava_fotos_e_miniaturas_nas_pastas_do_app(self):
        photo, mini = helpers.fixture_photo("sala-2.jpg"), helpers.fixture_photo("sala-3.jpg")
        added = S._extract_media(self.zip({"backup/photos/n1.jpg": photo, "backup/thumbs/n1.jpg": mini}))
        self.assertEqual(added, 1, "a miniatura não conta como foto nova")
        with open(os.path.join(S.PHOTOS_DIR, "n1.jpg"), "rb") as f:
            self.assertEqual(f.read(), photo)
        with open(os.path.join(S.THUMBS_DIR, "n1.jpg"), "rb") as f:
            self.assertEqual(f.read(), mini)

    def test_conta_so_as_fotos_novas(self):
        z = self.zip({"photos/sala-1.jpg": b"ja existe", "photos/n1.jpg": b"1", "photos/n2.jpg": b"2", "thumbs/n3.jpg": b"3"})
        self.assertEqual(S._extract_media(z), 2)

    def test_nada_novo_conta_zero(self):
        self.assertEqual(S._extract_media(self.zip({"photos/sala-1.jpg": b"x", "thumbs/sala-1.jpg": b"x"})), 0)

    def test_ponto_ponto_no_caminho_nao_sai_da_pasta(self):
        before = self.all_files()
        z = self.zip({"../../photos/fora1.jpg": b"1", "photos/../../fora2.jpg": b"2", "photos/../fora3.jpg": b"3", "photos/../thumbs/fora4.jpg": b"4"})
        S._extract_media(z)
        new_ones = sorted(os.path.relpath(p, S.DATA_DIR) for p in self.all_files() - before)
        self.assertEqual(new_ones, [os.path.join("photos", "fora1.jpg"), os.path.join("thumbs", "fora4.jpg")],
                         "só o nome do arquivo vale; nada fora de photos/ e thumbs/")

    def test_caminho_absoluto_vai_para_a_pasta_do_app(self):
        S._extract_media(self.zip({"/photos/abs1.jpg": b"1", "/etc/photos/abs2.jpg": b"2"}))
        self.assertTrue(S.photo_exists("abs1.jpg") and S.photo_exists("abs2.jpg"))
        self.assertFalse(os.path.exists("/photos/abs1.jpg"))
        self.assertFalse(os.path.exists("/etc/photos/abs2.jpg"))

    @unittest.skipIf(os.name == "nt", "no Windows, o zipfile troca a barra invertida pela barra")
    def test_barra_invertida_nao_e_extraida(self):
        before = self.all_files()
        self.assertEqual(S._extract_media(self.zip({"photos\\inv1.jpg": b"1", "..\\..\\photos\\inv2.jpg": b"2"})), 0)
        self.assertEqual(self.all_files(), before)

    def test_arquivo_que_nao_e_imagem_fica_de_fora(self):
        before = set(os.listdir(S.PHOTOS_DIR))
        S._extract_media(self.zip({"photos/leia.txt": b"x", "photos/pagina.html": b"<script>", "photos/desenho.svg": b"<svg/>"}))
        self.assertEqual(set(os.listdir(S.PHOTOS_DIR)), before)

    def test_foto_repetida_em_duas_pastas_entra_uma_vez(self):
        z = self.zip({"parte1/photos/rep.jpg": b"primeira", "parte2/photos/rep.jpg": b"segunda"})
        self.assertEqual(S._extract_media(z), 1)
        with open(os.path.join(S.PHOTOS_DIR, "rep.jpg"), "rb") as f:
            self.assertEqual(f.read(), b"primeira", "a primeira fica; a repetida não troca")

    def test_miniatura_que_ja_existe_nao_e_trocada(self):
        with open(os.path.join(S.THUMBS_DIR, "quarto-1.jpg"), "rb") as f:
            original = f.read()
        S._extract_media(self.zip({"thumbs/quarto-1.jpg": b"outra"}))
        with open(os.path.join(S.THUMBS_DIR, "quarto-1.jpg"), "rb") as f:
            self.assertEqual(f.read(), original)

    def test_nao_deixa_temporarios(self):
        S._extract_media(self.zip({"photos/t1.jpg": b"1", "thumbs/t1.jpg": b"1", "photos/t2.png": b"2"}))
        leftovers = [n for d in (S.PHOTOS_DIR, S.THUMBS_DIR) for n in os.listdir(d) if n.endswith(".tmp")]
        self.assertEqual(leftovers, [])

    def test_arquivo_acima_de_60_mb_e_pulado(self):
        z = FakeZip([FakeInfo("photos/grande.jpg", 60 * 1024 * 1024 + 1), FakeInfo("photos/pequena.jpg", 1000)])
        self.assertEqual(S._extract_media(z), 1)
        self.assertEqual(z.open_items, ["photos/pequena.jpg"], "a grande nem é lida")
        self.assertFalse(S.photo_exists("grande.jpg"))

    def test_foto_que_nao_abre_diz_o_motivo_e_nao_deixa_temporario(self):
        """Com senha, compactada de outro jeito ou danificada, cada uma com o texto da família."""
        import zlib
        for error, text in ((RuntimeError("senha"), S.WITH_PASSWORD), (NotImplementedError("método"), S.COMPRESSED),
                            (zlib.error("quebrado"), S.DAMAGED)):
            z = FailingZip([FakeInfo(f"photos/falha-{type(error).__name__}.jpg", 1000)], error)
            with self.subTest(erro=type(error).__name__), self.assertLogs("inventaria", "WARNING"):
                self.assertEqual(self.assertApiError(400, S._extract_media, z).msg, text)
            self.assertEqual([n for n in os.listdir(S.PHOTOS_DIR) if n.endswith(".tmp")], [])

    def test_total_acima_de_8_gb_e_recusado(self):
        z = FakeZip([FakeInfo(f"photos/f{n:03d}.jpg", 59 * 1024 * 1024) for n in range(140)])
        self.assertApiError(400, S._extract_media, z, msg_part="passam de 8 GB")
        self.assertLess(len(z.open_items), 140, "para antes de ler tudo")


class RestoreZip(UnitBase):
    def test_restaurar_marca_a_versao_como_restore(self):
        p = file("r.zip", helpers.zip_bytes({"inventario.json": json.dumps(little())}))
        safety, _, replaced = S.restore_zip(p, "antes-de-restaurar")
        self.assertTrue(replaced)
        self.assertTrue(safety["name"].startswith("antes-de-restaurar-"))
        v = self.store.history_list()[0]
        self.assertEqual((v["reason"], v["items"]), ("restore", 38))

    def test_parte_so_de_fotos_nao_guarda_versao_nem_copia(self):
        S.restore_zip(file("p.zip", helpers.zip_bytes({"photos/parte.jpg": helpers.jpeg()})), "antes-de-importar")
        self.assertEqual(self.store.history_list(), [])
        self.assertEqual(os.listdir(S.SHARE_DIR), [])

    def test_casa_vazia_troca_sem_copia_na_share(self):
        self.store.data["rooms"], self.store.data["items"] = [], []
        self.store.save()
        p = file("primeiro.zip", helpers.zip_bytes({"inventario.json": inventory_json(), "photos/novidade.jpg": helpers.jpeg()}))
        self.assertEqual(S.restore_zip(p, "antes-de-importar"), (None, 1, True))
        self.assertEqual(len(self.store.data["items"]), 38)
        self.assertEqual(os.listdir(S.SHARE_DIR), [])

    def test_itens_podem_citar_fotos_que_chegam_em_outra_parte(self):
        d = little()
        d["items"][0]["photos"] = ["p1.jpg", "p2.jpg"]
        part1 = file("parte1.zip", helpers.zip_bytes({"inventario.json": json.dumps(d), "photos/p1.jpg": helpers.jpeg()}))
        self.assertEqual(S.restore_zip(part1, "antes-de-importar")[1:], (1, True))
        self.assertEqual(self.store.item("i1")["photos"], ["p1.jpg", "p2.jpg"])
        rev = self.store.data["rev"]
        part2 = file("parte2.zip", helpers.zip_bytes({"photos/p2.jpg": helpers.jpeg(), "thumbs/p2.jpg": helpers.jpeg()}))
        self.assertEqual(S.restore_zip(part2, "antes-de-importar"), (None, 1, False))
        self.assertTrue(S.photo_exists("p1.jpg") and S.photo_exists("p2.jpg"))
        self.assertEqual((self.store.data["rev"], self.store.item("i1")["photos"]), (rev, ["p1.jpg", "p2.jpg"]))

    def test_inventario_invalido_nao_traz_fotos(self):
        bad = {"rooms": [{"id": "r", "name": "R"}], "items": [{"id": "i", "room": "outro"}]}
        p = file("inv.zip", helpers.zip_bytes({"inventario.json": json.dumps(bad), "photos/naovem.jpg": helpers.jpeg()}))
        self.assertApiError(400, S.restore_zip, p, "antes-de-importar", msg_part="danificado")
        self.assertFalse(S.photo_exists("naovem.jpg"))
        self.assertEqual((len(self.store.data["items"]), os.listdir(S.SHARE_DIR)), (38, []))

    def test_sem_share_restaura_e_guarda_a_versao(self):
        p = file("s.zip", helpers.zip_bytes({"inventario.json": json.dumps(little())}))
        with mock.patch.object(S, "SHARE_DIR", os.path.join(__file__, "share", "inventario")):
            self.assertEqual(S.restore_zip(p, "antes-de-importar"), (None, 0, True))
        self.assertEqual([r["name"] for r in self.store.data["rooms"]], ["Cômodo 1"])
        self.assertEqual(self.store.history_list()[0]["reason"], "import")

    def test_zip_exportado_volta_igual(self):
        original = json.loads(json.dumps({k: self.store.data[k] for k in ("rooms", "items")}))
        self.store.create_cat({"name": "Ferramentas"})
        cats = self.store.cats()
        with open(os.path.join(S.TMP_DIR, "exportado.zip"), "wb") as f:
            S.write_zip(f)
        self.store.delete_item("sal-001")
        self.store.update_room("cozinha", {"name": "Copa"})
        self.store.delete_cat("ferramentas")
        S.restore_zip(os.path.join(S.TMP_DIR, "exportado.zip"), "antes-de-importar")
        self.assertEqual(self.store.data["rooms"], original["rooms"])
        self.assertEqual(self.store.data["items"], original["items"])
        self.assertEqual(self.store.cats(), cats)

    def test_backup_sem_categorias_volta_a_lista_padrao(self):
        self.store.create_cat({"name": "Ferramentas"})
        S.restore_zip(file("antigo.zip", helpers.zip_bytes({"inventario.json": inventory_json()})), "antes-de-restaurar")
        self.assertNotIn("cats", self.store.data)
        self.assertEqual(self.store.cats(), S.default_cats())

    def test_valor_em_texto_nao_impede_restaurar_outro_backup(self):
        d = helpers.fixture_data()
        d["items"][0]["value"] = "1.200,50"
        try:
            self.store.replace_all(d, "import")
        except S.ApiError:
            return  # recusar o arquivo na importação também resolve
        p = file("bom.zip", helpers.zip_bytes({"inventario.json": inventory_json()}))
        self.assertTrue(S.restore_zip(p, "antes-de-importar")[2])
        self.assertEqual(self.store.item("sal-001")["value"], 1800)


class Sends(UnitBase):
    def submission(self, content: bytes, dimension=None, uid=UID):
        part, meta = S.upload_paths(uid)
        helpers.write_file(part, content)
        S.write_json_atomic(meta, {"name": "arquivo", "size": len(content) if dimension is None else dimension, "created": S.now_iso()})
        return part, meta

    def ages(self, *paths, seconds):
        for p in paths:
            os.utime(p, (time.time() - seconds,) * 2)

    def test_caminhos_ficam_na_pasta_temporaria(self):
        part, meta = S.upload_paths(UID)
        self.assertEqual(part, os.path.join(S.TMP_DIR, f"upload-{UID}.part"))
        self.assertEqual(meta, os.path.join(S.TMP_DIR, f"upload-{UID}.json"))

    def test_id_invalido_e_recusado(self):
        for bad in (UID.upper(), "abc", UID + "0", "g" * 16, None, "", UID[:-1] + "/", "../" + UID[3:]):
            with self.subTest(ruim=bad):
                self.assertApiError(404, S.upload_paths, bad, msg_part="Envio não encontrado")

    def test_devolve_os_caminhos_e_o_registro(self):
        part, meta = self.submission(b"abc")
        p, m, info = S.upload_meta(UID)
        self.assertEqual((p, m, info["size"], info["name"]), (part, meta, 3, "arquivo"))

    def test_sem_a_parte_o_envio_expirou(self):
        part, _ = self.submission(b"abc")
        os.unlink(part)
        self.assertApiError(404, S.upload_meta, UID, msg_part="expirou")

    def test_sem_o_registro_o_envio_expirou(self):
        _, meta = self.submission(b"abc")
        os.unlink(meta)
        self.assertApiError(404, S.upload_meta, UID, msg_part="expirou")

    def test_limpeza_mantem_os_envios_recentes(self):
        part, meta = self.submission(b"abc")
        self.ages(part, meta, seconds=23 * 3600)
        S.cleanup_uploads()
        self.assertTrue(os.path.exists(part) and os.path.exists(meta), "menos de um dia: o envio pode continuar")

    def test_limpeza_nao_mexe_em_outros_arquivos(self):
        part, meta = self.submission(b"abc")
        other_items = [helpers.write_file(os.path.join(S.TMP_DIR, n), b"x") for n in ("exportando.zip", ".tmp-abc.json", "uploads.txt")]
        self.ages(part, meta, *other_items, seconds=3 * 86400)
        S.cleanup_uploads()
        self.assertFalse(os.path.exists(part) or os.path.exists(meta))
        self.assertTrue(all(os.path.exists(p) for p in other_items), "só os arquivos upload- são do envio")

    def test_limpeza_com_idade_escolhida(self):
        part, meta = self.submission(b"abc")
        self.ages(part, meta, seconds=600)
        S.cleanup_uploads()
        self.assertTrue(os.path.exists(part))
        S.cleanup_uploads(max_age=300)
        self.assertFalse(os.path.exists(part) or os.path.exists(meta))

    def test_limpeza_sem_a_pasta_temporaria_nao_da_erro(self):
        shutil.rmtree(S.TMP_DIR)
        S.cleanup_uploads()
        self.assertFalse(os.path.exists(S.TMP_DIR))

    def test_cancelar_apaga_as_duas_partes(self):
        part, meta = self.submission(b"abc")
        S.drop_upload(UID)
        self.assertFalse(os.path.exists(part) or os.path.exists(meta))
        S.drop_upload(UID)  # de novo, sem erro (o navegador pode cancelar duas vezes)

    def test_cancelar_com_id_invalido_nao_apaga_nada(self):
        leftover = [helpers.write_file(os.path.join(S.TMP_DIR, f"upload-{s}"), b"x") for s in (".part", ".json")]
        self.assertApiError(404, S.drop_upload, "")
        self.assertTrue(all(os.path.exists(p) for p in leftover))

    def test_cancelar_pela_rota_com_id_invalido(self):
        self.assertApiError(404, S.r_upload_cancel, Response(), "zz", query={})

    def test_envio_que_falha_ao_restaurar_e_apagado(self):
        part, meta = self.submission(b"nada disso e backup")
        self.assertApiError(400, S.r_upload_restore, Response(), UID, query={}, msg_part="não é um backup do InventarIA")
        self.assertFalse(os.path.exists(part) or os.path.exists(meta), "um envio ruim não fica ocupando espaço")

    def test_envio_incompleto_nao_restaura_e_pode_continuar(self):
        part, meta = self.submission(b"{", dimension=100)
        rev = self.store.data["rev"]
        self.assertApiError(400, S.r_upload_restore, Response(), UID, query={}, msg_part="não terminou")
        self.assertTrue(os.path.exists(part) and os.path.exists(meta))
        self.assertEqual(self.store.data["rev"], rev)

    def test_envio_de_json_completo_troca_o_inventario(self):
        self.submission(json.dumps(little(2)).encode())
        h = Response()
        S.r_upload_restore(h, UID, query={})
        r = h.json()
        self.assertEqual((r["ok"], r["replaced"], r["photosAdded"], r["items"], r["rooms"]), (True, True, 0, 1, 2))
        self.assertTrue(r["safety"]["name"].startswith("antes-de-importar-"))
        self.assertEqual(r["rev"], self.store.data["rev"])
        self.assertRaises(S.ApiError, S.upload_meta, UID)

    def test_envio_de_zip_so_de_fotos_responde_sem_trocar(self):
        self.submission(helpers.zip_bytes({"photos/enviada.jpg": helpers.jpeg()}))
        h = Response()
        S.r_upload_restore(h, UID, query={})
        r = h.json()
        self.assertEqual((r["replaced"], r["photosAdded"], r["safety"], r["items"]), (False, 1, None, 38))
        self.assertTrue(S.photo_exists("enviada.jpg"))

    def full_home(self) -> dict:
        d = little()
        d["rooms"].append({"id": "consumiveis", "name": "Consumíveis", "kind": "consumiveis"})
        d["items"][0].update(warranty="2028-01-10", anexos=[{"file": "a" * 24 + ".pdf", "nome": "Nota", "tipo": "application/pdf", "tam": 10, "em": "2026-11-01"}])
        d["items"].append({"id": "c1", "room": "consumiveis", "name": "Café exemplo", "dur": 30})
        return d

    def test_importar_liga_o_que_veio(self):
        """Num app novo, os consumíveis, a garantia e os anexos vinham no arquivo e não apareciam: as opções deles começam desligadas."""
        self.store.settings["garantia"] = False  # como num app novo
        sentence = "Liguei os consumíveis, a garantia e os anexos, que vieram junto."
        self.submission(json.dumps(self.full_home()).encode())
        h = Response()
        S.r_upload_restore(h, UID, query={})
        self.assertEqual(h.json()["ligou"], sentence)
        self.assertEqual([self.store.settings.get(k) for k in ("consumiveis", "garantia", "anexos", "zones")], [True, True, True, None], "as zonas não vieram")
        self.assertTrue(S.DATABASE.read("opcoes")["consumiveis"], "a opção fica gravada")
        # o Importar de um JSON (a prévia e o app antigo): o mesmo; já ligadas, sem a frase; desligada antes de importar, liga
        h = Response({"data": self.full_home()})
        S.r_import(h, query={})
        self.assertNotIn("ligou", h.json())
        S.apply_settings({"garantia": False})
        h = Response({"data": self.full_home()})
        S.r_import(h, query={})
        self.assertEqual(h.json()["ligou"], "Liguei a garantia, que veio junto.")

    def test_restaurar_so_liga_o_que_a_casa_nao_tinha(self):
        """Voltar a um backup ou a uma versão daqui não desfaz a opção que alguém desligou; num app vazio, liga tudo o que veio."""
        self.store.settings["garantia"] = False
        helpers.write_file(os.path.join(S.SHARE_DIR, "cheio.zip"), helpers.zip_bytes({"inventario.json": json.dumps(self.full_home())}))
        self.store.data["rooms"], self.store.data["items"] = [], []
        self.store.save()
        h = Response({"name": "cheio.zip"})
        S.r_backup_restore(h, query={})
        self.assertEqual(h.json()["ligou"], "Liguei os consumíveis, a garantia e os anexos, que vieram junto.")
        S.apply_settings({"garantia": False})
        h = Response({"name": "cheio.zip"})
        S.r_backup_restore(h, query={})
        self.assertNotIn("ligou", h.json())
        self.assertIs(self.store.settings["garantia"], False, "desligada por alguém, continua desligada")
        S.write_json_atomic(os.path.join(S.HISTORY_DIR, "inventario-20260101-120000.json"), helpers.fixture_data())
        h = Response({"name": "inventario-20260101-120000.json"})
        S.r_history_restore(h, query={})
        self.assertEqual(h.json()["ligou"], "Liguei as zonas, que vieram junto.")

    def test_a_opcao_que_nao_grava_nao_desfaz_o_importar(self):
        self.submission(json.dumps(self.full_home()).encode())
        h = Response()
        with mock.patch.object(S, "apply_settings", side_effect=S.ApiError(507, "O disco do Home Assistant está cheio. Nada foi salvo.")):
            S.r_upload_restore(h, UID, query={})
        self.assertEqual((h.json()["ok"], h.json().get("ligou")), (True, None))
        self.assertEqual(len(self.store.data["items"]), 2)

    def test_informacao_do_envio_completo(self):
        self.submission(helpers.zip_bytes({"inventario.json": inventory_json(), "photos/a.jpg": helpers.jpeg()}))
        h = Response(command="GET")
        S.r_upload_info(h, UID, query={})
        self.assertEqual(h.json(), {"kind": "backup", "hasData": True, "items": 38, "rooms": 6, "photos": 1})

    def test_informacao_do_envio_incompleto(self):
        self.submission(b"PK", dimension=50)
        self.assertApiError(400, S.r_upload_info, Response(command="GET"), UID, query={}, msg_part="não terminou")


if __name__ == "__main__":
    unittest.main()
