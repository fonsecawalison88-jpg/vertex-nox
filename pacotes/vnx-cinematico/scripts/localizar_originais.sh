#!/data/data/com.termux/files/usr/bin/bash
# SOMENTE LEITURA. Localiza no Termux os arquivos usados no último vídeo cinematográfico
# (motor, câmera, transições, Polaroid/painel, legendas, trilha/SFX, narração Lucas Calmo).
# Nunca lê nem lista conteúdo de .env, tokens, client_secret ou cookies.
# Uso: bash localizar_originais.sh [PASTA_AGENTE] > ~/vnx/originais.txt
AG="${1:-$HOME/youtube-automation-agent}"
EXCL='(\.env|token|client_secret|credential|cookie|\.git/|node_modules|__pycache__|\.venv)'
echo "== Agente: $AG"; [ -d "$AG" ] || { echo "pasta não encontrada"; exit 1; }
echo; echo "== Produção mais recente (pastas de saída por data)"
find "$AG" -maxdepth 3 -type d \( -iname 'output*' -o -iname 'saida*' -o -iname 'render*' -o -iname 'producao*' -o -iname 'videos*' \) 2>/dev/null \
 | while read d; do ls -1dt "$d"/*/ 2>/dev/null | head -3; done
echo; echo "== Últimos MP4 gerados"
find "$AG" "$HOME/storage/shared/Movies" "$HOME/storage/shared/DCIM" -type f -iname '*.mp4' -mtime -30 2>/dev/null \
 | grep -Ev "$EXCL" | xargs -r ls -lt 2>/dev/null | head -10
echo; echo "== Código por componente (arquivo: nº de ocorrências)"
busca() { echo "-- $1"; grep -rIlE -i "$2" "$AG" --include='*.py' --include='*.sh' --include='*.js' --include='*.json' --include='*.ass' --include='*.md' 2>/dev/null | grep -Ev "$EXCL" | head -15; }
busca "Motor de renderização"        'ffmpeg|subprocess.*ffmpeg|moviepy|filter_complex'
busca "Câmera / Ken Burns"           'zoompan|ken.?burns|crop=.*t\b|camera'
busca "Transições"                   'xfade|transic|crossfade|fadeblack'
busca "Polaroid / painel"            'polaroid|painel|board|corti[cç]a|alfinete|fio.?vermelho|pin'
busca "Títulos / legendas / destaque" '\.ass\b|subtitles=|drawtext|legenda|destaque|gancho|etiqueta'
busca "Trilha / SFX"                 'whoosh|sfx|trilha|sidechaincompress|loudnorm|anoisesrc'
busca "Narração / sincronia"         'edge.?tts|lucas|calmo|silencedetect|srt|vtt|whisper'
echo; echo "== Mídia de apoio (fontes, sons, molduras)"
find "$AG" -type f \( -iname '*.ttf' -o -iname '*.otf' -o -iname '*.wav' -o -iname '*.mp3' -o -iname '*.ogg' -o -iname '*polaroid*' -o -iname '*frame*.png' \) -mtime -60 2>/dev/null \
 | grep -Ev "$EXCL" | head -40
echo; echo "== Referência de voz Lucas Calmo"
find "$AG" "$HOME/storage/shared" -type f -iname '*lucas*' 2>/dev/null | grep -Ev "$EXCL" | head -10
grep -rIn -i 'lucas' "$AG" --include='*.py' --include='*.json' --include='*.sh' 2>/dev/null | grep -Ev "$EXCL" | sed -E 's/(key|token|secret)[^ ]*/\1=****/Ig' | head -10
echo; echo "== Dependências instaladas"
python -c "import sys;print('python',sys.version.split()[0])" 2>/dev/null
ffmpeg -version 2>/dev/null | head -1
pip list 2>/dev/null | grep -iE 'pillow|edge-tts|moviepy|numpy|whisper|pydub'
echo; echo "FIM (nada foi alterado)"
