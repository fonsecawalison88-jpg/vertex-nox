#!/data/data/com.termux/files/usr/bin/bash
# ⚠️ CRIA ARQUIVOS (só dentro do pacote; não toca no agente). Rode após autorizar.
# Copia para vnx-cinematico/originais/ os arquivos listados em lista.txt (um caminho por linha),
# recusando qualquer arquivo sensível.
# Uso: bash copiar_originais.sh lista.txt
set -e
DEST="$(cd "$(dirname "$0")/.." && pwd)/originais"; mkdir -p "$DEST"
while IFS= read -r f; do
  [ -z "$f" ] && continue
  echo "$f" | grep -qiE '(\.env|token|client_secret|credential|cookie)' && { echo "RECUSADO (sensível): $f"; continue; }
  [ -f "$f" ] && cp -p --parents "$f" "$DEST" 2>/dev/null || cp -p "$f" "$DEST/"
  echo "copiado: $f"
done < "$1"
