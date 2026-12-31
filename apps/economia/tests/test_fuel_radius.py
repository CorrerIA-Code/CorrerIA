"""A Distância dos postos: os postos do mapa (OpenStreetMap) no raio da casa, ligados às linhas da ANP pela rua e o número ou pelo nome, com a
distância de cada um; as cidades vizinhas do mapa entram na leitura da ANP. A ANP e o mapa são servidores de mentira; cidades, postos, ruas e
preços inventados."""
import http.server
import json
import threading
import unittest
import unittest.mock
import urllib.parse
from datetime import datetime, timedelta, timezone

from support import clean, server
from test_anp import PAGE

HDR = "Regiao - Sigla;Estado - Sigla;Municipio;Revenda;CNPJ da Revenda;Nome da Rua;Numero Rua;Complemento;Bairro;Cep;Produto;Data da Coleta;Valor de Venda;Valor de Compra;Unidade de Medida;Bandeira"
LAT, LON = -10.0, -50.0
KM = 0.009  # ~1 km em latitude


def row(city, gas_station, street, number, product, price, data="23/11/2026"):
    return f"N;EX;{city};{gas_station}; 00.000.000/0001-00;{street};{number};;Centro;00000-000;{product};{data};{price};;R$ / litro;BRANCA"


GAS = "\n".join([HDR,
    row("EXEMPLOPOLIS", "POSTO DA ANA LTDA", "RUA DAS FLORES", "10", "GASOLINA", "5,99"),
    row("EXEMPLOPOLIS", "AUTO POSTO BETO LTDA", "AVENIDA CENTRAL", "200", "GASOLINA", "6,09"),
    row("VIZINHOPOLIS", "COMERCIO DE COMBUSTIVEIS CARLA", "RUA DO SOL", "5", "GASOLINA", "5,89"),
    row("EXEMPLOPOLIS", "POSTO LONGE", "RUA DISTANTE", "1", "GASOLINA", "5,50"),
    row("EXEMPLOPOLIS", "POSTO DAVI", "RUA SEM MAPA", "3", "GASOLINA", "5,70"),
    row("OUTRAPOLIS", "POSTO DE FORA", "RUA X", "1", "GASOLINA", "4,00"),
    row("EXEMPLOPOLIS", "POSTO DA ANA LTDA", "RUA DAS FLORES", "10", "ETANOL", "4,19")])
DIESEL = HDR


def no(km, **tags):
    return {"type": "node", "lat": LAT - km * KM, "lon": LON, "tags": dict(tags, amenity="fuel")}


OSM = [
    no(0.5, name="Posto da Ana", **{"addr:street": "Rua das Flores", "addr:housenumber": "10", "addr:city": "Exemplópolis"}),
    no(3.0, name="Posto Beto", **{"addr:street": "Avenida Central"}),
    {"type": "way", "center": {"lat": LAT - 4.0 * KM, "lon": LON},
     "tags": {"brand": "Carla", "amenity": "fuel", "addr:street": "Rua do Sol", "addr:housenumber": "5", "addr:city": "Vizinhópolis"}},
    no(22.0, name="Posto Longe", **{"addr:street": "Rua Distante", "addr:housenumber": "1"}),
    {"type": "node", "tags": {"name": "Sem lugar", "amenity": "fuel"}},
]


class Fake:
    """A ANP (GET dos arquivos) e o Overpass (POST /overpass) de mentira."""
    def __init__(self):
        self.osm, self.osm_status, self.requests, self.queries = list(OSM), 200, [], []
        owner = self

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                owner.requests.append(self.path)
                body = {"/ultimas-4-semanas-gasolina-etanol.csv": GAS, "/ultimas-4-semanas-diesel-gnv.csv": DIESEL, "/dados": PAGE.format(base=owner.url)}.get(self.path)
                self.send_response(200 if body is not None else 404)
                self.end_headers()
                self.wfile.write((body or "").encode("utf-8"))

            def do_POST(self):
                q = urllib.parse.parse_qs(self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode())["data"][0]
                owner.queries.append(q)
                self.send_response(owner.osm_status)
                self.end_headers()
                self.wfile.write(json.dumps({"elements": owner.osm}).encode())
        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()


