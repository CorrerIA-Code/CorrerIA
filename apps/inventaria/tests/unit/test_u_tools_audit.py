"""A auditoria da tela contra as ferramentas do CorrerIA: o recebimento e o apagar dos vendidos, duplicar, tirar fotos, a ordem dos cômodos, a foto
de um cômodo, as opções, os apps das novidades e o backup. A casa de teste (inventada)."""
import base64
import json
from unittest import mock

from _boot import server as S
from test_u_sales import Base, Gerencia

from ai import tools_inventaria as F
from assistant import values_inventaria as values  # noqa: E402


class SoldItems(Base):
    def test_receber_e_apagar(self):
        self.call_fn("marcar_vendido", {"id": self.it["id"], "valor": 300})
        self.error("receber_venda", {"id": self.it["id"]}, "O GerencIA não está compartilhando")
        self.gerencia()
        self.assertEqual(self.call_fn("receber_venda", {"id": self.it["name"]}), f"Recebimento lançado no GerencIA: {self.it['name']} (R$ 300).")
        self.assertEqual(Gerencia.requests[-1][2]["valor"], 300)
        self.error("receber_venda", {"id": self.it["id"]}, "já foi lançado")
        self.assertIn("continua lá", self.call_fn("apagar_vendido", {"id": self.it["id"]}))
        self.assertEqual(self.store.sold(), [])
        self.error("apagar_vendido", {"id": self.it["id"]}, "não está nos vendidos")


class Items(Base):
    def test_duplicar(self):
        self.store.update_item("sal-001", {"brand": "Marca do Sol", "model": "M-100"}, "Ana")
        it = self.store.item("sal-001")
        before = len(self.store.data["items"])
        t = self.call_fn("duplicar_item", {"id": "SAL-001", "vezes": 2})
        self.assertTrue(t.startswith(f"2 cópias criadas de {it['name']}: "), t)
        new_ones = self.store.data["items"][before:]
        self.assertEqual([(n["name"], n["room"], n.get("zone"), n["cat"], n["value"], n["photos"]) for n in new_ones], [(it["name"], it["room"], it.get("zone"), it["cat"], it["value"], it["photos"])] * 2)
        self.assertEqual([(n.get("brand"), n.get("model")) for n in new_ones], [("Marca do Sol", "M-100")] * 2, "a marca e o modelo, como na tela")
        self.assertEqual(new_ones[0]["createdBy"], "Ana")
        self.call_fn("duplicar_item", {"id": "sal-001", "nome": "Abajur da Ana", "comodo": "Quarto"})
        n = self.store.data["items"][-1]
        self.assertEqual((n["name"], n["room"], n.get("zone", "")), ("Abajur da Ana", "quarto", ""), "noutro cômodo, sem a zona de lá")
        self.error("duplicar_item", {"id": "sal-001", "vezes": 11}, "de 1 a 10")
        self.store.settings["consumiveis"] = True
        self.store.create_room({"kind": "consumiveis"})
        self.error("duplicar_item", {"id": "sal-001", "comodo": "Consumíveis"}, "Um consumível se duplica")

    def test_tirar_fotos(self):
        it = self.store.item("sal-001")
        photos = ["sala-1.jpg", "cozinha-1.jpg", "quarto-1.jpg"]
        self.store.update_item(it["id"], {"photos": photos}, "Ana")
        self.assertEqual(self.call_fn("tirar_fotos", {"id": "sal-001", "quais": [1, 3]}), f"2 fotos tiradas de {it['name']} (SAL-001); fica 1.")
        self.assertEqual(self.store.item("sal-001")["photos"], ["cozinha-1.jpg"])
        self.error("tirar_fotos", {"id": "sal-001", "quais": [2]}, "a 2 não existe")
        self.error("tirar_fotos", {"id": "sal-001"}, "Diga quais")
        self.assertIn("1 foto tirada", self.call_fn("tirar_fotos", {"id": "sal-001", "todas": True}))
        self.error("tirar_fotos", {"id": "sal-001", "todas": True}, "não tem fotos")


