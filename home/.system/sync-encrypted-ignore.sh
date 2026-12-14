#!/usr/bin/env bash
# Keep the `{{ if not .secrets }}` section of home/.chezmoiignore in sync with
# every `encrypted_*.age` file under home/. Invoked as a post-hook for
# `chezmoi add` and `chezmoi chattr` (via home/.chezmoi.toml.tmpl).

set -o errexit -o nounset -o pipefail

chezmoi_cmd=("${CHEZMOI_EXECUTABLE:-chezmoi}")
if [ -n "${CHEZMOI_CONFIG_FILE:-}" ]; then
  chezmoi_cmd+=(--config "${CHEZMOI_CONFIG_FILE}")
fi

source_dir="${CHEZMOI_SOURCE_DIR:-$("${chezmoi_cmd[@]}" source-path)}"
chezmoi_cmd+=(--source "${source_dir}")
dest_dir="${CHEZMOI_DEST_DIR:-${HOME}}"
ignore_file="${source_dir}/.chezmoiignore"

[ -f "${ignore_file}" ] || exit 0

if [ -n "${CHEZMOI_ARGS:-}" ]; then
  case " ${CHEZMOI_ARGS} " in
  *" --dry-run"* | *" -n "*)
    exit 0
    ;;
  esac
fi

begin_marker="# BEGIN AUTO-ENCRYPTED (managed by .system/sync-encrypted-ignore.sh)"
end_marker="# END AUTO-ENCRYPTED"

if ! grep -qF "${begin_marker}" "${ignore_file}" || ! grep -qF "${end_marker}" "${ignore_file}"; then
  echo "sync-encrypted-ignore.sh: missing markers in ${ignore_file}" >&2
  exit 1
fi

tmp_entries="$(mktemp)"
tmp_out="$(mktemp)"
trap 'rm -f "${tmp_entries}" "${tmp_out}"' EXIT

while IFS= read -r -d '' enc_file; do
  target_path="$("${chezmoi_cmd[@]}" target-path "${enc_file}")"
  rel="${target_path#"${dest_dir}/"}"
  rel="${rel#"${HOME}/"}"
  plain="${rel%.age}"
  printf '%s\n%s.age\n' "${plain}" "${plain}" >>"${tmp_entries}"
done < <(find "${source_dir}" -type f -name '*encrypted_*.age' ! -path "${source_dir}/.system/*" -print0)

if [ -s "${tmp_entries}" ]; then
  sort -u -o "${tmp_entries}" "${tmp_entries}"
fi

awk -v begin="${begin_marker}" -v end="${end_marker}" -v entries_file="${tmp_entries}" '
  $0 == begin {
    print
    while ((getline line < entries_file) > 0) {
      print line
    }
    close(entries_file)
    in_block = 1
    next
  }
  $0 == end {
    in_block = 0
    print
    next
  }
  !in_block { print }
' "${ignore_file}" >"${tmp_out}"

if ! cmp -s "${tmp_out}" "${ignore_file}"; then
  cat "${tmp_out}" >"${ignore_file}"
  echo "Updated ${ignore_file} encrypted targets"
fi
