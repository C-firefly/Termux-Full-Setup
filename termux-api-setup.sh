#!/data/data/com.termux/files/usr/bin/bash
# =============================================================================
# termux-api-setup.sh  -  one-stop Termux:API setup + quick toggles
# C-Firefly
# =============================================================================
# WHAT IT DOES
#   setup      Install packages, check the Termux:API app, request storage,
#              trigger every Android permission popup (SMS, call log, contacts,
#              location, camera, mic, phone...), optionally auto-grant them via
#              a privileged shell (root / Shizuku rish / ADB), then self-test.
#   wifi|bt|torch|data|airplane  on|off     Toggle things (with fallbacks).
#   status     Show battery / wifi / phone info.
#   test       Re-run the API self-test only.
#   perms      Re-run permission prompts / auto-grant only.
#   adb-pair   Guided ADB wireless self-pairing (enables auto-grant + toggles
#              without root).
#   install    Install this script as `tapi` in $PREFIX/bin.
#
# USAGE
#   bash termux-api-setup.sh            # full setup
#   bash termux-api-setup.sh wifi off
#   DEBUG=1 bash termux-api-setup.sh    # verbose (set -x) -> also in log file
#
# REQUIREMENTS (cannot be done from a script)
#   1. Install the *Termux:API* Android app from the SAME source as Termux
#      (F-Droid or GitHub). Mixing Play Store/F-Droid builds breaks it.
#   2. Open the Termux:API app once.
#
# HONEST LIMITS (Android restrictions, not script bugs)
#   * Runtime permissions can only be granted by the user via popup, OR by a
#     privileged shell (root / Shizuku / ADB) using `pm grant`.
#   * termux-wifi-enable only works on Android <= 9. On 10+ we fall back to
#     `svc wifi` through a privileged shell, else open the Wi-Fi settings page.
#   * There is NO termux-api command for Bluetooth, mobile data or airplane
#     mode. They need a privileged shell (root / rish / adb), else we open
#     the settings page so you can tap it yourself.
#   * Torch (termux-torch) and everything else in termux-api works unprivileged.
#
# DEBUG TIPS
#   * Log file: $LOG_FILE  (every command + output is appended).
#   * API command hangs forever?  -> Termux:API app missing, battery-optimised,
#     or permission popup waiting. We wrap calls with `timeout` to avoid that.
#   * Empty output from termux-sms-list etc. -> permission not granted yet.
#   * Check `termux-battery-status`: if that fails, nothing else will work.
#
# IDEAS / TODO
#   - Add termux-job-scheduler / termux-notification hooks for automation.
#   - Add Tasker-style profiles (wifi off when battery < 15%).
#   - Add SAF (termux-saf-*) setup for non-/sdcard storage.
# =============================================================================

set -u
# NOTE: no `set -e` on purpose. Many probes are *expected* to fail (denied
# permission, missing root) and we handle those ourselves.
[ "${DEBUG:-0}" = "1" ] && set -x

# ----------------------------- configuration ---------------------------------
VERSION="1.0.0"
PREFIX="${PREFIX:-/data/data/com.termux/files/usr}"
LOG_FILE="${LOG_FILE:-$HOME/.termux-api-setup.log}"
API_TIMEOUT="${API_TIMEOUT:-20}"          # seconds per API call (popups need time)
API_PKG="com.termux.api"                  # Android package of Termux:API app
TERMUX_PKG="com.termux"
SDK="$(getprop ro.build.version.sdk 2>/dev/null || echo 0)"
TMP="${TMPDIR:-$PREFIX/tmp}"

# Packages the script needs. Add more here.
PKGS=(termux-api jq coreutils android-tools)

# Android runtime permissions Termux:API may use (for `pm grant`).
# Add/remove here if a new termux-api feature needs one.
ANDROID_PERMS=(
  android.permission.READ_SMS
  android.permission.SEND_SMS
  android.permission.RECEIVE_SMS
  android.permission.READ_CALL_LOG
  android.permission.WRITE_CALL_LOG
  android.permission.READ_CONTACTS
  android.permission.WRITE_CONTACTS
  android.permission.CALL_PHONE
  android.permission.READ_PHONE_STATE
  android.permission.READ_PHONE_NUMBERS
  android.permission.ACCESS_FINE_LOCATION
  android.permission.ACCESS_COARSE_LOCATION
  android.permission.ACCESS_BACKGROUND_LOCATION
  android.permission.CAMERA
  android.permission.RECORD_AUDIO
  android.permission.READ_EXTERNAL_STORAGE
  android.permission.WRITE_EXTERNAL_STORAGE
  android.permission.POST_NOTIFICATIONS      # Android 13+
  android.permission.BODY_SENSORS
)

