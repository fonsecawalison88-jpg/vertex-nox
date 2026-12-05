"""Trilha sonora, efeitos sonoros e mixagem final (-14 LUFS, TP -1.5, 2 passadas).

- Banco de SFX: sintetizado localmente com FFmpeg (whoosh, impacto, obturador, riser,
  batida grave) + amostras CC0 do pacote (datilografia, pop, plop, VHS).
- Trilha: arquivo do usuário (loop) ou drone sombrio procedural + vento (estilo do canal).
- Ducking da trilha pela voz (sidechaincompress).
"""
import json, os, re
from .util import ffmpeg, rodar, SONS, log

SINTESE = {
    "whoosh":   "anoisesrc=color=pink:d=0.9:a=0.9,highpass=f=350,lowpass=f=3800,afade=t=in:d=0.42:curve=exp,afade=t=out:st=0.42:d=0.48:curve=exp",
    "impacto":  "sine=f=46:d=1.8,volume=1.6,afade=t=out:d=1.8:curve=exp[a];anoisesrc=color=brown:d=0.5,lowpass=f=260,afade=t=out:d=0.5:curve=exp[b];[a][b]amix=inputs=2:normalize=0",
    "obturador": "anoisesrc=color=white:d=0.05,highpass=f=1800,volume=0.8[a];anoisesrc=color=white:d=0.07,highpass=f=1200,adelay=95|95,volume=0.6[b];[a][b]amix=inputs=2:normalize=0,apad=pad_dur=0.2",
    "riser":    "anoisesrc=color=white:d=2.2:a=0.6,bandpass=f=2600:w=1800,afade=t=in:d=2.1:curve=exp,afade=t=out:st=2.1:d=0.1",
    "batida":   "sine=f=58:d=0.9,afade=t=out:d=0.9:curve=exp,volume=1.4",
}
AMOSTRAS = {"datilografia": "datilografia.ogg", "pop": "pop.ogg", "plop": "plop.ogg", "vhs": "vhs.ogg"}


def banco(pasta):
    """Gera (uma vez) os SFX sintetizados. Retorna dict nome→arquivo."""
    os.makedirs(pasta, exist_ok=True)
    out = {}
    for nome, filtro in SINTESE.items():
        arq = os.path.join(pasta, nome + ".wav")
        if not os.path.isfile(arq):
            if ";" in filtro or "[" in filtro:
                ffmpeg(["-filter_complex", filtro + ",aformat=sample_rates=48000:channel_layouts=stereo[o]", "-map", "[o]", arq])
            else:
                ffmpeg(["-f", "lavfi", "-i", filtro, "-af", "aformat=sample_rates=48000:channel_layouts=stereo", arq])
        out[nome] = arq
    for nome, f in AMOSTRAS.items():
        out[nome] = os.path.join(SONS, f)
    return out


def trilha_procedural(dur, saida, est):
    """Drone grave (lá/mi) com respiração lenta + vento marrom (assinatura sonora do canal)."""
    a = est["audio"]
    filtro = (
        f"sine=f=55:d={dur},volume=0.55[s1];sine=f=82.41:d={dur},volume=0.32[s2];"
        f"sine=f=110.3:d={dur},volume=0.12[s3];"
        f"[s1][s2][s3]amix=inputs=3:normalize=0,tremolo=f=0.1:d=0.5,lowpass=f=900,volume={a['trilha_db']}dB[dr];"
        f"anoisesrc=color=brown:d={dur}:a=0.6,highpass=f=60,lowpass=f=420,tremolo=f=0.13:d=0.6,volume={a['vento_db']}dB[vt];"
        f"[dr][vt]amix=inputs=2:normalize=0,afade=t=in:d=2,afade=t=out:st={max(dur - 2.5, 0)}:d=2.5,"
        f"aformat=sample_rates=48000:channel_layouts=stereo[o]")
    ffmpeg(["-filter_complex", filtro, "-map", "[o]", saida])
    return saida


def trilha_arquivo(arquivo, dur, saida, est):
    ffmpeg(["-stream_loop", "-1", "-i", arquivo, "-t", f"{dur}", "-af",
            f"volume={est['audio']['trilha_db'] + 6}dB,afade=t=in:d=1.5,afade=t=out:st={max(dur - 3, 0)}:d=3,"
            "aformat=sample_rates=48000:channel_layouts=stereo", saida])
    return saida


def faixa_sfx(eventos, dur, saida, est, sons):
    """eventos: [(tempo, nome, ganho_db, dur_max)] → faixa única de SFX."""
    if not eventos:
        ffmpeg(["-f", "lavfi", "-i", f"anullsrc=r=48000:cl=stereo", "-t", f"{dur}", saida])
        return saida
    args, fil, labs = [], [], []
    base = est["audio"]["sfx_db"]
    for i, (t, nome, g, lim) in enumerate(eventos):
        args += ["-i", sons[nome]]
        ms = int(max(t, 0) * 1000)
        corte = f"atrim=0:{lim}," if lim else ""
        fil.append(f"[{i}:a]{corte}aformat=sample_rates=48000:channel_layouts=stereo,volume={base + g}dB,adelay={ms}|{ms}[e{i}]")
        labs.append(f"[e{i}]")
    fil.append("".join(labs) + f"amix=inputs={len(labs)}:normalize=0:duration=longest,apad,atrim=0:{dur}[o]")
    ffmpeg(args + ["-filter_complex", ";".join(fil), "-map", "[o]", saida])
    return saida


def mixar(voz, trilha, sfx, dur, saida, est, pos_voz, atraso_voz=0.0):
    """Voz tratada + trilha com ducking + SFX → loudnorm 2 passadas → WAV final."""
    a, d = est["audio"], est["audio"]["duck"]
    ms = int(atraso_voz * 1000)
    grafo = (f"[0:a]aformat=sample_rates=48000:channel_layouts=stereo,{pos_voz},adelay={ms}|{ms},apad,atrim=0:{dur},asplit=2[v][vsc];"
             f"[1:a]aformat=sample_rates=48000:channel_layouts=stereo[t];"
             f"[t][vsc]sidechaincompress=threshold={d['threshold']}:ratio={d['ratio']}:attack={d['attack']}:release={d['release']}[td];"
             f"[v][td][2:a]amix=inputs=3:normalize=0:duration=first")
    tmp = saida + ".pre.wav"
    ffmpeg(["-i", voz, "-i", trilha, "-i", sfx, "-filter_complex", grafo + "[o]", "-map", "[o]", tmp])
    # passada 1: medição
    r = rodar(["ffmpeg", "-hide_banner", "-i", tmp, "-af",
               f"loudnorm=I={a['lufs']}:TP={a['tp']}:LRA={a['lra']}:print_format=json", "-f", "null", "-"])
    m = json.loads(re.findall(r"\{[^{}]+\}", r.stderr)[-1])
    ln = (f"loudnorm=I={a['lufs']}:TP={a['tp']}:LRA={a['lra']}:measured_I={m['input_i']}:"
          f"measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:"
          f"offset={m['target_offset']}:linear=true")
    ffmpeg(["-i", tmp, "-af", ln + ",alimiter=limit=0.79:level=false:attack=2:release=60,aresample=48000", saida])
    os.remove(tmp)
    log(f"áudio: entrada {m['input_i']} LUFS → alvo {a['lufs']} LUFS")
    return saida
