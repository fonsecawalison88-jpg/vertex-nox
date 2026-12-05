"""Movimentos de câmera (Ken Burns cinematográfico) e color grade VÉRTEX NÓX.

Tudo vira expressão do filtro zoompan do FFmpeg, com easing suave (smoothstep),
superamostragem para evitar tremido e alternância automática entre presets.
"""

PRESETS = ["zoom_in", "pan_dir", "zoom_out", "pan_esq", "push", "subir", "pull", "descer"]


def _ease(n):
    p = f"(on/{max(n - 1, 1)})"
    return f"({p}*{p}*(3-2*{p}))"  # smoothstep


def zoompan(preset, n_quadros, w, h, fps, z=0.12):
    """Retorna filtro zoompan para uma imagem parada (n_quadros de saída)."""
    e = _ease(n_quadros)
    cx, cy = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    livre_x, livre_y = "(iw-iw/zoom)", "(ih-ih/zoom)"
    zf = 1 + z
    m = {
        "zoom_in":  (f"1+{z}*{e}", cx, cy),
        "zoom_out": (f"{zf}-{z}*{e}", cx, cy),
        "pan_dir":  (f"{zf}", f"{livre_x}*{e}", cy),
        "pan_esq":  (f"{zf}", f"{livre_x}*(1-{e})", cy),
        "push":     (f"1+{z * 1.6:.3f}*{e}", cx, f"{livre_y}*0.42"),
        "pull":     (f"{1 + z * 1.6:.3f}-{z * 1.6:.3f}*{e}", cx, f"{livre_y}*0.42"),
        "subir":    (f"{zf}", cx, f"{livre_y}*(1-{e})"),
        "descer":   (f"{zf}", cx, f"{livre_y}*{e}"),
        "fixo":     ("1.0", cx, cy),
        # tremor: push curto com micro-chacoalhada (momentos de choque)
        "tremor":   (f"1+{z}*{e}", f"{cx}+4*sin(on*2.1)", f"{cy}+3*cos(on*2.7)"),
    }
    zexp, xexp, yexp = m.get(preset, m["zoom_in"])
    return (f"zoompan=z='{zexp}':x='{xexp}':y='{yexp}':d={n_quadros}"
            f":s={w}x{h}:fps={fps}")


def trajeto(pontos, n_quadros, w, h, fps):
    """Câmera que percorre pontos (cx, cy, zoom normalizados) — usado no painel de investigação.

    Cada ponto tem uma pausa (60% do trecho) e um deslocamento suave (40%).
    """
    k = len(pontos)
    if k == 1:
        cx, cy, z = pontos[0]
        return trajeto([(cx, cy, z * 0.92), (cx, cy, z)], n_quadros, w, h, fps)
    seg = n_quadros / (k - 1)

    def interp(idx):
        expr = f"{pontos[-1][idx]}"
        for i in range(k - 2, -1, -1):
            a, b = pontos[i][idx], pontos[i + 1][idx]
            ini = i * seg
            fim = (i + 1) * seg
            mov_ini = ini + seg * 0.6  # segura no ponto, depois desliza
            p = f"clip((on-{mov_ini:.1f})/{seg * 0.4:.1f},0,1)"
            s = f"({p}*{p}*(3-2*{p}))"
            expr = f"if(lt(on,{fim:.1f}),{a}+({b}-{a})*{s},{expr})"
        return expr

    zexp = interp(2)
    xexp = f"({interp(0)})*iw-iw/zoom/2"
    yexp = f"({interp(1)})*ih-ih/zoom/2"
    return (f"zoompan=z='{zexp}':x='{xexp}':y='{yexp}':d={n_quadros}"
            f":s={w}x{h}:fps={fps}")


def grade(est, w, h):
    """Color grade do canal: contraste, azul frio x laranja, vinheta e grão de filme."""
    g = est["grade"]
    return (f"eq=contrast={g['contraste']}:saturation={g['saturacao']}:brightness={g['brilho']},"
            f"{g['teal_laranja']},vignette={g['vinheta']},"
            f"noise=alls={g['grao']}:allf=t,format=yuv420p")


def preparar_imagem(w, h, s):
    """Escala/corta a imagem para a superamostragem antes do zoompan (evita serrilhado)."""
    W, H = int(w * s), int(h * s)
    return f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1"


def deriva_video(w, h, dur, preset):
    """Movimento leve sobre clipes de vídeo (Flow): crop animado no tempo."""
    W, H = int(w * 1.08), int(h * 1.08)
    p = f"min(t/{max(dur, 0.1):.2f},1)"
    x = {"pan_esq": f"(iw-ow)*(1-{p})", "pan_dir": f"(iw-ow)*{p}"}.get(preset, "(iw-ow)/2")
    y = {"subir": f"(ih-oh)*(1-{p})", "descer": f"(ih-oh)*{p}"}.get(preset, "(ih-oh)/2")
    return (f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
            f"crop={w}:{h}:x='{x}':y='{y}',setsar=1")
