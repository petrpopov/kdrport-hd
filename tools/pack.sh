#!/usr/bin/env bash
# Сборка HD-паков: dist/kdrport-hd-<game>-<ver>.tar.zst (+ dist/SHA256SUMS).
# Использование: tools/pack.sh [версия] [game ...]   (по умолчанию 2026.11 и все игры)
#   tools/pack.sh 2027.01 vz         — только пак vz (новый выпуск одной игры)
#   tools/pack.sh 2027.01            — все игры
# Внутри архива корень "<game>/...": распаковка в <игра>/kdrport_hd/ даёт <игра>/kdrport_hd/<game>/...
# Архив больше лимита GitHub (2 ГиБ) режется на <имя>-part1, -part2 ... (склейка: cat part* | tar --zstd -x).
set -euo pipefail

case "${1:-}" in -h|--help) sed -n '2,7p' "$0"; exit 0 ;; esac
VER="${1:-2026.11}"; shift || true
GAMES=("$@"); [ ${#GAMES[@]} -gt 0 ] || GAMES=(kdr pc18 vz)
for g in "${GAMES[@]}"; do
  case "$g" in kdr|pc18|vz) ;; *) echo "неизвестная игра: $g (kdr, pc18, vz)" >&2; exit 1 ;; esac
done
LIMIT=$((1900 * 1024 * 1024))

# Родительские каталоги kdrport_hd на внешнем диске; можно переопределить переменной SRC_<game>.
declare_src() {
  case "$1" in
    kdr)  echo "${SRC_kdr:-/Volumes/T7/Games/ParadiseCrackedRemaster/kdrport_hd}" ;;
    pc18) echo "${SRC_pc18:-/Volumes/T7/Games/ParadiseCracked_1.8.0/kdrport_hd}" ;;
    vz)   echo "${SRC_vz:-/Volumes/T7/Games/PowerOfLawMissions/kdrport_hd}" ;;
    *) echo "unknown game: $1" >&2; return 1 ;;
  esac
}

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
mkdir -p "$ROOT/dist"
sha() { if command -v sha256sum >/dev/null; then sha256sum "$@"; else shasum -a 256 "$@"; fi; }

for g in "${GAMES[@]}"; do
  src="$(declare_src "$g")"
  [ -d "$src/$g" ] || { echo "нет $src/$g" >&2; exit 1; }
  out="$ROOT/dist/kdrport-hd-$g-$VER.tar.zst"
  echo "== $g: $src/$g -> $out"
  start=$SECONDS
  COPYFILE_DISABLE=1 tar --use-compress-program="zstd -19 -T0" -cf "$out" -C "$src" "$g"
  size=$(stat -f%z "$out" 2>/dev/null || stat -c%s "$out")
  echo "$g: $size bytes, $((SECONDS - start)) s"
  if [ "$size" -gt "$LIMIT" ]; then
    echo "$g: больше лимита, режу на части"
    split -b "$LIMIT" -d -a 1 "$out" "$out.part"
    rm "$out"
    i=1
    for p in "$out".part*; do mv "$p" "$out-part$i"; i=$((i + 1)); done
  fi
done

# SHA256SUMS — все архивы этой версии в dist/ (при выпуске одной игры — только её).
( cd "$ROOT/dist" && sha kdrport-hd-*-"$VER".tar.zst* > SHA256SUMS )
ls -la "$ROOT/dist"
