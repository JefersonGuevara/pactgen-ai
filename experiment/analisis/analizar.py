#!/usr/bin/env python3
"""Análisis del experimento de PactGen-AI (memoria, secciones 3.4.7 y 4.3).

Solo usa la biblioteca estándar de Python 3.8+. Lee los datos del experimento y escribe
un informe en Markdown y un JSON con todos los valores.

    python experiment/analisis/analizar.py                      # desde la raíz del repositorio
    python experiment/analisis/analizar.py --raiz <dir> --salida experiment/analisis/resultados

Entradas (rutas relativas a la raíz del repositorio):
  experiment/datos/registro_tiempos.csv        un registro por bloque y ejecución (T_gen)
  experiment/datos/operaciones.csv             una fila por operación, condición y ejecución
  experiment/evaluacion/rubrica_Qsem.csv       puntuaciones de los dos evaluadores
  experiment/evaluacion/clave_anonimizacion.csv  id_anonimo -> condición (se abre al final)
  validation/breaking-changes/resultados/{manual,pactgen}-P?.csv   salida de mutar.ps1

Decisiones prerregistradas (memoria 3.4.7): Q_sem con Wilcoxon exacto por operación (n = 20);
COV_op y TC_rate con McNemar exacta por operación; BC_recall con McNemar exacta por mutante
(n = 25) y umbral relativo del 70 %; FP_rate y T_gen descriptivos; kappa ponderado cuadrático;
ejecución 1 = revisada; ejecuciones 1–3 para la variabilidad; todo con y sin P1.
"""
import argparse, csv, json, math, os, statistics, sys
from collections import defaultdict
from datetime import datetime

PROVEEDORES = ["P1", "P2", "P3", "P4", "P5"]
UMBRALES = {  # memoria, Tabla 9: (aceptación, excelencia)
    "COV_op": (75.0, 90.0), "TC_rate": (80.0, 95.0), "Q_sem": (3.0, 4.0),
    "BC_recall_rel": (70.0, 90.0), "FP_rate": (10.0, 0.0), "T_gen_red": (50.0, 70.0), "Costo": (0.10, 0.05),
}

# ---------------------------------------------------------------- estadística (exacta, sin dependencias)
def mcnemar_exacta(b, c):
    """p bilateral exacto de McNemar (binomial con p = 0,5 sobre los pares discordantes)."""
    n = b + c
    if n == 0:
        return None
    k = min(b, c)
    p = sum(math.comb(n, i) for i in range(0, k + 1)) / 2 ** n * 2
    return min(1.0, p)

def _rangos(valores):
    orden = sorted(range(len(valores)), key=lambda i: valores[i])
    r = [0.0] * len(valores); i = 0
    while i < len(orden):
        j = i
        while j + 1 < len(orden) and valores[orden[j + 1]] == valores[orden[i]]:
            j += 1
        for k in range(i, j + 1):
            r[orden[k]] = (i + j) / 2 + 1
        i = j + 1
    return r

def wilcoxon_exacta(x, y):
    """Wilcoxon de rangos con signo, bilateral y exacto (descarta diferencias nulas, rangos medios en empates).
    Devuelve dict con n, W+, p y r = Z/sqrt(N) (Z de la aproximación normal, solo para el tamaño de efecto)."""
    d = [a - b for a, b in zip(x, y) if a - b != 0]
    n = len(d)
    if n == 0:
        return {"n": 0, "W+": 0.0, "p": None, "r": 0.0}
    r = _rangos([abs(v) for v in d])
    wplus = sum(rk for rk, v in zip(r, d) if v > 0)
    r2 = [int(round(2 * rk)) for rk in r]                 # rangos dobles: enteros también con empates
    total = sum(r2)
    dist = defaultdict(int); dist[0] = 1
    for rk in r2:
        nuevo = defaultdict(int)
        for s, c in dist.items():
            nuevo[s] += c; nuevo[s + rk] += c
        dist = nuevo
    w2 = int(round(2 * wplus)); media = total / 2
    extremo = abs(w2 - media)
    p = sum(c for s, c in dist.items() if abs(s - media) >= extremo - 1e-9) / 2 ** n
    var = sum(rk * rk for rk in r) / 4
    z = (wplus - sum(r) / 2) / math.sqrt(var) if var > 0 else 0.0
    return {"n": n, "W+": wplus, "p": min(1.0, p), "r": z / math.sqrt(n)}