class Base(unittest.TestCase):
    def setUp(self):
        self.f = Fake()
        self.addCleanup(self.f.close)
        self.S, self.folder, self.log = server({"OFERTAS_ANP": self.f.url + "/dados", "OFERTAS_OVERPASS": self.f.url + "/overpass",
                                                 "OFERTAS_CASA": f"{LAT},{LON}"})
        self.addCleanup(clean, self.folder)
        self.S.write_json(self.S.FLYERS, {"_cep": {"cep": "00000000", "cidade": "Exemplópolis", "uf": "EX"}})
        fresh = unittest.mock.patch.object(self.S.fuel, "STALE_DAYS", 10 ** 5)  # as coletas de mentira têm dia fixo
        fresh.start()
        self.addCleanup(fresh.stop)
        self.cfg(2)

    def cfg(self, radius, **more):
        self.S.write_config({"cep": "00000-000", "raio_km": radius, "categorias": ["mercados"], "lista": [], "correria": True, **more})

    def gas_stations(self, e, product="gasolina"):
        return [(x["posto"], x.get("km")) for p in e["produtos"] if p["produto"] == product for x in p["postos"]]


class Rules(Base):
    def test_ler_com_as_cidades_vizinhas(self):
        A = self.S.anp
        so = A.read(GAS.split("\n"), "Exemplópolis", "EX")
        self.assertEqual({x["posto"] for x in so}, {"Posto Da Ana Ltda", "Auto Posto Beto Ltda", "Posto Longe", "Posto Davi"})
        self.assertNotIn("cidade", so[0], "as da cidade da casa não levam a cidade")
        with_ = A.read(GAS.split("\n"), "Exemplópolis", "EX", other_ones=["Vizinhópolis", "Exemplópolis"])
        carla = [x for x in with_ if x["posto"].startswith("Comercio")]
        self.assertEqual([x["cidade"] for x in carla], ["Vizinhopolis"], "a vizinha entra com o nome dela")
        self.assertNotIn("Posto De Fora", {x["posto"] for x in with_}, "a cidade que o mapa não disse fica de fora")

    def test_a_distancia_e_a_ligacao_com_o_mapa(self):
        S = self.S
        # A distância é a do Onde (raio_km), inteira, também a de quem mora no sítio; o comb_raio_km de antes não vale
        self.assertEqual([S.comb_radius(c) for c in ({}, {"raio_km": 5}, {"raio_km": "10"}, {"raio_km": 1.5}, {"raio_km": "x"},
                                                   {"raio_km": 99}, {"raio_km": 500}, {"comb_raio_km": 20}, None)], [2, 5, 10, 1.5, 2, 99, 100, 2, 2])
        self.assertEqual(S.street_key("Rua Das Flores 10"), ("flores", "10"))
        self.assertEqual(S.street_key("Av. Central"), ("central", ""), "a abreviação do tipo sai")
        self.assertEqual(S.street_key("10"), ("10", ""))
        self.assertEqual(S.station_key("Auto Posto Beto Ltda"), {"beto"})
        self.assertEqual(S.station_key("Posto Shell Centro"), {"centro"}, "a marca e as palavras de posto não contam")
        map_data = [{"nome": "Posto da Ana", "rua": "Rua das Flores", "numero": "10", "km": 0.5},
                {"nome": "Outro", "rua": "Rua das Flores", "numero": "99", "km": 0.9},
                {"nome": "Posto Beto", "rua": "Avenida Central", "km": 3.0},
                {"nome": "Posto Edu", "operador": "Edu Combustíveis", "km": 1.2},
                {"nome": "Posto Gil", "rua": "Rua Um", "km": 2.0}, {"nome": "Posto Gil", "rua": "Rua Dois", "km": 2.5}]
        find = lambda gas_station, street: (S.map_gas_station({"posto": gas_station, "rua": street}, map_data) or {}).get("km")  # noqa: E731
        self.assertEqual(find("Qualquer", "Rua Das Flores 10"), 0.5, "a rua e o número")
        self.assertEqual(find("Posto Da Ana", "Rua Das Flores"), 0.5, "a rua e o nome")
        self.assertEqual(find("Sem Nome", "Rua Das Flores"), None, "duas na rua, sem número nem nome: nenhuma")
        self.assertEqual(find("Qualquer Coisa", "Avenida Central 200"), 3.0, "o único da rua")
        self.assertEqual(find("Edu Comercio De Combustiveis", "Rua Que Nao Tem"), 1.2, "sem a rua, o nome (também o do operador)")
        self.assertEqual(find("Posto Gil", ""), None, "dois com o mesmo nome: nenhum")
        rows = [{"posto": "Posto Da Ana", "rua": "Rua Das Flores 10", "preco": 5.99}, {"posto": "Posto Da Ana", "rua": "Rua Das Flores 10", "preco": 4.19},
                  {"posto": "Auto Posto Beto", "rua": "Avenida Central 200", "preco": 6.0}, {"posto": "Zeca", "rua": "Rua Zeca 1", "preco": 5.0}]
        self.assertEqual([(x["preco"], x["km"]) for x in S.gas_stations_in_radius(rows, map_data, 2)], [(5.99, 0.5), (4.19, 0.5)])

    def test_a_mesma_rua_e_o_mesmo_nome_noutra_cidade_nao_contam(self):
        """Com o Onde em 100 km entram muitas cidades: o posto daqui aparecia com a distância do de lá, ou sumia entre dois iguais."""
        main = {"posto": "Posto Central", "rua": "Rua Quinze 100", "preco": 5.0}
        here = {"nome": "Posto Central", "rua": "Rua Quinze", "cidade": "Exemplópolis", "km": 1.0}
        there = {"nome": "Posto Central", "rua": "Rua Quinze", "cidade": "Vizinhópolis", "km": 80.0}
        kms = lambda rows, stations: [x["km"] for x in self.S.gas_stations_in_radius(rows, stations, 100, "EXEMPLOPOLIS")]  # noqa: E731
        self.assertEqual(kms([main], [there]), [], "o daqui não está no mapa")
        self.assertEqual(kms([main], [here, there]), [1.0])
        self.assertEqual(kms([main, dict(main, cidade="Vizinhopolis")], [here, there]), [1.0, 80.0], "cada cidade com o seu")
        self.assertEqual(kms([main], [dict(there, cidade="", km=3.0)]), [3.0], "o mapa que não diz a cidade vale")


