#!/usr/bin/env bash
# Exercise the real file job against rclone's local backend, never Google Drive.
set -euo pipefail

# Run from the repo root: bash _tests/gdrive-sync.sh
runner="$PWD/home/dot_local/bin/local/executable_gdrive-sync"
sandbox=$(mktemp -d)
trap 'rm -rf -- "$sandbox"' EXIT
export HOME="$sandbox" XDG_STATE_HOME="$sandbox/state" XDG_CONFIG_HOME="$sandbox/config" XDG_RUNTIME_DIR="$sandbox" RCLONE_CONFIG=/dev/null
export live="$sandbox/local.kdbx" remote="$sandbox/remote.kdbx"
state="$XDG_STATE_HOME/gdrive-sync/test.md5"

# Keep the network checks and notifications local. Inject saves at known
# points instead of trying to time writes against a live rclone process.
ip() { echo 'default via gateway dev test'; }
nmcli() { echo no; }
curl() { :; }
notify-send() { echo notified >>"$HOME/alerts"; }
sleep() {
  if [[ -e "$HOME/debounce" ]]; then
    mv "$HOME/debounce" "$live"
  fi
}
rclone() {
  if [[ "$1" == lsjson && -e "$HOME/no-hash" ]]; then
    echo '{"IsDir":false,"Hashes":{}}'
    return
  fi
  if [[ "$1" == copyto ]]; then
    if [[ "$3" == "$remote" ]]; then
      [[ "$2" != "$live" && $(stat -c %a "$2") == 600 ]] || return 1
      if [[ -e "$HOME/save" ]]; then
        mv "$HOME/save" "$live"
      fi
      cat "$2" >>"$HOME/uploads"
    elif [[ -e "$HOME/download-save" ]]; then
      mv "$HOME/download-save" "$live"
    fi
    echo copied >>"$HOME/transfers"
  fi
  command rclone "$@" || return $?
  if [[ "$1" == copyto && -e "$HOME/disconnect" ]]; then
    mv "$HOME/disconnect" "$HOME/no-hash"
  fi
  if [[ "$1" == copyto && -e "$HOME/bad-copy" ]]; then
    echo mismatch >"$3"
  fi
}
export -f ip nmcli curl notify-send sleep rclone
sync_job() { bash "$runner" -f -m file --name test "$@" "$live" "$remote"; }
check_synced() {
  cmp "$live" "$remote"
  [[ $(<"$state") == "$(md5sum <"$live" | cut -d' ' -f1)" ]]
  if compgen -G "$sandbox/.gdrive-sync.*" >/dev/null; then return 1; fi
}

echo original >"$live"
sync_job --dry-run
[[ ! -e "$remote" && ! -e "$state" ]]
sync_job
check_synced
echo 'PASS: dry run and initial upload'

echo pending >"$live"
echo debounced >"$HOME/debounce"
echo saved-again >"$HOME/save"
sync_job
check_synced
[[ $(<"$HOME/uploads") == $'original\ndebounced\nsaved-again' ]]
echo 'PASS: coalesced saves and immediate second upload'

before=$(<"$state")
echo pending-upload >"$live"
touch "$HOME/disconnect"
if sync_job; then exit 1; fi
[[ $(<"$state") == "$before" ]]
echo newer-save >"$live"
rm "$HOME/no-hash"
sync_job
check_synced
echo 'PASS: interrupted verification followed by another local save'

echo remote-only >"$remote"
sync_job
check_synced
[[ $(stat -c %a "$live") == 600 ]]
echo 'PASS: download'

before=$(<"$state")
echo another-remote >"$remote"
echo new-local >"$HOME/download-save"
if sync_job; then exit 1; fi
[[ $(<"$live") == new-local && $(<"$state") == "$before" ]]
copies=("$live".conflict-*)
cmp "$remote" "${copies[0]}"
n=$(wc -l <"$HOME/transfers")
if sync_job; then exit 1; fi
[[ $(wc -l <"$HOME/transfers") == "$n" && $(<"$HOME/alerts") == notified ]]
echo 'PASS: concurrent local edit during download and repeated conflict'

cp "$live" "$remote"
sync_job
check_synced
before=$(<"$state")
echo unsynced >"$live"
touch "$HOME/no-hash"
if sync_job; then exit 1; fi
[[ $(<"$state") == "$before" && $(<"$remote") == new-local ]]
echo 'PASS: missing remote checksum is not a missing file'
mv "$HOME/no-hash" "$HOME/bad-copy"
if sync_job; then exit 1; fi
[[ $(<"$state") == "$before" && $(<"$live") == unsynced ]]
if compgen -G "$sandbox/.gdrive-sync.*" >/dev/null; then exit 1; fi
echo 'PASS: corrupted upload rejected, state unchanged and snapshot cleaned up'
