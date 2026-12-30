package br.com.correria.app

import android.content.Context
import android.content.SharedPreferences
import kotlin.properties.ReadWriteProperty
import kotlin.reflect.KProperty

/**
 * O que o aplicativo guarda neste celular, na área que só ele abre e fora do backup do Android. A chave de cada campo já está gravada no celular de quem
 * instalou: não muda, mesmo que o nome do campo mude.
 */
class Store(ctx: Context) {
    private val prefs: SharedPreferences = ctx.applicationContext.getSharedPreferences("correria", Context.MODE_PRIVATE)

    var address by text("endereco") // a origem do site
    var person by text("pessoa") // o login de quem escolheu o que os apps usam
    var deviceId by text("marca") // o nome deste celular para o site: sorteado, e o mesmo até trocar de endereço
    var signedOut by flag("saiu") // a pessoa saiu do site de propósito
    var hasHomeAssistant by flag("comHA") // o site está ligado a um Home Assistant
    var baseInHomeAssistant by flag("baseHA") // a base da casa é o Home Assistant: quem diz onde cada pessoa está é o aplicativo dele
    var askedSignIn by flag("pediuEntrar") // o aviso «Entre de novo» já apareceu
    var askedHomeNetwork by flag("askedHomeNetwork") // e o da permissão para a rede da casa também

    // os avisos
    var noticesEnabled by flag("avisos")
    var registration by text("registro") // o nome deste registro no distribuidor
    var siteKey by text("chaveDoSite")
    var endpoint by text("entrega") // para onde o site manda os avisos deste celular
    var publicKey by text("publica")
    var privateKey by text("privada")
    var secret by text("segredo")

    // o que os apps usam
    var reported by textSet("conta")
    var banks by textSet("bancos")
    var purchases by text("compras") // os avisos do banco que o site não recebeu: [{pacote, titulo, texto, em}]
    var lastPurchase by time("ultimaCompra")
    var lastAppUse by time("ultimoApp")
    var hasReported by flag("contou") // o site sabe de alguma coisa deste celular

    // as etiquetas de encostar
    var touches by text("touches") // os toques que o site não recebeu (TouchQueue.kt)
    var places by textSet("places") // os códigos que abrem um lugar

    fun clear() = prefs.edit().clear().commit()

    private fun text(key: String) = field({ prefs.getString(key, "").orEmpty() }, { e, v -> e.putString(key, v) })
    private fun flag(key: String) = field({ prefs.getBoolean(key, false) }, { e, v -> e.putBoolean(key, v) })
    private fun time(key: String) = field({ prefs.getLong(key, 0) }, { e, v -> e.putLong(key, v) })
    private fun textSet(key: String) = field<Set<String>>({ prefs.getStringSet(key, emptySet()).orEmpty().toSet() }, { e, v -> e.putStringSet(key, v) })

    private fun <T> field(read: () -> T, write: (SharedPreferences.Editor, T) -> Unit) = object : ReadWriteProperty<Store, T> {
        override fun getValue(thisRef: Store, property: KProperty<*>): T = read()
        override fun setValue(thisRef: Store, property: KProperty<*>, value: T) = prefs.edit().also { write(it, value) }.apply()
    }
}
