#!/data/data/com.termux/files/usr/bin/bash
# ⚠️ ALTERA O SISTEMA (instala pacotes) — rode só depois de autorizar.
# Dependências do pacote VÉRTEX NÓX cinematográfico. Tudo gratuito e local.
set -e
pkg install -y python ffmpeg python-pillow
pip install --upgrade edge-tts
ffmpeg -hide_banner -filters 2>/dev/null | grep -qE ' subtitles ' && echo "libass OK" || echo "AVISO: ffmpeg sem filtro subtitles (libass)"
ffmpeg -hide_banner -filters 2>/dev/null | grep -qE ' xfade ' && echo "xfade OK" || echo "AVISO: ffmpeg sem xfade (atualize: pkg upgrade ffmpeg)"
python -c "import PIL; print('Pillow', PIL.__version__)"