def kappa_cuadratica(a, b, categorias=(1, 2, 3, 4, 5)):
    k = len(categorias); idx = {c: i for i, c in enumerate(categorias)}; n = len(a)
    if n == 0:
        return None
    o = [[0] * k for _ in range(k)]
    for u, v in zip(a, b):
        o[idx[u]][idx[v]] += 1
    fa = [sum(o[i]) for i in range(k)]; fb = [sum(o[i][j] for i in range(k)) for j in range(k)]
    w = [[((i - j) ** 2) / ((k - 1) ** 2) for j in range(k)] for i in range(k)]
    obs = sum(w[i][j] * o[i][j] for i in range(k) for j in range(k)) / n
    esp = sum(w[i][j] * fa[i] * fb[j] for i in range(k) for j in range(k)) / (n * n)
    return 1.0 if esp == 0 else 1 - obs / esp

def landis_koch(k):
    if k is None: return "—"
    for lim, txt in [(0, "pobre"), (0.20, "leve"), (0.40, "aceptable"), (0.60, "moderada"), (0.80, "sustancial")]:
        if k <= lim: return txt
    return "casi perfecta"

# ---------------------------------------------------------------- lectura
def leer_csv(ruta):
    if not os.path.exists(ruta):
        return []
    with open(ruta, encoding="utf-8-sig", newline="") as f:
        return [{k.strip(): (v or "").strip() for k, v in fila.items()} for fila in csv.DictReader(f)]

def num(v, defecto=None):
    try:
        return float(str(v).replace(",", "."))
    except (TypeError, ValueError):
        return defecto

def minutos(h):
    return datetime.strptime(h, "%H:%M").hour * 60 + datetime.strptime(h, "%H:%M").minute if h else None

def si(v):
    return str(v).lower() in ("1", "true", "si", "sí", "yes")

