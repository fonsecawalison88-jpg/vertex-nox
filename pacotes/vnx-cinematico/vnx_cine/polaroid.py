"""Molduras Polaroid e painel de investigação (Pillow).

- cartao(): foto em moldura Polaroid (papel envelhecido, rodapé com legenda
  datilografada, fita adesiva, sombra suave, leve rotação).
- cena_polaroid(): fundo desfocado/escurecido + cartão em PNG para o motor animar.
- painel(): quadro de investigação escuro com polaroids, alfinetes, fios vermelhos
  e notas; devolve os pontos de foco para a câmera percorrer.
"""
import math, random
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps, ImageEnhance
from .util import fonte


def _f(nome, tam):
    arq = {"Special Elite": "SpecialElite-Regular.ttf", "Anton": "Anton-Regular.ttf",
           "Bebas Neue": "BebasNeue-Regular.ttf"}.get(nome, nome)
    return ImageFont.truetype(fonte(arq), max(8, int(tam)))


def _cobrir(img, w, h):
    return ImageOps.fit(img.convert("RGB"), (w, h), Image.LANCZOS)


def _papel(w, h, cor, seed):
    base = Image.new("RGB", (w, h), tuple(cor))
    ruido = Image.effect_noise((w, h), 18).convert("L")
    textura = ImageOps.colorize(ruido, (cor[0] - 26, cor[1] - 26, cor[2] - 30), tuple(cor))
    papel = Image.blend(base, textura, 0.45)
    # manchas de envelhecimento nas bordas
    m = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(m)
    d.rectangle([0, 0, w - 1, h - 1], outline=90, width=max(2, w // 60))
    m = m.filter(ImageFilter.GaussianBlur(w // 40))
    sujo = Image.new("RGB", (w, h), (150, 132, 100))
    return Image.composite(sujo, papel, m)


def cartao(foto, largura, legenda="", est=None, rot=None, seed=0):
    """Devolve RGBA do Polaroid (com sombra) já rotacionado."""
    est = est or {}
    rnd = random.Random(seed)
    borda = int(largura * est.get("borda", 0.06))
    rodape = int(largura * est.get("rodape", 0.24))
    lado = largura - 2 * borda
    W, H = largura, borda + lado + rodape
    card = _papel(W, H, est.get("papel", [238, 234, 224]), seed)
    img = foto if isinstance(foto, Image.Image) else Image.open(foto)
    img = _cobrir(img, lado, lado)
    img = ImageEnhance.Color(img).enhance(0.82)
    img = ImageEnhance.Contrast(img).enhance(1.08)
    # leve desbotado quente de filme instantâneo
    img = Image.blend(img, Image.new("RGB", img.size, (255, 214, 170)), 0.06)
    card.paste(img, (borda, borda))
    d = ImageDraw.Draw(card)
    d.rectangle([borda, borda, borda + lado, borda + lado], outline=(40, 36, 32), width=1)
    if legenda:
        tam = rodape * 0.30
        fn = _f(est.get("fonte", "Special Elite"), tam)
        while d.textlength(legenda, font=fn) > lado and tam > 10:
            tam *= 0.9
            fn = _f(est.get("fonte", "Special Elite"), tam)
        tw = d.textlength(legenda, font=fn)
        d.text(((W - tw) / 2, borda + lado + rodape * 0.30), legenda, font=fn, fill=(34, 30, 38))
    if est.get("fita", True):
        fw, fh = int(W * 0.34), int(W * 0.09)
        fita = Image.new("RGBA", (fw, fh), (226, 216, 180, 150))
        fita = fita.rotate(rnd.uniform(-8, 8), expand=True, resample=Image.BICUBIC)
        card = card.convert("RGBA")
        card.alpha_composite(fita, (int(W / 2 - fita.width / 2), 0))
    card = card.convert("RGBA")
    rot = rnd.uniform(-est.get("rotacao_max", 6), est.get("rotacao_max", 6)) if rot is None else rot
    card = card.rotate(rot, expand=True, resample=Image.BICUBIC)
    return _sombra(card, est.get("sombra", 26))


def _sombra(rgba, raio):
    pad = raio * 2
    out = Image.new("RGBA", (rgba.width + pad * 2, rgba.height + pad * 2), (0, 0, 0, 0))
    a = rgba.split()[-1]
    sh = Image.new("RGBA", rgba.size, (0, 0, 0, 200))
    sh.putalpha(a.point(lambda v: int(v * 0.75)))
    out.alpha_composite(sh, (pad + raio // 3, pad + raio // 2))
    out = out.filter(ImageFilter.GaussianBlur(raio // 2))
    out.alpha_composite(rgba, (pad, pad))
    return out


def cena_polaroid(foto, w, h, legenda, est, seed, pasta, nome):
    """Gera fundo (desfocado, escuro) + cartão PNG. Retorna (fundo, cartao, x, y)."""
    img = Image.open(foto)
    fundo = _cobrir(img, w, h).filter(ImageFilter.GaussianBlur(max(w, h) // 60))
    fundo = ImageEnhance.Brightness(fundo).enhance(0.38)
    fundo = ImageEnhance.Color(fundo).enhance(0.6)
    largura = int(min(w, h) * (0.62 if h > w else 0.46))
    c = cartao(img, largura, legenda, est, seed=seed)
    f_arq, c_arq = f"{pasta}/{nome}_fundo.jpg", f"{pasta}/{nome}_cartao.png"
    fundo.save(f_arq, quality=94)
    c.save(c_arq)
    x = (w - c.width) // 2
    y = (h - c.height) // 2 - (int(h * 0.04) if h > w else 0)
    return f_arq, c_arq, x, y


def _fundo_painel(W, H, est, seed):
    cor = est.get("cortica", [92, 66, 44])
    ruido = Image.effect_noise((W // 4, H // 4), 60).convert("L").resize((W, H), Image.BICUBIC)
    base = ImageOps.colorize(ruido, tuple(max(0, c - 55) for c in cor), tuple(cor))
    fino = Image.effect_noise((W, H), 30).convert("L")
    base = Image.blend(base, ImageOps.colorize(fino, (20, 14, 10), tuple(cor)), 0.35)
    if est.get("modo", "escuro") == "escuro":
        base = ImageEnhance.Brightness(base).enhance(0.55)
    # vinheta forte (luz de mesa no centro)
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).ellipse([-W * 0.15, -H * 0.2, W * 1.15, H * 1.2], fill=255)
    m = m.filter(ImageFilter.GaussianBlur(min(W, H) // 5))
    escuro = Image.new("RGB", (W, H), tuple(est.get("fundo", [26, 22, 20])))
    return Image.composite(base, escuro, m).convert("RGBA")


def _alfinete(d, x, y, r, cor):
    d.ellipse([x - r + r // 3, y - r + r // 2, x + r + r // 3, y + r + r // 2], fill=(0, 0, 0, 120))
    d.ellipse([x - r, y - r, x + r, y + r], fill=tuple(cor) + (255,))
    d.ellipse([x - r // 3 - r // 4, y - r // 2 - r // 4, x - r // 4 + r // 6, y - r // 6], fill=(255, 190, 190, 220))


def _fio(d, a, b, cor, larg):
    """Fio vermelho com leve barriga (curva quadrática)."""
    (x1, y1), (x2, y2) = a, b
    dist = math.hypot(x2 - x1, y2 - y1)
    mx, my = (x1 + x2) / 2, (y1 + y2) / 2 + dist * 0.06
    pts = []
    for i in range(41):
        t = i / 40
        pts.append(((1 - t) ** 2 * x1 + 2 * (1 - t) * t * mx + t * t * x2,
                    (1 - t) ** 2 * y1 + 2 * (1 - t) * t * my + t * t * y2))
    d.line([(x + 2, y + 3) for x, y in pts], fill=(0, 0, 0, 110), width=larg)
    d.line(pts, fill=tuple(cor) + (255,), width=larg)


def painel(fotos, w, h, est_pol, est_pain, s, seed, saida, notas=None, fios=None):
    """Monta o painel de investigação em resolução s× (para a câmera percorrer sem perder nitidez).

    fotos: [{"arquivo":..., "legenda":...}, ...]  (2 a 6 funcionam melhor)
    notas: [{"texto":..., "perto": idx}]   fios: [[i, j], ...] (padrão: em sequência)
    Retorna lista de pontos (cx, cy, zoom) normalizados para camera.trajeto().
    """
    rnd = random.Random(seed)
    W, H = int(w * s), int(h * s)
    quadro = _fundo_painel(W, H, est_pain, seed)
    n = len(fotos)
    vertical = h > w
    cols = 2 if vertical else min(3, max(2, math.ceil(n / 2)))
    linhas = math.ceil(n / cols)
    larg = int(min(W / cols, H / max(linhas, 1)) * 0.62)
    centros = []
    for i, f in enumerate(fotos):
        c, l = i % cols, i // cols
        cx = W * (c + 0.5) / cols + rnd.uniform(-0.05, 0.05) * W
        cy = H * (l + 0.5) / linhas + rnd.uniform(-0.04, 0.04) * H
        card = cartao(f["arquivo"], larg, f.get("legenda", ""), est_pol, seed=seed + i)
        quadro.alpha_composite(card, (int(cx - card.width / 2), int(cy - card.height / 2)))
        centros.append((cx, cy - card.height * 0.38))
    d = ImageDraw.Draw(quadro)
    fios = fios if fios is not None else [[i, i + 1] for i in range(n - 1)]
    for a, b in fios:
        if a < n and b < n:
            _fio(d, centros[a], centros[b], est_pain.get("fio", [178, 24, 24]), max(3, int(W / 520)))
    for (x, y) in centros:
        _alfinete(d, int(x), int(y), max(8, int(W / 150)), est_pain.get("alfinete", [200, 30, 30]))
    for nt in notas or []:
        i = min(nt.get("perto", 0), n - 1)
        nw = int(larg * 0.55)
        nota = Image.new("RGBA", (nw, int(nw * 0.75)), tuple(est_pain.get("nota", [236, 214, 120])) + (255,))
        dn = ImageDraw.Draw(nota)
        fn = _f("Special Elite", nw * 0.12)
        y = nw * 0.08
        for linha in _quebrar(nt["texto"], dn, fn, nw * 0.86):
            dn.text((nw * 0.07, y), linha, font=fn, fill=(40, 28, 20))
            y += nw * 0.15
        nota = _sombra(nota.rotate(rnd.uniform(-7, 7), expand=True, resample=Image.BICUBIC), 12)
        cx, cy = centros[i]
        quadro.alpha_composite(nota, (int(min(W - nota.width, cx + larg * 0.25)), int(min(H - nota.height, cy + larg * 0.7))))
    quadro.convert("RGB").save(saida, quality=93)
    zoom = 1.9 if n > 2 else 1.5
    pontos = [(0.5, 0.5, 1.0)] + [(x / W, (y + larg * 0.4) / H, zoom) for x, y in centros] + [(0.5, 0.5, 1.02)]
    return pontos


def _quebrar(txt, d, fn, maxw):
    linhas, atual = [], ""
    for p in txt.split():
        t = (atual + " " + p).strip()
        if d.textlength(t, font=fn) > maxw and atual:
            linhas.append(atual)
            atual = p
        else:
            atual = t
    return linhas + ([atual] if atual else [])
