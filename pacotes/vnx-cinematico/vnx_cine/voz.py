"""Narração: voz de referência 'Lucas Calmo' para Shorts.

Política (sem serviços pagos):
1. Se existir o MP3 da narração (gerado por você com a voz Lucas Calmo no app de origem),
   ele é usado como está e só recebe o tratamento de voz do perfil.
2. Shorts (modo 'arquivo_obrigatorio'): sem o MP3 o render PARA — nunca troca por Edge TTS.
3. Vídeo longo: sem o MP3, gera com Edge TTS (gratuito) + legenda SRT.
"""
import os, shutil, subprocess
from .util import config, log


def obter(projeto, pasta_proj, formato, saida_dir):
    perfil = config("voz")[formato]
    arq = projeto.get("narracao") or perfil["arquivo"]
    arq = arq if os.path.isabs(arq) else os.path.join(pasta_proj, arq)
    leg = projeto.get("legenda_narracao")
    leg = (leg if os.path.isabs(leg) else os.path.join(pasta_proj, leg)) if leg else None
    if os.path.isfile(arq):
        if not leg:
            for ext in (".srt", ".vtt"):
                cand = os.path.splitext(arq)[0] + ext
                if os.path.isfile(cand):
                    leg = cand
        log(f"voz: usando arquivo de referência ({perfil['referencia']}): {os.path.basename(arq)}")
        return arq, leg, perfil
    if perfil.get("modo") == "arquivo_obrigatorio":
        raise SystemExit(f"PARADO: MP3 da voz {perfil['referencia']} não encontrado em {arq}. "
                         "Forneça o arquivo manualmente (sem substituição automática).")
    texto = projeto.get("texto_narracao") or " ".join(c.get("texto", "") for c in projeto["cenas"])
    if not texto.strip():
        raise SystemExit("Sem narração: coloque o MP3 em voz/narracao.mp3 ou preencha 'texto' das cenas.")
    if not shutil.which("edge-tts"):
        raise SystemExit("MP3 da narração ausente e edge-tts não instalado (pip install edge-tts).")
    e = perfil["edge_tts"]
    os.makedirs(saida_dir, exist_ok=True)
    txt = os.path.join(saida_dir, "narracao.txt")
    open(txt, "w", encoding="utf-8").write(texto)
    mp3, srt = os.path.join(saida_dir, "narracao.mp3"), os.path.join(saida_dir, "narracao.srt")
    log(f"voz: arquivo ausente (formato longo) → Edge TTS {e['voz']} (grátis)")
    subprocess.run(["edge-tts", "--voice", e["voz"], f"--rate={e['rate']}", f"--pitch={e['pitch']}",
                    f"--volume={e['volume']}", "--file", txt, "--write-media", mp3,
                    "--write-subtitles", srt], check=True)
    return mp3, srt, perfil