# "Label|command" - each is run once so Android shows its permission popup.
# Also reused by the self-test. Keep commands cheap and read-only.
PERM_TESTS=(
  "Battery|termux-battery-status"
  "SMS read|termux-sms-list -l 1"
  "Call log|termux-call-log -l 1"
  "Contacts|termux-contact-list"
  "Phone info|termux-telephony-deviceinfo"
  "Wi-Fi info|termux-wifi-connectioninfo"
  "Location (last)|termux-location -p network -r last"
  "Camera info|termux-camera-info"
  "Clipboard|termux-clipboard-get"
  "Volume|termux-volume"
)

# ------------------------------- helpers -------------------------------------
C_R=$'\e[31m'; C_G=$'\e[32m'; C_Y=$'\e[33m'; C_B=$'\e[34m'; C_0=$'\e[0m'
_log()  { printf '%s %s\n' "$(date '+%F %T')" "$*" >> "$LOG_FILE"; }
info()  { printf '%s[i]%s %s\n' "$C_B" "$C_0" "$*"; _log "INFO $*"; }
ok()    { printf '%s[+]%s %s\n' "$C_G" "$C_0" "$*"; _log "OK   $*"; }
warn()  { printf '%s[!]%s %s\n' "$C_Y" "$C_0" "$*"; _log "WARN $*"; }
err()   { printf '%s[x]%s %s\n' "$C_R" "$C_0" "$*"; _log "ERR  $*"; }
step()  { printf '\n%s== %s ==%s\n' "$C_B" "$*" "$C_0"; _log "STEP $*"; }
have()  { command -v "$1" >/dev/null 2>&1; }

ask() {  # ask "question" -> returns 0 for yes. Default = yes.
  local a; read -r -p "$1 [Y/n] " a; case "${a:-y}" in [Yy]*) return 0;; *) return 1;; esac
}

# Run an API command with a timeout; output to stdout, details to log.
api() {
  local out rc
  out="$(timeout "$API_TIMEOUT" "$@" 2>&1)"; rc=$?
  _log "CMD $* (rc=$rc) :: $(printf '%s' "$out" | head -c 300 | tr '\n' ' ')"
  printf '%s' "$out"
  return $rc
}

# ------------------- privileged shell (root / rish / adb) --------------------
# Needed for: `pm grant`, Bluetooth, mobile data, airplane mode, modern Wi-Fi.
# Detection order: root -> Shizuku rish -> ADB (wireless debugging to self).
PRIV_METHOD=""
detect_priv() {
  [ -n "$PRIV_METHOD" ] && return 0
  if have su && su -c id 2>/dev/null | grep -q 'uid=0'; then
    PRIV_METHOD="su"
  elif have rish && rish -c id 2>/dev/null | grep -q 'uid='; then
    PRIV_METHOD="rish"
  elif have adb && adb devices 2>/dev/null | awk 'NR>1 && $2=="device"{f=1} END{exit !f}'; then
    PRIV_METHOD="adb"
  else
    PRIV_METHOD="none"
  fi
  _log "PRIV method=$PRIV_METHOD"
}

priv() {  # priv <shell command string>
  detect_priv
  case "$PRIV_METHOD" in
    su)   su -c "$1" ;;
    rish) rish -c "$1" ;;
    adb)  adb shell "$1" ;;
    *)    return 127 ;;
  esac
}
has_priv() { detect_priv; [ "$PRIV_METHOD" != "none" ]; }

open_settings() {  # open_settings <android.settings.ACTION>
  have am && am start -a "$1" >/dev/null 2>&1
}

# ------------------------------- steps ---------------------------------------
install_packages() {
  step "Installing packages: ${PKGS[*]}"
  pkg update -y >>"$LOG_FILE" 2>&1
  for p in "${PKGS[@]}"; do
    if pkg install -y "$p" >>"$LOG_FILE" 2>&1; then ok "$p"; else warn "failed: $p (see log)"; fi
  done
}

check_api_app() {
  step "Checking Termux:API app"
  local out
  out="$(api termux-battery-status)"
  if printf '%s' "$out" | grep -q '"percentage"'; then
    ok "Termux:API app responds."
  else
    err "No response from Termux:API app."
    cat <<EOF
    -> Install Termux:API (same source as Termux: F-Droid or GitHub), open it
       once, disable battery optimisation for it, then re-run this script.
    Raw output: ${out:-<empty / timeout>}
EOF
    return 1
  fi
}

