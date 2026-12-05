"""CLI: python -m vnx_cine <comando> ...

  render  projeto.json [--rapido] [--previa] [--saida DIR]
  importar --roteiro roteiro.txt --imagens img/ [--formato short|longo] [--saida projeto.json]
  checar  video.mp4
  sons    [DIR]        (gera o banco de SFX sintetizados)
"""
import argparse, glob, json, os, re, sys
from .util import rodar, ffmpeg, log


def importar(a):
    txt = open(a.roteiro, encoding="utf-8").read()
    partes = re.split(r"\[C(\d+)\]", txt)
    cenas = []
    for i in range(1, len(partes), 2):
        num, texto = int(partes[i]), " ".join(partes[i + 1].split())
        imgs = []
        for suf in ("", "b", "c", "d"):
            for pad in (f"C{num:02d}{suf}", f"C{num}{suf}"):
                achou = [f for f in glob.glob(os.path.join(a.imagens, pad + ".*"))
                         if f.lower().endswith((".jpg", ".jpeg", ".png", ".webp", ".mp4"))]
                if achou:
                    imgs.append(os.path.relpath(achou[0], os.path.dirname(os.path.abspath(a.saida))))
                    break
        tipo = "video" if imgs and imgs[0].endswith(".mp4") else "imagem"
        cenas.append({"tipo": tipo, "imagens": imgs, "texto": texto, "camera": "auto", "transicao": "fade"})
    proj = {"id": os.path.splitext(os.path.basename(a.roteiro))[0], "formato": a.formato,
            "narracao": "voz/narracao.mp3", "destaques": [], "cenas": cenas}
    json.dump(proj, open(a.saida, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    falt = [i + 1 for i, c in enumerate(cenas) if not c["imagens"]]
    log(f"{len(cenas)} cenas → {a.saida}" + (f" | sem imagem: C{falt}" if falt else ""))


def checar(a):
    r = rodar(["ffprobe", "-v", "error", "-show_entries",
               "format=duration:stream=codec_name,width,height,pix_fmt,profile,r_frame_rate",
               "-of", "default=nw=1", a.video])
    print(r.stdout.strip())
    r = rodar(["ffmpeg", "-hide_banner", "-i", a.video, "-af", "ebur128=peak=true", "-f", "null", "-"])
    print("\n".join(l.strip() for l in r.stderr.splitlines()[-12:] if re.search(r"I:|Peak:|LRA:", l)))
    folha = os.path.splitext(a.video)[0] + "_folha.jpg"
    ffmpeg(["-i", a.video, "-vf", "fps=1/3,scale=480:-2,tile=4x3", "-frames:v", "1", folha])
    print("folha de contato:", folha)


def main():
    ap = argparse.ArgumentParser(prog="vnx_cine")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("render"); r.add_argument("projeto"); r.add_argument("--rapido", action="store_true")
    r.add_argument("--previa", action="store_true"); r.add_argument("--saida")
    i = sub.add_parser("importar"); i.add_argument("--roteiro", required=True); i.add_argument("--imagens", required=True)
    i.add_argument("--formato", default="longo", choices=["longo", "short"]); i.add_argument("--saida", default="projeto.json")
    c = sub.add_parser("checar"); c.add_argument("video")
    s = sub.add_parser("sons"); s.add_argument("dir", nargs="?", default="sfx_vnx")
    a = ap.parse_args()
    if a.cmd == "render":
        from .motor import Render
        Render(a.projeto, a.saida, a.rapido, a.previa).executar()
    elif a.cmd == "importar":
        importar(a)
    elif a.cmd == "checar":
        checar(a)
    elif a.cmd == "sons":
        from .audio import banco
        print(banco(a.dir))


if __name__ == "__main__":
    sys.exit(main())
