package br.com.correria.app

import android.content.Context
import android.content.SharedPreferences
import kotlin.properties.ReadWriteProperty
import kotlin.reflect.KProperty

/** O que o aplicativo guarda neste celular, na área que só ele abre e fora do backup do Android. */
class Guarda(ctx: Context) {
    private val p: SharedPreferences = ctx.applicationContext.getSharedPreferences("correria", Context.MODE_PRIVATE)

    var endereco by texto() // a origem do site
    var pessoa by texto() // o login de quem escolheu o que os apps usam
    var marca by texto() // o nome deste celular para o site: sorteado, e o mesmo até trocar de endereço
    var saiu by chave() // a pessoa saiu do site de propósito
    var comHA by chave() // o site está ligado a um Home Assistant
    var baseHA by chave() // a base da casa é o Home Assistant: quem diz onde cada pessoa está é o aplicativo dele
    var pediuEntrar by chave() // o aviso «Entre de novo» já apareceu

    // os avisos
    var avisos by chave()
    var registro by texto() // o nome deste registro no distribuidor
    var chaveDoSite by texto()
    var entrega by texto() // para onde o site manda os avisos deste celular
    var publica by texto()
    var privada by texto()
    var segredo by texto()

    // o que os apps usam
    var conta by lista()
    var bancos by lista()
    var compras by texto() // os avisos do banco que o site não recebeu: [{pacote, titulo, texto, em}]
    var ultimaCompra by hora()
    var ultimoApp by hora()
    var contou by chave() // o site sabe de alguma coisa deste celular

    // as etiquetas de encostar
    var touches by texto() // os toques que o site não recebeu (TouchQueue.kt)
    var places by lista() // os códigos que abrem um lugar

    fun limpar() = p.edit().clear().commit()

    private fun texto() = campo({ p.getString(it, "").orEmpty() }, { e, n, v -> e.putString(n, v) })
    private fun chave() = campo({ p.getBoolean(it, false) }, { e, n, v -> e.putBoolean(n, v) })
    private fun hora() = campo({ p.getLong(it, 0) }, { e, n, v -> e.putLong(n, v) })
    private fun lista() = campo<Set<String>>({ p.getStringSet(it, emptySet()).orEmpty().toSet() }, { e, n, v -> e.putStringSet(n, v) })

    private fun <T> campo(ler: (String) -> T, gravar: (SharedPreferences.Editor, String, T) -> Unit) = object : ReadWriteProperty<Guarda, T> {
        override fun getValue(thisRef: Guarda, property: KProperty<*>): T = ler(property.name)
        override fun setValue(thisRef: Guarda, property: KProperty<*>, value: T) = p.edit().also { gravar(it, property.name, value) }.apply()
    }
}
