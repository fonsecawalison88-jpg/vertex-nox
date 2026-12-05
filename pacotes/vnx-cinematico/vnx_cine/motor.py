"""Motor de edição e renderização VÉRTEX NÓX.

Fluxo: voz → sincronia → clipes por cena (câmera + grade) → transições → textos ASS
→ SFX + trilha + mix -14 LUFS → MP4 final (yuv420p, high@4.1, faststart).
Etapas com cache por assinatura: rodar de novo retoma de onde parou, sem refazer.
"""
import os, random
from . import camera, polaroid, titulos, transicoes, audio, sincronia, voz
from .util import carregar_json, config, ffmpeg, duracao, assinatura, em_cache, marcar, perfil_render, log, FONTES

EXT_IMG = (".jpg", ".jpeg", ".png", ".webp")


class Render:
    def __init__(self, arq_projeto, saida=None, rapido=False, previa=False):
        self.arq = os.path.abspath(arq_projeto)
        self.base = os.path.dirname(self.arq)
        self.p = carregar_json(self.arq)
        self.est = config("estilo")
        self.formato = self.p.get("formato", "longo")
        f = self.est["formatos"][self.formato]
        esc = 0.5 if previa else 1.0
        self.w, self.h = int(f["w"] * esc) // 2 * 2, int(f["h"] * esc) // 2 * 2
        self.s = 1.0 if previa else self.est["camera"]["superamostragem"]
        self.fps = self.est["fps"]
        self.preset, self.crf = perfil_render(rapido or previa)
        self.T = self.est["transicao"]["duracao"]
        self.dir = os.path.abspath(saida or os.path.join(self.base, "render", self.p.get("id", "video")))
        self.tmp = os.path.join(self.dir, "_trabalho")
        os.makedirs(self.tmp, exist_ok=True)
        self.zoom = self.est["camera"]["zoom_short" if self.formato == "short" else "zoom_longo"]

    def cam(self, a):
        return a if os.path.isabs(a) else os.path.join(self.base, a)

    # ---------- planejamento ----------
    def planejar(self):
        self.voz, leg, self.perfil = voz.obter(self.p, self.base, self.formato, self.tmp)
        cenas = self.p["cenas"]
        palavras = sincronia.palavras_de_legenda(sincronia.ler_legenda(leg)) if leg else None
        min_c = 1.8 if self.formato == "short" else 2.6
        self.atraso = float(self.p.get("atraso_voz", 0))
        tempos, self.total = sincronia.tempos_cenas(cenas, self.voz, palavras, min_cena=min_c)
        if self.atraso:
            tempos = [(0.0 if i == 0 else a + self.atraso, d + (self.atraso if i == 0 else 0)) for i, (a, d) in enumerate(tempos)]
            self.total += self.atraso
            if palavras:
                palavras = [(a + self.atraso, b + self.atraso, w) for a, b, w in palavras]
        self.palavras = palavras or sincronia.palavras_sem_legenda(cenas, tempos)
        # expande cenas com várias imagens (C01, C01b, C01c) em subcenas
        plano, rot = [], 0
        for i, (c, (ini, dur)) in enumerate(zip(cenas, tempos)):
            imgs = c.get("imagens") or ([c["arquivo"]] if c.get("arquivo") else [None])
            n = max(1, min(len(imgs), int(dur // min_c)))
            for k in range(n):
                sub = dict(c) if k == 0 else {"tipo": c.get("tipo", "imagem"), "transicao": "fade"}
                sub["arquivo"] = imgs[k]
                if sub.get("camera", "auto") == "auto":
                    sub["camera"] = camera.PRESETS[rot % len(camera.PRESETS)]
                    rot += 1
                plano.append((sub, ini + dur * k / n, dur / n, i))
        self.plano = plano
        log(f"plano: {len(cenas)} cenas → {len(plano)} clipes, {self.total:.1f}s, {self.w}x{self.h}")

    # ---------- clipes ----------
    def clipe(self, idx, c, dur):
        ultimo = idx == len(self.plano) - 1
        L = dur + (0 if ultimo else self.T)
        n = max(2, round(L * self.fps))
        saida = os.path.join(self.tmp, f"clipe_{idx:03d}.mp4")
        assin = assinatura(c, L, self.w, self.h, self.s, self.crf, self.cam(c["arquivo"]) if c.get("arquivo") else "")
        if em_cache(saida, assin):
            return saida
        tipo = c.get("tipo", "imagem")
        g = camera.grade(self.est, self.w, self.h)
        cod = ["-c:v", "libx264", "-preset", self.preset, "-crf", str(max(self.crf - 2, 14)), "-pix_fmt", "yuv420p", "-an"]
        prep = camera.preparar_imagem(self.w, self.h, self.s)
        if tipo == "imagem":
            zp = camera.zoompan(c["camera"], n, self.w, self.h, self.fps, self.zoom)
            ffmpeg(["-i", self.cam(c["arquivo"]), "-vf", f"{prep},{zp},{g}", "-frames:v", str(n)] + cod + [saida])
        elif tipo == "video":
            ffmpeg(["-stream_loop", "-1", "-i", self.cam(c["arquivo"]), "-t", f"{L:.3f}", "-vf",
                    f"fps={self.fps},{camera.deriva_video(self.w, self.h, L, c['camera'])},{g}"] + cod + [saida])
        elif tipo == "polaroid":
            fundo, cartao, x, y = polaroid.cena_polaroid(self.cam(c["arquivo"]), self.w, self.h, c.get("legenda_foto", ""),
                                                        self.est["polaroid"], idx, self.tmp, f"pol_{idx:03d}")
            E = self.est["polaroid"]["entrada_s"]
            zp = camera.zoompan("zoom_in", n, self.w, self.h, self.fps, 0.06)
            ch = self.h
            yexp = f"if(lt(t,{E}),{y}-({ch}+{y})*pow(1-t/{E},3),{y}+3*sin(t*0.9))"
            ffmpeg(["-i", fundo, "-loop", "1", "-framerate", str(self.fps), "-i", cartao, "-filter_complex",
                    f"[0:v]{prep},{zp}[bg];[1:v]format=rgba[c];[bg][c]overlay=x={x}:y='{yexp}':shortest=1,{g}",
                    "-frames:v", str(n)] + cod + [saida])
        elif tipo == "painel":
            quadro = os.path.join(self.tmp, f"painel_{idx:03d}.jpg")
            fotos = [{"arquivo": self.cam(f["arquivo"]), "legenda": f.get("legenda", "")} for f in c["fotos"]]
            pts = polaroid.painel(fotos, self.w, self.h, self.est["polaroid"], self.est["painel"], max(self.s, 1.5),
                                  idx, quadro, c.get("notas"), c.get("fios"))
            zp = camera.trajeto(pts, n, self.w, self.h, self.fps)
            ffmpeg(["-i", quadro, "-vf", f"{zp},{g}", "-frames:v", str(n)] + cod + [saida])
        elif tipo == "titulo":
            if c.get("arquivo"):
                zp = camera.zoompan("push", n, self.w, self.h, self.fps, 0.08)
                vf = f"{prep},{zp},eq=brightness=-0.18:saturation=0.6,{g}"
                ffmpeg(["-i", self.cam(c["arquivo"]), "-vf", vf, "-frames:v", str(n)] + cod + [saida])
            else:
                ffmpeg(["-f", "lavfi", "-i", f"color=c=0x0b0d10:s={self.w}x{self.h}:r={self.fps}:d={L:.3f}",
                        "-vf", g] + cod + [saida])
        else:
            raise SystemExit(f"tipo de cena desconhecido: {tipo}")
        marcar(saida, assin)
        return saida

    # ---------- textos e sons ----------
    def eventos(self):
        w, h, est = self.w, self.h, self.est
        ass = titulos.cabecalho(w, h, est, self.formato)
        sfx = []
        dest = set(self.p.get("destaques", []))
        for c in self.p["cenas"]:
            dest.update(c.get("destaques", []))
        ass += titulos.legendas_pop(self.palavras, dest, est, est["legenda"]["palavras_por_bloco"])
        trans_sfx = self.p.get("sfx_transicoes", True)
        for k, (c, ini, dur, ci) in enumerate(self.plano):
            if k and trans_sfx and c.get("transicao", "fade") != "corte":
                sfx.append((ini - 0.38, "whoosh", -6, None))
            if c.get("flash"):
                ass += titulos.flash(ini, w, h)
                sfx.append((ini, "impacto", 0, None))
            if c.get("gancho"):
                ass += titulos.gancho(c["gancho"], ini + 0.05, ini + min(dur, c.get("gancho_s", 2.8)), est)
            if c.get("etiqueta"):
                ass += titulos.etiqueta(c["etiqueta"], ini + 0.2, ini + dur - 0.1)
                sfx.append((ini + 0.2, "datilografia", -12, round(len(c["etiqueta"]) * 0.035, 2)))
            if c.get("gigante"):
                t = ini + c.get("gigante_em", 0.25)
                ass += titulos.gigante(c["gigante"], t, c.get("gigante_s", 1.3), w, h, seed=k)
                sfx.append((t, "batida", 2, None))
            tipo = c.get("tipo", "imagem")
            if tipo == "polaroid":
                E = est["polaroid"]["entrada_s"]
                ass += titulos.flash(ini + E, w, h, 0.16)
                sfx += [(ini + E - 0.02, "obturador", 0, None), (ini + E + 0.05, "plop", -6, None)]
            if tipo == "painel":
                npts = len(c["fotos"]) + 2
                seg = (dur + self.T) / (npts - 1)
                for j in range(npts - 1):
                    sfx.append((ini + seg * j + seg * 0.6, "whoosh", -12, None))
                    if 0 < j + 1 < npts - 1:
                        sfx.append((ini + seg * (j + 1), "plop", -9, None))
            if tipo == "titulo":
                ass += titulos.cartela(c.get("titulo", ""), c.get("sub", ""), ini + 0.1, dur - 0.1, w, h)
                if ini > 2.2:
                    sfx.append((ini - 2.1, "riser", -6, None))
                sfx.append((ini + 0.1, "impacto", -2, None))
            for e in c.get("sfx", []):
                sfx.append((ini + e.get("em", 0), e["nome"], e.get("db", 0), e.get("max")))
        arq = os.path.join(self.tmp, "textos.ass")
        open(arq, "w", encoding="utf-8").write("\n".join(ass) + "\n")
        return arq, sorted(sfx)

    # ---------- execução ----------
    def executar(self):
        self.planejar()
        clips = []
        for k, (c, ini, dur, ci) in enumerate(self.plano):
            log(f"clipe {k + 1}/{len(self.plano)} [{c.get('tipo', 'imagem')}/{c.get('camera')}] {dur:.1f}s")
            clips.append(self.clipe(k, c, dur))
        durs = [d for _, _, d, _ in self.plano]
        tipos = [c.get("transicao", self.est["transicao"]["padrao"]) for c, _, _, _ in self.plano]
        video = transicoes.juntar(clips, durs, tipos, self.T, self.tmp, self.preset, self.fps,
                                  self.est["transicao"]["grupo"])
        ass, sfx = self.eventos()
        sons = audio.banco(os.path.join(self.tmp, "sfx"))
        trilha = os.path.join(self.tmp, "trilha.wav")
        if self.p.get("trilha"):
            audio.trilha_arquivo(self.cam(self.p["trilha"]), self.total, trilha, self.est)
        else:
            audio.trilha_procedural(self.total, trilha, self.est)
        faixa = audio.faixa_sfx(sfx, self.total, os.path.join(self.tmp, "sfx.wav"), self.est, sons)
        mix = audio.mixar(self.voz, trilha, faixa, self.total, os.path.join(self.tmp, "mix.wav"),
                          self.est, self.perfil["pos_processamento"], self.atraso)
        tr = self.est["transicao"]
        final = os.path.join(self.dir, f"{self.p.get('id', 'video')}_{self.formato}.mp4")
        saida = self.est["saida"].format(preset=self.preset, crf=self.crf).split()
        fontes = FONTES.replace("\\", "/").replace(":", "\\:")
        vf = (f"subtitles=textos.ass:fontsdir='{fontes}',fade=t=in:d={tr['fade_in']},"
              f"fade=t=out:st={self.total - tr['fade_out']:.2f}:d={tr['fade_out']},format=yuv420p")
        log("render final (textos + áudio)…")
        ffmpeg(["-i", video, "-i", mix, "-vf", vf, "-map", "0:v", "-map", "1:a", "-r", str(self.fps),
                "-t", f"{self.total:.3f}"] + saida + [final], cwd=self.tmp)
        log(f"PRONTO: {final} ({duracao(final):.1f}s)")
        return final