# ---------------------------------------------------------------- análisis
def analizar(raiz, excluir=()):
    keep = lambda p: p not in excluir
    R = {"excluidos": list(excluir)}

    # --- operaciones (COV_op, TC_rate, costo, variabilidad)
    ops = [o for o in leer_csv(os.path.join(raiz, "experiment/datos/operaciones.csv")) if keep(o.get("proveedor")) and o.get("cubierta", "") != ""]
    def por_op(cond, ejec="1"):
        return {(o["proveedor"], o["operationId"]): o for o in ops if o["condicion"] == cond and o.get("ejecucion", "1") == ejec}
    man, pg = por_op("manual"), por_op("pactgen")
    claves = sorted(set(man) | set(pg))
    def met(d, ks):
        cov = [si(d[k]["cubierta"]) if k in d else False for k in ks]
        tot = sum(int(num(d[k]["pruebas"], 0)) for k in ks if k in d)
        ok = sum(int(num(d[k]["pruebas_verdes_sin_edicion"], 0)) for k in ks if k in d)
        opok = [k in d and num(d[k]["pruebas"], 0) > 0 and num(d[k]["pruebas"], 0) == num(d[k]["pruebas_verdes_sin_edicion"], 0) for k in ks]
        return cov, tot, ok, opok
    if claves:
        cm, tm, okm, om = met(man, claves); cp, tp, okp, op_ = met(pg, claves)
        n = len(claves)
        R["COV_op"] = {"n_operaciones": n, "manual": 100 * sum(cm) / n, "pactgen": 100 * sum(cp) / n,
                       "b_solo_pactgen": sum(1 for a, b in zip(cm, cp) if b and not a), "c_solo_manual": sum(1 for a, b in zip(cm, cp) if a and not b)}
        R["COV_op"]["p_mcnemar"] = mcnemar_exacta(R["COV_op"]["b_solo_pactgen"], R["COV_op"]["c_solo_manual"])
        R["TC_rate"] = {"manual": 100 * okm / tm if tm else None, "pactgen": 100 * okp / tp if tp else None,
                        "pruebas_manual": tm, "pruebas_pactgen": tp,
                        "b_solo_pactgen": sum(1 for a, b in zip(om, op_) if b and not a), "c_solo_manual": sum(1 for a, b in zip(om, op_) if a and not b)}
        R["TC_rate"]["p_mcnemar"] = mcnemar_exacta(R["TC_rate"]["b_solo_pactgen"], R["TC_rate"]["c_solo_manual"])
        # variabilidad (ejecuciones 1-3 de la herramienta) y costo por microservicio
        var = {}
        for e in ("1", "2", "3"):
            d = por_op("pactgen", e)
            if not d: continue
            ks = sorted(d); c_, t_, k_, _ = met(d, ks)
            costo_ms = defaultdict(float)
            for (p, _o), fila in d.items(): costo_ms[p] += num(fila.get("costo_usd"), 0.0)
            var[e] = {"COV_op": 100 * sum(c_) / len(claves), "TC_rate": 100 * k_ / t_ if t_ else None,
                      "costo_medio_microservicio": statistics.mean(costo_ms.values()) if costo_ms else None,
                      "costo_por_operacion": sum(costo_ms.values()) / len(ks)}
        def ms(clave):
            v = [x[clave] for x in var.values() if x.get(clave) is not None]
            return {"media": statistics.mean(v), "dt": statistics.stdev(v) if len(v) > 1 else 0.0, "n": len(v)} if v else None
        R["variabilidad"] = {"por_ejecucion": var, "COV_op": ms("COV_op"), "TC_rate": ms("TC_rate"),
                             "costo_medio_microservicio": ms("costo_medio_microservicio")}

    # --- Q_sem
    rub = [r for r in leer_csv(os.path.join(raiz, "experiment/evaluacion/rubrica_Qsem.csv")) if keep(r.get("proveedor")) and r.get("puntuacion_1a5", "") != ""]
    clave = {r["id_anonimo"]: r["condicion"] for r in leer_csv(os.path.join(raiz, "experiment/evaluacion/clave_anonimizacion.csv"))}
    if rub and clave:
        notas = defaultdict(dict)   # (prov, op, cond) -> {evaluador: nota}
        for r in rub:
            notas[(r["proveedor"], r["operationId"], clave[r["id_anonimo"]])][r["evaluador"]] = int(num(r["puntuacion_1a5"]))
        evals = sorted({e for d in notas.values() for e in d})
        opsq = sorted({(p, o) for p, o, _ in notas})
        def serie(cond, ev=None):
            out = []
            for k in opsq:
                d = notas.get((k[0], k[1], cond), {})
                v = [d[e] for e in evals if e in d] if ev is None else ([d[ev]] if ev in d else [])
                out.append(statistics.mean(v) if v else None)
            return out
        q = {"n_operaciones": len(opsq), "evaluadores": evals}
        for etiqueta, ev in [("media_evaluadores", None)] + [(f"evaluador_{e}", e) for e in evals]:
            m, p = serie("manual", ev), serie("pactgen", ev)
            pares = [(a, b) for a, b in zip(p, m) if a is not None and b is not None]
            q[etiqueta] = {"manual": statistics.mean([b for _, b in pares]) if pares else None,
                           "pactgen": statistics.mean([a for a, _ in pares]) if pares else None,
                           "wilcoxon": wilcoxon_exacta([a for a, _ in pares], [b for _, b in pares])}
        if len(evals) >= 2:
            a, b = [], []
            for d in notas.values():
                if evals[0] in d and evals[1] in d: a.append(d[evals[0]]); b.append(d[evals[1]])
            k = kappa_cuadratica(a, b); q["kappa_ponderado"] = k; q["kappa_interpretacion"] = landis_koch(k); q["kappa_n"] = len(a)
        R["Q_sem"] = q

    # --- BC_recall y FP_rate
    dirm = os.path.join(raiz, "validation/breaking-changes/resultados")
    det = {}
    for cond in ("manual", "pactgen"):
        for p in PROVEEDORES:
            if not keep(p): continue
            for f in leer_csv(os.path.join(dirm, f"{cond}-{p}.csv")):
                det[(cond, f["proveedor"], f["mutante"])] = (f["tipo"], si(f["detectado"]))
    if det:
        bc = sorted({(p, m) for c, p, m in det if det[(c, p, m)][0] == "incompatible"})
        nb = sorted({(p, m) for c, p, m in det if det[(c, p, m)][0] == "compatible"})
        g = lambda c, k: det.get((c, k[0], k[1]), (None, False))[1]
        rm = 100 * sum(g("manual", k) for k in bc) / len(bc) if bc else None
        rp = 100 * sum(g("pactgen", k) for k in bc) / len(bc) if bc else None
        b = sum(1 for k in bc if g("pactgen", k) and not g("manual", k)); c = sum(1 for k in bc if g("manual", k) and not g("pactgen", k))
        R["BC_recall"] = {"n_mutantes": len(bc), "manual": rm, "pactgen": rp, "b_solo_pactgen": b, "c_solo_manual": c,
                          "p_mcnemar": mcnemar_exacta(b, c), "relativo_pct": (100 * rp / rm) if rm else None,
                          "techo": (rm == 100.0 and rp == 100.0)}
        R["FP_rate"] = {"n_mutantes": len(nb), "manual": 100 * sum(g("manual", k) for k in nb) / len(nb) if nb else None,
                        "pactgen": 100 * sum(g("pactgen", k) for k in nb) / len(nb) if nb else None}

    # --- T_gen (ejecución 1, minutos de trabajo humano hasta la primera prueba verde, menos pausas)
    reg = [r for r in leer_csv(os.path.join(raiz, "experiment/datos/registro_tiempos.csv")) if keep(r.get("proveedor")) and r.get("ejecucion", "1") == "1"]
    t = {}
    for r in reg:
        ini, verde = minutos(r.get("hora_inicio")), minutos(r.get("hora_primera_prueba_verde"))
        if ini is not None and verde is not None:
            t[(r["proveedor"], r["condicion"])] = verde - ini - num(r.get("pausas_min"), 0.0)
    provs = sorted({p for p, _ in t if (p, "manual") in t and (p, "pactgen") in t})
    if provs:
        m = [t[(p, "manual")] for p in provs]; pg_ = [t[(p, "pactgen")] for p in provs]
        red = [100 * (a - b) / a for a, b in zip(m, pg_) if a]
        R["T_gen"] = {"proveedores": provs, "manual_min": dict(zip(provs, m)), "pactgen_min": dict(zip(provs, pg_)),
                      "mediana_manual": statistics.median(m), "mediana_pactgen": statistics.median(pg_),
                      "reduccion_mediana_pct": 100 * (statistics.median(m) - statistics.median(pg_)) / statistics.median(m),
                      "reduccion_por_proveedor_pct": dict(zip(provs, red)),
                      "rango_reduccion_pct": [min(red), max(red)] if red else None,
                      "wilcoxon_informativo": wilcoxon_exacta(pg_, m)}

    # --- veredicto frente a los umbrales
    v = {}
    def juicio(valor, acept, exc, menor=False):
        if valor is None: return "sin datos"
        if menor: return "excelencia" if valor <= exc else ("aceptado" if valor <= acept else "no alcanzado")
        return "excelencia" if valor >= exc else ("aceptado" if valor >= acept else "no alcanzado")
    if "COV_op" in R: v["COV_op"] = juicio(R["COV_op"]["pactgen"], *UMBRALES["COV_op"])
    if "TC_rate" in R: v["TC_rate"] = juicio(R["TC_rate"]["pactgen"], *UMBRALES["TC_rate"])
    if "Q_sem" in R: v["Q_sem"] = juicio(R["Q_sem"]["media_evaluadores"]["pactgen"], *UMBRALES["Q_sem"])
    if "BC_recall" in R: v["BC_recall"] = juicio(R["BC_recall"]["relativo_pct"], *UMBRALES["BC_recall_rel"])
    if "FP_rate" in R:
        f = R["FP_rate"]["pactgen"]
        v["FP_rate"] = "sin datos" if f is None else ("excelencia" if f == 0 else ("aceptado" if f <= 10 else "no alcanzado"))
    if "T_gen" in R: v["T_gen (descriptivo)"] = juicio(R["T_gen"]["reduccion_mediana_pct"], *UMBRALES["T_gen_red"])
    cm_ = (R.get("variabilidad") or {}).get("costo_medio_microservicio")
    if cm_: v["Costo"] = juicio(cm_["media"], *UMBRALES["Costo"], menor=True)
    R["veredicto"] = v
    return R