class Rooms(Base):
    def test_ordenar(self):
        home = lambda: [r["id"] for r in sorted(self.store.data["rooms"], key=lambda r: r["order"]) if not r.get("kind")]  # noqa: E731
        self.assertEqual(home()[:3], ["sala", "cozinha", "quarto"])
        t = self.call_fn("ordenar_comodos", {"comodo": "Quarto", "posicao": 1})
        self.assertTrue(t.startswith("Quarto agora é o 1º. A ordem: Quarto, Sala de estar, Cozinha"), t)
        self.assertEqual(home()[:3], ["quarto", "sala", "cozinha"])
        self.assertIn("agora é o 6º", self.call_fn("ordenar_comodos", {"comodo": "quarto", "posicao": 99}))
        self.assertEqual(home()[-1], "quarto")
        self.error("ordenar_comodos", {"comodo": "Sala", "posicao": 0}, "1 é o primeiro")
        self.store.settings["consumiveis"] = True
        self.store.create_room({"kind": "consumiveis"})
        self.error("ordenar_comodos", {"comodo": "Consumíveis", "posicao": 1}, "ficam sempre no fim")

    def test_foto_do_comodo(self):
        with open(S.os.path.join(S.PHOTOS_DIR, "sala-1.jpg"), "rb") as f:
            attachment = {"tipo": "image/jpeg", "nome": "f.jpg", "b64": base64.b64encode(f.read()).decode()}
        before = len(self.store.room("cozinha")["photos"])
        t = F.call_fn("anexar_foto", {"comodo": "Cozinha"}, {"nome": "Ana"}, "WhatsApp", attachment=attachment)
        self.assertEqual(t, f"Foto guardada no cômodo Cozinha: agora tem {before + 1} fotos." if before else "Foto guardada no cômodo Cozinha: agora tem 1 foto.")
        with self.assertRaises(values.ToolError) as cm:
            F.call_fn("anexar_foto", {}, {"nome": "Ana"}, "WhatsApp", attachment=attachment)
        self.assertIn("Diga o item (id) ou o cômodo", str(cm.exception))
        self.store.settings["consumiveis"] = True
        self.store.create_room({"kind": "consumiveis"})
        with self.assertRaises(values.ToolError) as cm:
            F.call_fn("anexar_foto", {"comodo": "Consumíveis"}, {"nome": "Ana"}, "WhatsApp", attachment=attachment)
        self.assertIn("não para uma área", str(cm.exception))


