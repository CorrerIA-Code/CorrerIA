"""O TomTom no EconomIA: a Hora de sair do CronologIA e o Roteiro com a chave dele, o Google no que ele não deu, o limite do mês, a chave recusada e o
serviço fora do ar. As respostas têm a forma da documentação (docs.tomtom.com); os endereços e as lojas são inventados."""
import json
import os
import time
import unittest.mock
import urllib.parse

from test_api_flows import Servidor
from test_routes import LISTA, LUGAR, OFERTAS
from test_leave_time import GoogleFalso
from support import Cenario

HOJE = "2026-11-02"
CHAVE = "chaveTomTomInventada1234"


class TomTomFalso(dict):
    """O Geocoding e o Routing, em /tomtom/ do servidor das lojas falsas: o que chegou e o que responder."""

    def __init__(self, lojas):
        super().__init__(lojas.rotas)
        lojas.rotas = self
        self.pedidos, self.estado, self.certeza, self.resultados = [], None, 0.98, True

    def __eq__(self, other):
        return self is other

    __hash__ = None

    def get(self, caminho, padrao=None):
        return self.responde if caminho.startswith("/tomtom/") else super().get(caminho, padrao)

    def responde(self, p):
        q, caminho = {k: v[0] for k, v in p.query.items()}, urllib.parse.unquote(p.caminho.removeprefix("/tomtom"))
        self.pedidos.append((caminho, q))
        if self.estado:
            return (self.estado, {"formatVersion": "0.0.12", "detailedError": {"code": "x", "message": "x"}})
        return self.lugar() if "/geocode/" in caminho else self.rota(caminho, q)

    def lugar(self):
        achado = {"type": "Point Address", "id": "BR/PAD/p0/1", "score": 9.1, "matchConfidence": {"score": self.certeza},
                  "address": {"streetNumber": "100", "streetName": "Rua das Flores", "municipality": "Exemplópolis", "countryCode": "BR", "freeformAddress": "Rua das Flores, 100, Centro, Exemplópolis"},
                  "position": {"lat": -23.55, "lon": -46.7}}
        return {"summary": {"numResults": 1}, "results": [achado] if self.resultados else []}

    def rota(self, caminho, q):
        pontos = [tuple(round(float(x), 3) for x in p.split(",")) for p in caminho.split("/calculateRoute/")[1].split("/")[0].split(":")]
        m, s = LUGAR.get(pontos[-1], (12340, 2041))
        n = len(pontos) - 2
        ordem = {"optimizedWaypoints": [{"providedIndex": i, "optimizedIndex": n - 1 - i} for i in range(n)]} if q.get("computeBestOrder") else {}
        return dict({"formatVersion": "0.0.12", "routes": [{"summary": {"lengthInMeters": m, "travelTimeInSeconds": s, "trafficDelayInSeconds": 15, "departureTime": "2026-11-02T10:00:00-03:00",
                                                                       "arrivalTime": "2026-11-02T10:34:01-03:00", "noTrafficTravelTimeInSeconds": 1500}}]}, **ordem)

    def rotas(self):
        return [p for p in self.pedidos if "/calculateRoute/" in p[0]]


class Base(Cenario):
    segredos = {"tomtom": {"key": CHAVE}}

    def setUp(self):
        super().setUp()
        self.hoje = HOJE
        self.S.hoje_br = lambda: self.hoje
        from integrations import tomtom
        self.T = tomtom
        self.falso = TomTomFalso(self.lojas)
        self.S.grava_segredos(self.segredos)
        tomtom.forget_refusal()

    def erro(self, dado, texto):
        with self.assertRaisesRegex(self.S.ErroFerramenta, texto) as e:
            self.S.hora_de_sair(dado)
        self.assertNotIn(CHAVE, str(e.exception))


