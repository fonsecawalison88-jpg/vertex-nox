"""Títulos, legendas e destaques visuais em ASS (queimados numa única passada com libass).

Elementos do estilo Bloop / dossiê VÉRTEX NÓX:
- legenda pop palavra-chave em amarelo (blocos curtos, escala que "salta");
- gancho na tela nos primeiros segundos;
- etiqueta no topo de cada cena com efeito de máquina de escrever;
- palavra gigante com tremor;
- flash branco nos cortes marcados;
- cartela "ARQUIVO VÉRTEX Nº ..." (título/capítulo).
"""
import random, re


def _t(s):
    s = max(0.0, s)
    h, r = divmod(s, 3600)
    m, r = divmod(r, 60)
    return f"{int(h)}:{int(m):02d}:{r:05.2f}"


def _esc(txt):
    return txt.replace("{", "(").replace("}", ")").replace("\n", "\\N")


def cabecalho(w, h, est, formato):
    c, f, lg = est["cores"], est["fontes"], est["legenda"][formato]
    k = h / 1080 if w > h else w / 1080
    estilos = [
        # Nome, Fonte, Tam, Prim, Sec, Contorno, Fundo, Neg, It, Sub, Ris, ScX, ScY, Esp, Ang, Borda, Cont, Somb, Alin, ML, MR, MV
        ("Legenda", f["legenda"], int(lg["tamanho"] * k), c["texto"], c["destaque"], c["contorno"], "&H96000000", 0, 0, 0, 0, 100, 100, 1, 0, 1, int(5 * k), int(2 * k), lg["alinhamento"], int(60 * k), int(60 * k), int(lg["margem_v"] * k)),
        ("Gancho", f["gigante"], int(86 * k * (1.25 if h > w else 1)), c["texto"], c["destaque"], c["contorno"], "&H96000000", 0, 0, 0, 0, 100, 100, 1, 0, 1, int(6 * k), int(3 * k), 8, 70, 70, int(h * 0.12)),
        ("Etiqueta", f["etiqueta"], int(34 * k), c["etiqueta_texto"], c["texto"], c["etiqueta_fundo"], c["etiqueta_fundo"], 0, 0, 0, 0, 100, 100, 2, 0, 3, int(12 * k), 0, 7, int(50 * k), 50, int(h * (0.06 if h > w else 0.05))),
        ("Gigante", f["gigante"], int((260 if h > w else 230) * k), c["destaque"], c["texto"], c["contorno"], "&HB4000000", 0, 0, 0, 0, 100, 100, 4, 0, 1, int(9 * k), int(5 * k), 5, 20, 20, 0),
        ("Titulo", f["titulo"], int(150 * k), c["texto"], c["texto"], c["contorno"], "&H00000000", 0, 0, 0, 0, 100, 100, 14, 0, 1, int(2 * k), 0, 5, 40, 40, 0),
        ("Sub", f["etiqueta"], int(44 * k), c["destaque"], c["texto"], c["contorno"], "&H00000000", 0, 0, 0, 0, 100, 100, 6, 0, 1, int(1 * k), 0, 5, 40, 40, 0),
        ("Flash", "Arial", 10, "&H00FFFFFF", "&H00FFFFFF", "&H00FFFFFF", "&H00FFFFFF", 0, 0, 0, 0, 100, 100, 0, 0, 1, 0, 0, 7, 0, 0, 0),
    ]
    linhas = ["[Script Info]", "ScriptType: v4.00+", f"PlayResX: {w}", f"PlayResY: {h}",
              "WrapStyle: 0", "ScaledBorderAndShadow: yes", "", "[V4+ Styles]",
              "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding"]
    for e in estilos:
        linhas.append("Style: " + ",".join(str(x) for x in e) + ",1")
    linhas += ["", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    return linhas


def _ev(camada, ini, fim, estilo, texto):
    return f"Dialogue: {camada},{_t(ini)},{_t(fim)},{estilo},,0,0,0,,{texto}"


def legendas_pop(palavras, destaques, est, maximo=3):
    """Blocos de até N palavras; quebra em pontuação; palavras-chave em amarelo."""
    cor = est["cores"]["destaque"]
    pop, esc = est["legenda"]["pop_ms"], est["legenda"]["escala_pop"]
    chaves = {re.sub(r"[^\w]", "", d.lower()) for d in destaques}
    blocos, atual = [], []
    for p in palavras:
        atual.append(p)
        if len(atual) >= maximo or re.search(r"[.!?…,;:]$", p[2]):
            blocos.append(atual)
            atual = []
    if atual:
        blocos.append(atual)
    ev = []
    for i, b in enumerate(blocos):
        ini = b[0][0]
        fim = blocos[i + 1][0][0] if i + 1 < len(blocos) else b[-1][1] + 0.3
        fim = min(fim, b[-1][1] + 0.6)
        partes = []
        for _, _, w in b:
            limpo = re.sub(r"[^\w]", "", w.lower())
            txt = _esc(w.upper().rstrip(",;"))
            partes.append(f"{{\\c{cor}}}{txt}{{\\c&HFFFFFF&}}" if limpo in chaves else txt)
        efeito = f"{{\\fscx{esc}\\fscy{esc}\\t(0,{pop},\\fscx100\\fscy100)}}"
        ev.append(_ev(5, ini, fim, "Legenda", efeito + " ".join(partes)))
    return ev


def gancho(texto, ini, fim, est):
    cor = est["cores"]["destaque"]
    txt = _esc(texto.upper())
    txt = re.sub(r"\*(.+?)\*", lambda m: f"{{\\c{cor}}}{m.group(1)}{{\\c&HFFFFFF&}}", txt)
    return [_ev(6, ini, fim, "Gancho", "{\\fad(120,200)\\fscx125\\fscy125\\t(0,160,\\fscx100\\fscy100)}" + txt)]


def etiqueta(texto, ini, fim, passo=0.035):
    """Efeito máquina de escrever: revela caractere a caractere, depois fica fixa."""
    txt = texto.upper()
    ev, t = [], ini
    for i in range(1, len(txt) + 1):
        prox = t + passo if i < len(txt) else fim
        ev.append(_ev(4, t, min(prox, fim), "Etiqueta", "{\\fad(0,250)}" + _esc(" " + txt[:i] + " ") if i == len(txt) else _esc(" " + txt[:i] + " ")))
        t += passo
        if t >= fim:
            break
    return ev


def gigante(palavra, ini, dur, w, h, seed=0, forca=7):
    """Palavra gigante com tremor (posições aleatórias a cada 2 quadros)."""
    rnd = random.Random(seed)
    ev, t, passo = [], ini, 2 / 30
    cx, cy = w / 2, h / 2
    txt = _esc(palavra.upper())
    primeiro = True
    while t < ini + dur:
        dx, dy, rz = rnd.uniform(-forca, forca), rnd.uniform(-forca, forca), rnd.uniform(-1.2, 1.2)
        pop = "\\fscx150\\fscy150\\t(0,140,\\fscx100\\fscy100)" if primeiro else ""
        fad = "\\fad(0,180)" if t + passo >= ini + dur else ""
        ev.append(_ev(7, t, min(t + passo, ini + dur), "Gigante",
                      f"{{\\pos({cx + dx:.0f},{cy + dy:.0f})\\frz{rz:.2f}{pop}{fad}}}{txt}"))
        primeiro = False
        t += passo
    return ev


def flash(t, w, h, dur=0.28):
    return [_ev(9, t, t + dur, "Flash", f"{{\\an7\\pos(0,0)\\p1\\fad(0,{int(dur * 1000) - 40})\\1a&H10&}}m 0 0 l {w} 0 {w} {h} 0 {h}")]


def cartela(titulo, sub, ini, dur, w, h):
    y = h / 2
    return [
        _ev(8, ini, ini + dur, "Titulo", f"{{\\pos({w / 2:.0f},{y - h * 0.03:.0f})\\fad(500,600)\\fsp30\\t(0,{int(dur * 1000)},\\fsp10)}}{_esc(titulo.upper())}"),
        _ev(8, ini + 0.5, ini + dur, "Sub", f"{{\\pos({w / 2:.0f},{y + h * 0.075:.0f})\\fad(400,600)}}{_esc(sub.upper())}"),
    ]
