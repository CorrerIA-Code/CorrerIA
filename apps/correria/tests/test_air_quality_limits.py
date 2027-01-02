"""A qualidade do ar, no limite: de quanto em quanto tempo pergunta, até quando vale a última leitura e o que vai para o registro. Sem rede."""
import unittest
import unittest.mock as mock

from integrations import air_quality as A

HOME = {"attributes": {"latitude": -19.9, "longitude": -43.9}}


class TheReading(unittest.TestCase):
    def setUp(self):
        self.time, self.logs, self.asked, self.reply, self.threads = [100_000.0], [], [], 61, []
        for where, name, new in ((A, "time", mock.Mock(time=lambda: self.time[0])), (A, "fetch", self.fetch), (A, "threading", mock.Mock(Lock=mock.MagicMock, Thread=self.thread))):
            p = mock.patch.object(where, name, new)
            p.start()
            self.addCleanup(p.stop)
        self.a = A.AirQuality(lambda path: HOME, lambda: True, lambda *a: self.logs.append(" ".join(map(str, a))))

    def fetch(self, *place):
        self.asked.append(place)
        if isinstance(self.reply, Exception):
            raise self.reply
        return A.describe(self.reply)

    def thread(self, target, daemon):
        t = mock.Mock(alive=True, target=target)
        t.is_alive = lambda: t.alive
        self.threads.append(t)
        return t

    def test_the_last_reading_for_three_hours(self):
        """Sem resposta, a última leitura vale 3 horas; o mesmo erro vai ao registro uma vez, e outro, de novo."""
        self.assertEqual(self.a.now(wait=True)["indice"], 61)
        self.reply = A.AirError("sem resposta")
        for after, says in ((10_799, 61), (10_800, None)):
            self.time[0] = 100_000.0 + after
            got = self.a.now(wait=True)
            self.assertEqual(got and got["indice"], says)
        self.assertEqual(len(self.logs), 1)
        self.time[0] += 600
        self.reply = A.AirError("o limite")
        self.a.now(wait=True)
        self.assertEqual([t.split(": ")[1] for t in self.logs], ["sem resposta", "o limite"])

    def test_when_it_asks_again(self):
        """Uma pergunta por hora e uma só de cada vez; depois de um erro, a cada 10 minutos."""
        self.a.now(wait=True)
        for after, started in ((3599, 0), (3600, 1), (3601, 1)):
            self.time[0] = 100_000.0 + after
            self.a.now()
            self.assertEqual(len(self.threads), started, after)
        self.threads[0].alive = False
        self.reply = A.AirError("sem resposta")
        self.threads[0].target()
        for after, started in ((599, 1), (600, 2)):
            self.time[0] = 103_601.0 + after
            self.a.now()
            self.assertEqual(len(self.threads), started, after)

    def test_how_much_it_reads(self):
        self.assertEqual(A.MAX_BYTES, 65536)