setup_storage() {
  step "Storage access"
  if [ -d "$HOME/storage/shared" ]; then
    ok "~/storage already set up."
  else
    info "Requesting storage - tap ALLOW on the popup."
    termux-setup-storage; sleep 4
    [ -d "$HOME/storage/shared" ] && ok "Storage ready." || warn "Storage not ready; run: termux-setup-storage"
  fi
}

trigger_prompts() {
  step "Triggering permission popups (tap ALLOW on each)"
  local entry label cmd out rc
  for entry in "${PERM_TESTS[@]}"; do
    label="${entry%%|*}"; cmd="${entry#*|}"
    info "$label ..."
    out="$(api $cmd)"; rc=$?
    if [ $rc -eq 0 ] && [ -n "$out" ]; then ok "$label"; else warn "$label: rc=$rc (denied or no data)"; fi
  done
  # Camera + mic only prompt when actually used.
  info "Camera (takes a test photo) ..."
  api termux-camera-photo -c 0 "$TMP/tapi-test.jpg" >/dev/null && [ -s "$TMP/tapi-test.jpg" ] \
    && { ok "Camera"; rm -f "$TMP/tapi-test.jpg"; } || warn "Camera not granted"
  info "Microphone (1s test) ..."
  api termux-microphone-record -f "$TMP/tapi-test.m4a" -l 1 >/dev/null; sleep 2
  termux-microphone-record -q >/dev/null 2>&1
  [ -s "$TMP/tapi-test.m4a" ] && { ok "Microphone"; rm -f "$TMP/tapi-test.m4a"; } || warn "Microphone not granted"
}

grant_all_perms() {
  step "Auto-granting permissions via privileged shell"
  if ! has_priv; then
    warn "No root / rish / adb available - skipping auto-grant."
    info "Run '$0 adb-pair' to set up ADB wireless (no root needed), or grant"
    info "manually: Android Settings > Apps > Termux:API > Permissions."
    return 1
  fi
  ok "Using: $PRIV_METHOD"
  local p
  for p in "${ANDROID_PERMS[@]}"; do
    p="${p%%#*}"; p="${p// /}"          # strip inline comments
    [ -z "$p" ] && continue
    if priv "pm grant $API_PKG $p" >>"$LOG_FILE" 2>&1; then ok "granted $p"
    else _log "skip $p (not declared/unsupported on this Android)"; fi
  done
  # Let Termux + Termux:API run in the background without being killed.
  priv "dumpsys deviceidle whitelist +$TERMUX_PKG" >>"$LOG_FILE" 2>&1 && ok "Battery whitelist: Termux"
  priv "dumpsys deviceidle whitelist +$API_PKG"    >>"$LOG_FILE" 2>&1 && ok "Battery whitelist: Termux:API"
}

adb_pair() {
  step "ADB wireless self-pairing (Android 11+)"
  have adb || { err "adb missing: pkg install android-tools"; return 1; }
  cat <<'EOF'
1) Settings > Developer options > Wireless debugging > ON
2) Tap "Pair device with pairing code". Keep that popup visible
   (use split-screen / floating window so Termux stays usable).
EOF
  local pport code cport
  read -r -p "Pairing PORT: " pport
  read -r -p "Pairing CODE: " code
  adb pair "localhost:${pport}" "$code" || { err "Pairing failed"; return 1; }
  read -r -p "Connect PORT (shown on main Wireless debugging screen): " cport
  adb connect "localhost:${cport}" && ok "ADB connected." || err "Connect failed"
  PRIV_METHOD=""; detect_priv; info "Privileged method now: $PRIV_METHOD"
  # NOTE: the connection can drop when Wi-Fi changes; re-run adb-pair if so.
}

self_test() {
  step "Self-test"
  local entry label cmd out rc pass=0 fail=0 failed=()
  for entry in "${PERM_TESTS[@]}"; do
    label="${entry%%|*}"; cmd="${entry#*|}"
    out="$(api $cmd)"; rc=$?
    if [ $rc -eq 0 ] && [ -n "$out" ]; then
      ok "$label"; pass=$((pass+1))
    else
      err "$label"; fail=$((fail+1)); failed+=("$label")
    fi
  done
  api termux-torch on  >/dev/null; sleep 1; api termux-torch off >/dev/null && ok "Torch (blinked)"
  api termux-vibrate -d 150 >/dev/null && ok "Vibrate"
  api termux-toast "Termux:API OK" >/dev/null && ok "Toast"
  echo
  info "Passed: $pass   Failed: $fail"
  [ $fail -gt 0 ] && warn "Failed: ${failed[*]}  -> run '$0 perms' or check the log: $LOG_FILE"
}

# ------------------------------- toggles -------------------------------------
# normalise on/off -> returns "on" or "off" or exits
onoff() { case "${1:-}" in on|1|true|enable) echo on;; off|0|false|disable) echo off;; *) return 1;; esac; }

