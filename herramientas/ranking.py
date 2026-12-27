"""Lo corre GitHub cuando alguien abre un «Puntaje: …»: valida los datos y actualiza mundial.json (rama ranking).
Los datos vienen de cualquiera: se leen como texto, se recortan y nunca se ejecutan."""
import json
import os
import re
import sys

NIVELES = {"calentar", "facil", "normal", "dificil", "experto"}


def leer(cuerpo):
    m = re.search(r"```json\s*(\{.{2,1500}?\})\s*```", cuerpo or "", re.S)
    if not m:
        return None
    try:
        d = json.loads(m[1])
    except ValueError:
        return None
    txt = lambda k, n: re.sub(r"[<>`|\\\[\]]", "", " ".join(str(d.get(k) or "").split()))[:n]
    num = lambda k, a, b: int(d[k]) if isinstance(d.get(k), (int, float)) and not isinstance(d.get(k), bool) and a <= d[k] <= b else None
    r = dict(apodo=txt("apodo", 24), tema=txt("tema", 90), artista=txt("artista", 60), id=str(d.get("id"))[:16], puntos=num("puntos", 1, 10000), acc=num("acc", 0, 100),
             nivel=d.get("nivel"), liga=num("liga", 0, 9999), t=num("t", 1.7e9, 4e9))
    if None in r.values() or not r["apodo"] or not r["tema"] or r["nivel"] not in NIVELES or not re.fullmatch(r"[\w-]{4,16}", r["id"]):
        return None
    return r if r["puntos"] <= r["acc"] * 100 + 4000 else None      # más puntos de los que esa afinación permite


def suma(filas, r, quien):
    """Una fila por persona, tema y nivel: queda la mejor."""
    r["quien"] = quien[:40]
    k = lambda x: (x["quien"], x["id"], x["nivel"])
    vieja = next((x for x in filas if k(x) == k(r)), None)
    if vieja and vieja["puntos"] >= r["puntos"]:
        return filas
    return sorted([x for x in filas if x is not vieja] + [r], key=lambda x: -x["puntos"])[:3000]


if __name__ == "__main__":
    ev = json.load(open(os.environ["GITHUB_EVENT_PATH"], encoding="utf8"))["issue"]
    r, f = leer(ev["body"]), sys.argv[1]
    if r:
        filas = json.load(open(f, encoding="utf8")) if os.path.exists(f) else []
        filas = suma(filas, r, ev["user"]["login"])
        with open(f, "w", encoding="utf8") as h:
            json.dump(filas, h, ensure_ascii=False, indent=0)
    with open(os.environ["GITHUB_OUTPUT"], "a") as h:
        h.write(f"ok={'si' if r else 'no'}\n")
