plugins {
    id("com.android.application")
}

android {
    namespace = "br.com.correria.app"
    compileSdk {
        version = release(37)
    }
    defaultConfig {
        applicationId = "br.com.correria.app"
        minSdk = 31
        targetSdk = 36
        versionCode = (System.getenv("GITHUB_RUN_NUMBER") ?: "1").toInt()
        versionName = "1.0.$versionCode"
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }
    buildTypes {
        release {
            isMinifyEnabled = false
            signingConfig = signingConfigs.getByName("debug") // a ação do GitHub assina de novo, com a chave do dono (android/README.md)
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    sourceSets.named("main") {
        kotlin.directories += "../shared/java" // o que o relógio também usa
        res.directories += "../shared/res"
    }
    sourceSets.named("androidTest") { kotlin.directories += "../shared/androidTest/java" }
    androidResources {
        ignoreAssetsPattern = "!.git:!.ds_store:!thumbs.db" // sem isto, uma pasta da demonstração que começa com _ ficaria de fora
    }
    lint {
        abortOnError = true
        disable += "OldTargetApi" // 36 de propósito: do 37 em diante, o Android 17 pede uma permissão a mais para falar com um site da rede da casa
    }
}

dependencies {
    implementation("androidx.webkit:webkit:1.18.0") // o canal com a página, só para o endereço do site
    implementation("org.unifiedpush.android:embedded-fcm-distributor:3.1.0") // os avisos pelo serviço do Google do celular, sem conta nem projeto
    implementation("com.google.android.gms:play-services-wearable:20.0.1") // o relógio da pessoa
    debugImplementation("androidx.core:core:1.13.1") // a conferência de acessibilidade, nos testes, pede um core mais novo que o dos outros
    testImplementation("junit:junit:4.13.2")
    androidTestImplementation("androidx.test:runner:1.7.0")
    androidTestImplementation("androidx.test.ext:junit:1.3.0")
    androidTestImplementation("androidx.test.uiautomator:uiautomator:2.4.1")
    androidTestImplementation("com.google.android.apps.common.testing.accessibility.framework:accessibility-test-framework:4.1.1") // a conferência de acessibilidade do Google
}
