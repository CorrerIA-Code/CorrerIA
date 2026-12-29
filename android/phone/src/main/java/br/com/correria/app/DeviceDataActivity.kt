package br.com.correria.app

import android.Manifest
import android.annotation.SuppressLint
import android.app.Activity
import android.content.ActivityNotFoundException
import android.content.ComponentName
import android.content.Intent
import android.graphics.drawable.Drawable
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import android.view.Gravity
import android.view.View
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.LinearLayout
import android.window.OnBackInvokedDispatcher

/** O que os apps usam deste celular: uma chave para cada coisa, com para que serve. Tudo nasce desligado. */
class DeviceDataActivity : Activity() {
    private lateinit var ui: ViewKit
    private lateinit var root: FrameLayout
    private var waiting: Item? = null // a pessoa foi à tela do Android permitir este
    private var showingBanks = false // na lista dos bancos
    private val problems = mutableMapOf<Item, String>()

    override fun onCreate(saved: Bundle?) {
        super.onCreate(saved)
        if (Store(this).address.isEmpty()) { // o atalho do ícone, antes de escrever o endereço
            startActivity(Intent(this, MainActivity::class.java))
            return finish()
        }
        ui = ViewKit(this)
        root = FrameLayout(this)
        setContentView(root)
        ui.keepOffBars(root)
        waiting = saved?.getString("waiting")?.let(Item::valueOf)
        showingBanks = saved?.getBoolean("banks") == true
        if (Build.VERSION.SDK_INT >= 33) onBackInvokedDispatcher.registerOnBackInvokedCallback(OnBackInvokedDispatcher.PRIORITY_DEFAULT, ::goBack)
    }

    override fun onSaveInstanceState(d: Bundle) {
        super.onSaveInstanceState(d)
        d.putString("waiting", waiting?.name)
        d.putBoolean("banks", showingBanks)
    }

    @SuppressLint("GestureBackNavigation") // do Android 13 em diante, quem atende é o registerOnBackInvokedCallback
    @Deprecated("Até o Android 12")
    override fun onBackPressed() = goBack()

    private fun goBack() {
        if (!showingBanks) return finish()
        showingBanks = false
        render()
    }

    override fun onResume() {
        super.onResume()
        if (isFinishing) return
        waiting?.let {
            waiting = null
            if (DeviceData.isAllowed(this, it)) turnOn(it) else problems[it] = RESTRICTED
        }
        render()
    }

    private fun render() = ScreenReader.keepPlace(root) {
        val scrolled = root.getChildAt(0)?.scrollY ?: 0
        root.removeAllViews()
        root.addView(if (showingBanks) bankList() else itemList())
        root.getChildAt(0).run { post { scrollTo(0, scrolled) } }
    }