class Server(Base):
    def test_a_busca_que_acaba_no_meio_da_leitura_ainda_aparece(self):
        """A tela só pergunta de novo enquanto está buscando: sem isso, os preços novos só apareciam ao reabrir."""
        fuel, read = self.S.fuel, self.S.fuel.data_files.read_json

        def ends_now(path, *default):
            d = read(path, *default)
            if path == fuel.FUEL:
                fuel.COMB["rodando"] = False
            return d
        fuel.COMB["rodando"] = True
        with unittest.mock.patch.object(fuel.data_files, "read_json", ends_now):
            self.assertTrue(self.S.fuel_state()["buscando"], "o que foi lido é o de antes")
        self.assertFalse(self.S.fuel_state()["buscando"])

    def test_so_os_postos_no_raio_com_a_distancia(self):
        S = self.S
        self.cfg(5)
        e = S.fuel_state(fetch=True, wait=True)
        self.assertEqual(self.gas_stations(e), [("Comercio De Combustiveis Carla", 4.0), ("Posto Da Ana Ltda", 0.5), ("Auto Posto Beto Ltda", 3.0)],
                         "o mais barato primeiro; a vizinha entra, o de 22 km e o que o mapa não tem, não")
        self.assertEqual((e["raio_km"], e["aviso"], e["erro"]), (5, "", ""))
        self.assertIn("around:5100,-10.000,-50.000", self.f.queries[0])
        m = S.read_json(S.MAP_GAS_STATIONS)
        self.assertEqual((m["raio_km"], m["cidades"], len(m["postos"])), (5, ["Vizinhópolis"], 4), "o elemento sem lugar fica de fora")
        self.assertEqual(S.read_json(S.FUEL)["outras"], ["Vizinhópolis"])
        n = len(self.f.requests)
        S.fuel_state(fetch=True, wait=True)
        self.assertEqual((len(self.f.requests), len(self.f.queries)), (n, 1), "dentro do prazo, nem a ANP nem o mapa de novo")
        # outra distância: o mapa é outro
        self.cfg(2)
        e = S.fuel_state(fetch=True, wait=True)
        self.assertEqual(self.gas_stations(e), [("Posto Da Ana Ltda", 0.5)])
        self.assertEqual(self.gas_stations(e, "etanol"), [("Posto Da Ana Ltda", 0.5)])
        self.assertEqual(len(self.f.queries), 2)
        self.assertIn("around:2100,", self.f.queries[1])
        # Os Postos de combustível desligados no Onde: nada
        self.cfg(2, postos=False)
        e = S.fuel_state(fetch=True)
        self.assertEqual((e["produtos"], e.get("desligado"), e["erro"]), ([], True, "Os Postos de combustível estão desligados em Configurações › Casa › Onde."))

    def test_o_mapa_velho_e_o_que_nao_abriu(self):
        S = self.S
        self.cfg(5)
        self.f.osm_status = 500
        e = S.fuel_state(fetch=True, wait=True)
        self.assertEqual((e["raio_km"], e["aviso"]), (0, "Não consegui abrir o mapa dos postos: aparecem os da cidade toda."))
        self.assertEqual(len(self.gas_stations(e)), 4, "sem o mapa, a cidade toda")
        self.assertTrue(any("Mapa dos postos" in x for x in self.log))
        n = len(self.f.queries)
        S.fuel_state()
        self.assertEqual(len(self.f.queries), n, "sem o Atualizar, não tenta o mapa de novo")
        self.f.osm_status = 200
        e = S.fuel_state(fetch=True, wait=True)
        self.assertEqual((e["raio_km"], e["aviso"], len(self.gas_stations(e))), (5, "", 3), "o Atualizar tenta de novo")
        m = S.read_json(S.MAP_GAS_STATIONS)
        m["em"] = (datetime.now(timezone.utc) - timedelta(days=S.COMB_MAP_DAYS + 1)).isoformat(timespec="seconds")
        S.write_json(S.MAP_GAS_STATIONS, m)
        self.assertIsNone(S.read_map_gas_stations(5), "velho")
        e = S.fuel_state()
        self.assertEqual(e["aviso"], "Aparecem os postos da cidade toda. Toque em Atualizar para ver só os de até 5 km.")
        S.write_json(S.MAP_GAS_STATIONS, {"em": "x"})
        self.assertIsNone(S.read_map_gas_stations(5))
        S.write_json(S.MAP_GAS_STATIONS, ["x"])
        self.assertIsNone(S.read_map_gas_stations(5))

    def test_a_silent_map_keeps_the_last_reading_of_this_city(self):
        S = self.S
        self.cfg(5)
        S.fuel_state(fetch=True, wait=True)
        m = S.read_json(S.MAP_GAS_STATIONS)
        old = {**m, "em": (datetime.now(timezone.utc) - timedelta(days=S.COMB_MAP_DAYS + 1)).isoformat(timespec="seconds")}
        S.write_json(S.MAP_GAS_STATIONS, old)
        self.f.osm_status = 504
        e = S.fuel_state(fetch=True, wait=True)
        self.assertEqual((e["raio_km"], e["aviso"], len(self.gas_stations(e))), (5, "O mapa dos postos não respondeu: aparecem os da última leitura.", 3))
        self.assertEqual(S.read_json(S.MAP_GAS_STATIONS), old, "o dia da leitura continua o dela: no próximo Atualizar, tenta de novo")
        for other in ({**old, "cidade": "Vizinhópolis"}, {k: v for k, v in old.items() if k != "cidade"}, {**old, "raio_km": 9}):
            S.write_json(S.MAP_GAS_STATIONS, other)
            self.assertEqual(S.fuel_state()["raio_km"], 0, "de outra cidade, de outra distância ou sem dizer de onde é: a cidade toda")

    def test_nenhum_posto_no_raio_e_a_cidade_vizinha_nova(self):
        S = self.S
        self.cfg(2)
        self.f.osm = [no(1.0, name="Posto Novo", **{"addr:street": "Rua Nova", "addr:housenumber": "1"})]
        e = S.fuel_state(fetch=True, wait=True)
        self.assertEqual(e["produtos"], [])
        self.assertEqual(e["erro"], "Nenhum posto da pesquisa da ANP a até 2 km de casa. Aumente a Distância em Configurações › Casa › Onde.")
        # o mapa traz uma cidade que a ANP guardada não leu: lê de novo
        m = S.read_json(S.MAP_GAS_STATIONS)
        m["cidades"] = ["Vizinhópolis"]
        S.write_json(S.MAP_GAS_STATIONS, m)
        n = len(self.f.requests)
        S.fuel_state(fetch=True, wait=True)
        self.assertGreater(len(self.f.requests), n)

    def test_ethanol_limit_of_the_car(self):
        S = self.S
        self.assertEqual([S.ethanol.ethanol_limit(x) for x in ({}, {"etanol_ate": 74}, {"etanol_ate": 49}, {"etanol_ate": 101}, {"etanol_ate": True}, {"etanol_ate": "74"}, None)],
                         [70, 74, 70, 70, 70, 70, 70])
        cfg = S.load_config()
        self.assertIn('"etanol_compensa_ate_pct": 70', S._tool_options({}, cfg, {}))
        text, _ = S._tool_change_options({"etanol_compensa_ate_pct": 74}, cfg, {})
        self.assertIn("o etanol compensa até 74% da gasolina", text)
        self.assertEqual(cfg["etanol_ate"], 74)
        self.assertIn('"etanol_compensa_ate_pct": 74', S._tool_options({}, cfg, {}))
        for bad in (49, 101, True, "74", 70.5):
            with self.assertRaises(S.ToolError):
                S._tool_change_options({"etanol_compensa_ate_pct": bad}, dict(cfg), {})

    def test_opcoes_e_a_ferramenta(self):
        S = self.S
        cfg = S.load_config()
        text, _ = S._tool_change_options({"postos": False}, cfg, {})
        self.assertIn("postos de combustível desligados", text)
        self.assertIs(cfg["postos"], False)
        self.assertIn('"postos": false', S._tool_options({}, cfg, {}))
        text, _ = S._tool_change_options({"postos": True, "buscar_preco_a_cada_dias": 15}, cfg, {})
        self.assertIn("o preço do combustível a cada 15 dias", text)
        self.assertEqual(cfg["comb_cada"], 15)
        text, _ = S._tool_change_options({"buscar_preco_a_cada_dias": 0}, cfg, {})
        self.assertIn("só quando pedido", text)
        free = dict(cfg)
        self.assertIn("o preço do combustível a cada 10 dias", S._tool_change_options({"buscar_preco_a_cada_dias": 10}, free, {})[0])
        self.assertEqual(free["comb_cada"], 10, "1.144.0: o número livre, como o Outro da tela")
        for bad in ({"postos": "sim"}, {"buscar_preco_a_cada_dias": 366}, {"buscar_preco_a_cada_dias": -1}, {"buscar_preco_a_cada_dias": True}, {"buscar_preco_a_cada_dias": "7"}):
            with self.assertRaises(S.ToolError):
                S._tool_change_options(bad, dict(cfg), {})
        o = S._tool_options({}, cfg, {})
        self.assertIn('"distancia_postos_km": 2', o, "a do Onde")
        self.assertIn('"buscar_preco_a_cada_dias": 0', o)
        cfg["raio_km"] = 5
        S.write_config(cfg)
        S.fuel_state(fetch=True, wait=True)
        t = S._tool_fuel({}, S.load_config(), {})
        self.assertIn("Preços dos postos a até 5 km de casa", t)
        self.assertIn("Rua Do Sol 5, Centro, Vizinhopolis, a 4,0 km", t)


