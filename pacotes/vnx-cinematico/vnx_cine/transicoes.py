"""Transições entre cenas com xfade, em grupos (evita estourar a memória no Termux).

Cada clipe é renderizado com duração = cena + T (exceto o último), então o
xfade em offset = soma das cenas anteriores mantém a sincronia com a narração.
"""
import os
from .util import ffmpeg, log

TIPOS = {"fade", "fadeblack", "fadewhite", "dissolve", "wipeleft", "wiperight", "slideup",
         "slidedown", "smoothleft", "smoothright", "circleopen", "circleclose", "radial",
         "hblur", "zoomin", "pixelize", "distance", "corte"}


def _xfade(clips, durs, tipos, T, saida, preset, fps):
    if len(clips) == 1:
        ffmpeg(["-i", clips[0], "-c", "copy", saida])
        return
    args, filtros = [], []
    for c in clips:
        args += ["-i", c]
    ant, off = "[0:v]", 0.0
    for i in range(1, len(clips)):
        off += durs[i - 1]
        tp = tipos[i] if tipos[i] in TIPOS else "fade"
        dur_t = 0.04 if tp == "corte" else T
        tp = "fade" if tp == "corte" else tp
        lab = f"[v{i}]"
        filtros.append(f"{ant}[{i}:v]xfade=transition={tp}:duration={dur_t}:offset={off + (T - dur_t):.3f}{lab}")
        ant = lab
    filtros[-1] = filtros[-1].rsplit("[", 1)[0] + ",format=yuv420p[out]"
    ffmpeg(args + ["-filter_complex", ";".join(filtros), "-map", "[out]", "-r", str(fps),
                   "-c:v", "libx264", "-preset", preset, "-crf", "16", "-pix_fmt", "yuv420p", saida])


def juntar(clips, durs, tipos, T, pasta, preset, fps, grupo=12):
    """clips: caminhos; durs: duração útil de cada cena; tipos: transição de ENTRADA de cada cena."""
    if len(clips) <= grupo:
        saida = os.path.join(pasta, "video_transicoes.mp4")
        _xfade(clips, durs, tipos, T, saida, preset, fps)
        return saida
    parciais, pdurs, ptipos = [], [], []
    for g in range(0, len(clips), grupo):
        sub = clips[g:g + grupo]
        saida = os.path.join(pasta, f"grupo_{g // grupo:02d}.mp4")
        log(f"transições: grupo {g // grupo + 1} ({len(sub)} cenas)")
        _xfade(sub, durs[g:g + grupo], tipos[g:g + grupo], T, saida, preset, fps)
        parciais.append(saida)
        pdurs.append(sum(durs[g:g + grupo]))
        ptipos.append(tipos[g])
    saida = os.path.join(pasta, "video_transicoes.mp4")
    _xfade(parciais, pdurs, ptipos, T, saida, preset, fps)
    return saida