    private fun header(title: String) = LinearLayout(this).apply {
        gravity = Gravity.CENTER_VERTICAL
        addView(ui.backButton(::goBack))
        addView(ui.title(title, 30f).apply { layoutParams = LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f).apply { marginStart = ui.dp(12) } })
    }

    private fun itemList(): View {
        val content = ui.column(header(getString(R.string.what_modules_use)), ui.text("Só sai deste celular o que você ligar aqui, e só para o seu site.", 16f), gap = 14)
        if (Store(this).hasHomeAssistant && DeviceData.hasHomeAssistantApp(this)) ui.append(content, ui.text("O aplicativo do Home Assistant também está neste celular. Deixe desligado aqui o que ele já conta.", 16f), 8)
        val enabled = DeviceData.enabled(this)
        val baseInHomeAssistant = Store(this).baseInHomeAssistant // onde cada um está vem do Home Assistant, e daqui não chegaria aos apps
        for (i in Item.entries) if (i != Item.LOCATION || !baseInHomeAssistant) ui.append(content, card(i, i in enabled), 18)
        if (baseInHomeAssistant) ui.append(content, ui.text("A localização vem do aplicativo do Home Assistant.", 16f), 18)
        return ui.page(content)
    }

    private fun card(i: Item, isOn: Boolean): View {
        val toggle = ui.toggle(i.label, isOn).apply { setOnClickListener { if (isChecked) enable(i) else disable(i) } }
        val row = LinearLayout(this).apply {
            gravity = Gravity.CENTER_VERTICAL
            addView(ui.iconBadge(i.icon))
            addView(ui.text(i.label, 17f, R.color.text, 600).apply { layoutParams = LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f).apply { marginStart = ui.dp(12); marginEnd = ui.dp(12) } })
            addView(toggle)
        }
        val card = ui.card(row, ui.text(i.description), gap = 10)
        val error = problems[i] ?: if (isOn && !DeviceData.isAllowed(this, i)) "O Android tirou a permissão. Desligue e ligue de novo." else ""
        if (error.isNotEmpty()) ui.append(card, ui.text(error, 15f, R.color.danger), 12)
        if (problems[i] == RESTRICTED || problems[i] == DENIED) ui.append(card, ui.button("Informações do app", R.drawable.ic_info, onTap = ::openAppInfo), 12)
        if (i == Item.LOCATION && isOn && error.isEmpty() && !DeviceData.hasPermission(this, Manifest.permission.ACCESS_BACKGROUND_LOCATION)) {
            ui.append(card, ui.text("Com o aplicativo fechado, a localização para. Escolha «Permitir o tempo todo».", 15f, R.color.danger), 12)
            ui.append(card, ui.button("Permitir o tempo todo", R.drawable.ic_place) { requestPermissions(arrayOf(Manifest.permission.ACCESS_BACKGROUND_LOCATION), ALWAYS) }, 12)
        }
        if (i == Item.PURCHASES && isOn && error.isEmpty()) {
            val n = Store(this).banks.size
            if (n == 0) ui.append(card, ui.text("Escolha pelo menos um banco.", 15f, R.color.danger), 12)
            ui.append(card, ui.button(if (n == 0) "Escolher os bancos" else "Escolher os bancos · $n", R.drawable.ic_card) {
                showingBanks = true
                render()
            }, 12)
        }
        return card
    }

    // ---- ligar e desligar
    private fun enable(i: Item) {
        problems.clear()
        when {
            i == Item.HEALTH && Build.VERSION.SDK_INT < 34 -> problems[i] = "Precisa do Android 14 ou mais novo."
            i == Item.LOCATION && !DeviceData.hasPermission(this, Manifest.permission.ACCESS_FINE_LOCATION) -> return requestPermissions(arrayOf(Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION), i.ordinal)
            i == Item.HEALTH && Build.VERSION.SDK_INT >= 34 && !DeviceData.isAllowed(this, i) -> return requestPermissions((HealthData.READ_PERMISSIONS + HealthData.BACKGROUND_PERMISSION).toTypedArray(), i.ordinal)
            DeviceData.isAllowed(this, i) -> turnOn(i)
            i == Item.PURCHASES -> return askInSettings(i, Intent(Settings.ACTION_NOTIFICATION_LISTENER_DETAIL_SETTINGS).putExtra(Settings.EXTRA_NOTIFICATION_LISTENER_COMPONENT_NAME, ComponentName(this, Bancos::class.java).flattenToString()))
            i == Item.APPS -> return askInSettings(i, Intent(Settings.ACTION_USAGE_ACCESS_SETTINGS, Uri.fromParts("package", packageName, null)))
        }
        render()
    }

    private fun turnOn(i: Item) {
        problems.remove(i)
        DeviceData.enable(this, i)
    }

    private fun disable(i: Item) {
        problems.clear()
        DeviceData.disable(this, i)
        render()
    }

    /** Estas duas permissões ficam numa tela do Android: a pessoa vai lá e volta. */
    private fun askInSettings(i: Item, settings: Intent) {
        waiting = i
        try {
            startActivity(settings)
        } catch (_: ActivityNotFoundException) {
            startActivity(Intent(if (i == Item.APPS) Settings.ACTION_USAGE_ACCESS_SETTINGS else Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS))
        }
    }

    private fun openAppInfo() = startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", packageName, null)))

    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<String>, results: IntArray) {
        if (requestCode == ALWAYS) DeviceData.trackLocation(this)
        else Item.entries.getOrNull(requestCode)?.let {
            if (DeviceData.isAllowed(this, it)) {
                turnOn(it)
                if (it == Item.LOCATION && !DeviceData.hasPermission(this, Manifest.permission.ACCESS_BACKGROUND_LOCATION)) requestPermissions(arrayOf(Manifest.permission.ACCESS_BACKGROUND_LOCATION), ALWAYS)
            } else problems[it] = DENIED
        }
        render()
    }

    // ---- os bancos
    private class App(val packageName: String, val label: String, val icon: Drawable)

    private fun bankList(): View {
        val content = ui.column(header("Os bancos"), ui.text("O CorrerIA lê só os avisos dos aplicativos marcados.", 16f), gap = 14)
        ioExecutor.execute {
            val pm = packageManager
            val chosen = Store(this).banks
            val apps = pm.queryIntentActivities(Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER), 0).map { it.activityInfo.applicationInfo }
                .distinctBy { it.packageName }.filter { it.packageName != packageName }.map { App(it.packageName, it.loadLabel(pm).toString(), it.loadIcon(pm)) }
                .sortedWith(compareBy({ it.packageName !in chosen }, { it.label.lowercase() }))
            runOnUiThread { if (showingBanks && !isDestroyed) for (a in apps) ui.append(content, appRow(a, a.packageName in chosen), 8) }
        }
        return ui.page(content)
    }

    private fun appRow(a: App, wasChosen: Boolean): View = LinearLayout(this).apply {
        var isChosen = wasChosen
        gravity = Gravity.CENTER_VERTICAL
        minimumHeight = ui.dp(56)
        setPadding(ui.dp(12), ui.dp(8), ui.dp(12), ui.dp(8))
        addView(ImageView(context).apply {
            setImageDrawable(a.icon)
            layoutParams = LinearLayout.LayoutParams(ui.dp(28), ui.dp(28))
            importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
        })
        addView(ui.text(a.label, 16f, R.color.text, 500).apply { layoutParams = LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f).apply { marginStart = ui.dp(10); marginEnd = ui.dp(10) } })
        val checkMark = ui.icon(R.drawable.ic_check, R.color.brand_text)
        addView(checkMark)
        fun repaint() {
            background = if (isChosen) ui.box(ui.colorOf(R.color.brand) and 0x00FFFFFF or 0x33000000, ui.colorOf(R.color.brand)) else ui.box(ui.colorOf(R.color.card), ui.colorOf(R.color.border))
            checkMark.visibility = if (isChosen) View.VISIBLE else View.INVISIBLE
            isSelected = isChosen
        }
        ui.asButton(this, a.label)
        setOnClickListener {
            isChosen = !isChosen
            val store = Store(this@DeviceDataActivity)
            store.banks = if (isChosen) store.banks + a.packageName else store.banks - a.packageName
            repaint()
        }
        repaint()
    }

    private companion object {
        const val ALWAYS = 100
        const val DENIED = "O Android não deixou. Abra as Informações do app, toque em Permissões e permita."
        const val RESTRICTED = "O Android não deixou. Se ele falou em configuração restrita, abra as Informações do app, toque nos três pontos do alto e em «Permitir configurações restritas». Depois ligue aqui de novo."
    }
}