toggle_wifi() {
  local s; s="$(onoff "${1:-}")" || { err "usage: wifi on|off"; return 1; }
  # Android <= 9: official API works.
  if [ "$SDK" -le 28 ]; then
    termux-wifi-enable "$([ "$s" = on ] && echo true || echo false)" && { ok "Wi-Fi $s"; return 0; }
  fi
  # Android 10+: need privileged shell.
  if has_priv && priv "svc wifi $([ "$s" = on ] && echo enable || echo disable)" >>"$LOG_FILE" 2>&1; then
    ok "Wi-Fi $s (via $PRIV_METHOD)"; return 0
  fi
  warn "Cannot toggle Wi-Fi directly (Android SDK $SDK, no privileged shell). Opening settings."
  open_settings android.settings.WIFI_SETTINGS
}

toggle_bt() {
  local s; s="$(onoff "${1:-}")" || { err "usage: bt on|off"; return 1; }
  if has_priv; then
    priv "svc bluetooth $([ "$s" = on ] && echo enable || echo disable)" >>"$LOG_FILE" 2>&1 \
      || priv "cmd bluetooth_manager $([ "$s" = on ] && echo enable || echo disable)" >>"$LOG_FILE" 2>&1
    [ $? -eq 0 ] && { ok "Bluetooth $s (via $PRIV_METHOD)"; return 0; }
  fi
  warn "No API for Bluetooth and no privileged shell. Opening settings."
  open_settings android.settings.BLUETOOTH_SETTINGS
}

toggle_torch() {
  local s; s="$(onoff "${1:-}")" || { err "usage: torch on|off"; return 1; }
  api termux-torch "$s" >/dev/null && ok "Torch $s" || err "Torch failed (camera permission?)"
}

toggle_data() {
  local s; s="$(onoff "${1:-}")" || { err "usage: data on|off"; return 1; }
  if has_priv && priv "svc data $([ "$s" = on ] && echo enable || echo disable)" >>"$LOG_FILE" 2>&1; then
    ok "Mobile data $s"
  else
    warn "Needs privileged shell. Opening settings."; open_settings android.settings.DATA_ROAMING_SETTINGS
  fi
}

toggle_airplane() {
  local s; s="$(onoff "${1:-}")" || { err "usage: airplane on|off"; return 1; }
  if has_priv && priv "cmd connectivity airplane-mode $([ "$s" = on ] && echo enable || echo disable)" >>"$LOG_FILE" 2>&1; then
    ok "Airplane mode $s"
  else
    warn "Needs privileged shell (Android 11+). Opening settings."; open_settings android.settings.AIRPLANE_MODE_SETTINGS
  fi
}

show_status() {
  step "Status"
  echo "Android SDK : $SDK"
  echo "Privileged  : $(detect_priv; echo "$PRIV_METHOD")"
  echo "--- battery ---";  api termux-battery-status
  echo; echo "--- wifi ---"; api termux-wifi-connectioninfo
  echo; echo "--- phone ---"; api termux-telephony-deviceinfo | head -n 12
}

install_alias() {
  local dest="$PREFIX/bin/tapi"
  cp "$0" "$dest" && chmod +x "$dest" && ok "Installed. Use e.g.: tapi wifi off | tapi torch on | tapi status"
}

usage() { sed -n '2,25p' "$0" | sed 's/^# \{0,1\}//'; }

# -------------------------------- main ---------------------------------------
full_setup() {
  : > "$LOG_FILE"
  info "termux-api-setup v$VERSION  (Android SDK $SDK)  log: $LOG_FILE"
  install_packages
  check_api_app || exit 1
  setup_storage
  if has_priv; then grant_all_perms; else
    warn "No privileged shell; falling back to manual popups."
  fi
  trigger_prompts
  self_test
  ask "Install shortcut command 'tapi' to \$PREFIX/bin?" && install_alias
  ok "Done. See $LOG_FILE for details."
}

cmd="${1:-setup}"; shift || true
case "$cmd" in
  setup)    full_setup ;;
  perms)    grant_all_perms; trigger_prompts ;;
  test)     self_test ;;
  status)   show_status ;;
  wifi)     toggle_wifi "${1:-}" ;;
  bt|bluetooth) toggle_bt "${1:-}" ;;
  torch|flashlight) toggle_torch "${1:-}" ;;
  data)     toggle_data "${1:-}" ;;
  airplane) toggle_airplane "${1:-}" ;;
  adb-pair) adb_pair ;;
  install)  install_alias ;;
  -h|--help|help) usage ;;
  *) err "Unknown command: $cmd"; usage; exit 1 ;;
esac
