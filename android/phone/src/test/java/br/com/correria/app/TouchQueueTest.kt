package br.com.correria.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.IOException

class TouchQueueTest {
    private var saved = ""
    private var now = 1_000_000L
    private var site: (Touch) -> TouchReply = { TouchReply.Say(it.code) }
    private val sent = mutableListOf<Pair<String, Long>>()
    private fun queue() = TouchQueue({ saved }, { saved = it }, { touch, age ->
        sent += touch.code to age
        site(touch)
    }, { now })

    @Test
    fun `com internet, vai na hora e sai da fila`() {
        val q = queue()
        val touch = q.add("a", "ana")
        assertEquals(TouchReply.Say("a"), q.flush("ana", touch.id))
        assertEquals(listOf("a" to 0L), sent)
        assertTrue(q.isEmpty())
        assertEquals("nada na fila", TouchReply.Done, q.flush("ana"))
    }

    @Test
    fun `sem internet, espera com a hora do toque e vai uma vez só, na ordem`() {
        site = { throw IOException("sem rede") }
        val first = queue().add("a", "ana")
        assertEquals(TouchReply.Later, queue().flush("ana", first.id))
        now += 60_000
        queue().add("b", "ana")
        assertEquals("o primeiro não foi: o segundo nem tenta", TouchReply.Later, queue().flush("ana"))
        assertEquals(listOf("a" to 0L, "a" to 60_000L), sent)
        site = { TouchReply.Say(it.id) }
        sent.clear()
        now += 60_000
        assertEquals("a resposta é a do toque pedido", TouchReply.Say(first.id), queue().flush("ana", first.id))
        assertEquals("o aplicativo fechou e abriu no meio", listOf("a" to 120_000L, "b" to 60_000L), sent)
        assertEquals(TouchReply.Done, queue().flush("ana"))
        assertEquals(2, sent.size)
    }

    @Test
    fun `a resposta perdida manda de novo com o mesmo número`() {
        val ids = mutableListOf<String>()
        site = {
            ids += it.id
            if (ids.size == 1) throw IOException("caiu depois de mandar") else TouchReply.Done
        }
        val q = queue()
        q.add("a", "ana")
        q.flush("ana")
        q.flush("ana")
        assertEquals(2, ids.size)
        assertEquals(1, ids.toSet().size)
    }

    @Test
    fun `sem a sessão espera, o de outra pessoa e o velho demais saem`() {
        site = { TouchReply.SignIn }
        val q = queue()
        q.add("a", "ana")
        assertEquals(TouchReply.SignIn, q.flush("ana"))
        assertEquals("outra pessoa entrou neste celular", TouchReply.Done, q.flush("beto"))
        assertTrue(q.isEmpty())
        q.add("b", "beto")
        now += TouchQueue.MAX_AGE + 1
        assertEquals(TouchReply.Done, q.flush("beto"))
        assertTrue(q.isEmpty())
        assertEquals(listOf("a" to 0L), sent)
    }

    @Test
    fun `o relógio que voltou, o guardado estragado e a fila cheia`() {
        val q = queue()
        q.add("a", "")
        now -= 5_000
        q.flush("")
        assertEquals(listOf("a" to 0L), sent)
        saved = "torto\n\nx y z w\n" + Touch("n1", "c", 5, "ana").line()
        assertEquals(Touch("n1", "c", 5, "ana"), Touch.parse(saved.lines().last()))
        q.remove("n1")
        assertTrue(q.isEmpty())
        repeat(TouchQueue.MAX + 5) { q.add("$it", "ana") }
        assertEquals(TouchQueue.MAX, saved.lines().size)
        assertEquals("os mais novos ficam", "${TouchQueue.MAX + 4}", Touch.parse(saved.lines().last())?.code)
    }

    @Test
    fun `o que o site responde`() {
        fun reply(status: Int, title: String = "", phrase: String = "", place: String = "", nobody: Boolean = false) = TouchReply.from(status, title, phrase, place, nobody)
        assertEquals(TouchReply.Say("💊 Dipirona · Tomado: a dose das 08:00."), reply(200, "💊 Dipirona", "Tomado: a dose das 08:00."))
        assertEquals(TouchReply.Open("/correria/inventaria/comodo/sala"), reply(200, place = "/correria/inventaria/comodo/sala"))
        assertEquals("só um lugar do site", TouchReply.Done, reply(200, place = "https://fora.exemplo/correria"))
        assertEquals(TouchReply.Say(TouchReply.NO_OWNER), reply(200, nobody = true))
        assertEquals("o que chegou de novo", TouchReply.Done, reply(200))
        assertEquals(TouchReply.SignIn, reply(401))
        assertEquals(TouchReply.Done, reply(409))
        for (s in listOf(429, 500, 502, 503)) assertEquals(TouchReply.Later, reply(s))
        for (s in listOf(400, 403, 404)) assertEquals("um site de antes", TouchReply.Say(TouchReply.REFUSED), reply(s))
    }
}
