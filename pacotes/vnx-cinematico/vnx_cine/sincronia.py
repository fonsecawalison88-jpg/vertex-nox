"""Sincronização da narração.

Ordem de precisão:
1. Legenda da narração (SRT/VTT do Edge TTS ou do app da voz) → linha do tempo por palavra
   → cada cena começa na 1ª palavra do seu texto (exato).
2. Sem legenda: pausas (silencedetect) + distribuição proporcional ao nº de letras,
   encaixando cada limite na pausa mais próxima (método aprovado nos vídeos longos).
"""
import re
from .util import rodar, duracao

TS = re.compile(r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)")
TS_CURTO = re.compile(r"(?:(\d+):)?(\d+):(\d+)[.](\d+)\s*-->\s*(?:(\d+):)?(\d+):(\d+)[.](\d+)")


def _seg(h, m, s, ms):
    return int(h or 0) * 3600 + int(m) * 60 + int(s) + int(ms.ljust(3, "0")[:3]) / 1000


def ler_legenda(caminho):
    """Lê SRT ou VTT → [(ini, fim, texto)]."""
    cues, bloco = [], None
    for linha in open(caminho, encoding="utf-8-sig"):
        linha = linha.strip()
        m = TS.search(linha) or TS_CURTO.search(linha)
        if m:
            g = m.groups()
            bloco = [_seg(*g[0:4]), _seg(*g[4:8]), []]
            cues.append(bloco)
        elif linha and bloco is not None and not linha.isdigit() and linha != "WEBVTT":
            bloco[2].append(re.sub(r"<[^>]+>", "", linha))
        elif not linha:
            bloco = None
    return [(a, b, " ".join(t)) for a, b, t in cues if t]


def palavras_de_legenda(cues):
    """Distribui as palavras de cada cue pelo tempo, proporcional ao tamanho."""
    out = []
    for ini, fim, txt in cues:
        ps = txt.split()
        if not ps:
            continue
        pesos = [len(p) + 1.5 for p in ps]
        tot, t = sum(pesos), ini
        for p, w in zip(ps, pesos):
            d = (fim - ini) * w / tot
            out.append((t, t + d, p))
            t += d
    return out


def pausas(audio, limiar_db=-38, minimo=0.3):
    r = rodar(["ffmpeg", "-hide_banner", "-i", audio, "-af",
               f"silencedetect=n={limiar_db}dB:d={minimo}", "-f", "null", "-"])
    ini = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", r.stderr)]
    fim = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", r.stderr)]
    return [(a + b) / 2 for a, b in zip(ini, fim)]


def _norm(p):
    return re.sub(r"[^\wà-ú]", "", p.lower())


def tempos_cenas(cenas, audio, palavras=None, min_cena=2.6, janela=3.0):
    """Devolve lista de (inicio, duracao) por cena cobrindo toda a narração."""
    total = duracao(audio)
    n = len(cenas)
    fixos = [c.get("duracao") for c in cenas]
    textos = [c.get("texto", "") for c in cenas]
    inicios = None
    if palavras and any(textos):
        # 1) alinhamento por palavras
        inicios, idx = [], 0
        for t in textos:
            inicios.append(palavras[min(idx, len(palavras) - 1)][0] if palavras else 0)
            idx += len(t.split())
        inicios[0] = 0.0
        inicios = [max(0.0, x - 0.12) if i else 0.0 for i, x in enumerate(inicios)]
    else:
        # 2) proporcional às letras + encaixe nas pausas
        pesos = [max(len(re.sub(r"\s", "", t)), 1) for t in textos]
        if not any(textos):
            pesos = [1] * n
        soma, acc, inicios = sum(pesos), 0, []
        ps = pausas(audio)
        for p in pesos:
            alvo = total * acc / soma
            perto = min(ps, key=lambda x: abs(x - alvo)) if ps else alvo
            inicios.append(perto if acc and abs(perto - alvo) <= janela else alvo)
            acc += p
        inicios[0] = 0.0
    # durações fixas (ex.: cartela de título) têm prioridade
    for i, f in enumerate(fixos):
        if f and i + 1 < n:
            inicios[i + 1] = inicios[i] + float(f)
    # garante ordem e duração mínima
    for i in range(1, n):
        inicios[i] = max(inicios[i], inicios[i - 1] + min_cena)
    fim_total = max(total + 0.6, inicios[-1] + min_cena)
    durs = [(inicios[i + 1] if i + 1 < n else fim_total) - inicios[i] for i in range(n)]
    return list(zip(inicios, durs)), fim_total


def palavras_sem_legenda(cenas, tempos):
    """Fallback: espalha o texto de cada cena dentro do seu intervalo."""
    out = []
    for c, (ini, dur) in zip(cenas, tempos):
        ps = c.get("texto", "").split()
        if not ps:
            continue
        util = dur * 0.92
        pesos = [len(p) + 1.5 for p in ps]
        tot, t = sum(pesos), ini + 0.05
        for p, w in zip(ps, pesos):
            d = util * w / tot
            out.append((t, t + d, p))
            t += d
    return out
