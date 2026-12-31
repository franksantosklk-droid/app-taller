"""El ordenador de usar y tirar: prueba la receta y cuenta que ha pasado. Aqui no hay nada de Frank."""
import json
import sys
from pathlib import Path

import receta as R

r, S = json.load(open("receta.json", encoding="utf-8")), Path("s")
S.mkdir(exist_ok=True)
sale = dict(bien=[], mal={}, archivos=[], ayuda="")
try:
    R.bajar(r, "casa")
    sale["archivos"] = [str(f.relative_to("casa")).replace("\\", "/") for f in sorted(Path("casa").rglob("*")) if f.is_file() and "espeak-ng-data" not in str(f)][:160]
    for o in r["opciones"]:
        try:
            dicho = []
            crudo, d = R.usar(r, o["id"], "casa", r["prueba"], dicho=dicho)
            if sys.platform == "win32" and not r.get("tildes") and r["prueba"].encode() not in dicho[0] and r["prueba"].encode("cp1252", "ignore") in dicho[0]:
                r["tildes"] = sale["tildes"] = True                # repite lo que ha leido, y lo ha leido mal
                crudo, d = R.usar(r, o["id"], "casa", r["prueba"], dicho=dicho)
                sale["leido_bien"] = r["prueba"].encode() in dicho[1]
            (S / (o["id"] + R.FIN.get(r["salida"], ".txt"))).write_bytes(crudo)
            sale["bien"].append(dict(id=o["id"], segundos=round(d, 1), peso=len(crudo), texto=crudo.decode("utf-8", "replace")[:1500] if r["salida"] in ("stdout", "txt") else ""))
        except Exception as x:
            sale["mal"][o["id"]] = str(x)[:1200]
    if sale["mal"]:                                                # para corregir la receta hace falta ver como se usa
        try:
            import subprocess
            p = subprocess.run([R.busca("casa", r["programa"]), "--help"], capture_output=True, timeout=30, stdin=subprocess.DEVNULL)
            sale["ayuda"] = (p.stdout + p.stderr).decode("utf-8", "replace")[:9000]
        except Exception:
            pass
except Exception as x:
    sale["mal"]["bajar"] = f"{type(x).__name__}: {x}"[:1200]
json.dump(sale, open(S / "resultado.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps(sale, ensure_ascii=True)[:3000])
sys.exit(not sale["bien"])