class HoraDeSair(Base):
    def test_o_lugar_e_o_tempo_com_o_transito(self):
        em = time.time() + 7200
        r = self.S.hora_de_sair({"local": "Rua das Flores, 100", "sair_em": em})
        self.assertEqual(r, {"lugar": "Rua das Flores 100", "endereco": "Rua das Flores, 100, Centro, Exemplópolis", "lat": -23.55, "lon": -46.7, "minutos": 35, "sem_transito": 25, "km": 12.3, "credito": "© TomTom"})
        (onde, q), (caminho, p) = self.falso.pedidos
        self.assertEqual((onde, q["countrySet"], q["key"]), ("/search/2/geocode/Rua das Flores, 100.json", "BR", CHAVE))
        self.assertTrue(caminho.startswith("/routing/1/calculateRoute/") and caminho.endswith(":-23.550000,-46.700000/json"), caminho)
        self.assertEqual((p["traffic"], p["travelMode"], p["departAt"]), ("true", "car", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(em))))
        self.S.hora_de_sair({"local": "rua das flores,  100"})
        self.assertEqual([len(self.falso.pedidos), "departAt" in self.falso.pedidos[-1][1]], [4, False])
        self.assertFalse(os.path.exists(self.S.LUGARES_ARQ), "os termos do TomTom não deixam guardar o que ele responde")
        self.assertEqual(self.S.google_quota.state("tomtom_rotas"), {"usadas": 2, "limite": 18000, "restam": 17998, "padrao": 18000, "gratis": 20000})

    def test_o_que_nao_da_certo_diz_o_que_fazer(self):
        self.falso.certeza = 0.3
        self.erro({"local": "Clínica Aurora"}, "não achou este endereço. Escreva o Local com a rua")
        self.falso.certeza, self.falso.resultados = 1, False
        self.erro({"local": "Clínica Aurora"}, "não achou este endereço")
        self.falso.resultados = True
        for estado, diz in ((400, "não achou"), (429, "pediu um tempo"), (503, "não respondeu")):
            self.falso.estado = estado
            with self.subTest(estado=estado):
                self.erro({"local": f"Rua {estado}"}, diz)
        with unittest.mock.patch.object(self.T, "API", "http://127.0.0.1:9"):
            self.erro({"local": "Rua sem rede"}, "não respondeu")
        self.falso.estado = 403
        self.erro({"local": "Rua Nova, 1"}, "recusou a chave")
        n = len(self.falso.pedidos)
        self.erro({"local": "Rua Nova, 1"}, "recusou a chave")
        self.assertEqual(len(self.falso.pedidos), n, "recusada, uma hora sem pedir")
        self.assertIn("recusou a chave", self.S.erro_das_rotas())

    def test_para_antes_do_limite_gratis(self):
        self.S.gravar_json(self.S.COTAS_API, {"tomtom_rota": {"mes": self.S._mes_br(), "usadas": 18000, "limite": 18000, "restam": 0}})
        self.erro({"local": "Rua das Flores, 100"}, "consultas do TomTom chegaram ao limite do mês")
        self.assertEqual(len(self.falso.rotas()), 0)
        self.S.grava_segredos(dict(self.segredos, tomtom_limites={"tomtom_rotas": 19000}))
        self.assertEqual(self.S.hora_de_sair({"local": "Rua das Flores, 100"})["minutos"], 35, "o limite que a pessoa pôs vale no lugar do da tabela")
        self.S.grava_segredos(dict(self.segredos, tomtom_limites={"tomtom_lugares": 1}))
        self.erro({"local": "Rua das Flores, 100"}, "chegaram ao limite do mês")
        self.hoje = "2026-12-01"
        self.assertEqual(self.S.hora_de_sair({"local": "Rua das Flores, 100"})["minutos"], 35, "no mês novo, volta")

    def test_com_as_duas_chaves_o_google_entra_no_que_faltou(self):
        g = GoogleFalso(self.lojas)
        self.S.grava_segredos(dict(self.segredos, google={"key": "chave-google"}))
        self.S.hora_de_sair({"local": "Rua das Flores, 100"})
        self.assertEqual(len(g.rotas), 0, "o TomTom responde primeiro")
        self.falso.resultados = False
        self.assertEqual(self.S.hora_de_sair({"local": "Clínica Aurora"})["lugar"], "Clínica Aurora")
        self.assertEqual((len(g.buscas), len(g.rotas)), (1, 1), "o nome de um lugar, só o Google acha")


