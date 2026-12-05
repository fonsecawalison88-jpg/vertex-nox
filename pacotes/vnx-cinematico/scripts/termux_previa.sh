#!/data/data/com.termux/files/usr/bin/bash
# VÉRTEX NÓX — instalação isolada + prévia cinematográfica (Termux / Android ARM64)
#
# Uso:  bash termux_previa.sh [CAMINHO_DO_MP3_LUCAS_CALMO] [--forcar]
#       padrão do MP3: ~/storage/shared/Download/lucas_calmo.mp3
#
# Garantias:
#  - Instala em ~/vnx/vnx-cinematico (FORA de ~/youtube-automation-agent: o motor atual e o banco
#    de produção não são lidos nem alterados).
#  - Instala só o que faltar entre: python, ffmpeg, python-pillow (pkg, gratuitos). Nada de edge-tts.
#  - Shorts usam EXCLUSIVAMENTE o MP3 Lucas Calmo fornecido; sem ele, para.
#  - Não publica nada. Não lê .env/tokens.
#  - Testes aprovados ficam em ~/vnx/vnx-cinematico/.estado e não são repetidos (use --forcar).
set -euo pipefail

REPO="fonsecawalison88-jpg/vertex-nox"
BRANCH="claude/vertex-nox-production-package-pg934k"
BASE="$HOME/vnx"; PKG="$BASE/vnx-cinematico"; EST="$PKG/.estado"
MP3="${1:-$HOME/storage/shared/Download/lucas_calmo.mp3}"
FORCAR=0; for a in "$@"; do [ "$a" = "--forcar" ] && FORCAR=1; done
[ "$MP3" = "--forcar" ] && MP3="$HOME/storage/shared/Download/lucas_calmo.mp3"

ok(){ printf '  [OK] %s\n' "$*"; }; av(){ printf '  [!!] %s\n' "$*"; }
falha(){ printf '\n[FALHA] %s\n' "$*"; exit 1; }
aprovado(){ [ "$FORCAR" = 0 ] && [ -f "$EST" ] && grep -qx "$1" "$EST"; }
registrar(){ grep -qx "$1" "$EST" 2>/dev/null || echo "$1" >> "$EST"; }

echo "== 1/5 Compatibilidade"
ARQ="$(uname -m)"; AND="$(getprop ro.build.version.release 2>/dev/null || echo '?')"
[ "$ARQ" = "aarch64" ] && ok "CPU $ARQ (ARM64)" || av "CPU $ARQ (não é ARM64; pode funcionar, mas não é o alvo)"
case "${PREFIX:-}" in *com.termux*) ok "Termux (Android $AND)";; *) falha "rode dentro do Termux";; esac
LIVRE=$(df -Pm "$HOME" | awk 'NR==2{print $4}')
[ "${LIVRE:-0}" -ge 600 ] && ok "espaço livre ${LIVRE} MB" || falha "pouco espaço (${LIVRE} MB; precisa ≥ 600 MB)"

echo "== 2/5 MP3 Lucas Calmo (obrigatório)"
[ -f "$MP3" ] || falha "MP3 não encontrado: $MP3
  Coloque o arquivo da voz Lucas Calmo nesse caminho (ou passe o caminho como 1º argumento).
  Se o arquivo estiver no armazenamento do celular e ~/storage não existir, rode antes: termux-setup-storage"

