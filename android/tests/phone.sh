#!/usr/bin/env bash
# O aplicativo no emulador já ligado, contra o site de verdade com a casa inventada (house.mjs). Usado pela ação do GitHub (.github/workflows/android.yml).
# As fotos da tela e os registros ficam em android/shots.
set -uo pipefail
cd "$(dirname "$0")/../.."
APP=br.com.correria.app
OUTPUT=android/phone/build/outputs/apk
mkdir -p android/shots
node android/tests/house.mjs "$(mktemp -d)" > android/shots/house.log 2>&1 &
HOUSE=$!
for _ in $(seq 100); do grep -q READY android/shots/house.log && break; sleep 0.2; done
adb reverse tcp:8123 tcp:8123 && adb reverse tcp:8124 tcp:8124
adb shell cmd location set-location-enabled true
adb shell settings put global hide_error_dialogs 1 # a tela inicial do emulador trava às vezes, e o recado dela cobre o aplicativo
adb shell cmd uimode night yes; adb shell cmd uimode night no # o Android só lê a chave de cima quando algo muda na tela
adb shell settings put secure immersive_mode_confirmations confirmed # sem isto, a explicação da tela cheia fica por cima
adb shell settings put system notification_cooldown_enabled 0 # sem isto, do Android 15 em diante, um aviso dele sobre isto entra na frente do nosso
trap 'kill $HOUSE 2>/dev/null' EXIT

run_test() {
  adb logcat -c
  adb shell am instrument -w -r -e class "$APP.$1" "$APP.test/androidx.test.runner.AndroidJUnitRunner" > "android/shots/$1.log" 2>&1
  grep -vE '^INSTRUMENTATION_STATUS(_CODE)?: (numtests|current|id|class|[-0-9])' "android/shots/$1.log" | grep -vE '^\s+at (org\.junit|androidx\.test|java\.lang|android\.)' | head -n 150
  adb logcat -d -v time '*:W' > "android/shots/$1.logcat.txt"
  grep -q '^OK (' "android/shots/$1.log"
}

FAILED=0
adb install -r -t $OUTPUT/debug/phone-debug.apk && adb install -r -t $OUTPUT/androidTest/debug/phone-debug-androidTest.apk || exit 1
for t in AppTest MediaTest ThreeModesTest TagTouchTest HomeNetworkPermissionTest StoredNamesTest; do run_test $t || FAILED=1; done
# o registro do Android não pode dizer nada da pessoa: o endereço, a sessão, a posição, as medidas nem o texto de um aviso (sem a hora
# e o número do processo, no começo da linha: às 21:49:20.075, a hora parecia uma posição)
if grep -hE "CorrerIA *\(" android/shots/*.logcat.txt | sed -E 's/^.*CorrerIA *\([^)]*\)://' | grep -E "localhost|correria=|20\.[0-9]{3}|70\.?5|Padaria|Vitamina|Regar|receita|etiqueta-de-teste"; then echo "::error::o registro do Android diz o que não pode"; FAILED=1; fi
# pelo serviço do Google de verdade: depende dele e da internet, então só avisa
if [ "${WITH_GOOGLE:-}" = 1 ]; then run_test GoogleNoticeTest && echo "::notice::o aviso chegou pelo serviço do Google" || echo "::warning::o aviso pelo serviço do Google não chegou no emulador"; fi

# o APK que a pessoa instala abre na tela do endereço
adb uninstall $APP.test > /dev/null; adb uninstall $APP > /dev/null
adb install signed/CorrerIA.apk && adb shell am start -W -n $APP/.Principal | tail -n 3
sleep 3
adb shell uiautomator dump /sdcard/screen.xml > /dev/null && adb shell cat /sdcard/screen.xml | grep -q "Endereço do site" || { echo "::error::o APK de instalar não abriu"; FAILED=1; }
adb shell screencap -p /sdcard/Pictures/correria-15-installed.png
adb pull /sdcard/Pictures android/shots/ > /dev/null
exit $FAILED
