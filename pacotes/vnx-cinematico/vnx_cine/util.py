"""Utilidades comuns: config, execução do FFmpeg, ffprobe, cache por hash."""
import hashlib, json, os, shlex, subprocess, sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONTES = os.path.join(RAIZ, "assets", "fontes")
SONS = os.path.join(RAIZ, "assets", "sons")


def carregar_json(caminho):
    with open(caminho, encoding="utf-8") as f:
        return json.load(f)


def config(nome):
    return carregar_json(os.path.join(RAIZ, "config", nome + ".json"))


def fonte(nome_arquivo):
    return os.path.join(FONTES, nome_arquivo)


def log(msg):
    print(f"[vnx] {msg}", flush=True)


def rodar(cmd, silencioso=True, cwd=None):
    """Executa comando (lista). Mostra o erro do FFmpeg resumido se falhar."""
    if os.environ.get("VNX_DEBUG"):
        log(" ".join(shlex.quote(c) for c in cmd))
    r = subprocess.run(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if r.returncode != 0:
        sys.stderr.write(r.stderr[-3000:])
        raise RuntimeError(f"falhou: {cmd[0]} (código {r.returncode})")
    return r


def ffmpeg(args, cwd=None):
    return rodar(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"] + args, cwd=cwd)


def duracao(arquivo):
    r = rodar(["ffprobe", "-v", "error", "-show_entries", "format=duration",
               "-of", "csv=p=0", arquivo])
    return float(r.stdout.strip())


def assinatura(*partes):
    h = hashlib.sha1()
    for p in partes:
        if isinstance(p, str) and os.path.isfile(p):
            st = os.stat(p)
            h.update(f"{p}:{st.st_size}:{int(st.st_mtime)}".encode())
        else:
            h.update(json.dumps(p, sort_keys=True, ensure_ascii=False).encode())
    return h.hexdigest()[:12]


def em_cache(saida, assin):
    """True se 'saida' existe e foi gerada com a mesma assinatura (retomada sem refazer)."""
    marca = saida + ".sig"
    return os.path.isfile(saida) and os.path.isfile(marca) and open(marca).read() == assin


def marcar(saida, assin):
    with open(saida + ".sig", "w") as f:
        f.write(assin)


def perfil_render(rapido):
    """Termux: 'rapido' = veryfast/crf 21; final = medium/crf 18 (qualidade da edição original)."""
    return ("veryfast", 21) if rapido else ("medium", 18)
