"""Bajar, abrir y usar un programa de GitHub siguiendo su receta. Lo usan igual el ordenador de pruebas y el PC de Frank.

Una receta no es codigo: dice que archivos, con que huella, que programa y con que palabras se le llama. No hay consola de por medio.
"""
import glob
import hashlib
import os
import re
import shutil
import subprocess
import tarfile
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path

HUECO = re.compile(r"\{(texto|archivo_texto|entrada|salida|casa(?::[^{}]{1,160})?)\}")
CLAVES = re.compile(r"(?i)key|token|secret|password|^GH_|^GITHUB|^ORCA|^CLAUDE")
FIN = {"wav": ".wav", "txt": ".txt", "png": ".png", "pdf": ".pdf", "jpg": ".jpg"}


def bajar(receta, casa, progreso=lambda *a: 0):
    """Todos los archivos, solo si son exactamente los que se revisaron."""
    casa = Path(casa)
    shutil.rmtree(casa, ignore_errors=True)
    casa.mkdir(parents=True)
    for k, a in enumerate(receta["archivos"]):
        h, f = hashlib.sha256(), casa / f"bajando-{k}"
        with urllib.request.urlopen(urllib.request.Request(a["url"], headers={"User-Agent": "ALFA"}), timeout=120) as r, f.open("wb") as o:
            while b := r.read(1 << 20):
                h.update(b), o.write(b), progreso(k, o.tell())
        if h.hexdigest() != a["sha256"]:
            raise ValueError("un archivo no es el que se revisó: " + a["archivo"])
        d = casa / str(k)
        d.mkdir()
        if a["archivo"].endswith(".zip"):
            with zipfile.ZipFile(f) as z:
                if any(".." in Path(n).parts or Path(n).is_absolute() or ":" in n for n in z.namelist()):
                    raise ValueError("el archivo se sale de su carpeta")
                z.extractall(d)
        else:
            with tarfile.open(f) as t:
                t.extractall(d, filter="data")
        f.unlink()


def busca(casa, patron):
    if ".." in patron or patron.startswith(("/", "\\")) or ":" in patron:
        raise ValueError("patrón no válido: " + patron)
    l = sorted(glob.glob(str(Path(casa) / "**" / patron), recursive=True), key=lambda x: (len(x), x))
    if not l:
        raise ValueError("no está en lo que se ha bajado: " + patron)
    return l[0]


def disfraz(t):
    """Muchos programas abiertos leen mal las tildes en Windows: esperan UTF-8 y Windows les da otra cosa. Asi les llegan bien."""
    return "".join(chr(b) if b in (0x81, 0x8D, 0x8F, 0x90, 0x9D) else bytes([b]).decode("cp1252") for b in t.encode("utf-8"))


def usar(receta, opcion, casa, texto, segundos=240, entrada="", correr=None, dicho=None):
    """Devuelve (bytes de salida, segundos). Sin claves en el entorno y en una carpeta de usar y tirar."""
    casa, o = Path(casa).resolve(), next(x for x in receta["opciones"] if x["id"] == opcion)
    exe = busca(casa, receta["programa"])
    if os.name != "nt":
        os.chmod(exe, 0o755)
    with tempfile.TemporaryDirectory(prefix="alfa-", ignore_cleanup_errors=True) as t:
        sale, arch = Path(t) / ("salida" + FIN.get(receta["salida"], ".txt")), Path(t) / "texto.txt"
        arch.write_text(texto, encoding="utf-8")

        def hueco(m):
            q = m[1]
            return (disfraz(texto) if receta.get("tildes") else texto) if q == "texto" else str(arch) if q == "archivo_texto" else str(entrada) if q == "entrada" else str(sale) if q == "salida" else str(casa) if q == "casa" else busca(casa, q[5:])
        orden, t0 = [exe, *(HUECO.sub(hueco, a) for a in o["args"])], time.time()
        if correr:
            codigo, fuera, mal = correr(orden, "", t, segundos)
        else:
            p = subprocess.run(orden, cwd=t, stdin=subprocess.DEVNULL, capture_output=True, timeout=segundos, env={k: v for k, v in os.environ.items() if not CLAVES.search(k)}, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if dicho is not None:
                dicho.append(p.stdout + p.stderr)
            codigo, fuera, mal = p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")
        d = time.time() - t0
        crudo = sale.read_bytes() if sale.is_file() else fuera.encode() if receta["salida"] in ("stdout", "txt") else b""
        if codigo or not crudo.strip():
            raise ValueError(f"el programa ha terminado con {codigo} y sin resultado: " + " ".join((mal or fuera).split())[-900:])
        if receta["salida"] == "wav" and (crudo[:4] != b"RIFF" or len(crudo) < 20000):
            raise ValueError("no ha salido una voz")
        return crudo, d
