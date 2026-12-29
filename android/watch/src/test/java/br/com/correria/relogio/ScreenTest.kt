package br.com.correria.relogio

import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate
import java.time.LocalDateTime
import java.time.ZoneId

class ScreenTest {
    private val day = "2026-11-02"
    private fun todayJson() = JSONObject("""{"titulo":"Hoje, segunda 02/11","dia":"$day","chegou":5,"avisos":["O ResolvIA não respondeu."],"vazio":"","grupos":[{"titulo":"Remédios","itens":[
        {"id":"","nome":"Dentista","detalhe":"15:00","feito":false,"tom":"","pode":false,"volta":false},
        {"id":"c|1","nome":"Colírio","detalhe":"20:00","feito":false,"tom":"atrasado","pode":true,"volta":true},
        {"id":"c|2","nome":"Café","detalhe":"","feito":true,"tom":"","pode":false,"volta":false},
        {"id":"c|3","nome":"Sem volta","detalhe":"","feito":false,"tom":"","pode":true,"volta":false}]}]}""")

    private fun items(queue: JSONArray = JSONArray(), route: String = TODAY) = Screen.parse(todayJson(), queue, route).groups[0].items
    private fun JSONArray.add(id: String, isDone: Boolean, route: String = TODAY, day: String = this@ScreenTest.day) = TapQueue.add(this, route, id, isDone, day)

    @Test
    fun `a tela como veio`() {
        val t = Screen.parse(todayJson(), JSONArray(), TODAY)
        assertEquals(listOf("Hoje, segunda 02/11", day, 5L, listOf("O ResolvIA não respondeu."), ""), listOf(t.title, t.day, t.receivedAt, t.notices, t.emptyText))
        assertEquals(listOf("Dentista false false", "Colírio false true", "Café true false", "Sem volta false true"), t.groups[0].items.map { "${it.name} ${it.isDone} ${it.canTap}" })
        assertEquals(listOf(false, true, false, false), t.groups[0].items.map { it.isAlert })
        assertTrue(Screen.parse(JSONObject(), JSONArray(), TODAY).groups.isEmpty())
    }

    @Test
    fun `o toque que espera a rede aparece por cima, só no dia e na lista dele`() {
        val i = items(JSONArray().add("c|1", true))[1]
        assertTrue(i.isDone && i.canTap && !i.isWaiting)
        assertTrue("só diz que espera quando não foi", Screen.parse(todayJson(), JSONArray().add("c|1", true), TODAY, isStalled = true).groups[0].items[1].isWaiting)
        assertFalse(items(JSONArray().add("c|1", true, SHOPPING))[1].isDone)
        assertFalse(items(JSONArray().add("c|1", true, day = "2026-11-01"))[1].isDone)
        assertFalse("o app não deixa voltar atrás", items(JSONArray().add("c|3", true))[3].canTap)
    }

    @Test
    fun `um item tem um toque só, o último`() {
        val f = JSONArray().add("c|1", true).add("c|2", true).add("c|1", false)
        assertEquals(listOf("c|2 true", "c|1 false"), Screen.objects(f).map { "${it.optString("id")} ${it.optBoolean("feito")}" })
        assertEquals(3, f.add("c|1", true, SHOPPING).length())
    }

    @Test
    fun `o que o site respondeu sai da fila, e o toque de depois fica`() {
        val sent = JSONArray().add("c|1", true)
        assertEquals(0, TapQueue.remove(sent, sent.getJSONObject(0)).length())
        val other = sent.add("c|1", false)
        assertEquals(1, TapQueue.remove(other, sent.getJSONObject(0)).length())
        assertEquals("a fila guardada e lida de novo é a mesma", 0, TapQueue.remove(JSONArray(sent.toString()), sent.getJSONObject(0)).length())
    }

    @Test
    fun `o que chegou ao site muda a tela guardada`() {
        val before = todayJson()
        val t = Screen.mark(before, "c|1", true)
        val i = Screen.parse(t, JSONArray(), TODAY).groups[0].items[1]
        assertTrue(i.isDone && i.canTap && !i.isWaiting && !i.isAlert)
        assertEquals("a de antes não muda", todayJson().toString(), before.toString())
        assertFalse(Screen.parse(Screen.mark(before, "c|3", true), JSONArray(), TODAY).groups[0].items[3].canTap)
        assertTrue(Screen.parse(Screen.mark(t, "c|1", false), JSONArray(), TODAY).groups[0].items[1].canTap)
        assertEquals("o que já está assim fica", todayJson().toString(), Screen.mark(before, "c|2", true).toString())
    }

    @Test
    fun `de quando é o que está na tela`() {
        val zone = ZoneId.of("America/Sao_Paulo")
        val ms = LocalDateTime.of(2026, 11, 2, 14, 5).atZone(zone).toInstant().toEpochMilli()
        assertEquals("das 14:05", ChecklistActivity.timeLabel(ms, LocalDate.of(2026, 11, 2), zone))
        assertEquals("de 02/11 às 14:05", ChecklistActivity.timeLabel(ms, LocalDate.of(2026, 11, 3), zone))
    }
}