# ---------------------------------------------------------------- informe
def f(v, d=1, pct=False):
    if v is None: return "—"
    if isinstance(v, float): s = f"{v:.{d}f}".replace(".", ",")
    else: s = str(v)
    return s + (" %" if pct else "")

def informe_md(todos):
    L = ["# Resultados del experimento de PactGen-AI", "", "Generado por `experiment/analisis/analizar.py`. "
         "Ejecución 1 (revisada) para la comparación; ejecuciones 1–3 para la variabilidad.", ""]
    for nombre, R in todos.items():
        L += [f"## {nombre}", ""]
        L += ["| Métrica | Manual | PactGen-AI | Prueba | p | Veredicto (Tabla 9) |", "|---|---|---|---|---|---|"]
        v = R.get("veredicto", {})
        if "COV_op" in R:
            c = R["COV_op"]; L.append(f"| COV_op (n = {c['n_operaciones']}) | {f(c['manual'], pct=True)} | {f(c['pactgen'], pct=True)} | McNemar exacta (b = {c['b_solo_pactgen']}, c = {c['c_solo_manual']}) | {f(c['p_mcnemar'], 3)} | {v.get('COV_op', '—')} |")
        if "TC_rate" in R:
            c = R["TC_rate"]; L.append(f"| TC_rate | {f(c['manual'], pct=True)} ({c['pruebas_manual']} pruebas) | {f(c['pactgen'], pct=True)} ({c['pruebas_pactgen']} pruebas) | McNemar exacta por operación | {f(c['p_mcnemar'], 3)} | {v.get('TC_rate', '—')} |")
        if "Q_sem" in R:
            q = R["Q_sem"]["media_evaluadores"]; w = q["wilcoxon"]
            L.append(f"| Q_sem (media de evaluadores) | {f(q['manual'], 2)} | {f(q['pactgen'], 2)} | Wilcoxon exacta (n = {w['n']}, r = {f(w['r'], 2)}) | {f(w['p'], 3)} | {v.get('Q_sem', '—')} |")
        if "BC_recall" in R:
            b = R["BC_recall"]; L.append(f"| BC_recall (n = {b['n_mutantes']}) | {f(b['manual'], pct=True)} | {f(b['pactgen'], pct=True)} (relativo: {f(b['relativo_pct'], pct=True)}) | McNemar exacta (b = {b['b_solo_pactgen']}, c = {b['c_solo_manual']}) | {f(b['p_mcnemar'], 3)} | {v.get('BC_recall', '—')} |")
        if "FP_rate" in R:
            b = R["FP_rate"]; L.append(f"| FP_rate (n = {b['n_mutantes']}) | {f(b['manual'], pct=True)} | {f(b['pactgen'], pct=True)} | descriptiva | — | {v.get('FP_rate', '—')} |")
        if "T_gen" in R:
            t = R["T_gen"]; L.append(f"| T_gen, mediana (n = {len(t['proveedores'])}) | {f(t['mediana_manual'])} min | {f(t['mediana_pactgen'])} min (reducción {f(t['reduccion_mediana_pct'], pct=True)}) | descriptiva (Wilcoxon informativo) | {f(t['wilcoxon_informativo']['p'], 3)} | {v.get('T_gen (descriptivo)', '—')} |")
        cm_ = (R.get("variabilidad") or {}).get("costo_medio_microservicio")
        if cm_:
            L.append(f"| Costo medio por microservicio | — | USD {f(cm_['media'], 4)} (dt {f(cm_['dt'], 4)}) | descriptiva | — | {v.get('Costo', '—')} |")
        L.append("")
        if "Q_sem" in R:
            q = R["Q_sem"]
            L += ["**Q_sem por evaluador**", "", "| Evaluador | Manual | PactGen-AI | p (Wilcoxon) |", "|---|---|---|---|"]
            for e in q["evaluadores"]:
                x = q[f"evaluador_{e}"]; L.append(f"| {e} | {f(x['manual'], 2)} | {f(x['pactgen'], 2)} | {f(x['wilcoxon']['p'], 3)} |")
            if "kappa_ponderado" in q:
                L += ["", f"Kappa ponderado cuadrático: {f(q['kappa_ponderado'], 2)} ({q['kappa_interpretacion']}, n = {q['kappa_n']})."]
            L.append("")
        if "variabilidad" in R:
            L += ["**Variabilidad de la herramienta (ejecuciones 1–3)**", "", "| Ejecución | COV_op | TC_rate | Costo medio por microservicio | Costo por operación |", "|---|---|---|---|---|"]
            for e, x in sorted(R["variabilidad"]["por_ejecucion"].items()):
                L.append(f"| {e} | {f(x['COV_op'], pct=True)} | {f(x['TC_rate'], pct=True)} | USD {f(x['costo_medio_microservicio'], 4)} | USD {f(x['costo_por_operacion'], 4)} |")
            L.append("")
        if "T_gen" in R:
            t = R["T_gen"]
            L += ["**T_gen por proveedor (minutos)**", "", "| Proveedor | Manual | PactGen-AI | Reducción |", "|---|---|---|---|"]
            for p in t["proveedores"]:
                L.append(f"| {p} | {f(t['manual_min'][p])} | {f(t['pactgen_min'][p])} | {f(t['reduccion_por_proveedor_pct'][p], pct=True)} |")
            L.append("")
        if R.get("BC_recall", {}).get("techo"):
            L += ["> Efecto techo: ambas condiciones detectan el 100 % de los mutantes incompatibles; McNemar no tiene pares discordantes y la comparación se apoya en el umbral relativo (memoria, amenazas a la validez).", ""]
    return "\n".join(L)

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--raiz", default=".", help="raíz del repositorio (por defecto, el directorio actual)")
    ap.add_argument("--salida", default="experiment/analisis/resultados")
    a = ap.parse_args()
    todos = {"Corpus completo (P1–P5)": analizar(a.raiz), "Sin P1 (análisis de sensibilidad)": analizar(a.raiz, excluir=("P1",))}
    out = os.path.join(a.raiz, a.salida) if not os.path.isabs(a.salida) else a.salida
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "resultados.json"), "w", encoding="utf-8") as fh:
        json.dump(todos, fh, ensure_ascii=False, indent=2, default=str)
    md = informe_md(todos)
    with open(os.path.join(out, "informe.md"), "w", encoding="utf-8") as fh:
        fh.write(md)
    print(md)

if __name__ == "__main__":
    sys.exit(main())