class Options(Base):
    PEOPLE_LIST = [{"id": "person.ana", "name": "Ana Souza", "phones": []}, {"id": "person.beto", "name": "Beto", "phones": []}]

    def test_ler_e_mudar_pelo_caminho_da_tela(self):
        with mock.patch.object(S, "news_people", return_value=self.PEOPLE_LIST):
            o = json.loads(self.call_fn("opcoes"))
            self.assertEqual((o["itens_da_casa"], o["zonas"], o["conferir_a_cada"], o["aviso_para"]), (True, S.zones_enabled(), 0, "todas as pessoas"))
            self.assertEqual((o["novidades"], o["horario"], o["avisar_no_celular"]), (True, "10:00", False), "o que vale sem ninguém ter mudado, como na tela")
            with mock.patch.object(S, "apply_settings", wraps=S.apply_settings) as ap:
                t = self.call_fn("mudar_opcoes", {"zonas": True, "conferir_a_cada": 15, "horario": "07:30", "aviso_para": ["ana", "Beto"], "avisar_no_celular": True})
            self.assertEqual(t, "Opções mudadas: zonas ligado; avisar no celular ligado; conferir as novidades a cada 15 dias; às 07:30; o aviso vai para Ana Souza, Beto.")
            ap.assert_called_once_with({"zones": True, "news_aviso": True, "news_every": 15, "news_hora": "07:30", "news_para": ["person.ana", "person.beto"]})
            o = json.loads(self.call_fn("opcoes"))
            self.assertEqual((o["zonas"], o["conferir_a_cada"], o["horario"], o["aviso_para"]), (True, 15, "07:30", ["Ana Souza", "Beto"]))
            self.assertIn("conferir as novidades só quando pedir", self.call_fn("mudar_opcoes", {"conferir_a_cada": 0}))
            # O Outro da tela: qualquer número de 1 a 365
            self.assertIn("conferir as novidades a cada 10 dias", self.call_fn("mudar_opcoes", {"conferir_a_cada": 10}))
            self.assertIn("conferir as novidades todo dia", self.call_fn("mudar_opcoes", {"conferir_a_cada": 1}))
            self.assertEqual(json.loads(self.call_fn("opcoes"))["conferir_a_cada"], 1)
            for bad in (366, -1, 2.5, "10", True):
                self.error("mudar_opcoes", {"conferir_a_cada": bad}, "conferir_a_cada: de 1 a 365 dias (0: só quando pedir).")
            self.error("mudar_opcoes", {}, "Nada a mudar")
            self.error("mudar_opcoes", {"zonas": "sim"}, "true ou false")
            self.error("mudar_opcoes", {"horario": "07:15"}, "de meia em meia hora")
            self.error("mudar_opcoes", {"aviso_para": ["Caio"]}, "Caio não é uma pessoa da casa. As pessoas: Ana Souza, Beto")
            self.error("mudar_opcoes", {"aviso_para": "Ana"}, "a lista das pessoas")
            self.error("mudar_opcoes", {"itens_da_casa": False, "bens": False, "consumiveis": False}, "Pelo menos um fica ligado")
        with mock.patch.object(S, "news_people", side_effect=OSError("fora do ar")):
            self.assertIn('"aviso_para"', self.call_fn("opcoes"))

    def test_o_backup_sozinho(self):
        """A chave da aba Dados também pelo CorrerIA."""
        self.assertIs(json.loads(self.call_fn("opcoes"))["backup_sozinho"], True, "ligado de início")
        self.assertIn("backup sozinho desligado", self.call_fn("mudar_opcoes", {"backup_sozinho": False}))
        self.assertIs(json.loads(self.call_fn("opcoes"))["backup_sozinho"], False)
        self.assertFalse(S.backup_auto())
        with mock.patch.object(S, "backup_look"):
            self.assertIn("backup sozinho ligado", self.call_fn("mudar_opcoes", {"backup_sozinho": True}))
        self.assertTrue(S.backup_auto())

    def test_backup(self):
        with mock.patch.object(S, "create_backup", return_value={"name": "inventario-2026.zip"}):
            self.assertEqual(self.call_fn("fazer_backup"), "Backup salvo em share/inventario/inventario-2026.zip.")


class AppsNews(Base):
    def test_listar_renomear_apagar(self):
        self.error("apps_novidades", {"acao": "listar"}, "")
        apps = {"apps": {"com.exemplo.banco": {"nome": "Banco Exemplo"}, "com.exemplo.mapa": {"nome": "Mapa"}}, "lido": {}, "apagados": {}}
        with mock.patch.object(S, "need_apps_on"), mock.patch.object(S, "apps_enabled", return_value=True), mock.patch.object(S, "apps_read", return_value=apps), \
                mock.patch.object(S, "app_rename") as ren, mock.patch.object(S, "app_remove") as rem:
            self.assertEqual(self.call_fn("apps_novidades", {"acao": "listar"}), "Apps acompanhados: Banco Exemplo (com.exemplo.banco); Mapa (com.exemplo.mapa)")
            self.assertEqual(self.call_fn("apps_novidades", {"acao": "renomear", "app": "mapa", "novo_nome": "Mapas"}), "Mapa agora se chama Mapas.")
            ren.assert_called_once_with({"pacote": "com.exemplo.mapa", "nome": "Mapas"})
            self.assertEqual(self.call_fn("apps_novidades", {"acao": "renomear", "app": "com.exemplo.mapa"}), "Mapa volta ao nome de antes.")
            self.assertIn("App tirado das novidades: Banco Exemplo", self.call_fn("apps_novidades", {"acao": "apagar", "app": "Banco exemplo"}))
            rem.assert_called_once_with("com.exemplo.banco")
            self.error("apps_novidades", {"acao": "apagar", "app": "Nada"}, "App não encontrado: Nada")
            self.error("apps_novidades", {"acao": "trocar", "app": "Mapa"}, "listar, renomear, apagar, sensores, usar_sensor ou tirar_sensor")
        with mock.patch.object(S, "need_apps_on"), mock.patch.object(S, "apps_enabled", return_value=True), mock.patch.object(S, "apps_read", return_value={"apps": {}, "lido": {}, "apagados": {}}):
            self.assertEqual(self.call_fn("apps_novidades", {"acao": "listar"}), "Nenhum app acompanhado ainda.")
