package br.com.correria.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.IOException

/** Uma etiqueta de mentira: o que já está nela, se aceita gravação e o que foi gravado. */
private class FakeChip(
    override val content: TagContent? = null,
    override val writable: Boolean = true,
    override val capacity: Int = 137, // a NTAG213, a menor das comuns
    override val id: String = "04a1b2",
    private val leaves: Boolean = false,
) : TagChip {
    var written: String? = null

    override fun write(code: String) {
        if (leaves) throw IOException("saiu")
        written = code
    }
}

class TagLinkerTest {
    private val code = "etiqueta-de-teste-000a"
    private fun ours(c: String = code) = TagContent(TagCode.MIME, c.toByteArray())
    private val other = TagContent("text/plain", "oi".toByteArray())

    @Test
    fun `o código é sorteado, cabe na etiqueta e volta igual`() {
        val codes = List(200) { TagCode.create() }
        assertEquals(200, codes.toSet().size)
        for (c in codes) assertEquals(c, TagCode.from(TagCode.MIME, c.toByteArray()))
        assertTrue(TagCode.size < 137)
    }

    @Test
    fun `a de outro tipo ou de tamanho estranho não é nossa`() {
        assertNull(TagCode.from("text/plain", code.toByteArray()))
        for (c in listOf("", "x", code + "x", code.dropLast(1), code.dropLast(1) + " ", code.dropLast(2) + "é", "https://casa.exemplo/x")) assertNull(c, TagCode.from(TagCode.MIME, c.toByteArray()))
        assertNull(TagCode.from(TagCode.MIME, ByteArray(100_000)))
    }

    @Test
    fun `a etiqueta em branco sai gravada só com o código`() {
        val chip = FakeChip()
        val answer = TagLinker.link(chip) as TagAnswer.Ready
        assertEquals(answer.code, chip.written)
        assertEquals(answer.code, TagCode.from(TagCode.MIME, answer.code.toByteArray()))
    }

    @Test
    fun `a nossa que a tela já usa fica como está, e a de outro módulo ganha um código novo`() {
        val known = FakeChip(ours())
        assertEquals(TagAnswer.Ready(code), TagLinker.link(known, setOf(code)))
        assertNull(known.written)
        val fromOther = FakeChip(ours())
        val answer = TagLinker.link(fromOther, setOf("etiqueta-de-teste-000b")) as TagAnswer.Ready
        assertNotEquals(code, answer.code)
        assertEquals(answer.code, fromOther.written)
        assertEquals("a protegida contra gravação serve com o código que tem", TagAnswer.Ready(code), TagLinker.link(FakeChip(ours(), writable = false)))
    }

    @Test
    fun `a que tem outra coisa só é gravada depois de a pessoa aceitar, e só ela`() {
        val chip = FakeChip(other)
        assertEquals(TagAnswer.Taken("04a1b2"), TagLinker.link(chip))
        assertEquals("aceitou para outra etiqueta", TagAnswer.Taken("04a1b2"), TagLinker.link(chip, replace = "04ffff"))
        assertEquals("sem número, não dá para saber se é a mesma", TagAnswer.Taken(""), TagLinker.link(FakeChip(other, id = "")))
        assertNull(chip.written)
        assertEquals(chip.also { TagLinker.link(it, replace = "04a1b2") }.written?.length, 22)
    }

    @Test
    fun `a que não aceita gravação, a pequena demais e a que saiu antes da hora`() {
        for (chip in listOf(FakeChip(writable = false), FakeChip(other, writable = false), FakeChip(capacity = 40))) assertEquals(TagAnswer.Failed(TagLinker.NOT_WRITABLE), TagLinker.link(chip))
        assertEquals(TagAnswer.Failed(TagLinker.MOVED), TagLinker.link(FakeChip(leaves = true)))
    }
}