echo "== 3/5 Dependências (instala só o que faltar)"
FALTA=()
command -v python >/dev/null 2>&1 || FALTA+=(python)
command -v ffmpeg >/dev/null 2>&1 && command -v ffprobe >/dev/null 2>&1 || FALTA+=(ffmpeg)
command -v curl >/dev/null 2>&1 || FALTA+=(curl)
if command -v python >/dev/null 2>&1 && python -c "import PIL" 2>/dev/null; then :; else FALTA+=(python-pillow); fi
if [ ${#FALTA[@]} -gt 0 ]; then
  echo "  instalando: ${FALTA[*]}"; pkg install -y "${FALTA[@]}" >/dev/null || falha "pkg install falhou"
fi
ok "python $(python -c 'import sys;print(sys.version.split()[0])') · Pillow $(python -c 'import PIL;print(PIL.__version__)')"
ok "$(ffmpeg -hide_banner -version | head -1 | cut -d' ' -f1-3)"
if ! aprovado "deps-ffmpeg-ok"; then
  FIL="$(ffmpeg -hide_banner -filters 2>/dev/null)"; ENC="$(ffmpeg -hide_banner -encoders 2>/dev/null)"
  for f in zoompan xfade subtitles loudnorm sidechaincompress silencedetect alimiter anoisesrc; do
    echo "$FIL" | grep -qE " $f " || falha "ffmpeg sem o filtro '$f' (rode: pkg upgrade ffmpeg)"
  done
  echo "$ENC" | grep -q libx264 || falha "ffmpeg sem libx264"
  echo "$ENC" | grep -qE ' aac ' || falha "ffmpeg sem encoder aac"
  registrar "deps-ffmpeg-ok"; ok "filtros e codecs do FFmpeg conferidos"
else ok "filtros do FFmpeg (aprovado antes — não refeito)"; fi
DUR="$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$MP3" 2>/dev/null || true)"
[ -n "$DUR" ] || falha "MP3 inválido/ilegível: $MP3"
ok "MP3 Lucas Calmo: $(basename "$MP3") · ${DUR%.*}s"
awk "BEGIN{exit !($DUR>60)}" && av "MP3 com mais de 60 s (Shorts: ideal 30–55 s)" || true

echo "== 4/5 Pacote (branch $BRANCH)"
mkdir -p "$BASE"; TMP="$(mktemp -d "$BASE/.baixando.XXXX")"
curl -fsSL "https://codeload.github.com/$REPO/tar.gz/refs/heads/$BRANCH" -o "$TMP/p.tgz" || falha "download falhou"
tar -xzf "$TMP/p.tgz" -C "$TMP" --wildcards '*/pacotes/vnx-cinematico/*' || falha "pacote não encontrado no branch"
NOVO="$(find "$TMP" -maxdepth 3 -type d -path '*/pacotes/vnx-cinematico' | head -1)"
[ -f "$NOVO/vnx_cine/motor.py" ] || falha "pacote incompleto"
[ -f "$EST" ] && cp "$EST" "$NOVO/.estado"
[ -d "$PKG/render" ] && mv "$PKG/render" "$NOVO/render"
rm -rf "$PKG.old"; [ -d "$PKG" ] && mv "$PKG" "$PKG.old"
mv "$NOVO" "$PKG"; rm -rf "$TMP" "$PKG.old"
VER="$(cd "$PKG" && find vnx_cine config assets -type f | sort | xargs sha256sum | sha256sum | cut -c1-12)"
MP3H="$(sha256sum "$MP3" | cut -c1-12)"
ok "instalado em $PKG (versão $VER)"

echo "== 5/5 Prévia isolada (540p, Short)"
PREV="$PKG/render/previa"; SAIDA="$PREV/previa-vnx_short.mp4"; CHAVE="previa-ok-$VER-$MP3H"
if aprovado "$CHAVE" && [ -f "$SAIDA" ]; then
  ok "prévia já aprovada com este pacote e este MP3 — não refeita (use --forcar)"
else
  mkdir -p "$PREV"
  SRT=""; for e in srt vtt; do [ -f "${MP3%.*}.$e" ] && SRT="${MP3%.*}.$e"; done
  python - "$PKG" "$MP3" "$SRT" "$PREV/projeto.json" <<'PY'
import json, os, sys
pkg, mp3, srt, out = sys.argv[1:5]
p = json.load(open(os.path.join(pkg, "exemplo", "projeto_short.json"), encoding="utf-8"))
p["id"] = "previa-vnx"; p["narracao"] = mp3
if srt: p["legenda_narracao"] = srt
for c in p["cenas"]:
    if c.get("arquivo"): c["arquivo"] = os.path.join(pkg, "exemplo", c["arquivo"])
    for f in c.get("fotos", []): f["arquivo"] = os.path.join(pkg, "exemplo", f["arquivo"])
json.dump(p, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
PY
  T0=$(date +%s)
  (cd "$PKG" && python -m vnx_cine render "$PREV/projeto.json" --previa --saida "$PREV") > "$PREV/render.log" 2>&1 \
    || { tail -15 "$PREV/render.log"; falha "render da prévia falhou (log: $PREV/render.log)"; }
  T1=$(date +%s); echo "  tempo de render: $((T1-T0)) s"
fi
CHK="$(cd "$PKG" && python -m vnx_cine checar "$SAIDA" 2>&1)"
W=$(echo "$CHK" | grep -m1 '^width=' | cut -d= -f2); H=$(echo "$CHK" | grep -m1 '^height=' | cut -d= -f2)
PIX=$(echo "$CHK" | grep -m1 '^pix_fmt=' | cut -d= -f2); D=$(echo "$CHK" | grep '^duration=' | tail -1 | cut -d= -f2)
LUFS=$(echo "$CHK" | grep -m1 'I:' | awk '{print $2}'); PK=$(echo "$CHK" | grep -m1 'Peak:' | awk '{print $2}')
[ "$PIX" = "yuv420p" ] && [ -n "$LUFS" ] && registrar "$CHAVE"
COPIA=""
if [ -d "$HOME/storage/shared/Movies" ]; then
  mkdir -p "$HOME/storage/shared/Movies/VNX"; cp -f "$SAIDA" "$HOME/storage/shared/Movies/VNX/"
  COPIA="$HOME/storage/shared/Movies/VNX/$(basename "$SAIDA")"
fi

cat <<EOF

================ RELATÓRIO VÉRTEX NÓX — PRÉVIA ================
Aparelho : $ARQ · Android $AND · livre ${LIVRE} MB
Deps     : ${FALTA[*]:-nenhuma instalada (já presentes)}
Pacote   : $PKG (v$VER) — agente em ~/youtube-automation-agent NÃO alterado
Voz      : Lucas Calmo (MP3 manual) · $(basename "$MP3") · sincronia: ${SRT:+legenda $(basename "$SRT")}${SRT:-pausas (sem .srt)}
Vídeo    : ${W}x${H} · ${D%.*}s · $PIX
Áudio    : ${LUFS} LUFS (alvo -14) · pico ${PK} dBFS (alvo ≤ -1)
MP4      : $SAIDA
${COPIA:+Galeria  : $COPIA}
Folha    : ${SAIDA%.mp4}_folha.jpg
Obs.     : imagens e textos de legenda são do exemplo; publicação: nenhuma.
===============================================================
EOF