class OnTheSpot(Base):
    """O Buscar o preço a cada (Configurações › Opções › Combustíveis): o laço do servidor busca sozinho."""

    def wait(self):
        for _ in range(400):
            if not self.S.COMB["rodando"]:
                return
            threading.Event().wait(0.02)

    def test_a_cada_tantos_dias(self):
        S = self.S
        self.assertEqual(S.comb_each({}), 0, "de início, Nunca")
        self.assertEqual([S.comb_each({"comb_cada": v}) for v in (7, "15", 3, 366, -1, True, "x", None)], [7, 15, 3, 0, 0, 0, 0, 0])
        self.assertFalse(S.fuel_right_away(), "Nunca: nada sozinho")
        self.assertEqual(self.f.requests, [])
        self.cfg(2, comb_cada=7)
        self.assertTrue(S.fuel_right_away(), "sem nada guardado, busca")
        self.wait()
        self.assertTrue(self.f.requests)
        n = len(self.f.requests)
        self.assertFalse(S.fuel_right_away(), "dentro do prazo, não")
        c = S.read_json(S.FUEL)
        c["buscado_em"] = (datetime.now(timezone.utc) - timedelta(days=8)).isoformat(timespec="seconds")
        S.write_json(S.FUEL, c)
        self.assertTrue(S.fuel_right_away(), "passou dos 7 dias: de novo")
        self.wait()
        self.assertGreater(len(self.f.requests), n)
        self.assertFalse(S.fuel_right_away(datetime.now(timezone.utc) + timedelta(days=3)))
        c = S.read_json(S.FUEL)
        c["buscado_em"] = "x"
        S.write_json(S.FUEL, c)
        with S._comb_lock:
            S.COMB["rodando"] = True
        self.assertFalse(S.fuel_right_away(), "uma busca de cada vez")
        S.COMB["rodando"] = False
        # a ANP fora do ar: o laço roda a cada minuto, e cada volta baixava tudo de novo
        with unittest.mock.patch.object(S.fuel, "_files", side_effect=OSError("fora do ar")):
            self.assertTrue(S.fuel_right_away())
            self.wait()
            self.assertFalse(S.fuel_right_away(), "um minuto depois, não")
        self.assertTrue(S.fuel_right_away(datetime.now(timezone.utc) + timedelta(hours=7)), "horas depois, tenta de novo")
        self.wait()
        self.assertIsNone(S.COMB["falhou"], "deu certo")
        self.cfg(2, comb_cada=7, postos=False)
        self.assertFalse(S.fuel_right_away(), "com os postos desligados, não")
        S.write_json(S.FLYERS, {})
        self.cfg(2, comb_cada=7, cep="")
        self.assertFalse(S.fuel_right_away(), "sem o CEP, não")


if __name__ == "__main__":
    unittest.main()