class Roteiro(Base):
    def setUp(self):
        super().setUp()
        self.config(lista=LISTA)
        self.S.gravar_json(self.S.OFERTAS, OFERTAS)

    def test_a_melhor_ordem_sem_guardar(self):
        S, cfg = self.S, self.S.ler_config()
        self.assertEqual(S.rotas_lojas(cfg, OFERTAS), {}, "a distância até cada loja fica 30 dias guardada: é só do Google")
        for _ in range(2):
            self.assertEqual(S.rota_roteiro(cfg, OFERTAS, ["aurora", "brisa", "duna"]), {"ordem": ["brisa", "aurora"], "km": 12.3, "min": 34, "credito": "© TomTom"})
        self.assertEqual([q["computeBestOrder"] for _, q in self.falso.pedidos], ["true"] * 2)
        self.assertFalse(os.path.exists(S.ROTAS_ARQ))
        self.assertIn("a melhor ordem: Mercado Cedro › Mercado Brisa › Mercado Aurora, 12,3 km e 34 min, ida e volta, de carro (© TomTom).", S.usar_ferramenta("roteiro", {}, "CorrerIA"))

    def test_sem_resposta_fica_a_linha_reta(self):
        self.falso.estado = 503
        self.assertIsNone(self.S.rota_roteiro(self.S.ler_config(), OFERTAS, ["aurora", "brisa"]))
        self.assertNotIn("melhor ordem", self.S.usar_ferramenta("roteiro", {}, "CorrerIA"))
        self.assertIsNone(self.S.erro_das_rotas(), "só a chave recusada vira aviso")


class AChave(Servidor):
    @classmethod
    def prepara(cls):
        cls.S.gravar_config({"cep": "00000-000", "raio_km": 2, "categorias": ["mercados"], "repor": {"sair": True}, "correria": True})

    def test_guardar_testar_e_apagar(self):
        falso = TomTomFalso(self.lojas)
        self.assertEqual(self.pede("GET", "/api/integracoes")[1]["tomtom"], {"tem_chave": False})
        self.assertEqual(self.pede("PUT", "/api/integracoes", {"tomtom": {"key": f" {CHAVE} "}})[0], 200)
        falso.estado = 403
        r = self.pede("POST", "/api/integracoes/testar", {"servico": "tomtom"})[1]
        self.assertEqual((r["ok"], "recusou a chave" in r["recusada"]), (False, True))
        falso.estado = None
        r = self.pede("POST", "/api/integracoes/testar", {"servico": "tomtom"})[1]
        self.assertEqual((r["ok"], r["msg"]), (True, "Pronta: o tempo de carro vem do TomTom, com o trânsito."))
        st, tudo = self.pede("GET", "/api/integracoes")
        self.assertEqual((tudo["tomtom"]["tem_chave"], tudo["tomtom"]["cota"]["limite"], CHAVE in json.dumps(tudo)), (True, 18000, False), "a chave não volta")
        with open(self.S.INTEGRACAO_ARQ, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["sair"], "/api/integracao/sair", "o CronologIA já pode pedir, sem a chave do Google")
        nomes = [x["nome"] for x in json.loads(self.S.usar_ferramenta("cotas", {}, "CorrerIA"))["apis"]]
        self.assertEqual(nomes, ["TomTom (Caminho de carro)", "TomTom (Achar endereços)"])
        self.assertNotIn("lugares", tudo["tomtom"])
        self.assertEqual([(x["id"], x["nome"], x["limite"]) for x in tudo["tomtom"]["limites"]], [("tomtom_rotas", "Caminho de carro", 18000), ("tomtom_lugares", "Achar endereços", 18000)])
        st, d = self.pede("PUT", "/api/integracoes", {"tomtom_limites": {"tomtom_rotas": 500}})
        self.assertEqual((st, d["tomtom"]["limites"][0]["limite"], d["tomtom"]["limites"][0]["proprio"]), (200, 500, 500))
        self.assertEqual(self.pede("PUT", "/api/integracoes", {"tomtom_limites": {"lojas": 5}}), (400, {"erro": "Não entendi o limite."}), "cada cartão com os dele")
        self.assertTrue(self.S.mexe_nas_chaves({"tomtom_limites": {"tomtom_rotas": 1}}), "só quem administra")
        self.pede("PUT", "/api/integracoes", {"tomtom": None})
        self.assertEqual(self.pede("GET", "/api/integracoes")[1]["tomtom"], {"tem_chave": False})
        self.assertEqual(self.pede("POST", "/api/integracoes/testar", {"servico": "tomtom"})[1]["msg"], "Falta a chave do TomTom.")
