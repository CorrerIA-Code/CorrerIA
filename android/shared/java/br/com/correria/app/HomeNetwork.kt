package br.com.correria.app

import android.Manifest
import android.annotation.SuppressLint
import android.content.Context
import android.content.pm.PackageManager
import android.net.ConnectivityManager
import android.net.IpPrefix
import android.net.Uri
import android.os.Build
import java.net.Inet6Address
import java.net.InetAddress

/** O site na rede da casa: do Android 17 em diante, o aplicativo só chega até ele depois que a pessoa permite os Dispositivos por perto. */
object HomeNetwork {
    @SuppressLint("InlinedApi") // o nome não existe antes do Android 17, e lá ninguém o pede
    const val PERMISSION = Manifest.permission.ACCESS_LOCAL_NETWORK

    /** Nada barra a rede da casa: o Android é mais velho, ou a pessoa já permitiu. */
    fun isOpen(ctx: Context): Boolean = Build.VERSION.SDK_INT < 37 || ctx.checkSelfPermission(PERMISSION) == PackageManager.PERMISSION_GRANTED

    /** O Android barra este site? Sem a permissão, a ligação não dá erro: fica parada até o tempo acabar. Pergunta o endereço à rede, e por isso nunca na tela. */
    fun isBlocked(ctx: Context, origin: String): Boolean {
        if (Build.VERSION.SDK_INT < 37 || isOpen(ctx)) return false
        val host = Uri.parse(origin).host ?: return false
        if (host.endsWith(".local")) return true // sem a permissão, nem o nome se acha
        val cm = ctx.getSystemService(ConnectivityManager::class.java)
        val nearby = cm.getLinkProperties(cm.activeNetwork)?.linkAddresses.orEmpty().filter { it.address is Inet6Address }.map { IpPrefix(it.address, it.prefixLength) }
        return runCatching { InetAddress.getAllByName(host).any { a -> isPrivate(a) || nearby.any { it.contains(a) } } }.getOrDefault(false) // sem internet, o nome não se acha
    }

    /** As faixas que só existem dentro de uma casa. No IPv6 não há uma: vale o começo do endereço do próprio aparelho (nearby). */
    fun isPrivate(a: InetAddress): Boolean = a.isSiteLocalAddress || a.isLinkLocalAddress || a.address.let { it.size == 4 && it[0] == 100.toByte() && it[1].toInt() and 0xC0 == 64 }
}
