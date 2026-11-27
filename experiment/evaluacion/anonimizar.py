#!/usr/bin/env python3
"""Paquetes ciegos para la evaluación de Q_sem (memoria 3.4.6; Tarea 5.1). Solo biblioteca estándar.

Lo que se evalúa es el contrato resultante, no el código Java: el contrato Pact V4 que producen las dos
condiciones con `mvn test` es comparable y contiene lo que mide la rúbrica (Anexo C, Tabla 23).

Para cada proveedor (P1–P5) lee target/pacts del bloque manual (<Px>-manual) y del bloque PactGen-AI
(<Px>-pactgen-run1, ejecución 1 revisada) en workspace/s1 y workspace/s2 (s0 = ensayo, se ignora). Asigna cada
interacción a su operación del OpenAPI (método + plantilla de ruta; gana la más concreta, como en
`pactgen validate`) y escribe un paquete Markdown neutro por operación y condición (40), numerados al azar
(Q01…Q40) con la semilla. La clave id → condición se escribe solo en --clave, que debe estar fuera del
repositorio; nunca se muestra en pantalla.

Neutralidad: solo se copian estado del proveedor, petición, respuesta y reglas de coincidencia (lista blanca).
Se descartan description, comments (Pact V4 guarda ahí el nombre de la clase de prueba), key, pending,
metadata, consumidor, proveedor y generadores. Content-Type se reduce al tipo de medio (sin charset), los
nombres de cabecera van en minúsculas, las claves JSON se ordenan y las interacciones se ordenan por método,
ruta y código.

Uso (desde la raíz del repositorio):
  python experiment/evaluacion/anonimizar.py --workspace experiment/workspace \\
      --openapi-dir validation/microservices --salida <dir> --clave <ruta fuera del repo> --semilla 20261207
"""
import argparse
import base64
import csv
import json
import random
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CORPUS = {
    "P1": "customers-service", "P2": "visits-service", "P3": "account-service",
    "P4": "statistics-service", "P5": "auth-service",
}
CONDICIONES = ("manual", "pactgen")
CARPETA = {"manual": "{p}-manual", "pactgen": "{p}-pactgen-run1"}
SESIONES = ("s1", "s2")
METODOS = ("get", "put", "post", "delete", "patch", "head", "options", "trace")
SEMILLA = 20261207


class ErrorDeEntrada(Exception):
    """Entrada inválida: el script termina con código 2."""


# ------------------------------------------------------------------ OpenAPI (solo método, ruta y operationId)

def operaciones(openapi: Path):
    """[(METODO, ruta, operationId)] de la sección paths, en estilo de bloque (como los OpenAPI del corpus)."""
    ops, en_paths, ruta, ind_ruta, metodo, ind_metodo = [], False, None, None, None, None
    for linea in openapi.read_text(encoding="utf-8").splitlines():
        if not linea.strip() or linea.lstrip().startswith("#"):
            continue
        ind = len(linea) - len(linea.lstrip(" "))
        texto = linea.strip()
        if ind == 0:
            en_paths = texto.rstrip() == "paths:"
            ruta = metodo = None
            continue
        if not en_paths:
            continue
        m_ruta = re.match(r"""^(["']?)(/[^"']*?)\1:\s*$""", texto)
        if m_ruta and (ind_ruta is None or ind <= ind_ruta):
            ind_ruta, ruta, metodo = ind, m_ruta.group(2), None
            continue
        m_met = re.match(r"^(%s):" % "|".join(METODOS), texto)
        if ruta and m_met and ind > ind_ruta and (ind_metodo is None or ind <= ind_metodo or metodo is None):
            ind_metodo, metodo = ind, m_met.group(1).upper()
            ops.append([metodo, ruta, None])
            m_id = re.search(r"operationId:\s*([^\s,}]+)", texto)   # estilo de flujo en la misma línea
            if m_id:
                ops[-1][2] = m_id.group(1).strip("'\"")
            continue
        m_id = re.match(r"operationId:\s*(\S+)", texto)
        if metodo and m_id and ind > ind_metodo and ops and ops[-1][2] is None:
            ops[-1][2] = m_id.group(1).strip("'\"")
    for o in ops:   # sin operationId: la misma regla que OpenApiLoader
        if o[2] is None:
            o[2] = o[0].lower() + re.sub(r"[^A-Za-z0-9]+", "_", o[1])
    if not ops:
        raise ErrorDeEntrada(f"{openapi}: no se encontró ninguna operación en paths")
    return [tuple(o) for o in ops]


def plantilla_a_regex(plantilla: str):
    partes = re.split(r"(\{[^}]*\})", plantilla)
    return re.compile("^" + "".join("[^/]+" if p.startswith("{") else re.escape(p) for p in partes) + "$")


def asignar(metodo: str, ruta: str, ops):
    """operationId de la plantilla más concreta (menos variables) con el mismo método; None si ninguna casa."""
    candidatas = [o for o in ops if o[0] == metodo and plantilla_a_regex(o[1]).match(ruta)]
    if not candidatas:
        return None
    return min(candidatas, key=lambda o: o[1].count("{"))


# ------------------------------------------------------------------ normalización de una interacción

def _cuerpo(b, content_type_cabecera):
    """Contenido JSON (o texto) de un cuerpo V4 ({content, contentType, encoded}) o V3 (el JSON directamente)."""
    if b is None:
        return None
    if isinstance(b, dict) and "content" in b and ("contentType" in b or "encoded" in b):
        contenido = b.get("content")
        if str(b.get("encoded", False)).lower() == "base64":
            contenido = base64.b64decode(contenido).decode("utf-8", "replace")
        if isinstance(contenido, str):
            ct = (b.get("contentType") or content_type_cabecera or "").lower()
            if "json" in ct:
                try:
                    return json.loads(contenido)
                except ValueError:
                    return contenido
        return contenido
    return b


def _cabeceras(h):
    out = {}
    for k, v in (h or {}).items():
        vals = v if isinstance(v, list) else [v]
        vals = [str(x) for x in vals]
        if k.lower() == "content-type":
            vals = [x.split(";")[0].strip() for x in vals]   # sin charset ni otros parámetros
        out[k.lower()] = ", ".join(vals)
    return dict(sorted(out.items()))


def _consulta(q):
    if isinstance(q, str):
        out = {}
        for parte in filter(None, q.split("&")):
            k, _, v = parte.partition("=")
            out.setdefault(k, []).append(v)
        q = out
    return {k: (v if isinstance(v, list) else [v]) for k, v in sorted((q or {}).items())}


def _reglas(mr, lado):
    """[(parte, ruta, regla)] de matchingRules V4 (o V3 con claves $.body...)."""
    filas = []
    for categoria, reglas in sorted((mr or {}).items()):
        if isinstance(reglas, dict) and "matchers" in reglas:      # categoría sin rutas (p. ej., status)
            reglas = {"": reglas}
        if not isinstance(reglas, dict):
            continue
        for ruta, def_ in sorted(reglas.items()):
            matchers = def_.get("matchers", [def_]) if isinstance(def_, dict) else []
            combinar = def_.get("combine", "AND") if isinstance(def_, dict) else "AND"
            texto = (" Y " if combinar == "AND" else " O ").join(_regla(m) for m in matchers)
            filas.append((f"{lado} · {_PARTES.get(categoria, categoria)}", ruta or "—", texto))
    return filas


_PARTES = {"body": "cuerpo", "header": "cabeceras", "headers": "cabeceras", "path": "ruta", "query": "consulta",
           "status": "código"}
_MATCH = {"type": "mismo tipo", "integer": "entero", "decimal": "decimal", "number": "número",
          "boolean": "booleano", "equality": "valor exacto", "null": "nulo", "include": "contiene",
          "regex": "expresión regular", "date": "fecha", "time": "hora", "timestamp": "fecha y hora",
          "datetime": "fecha y hora", "values": "valores (claves libres)", "contentType": "tipo de contenido",
          "semver": "versión semántica", "statusCode": "código de estado", "notEmpty": "no vacío",
          "eachKey": "cada clave", "eachValue": "cada valor", "arrayContains": "el arreglo contiene"}


def _regla(m):
    nombre = _MATCH.get(m.get("match", ""), m.get("match", "?"))
    extras = []
    for k in ("regex", "format", "value", "min", "max", "status"):
        if k in m:
            extras.append(f"{k} = `{m[k]}`" if k in ("regex", "format", "value") else f"{k} = {m[k]}")
    return nombre + (f" ({', '.join(extras)})" if extras else "")


def normalizar(it):
    """Solo lo que mide la rúbrica, sin nada que identifique la condición."""
    req, res = it.get("request", {}), it.get("response", {})
    h_req, h_res = _cabeceras(req.get("headers")), _cabeceras(res.get("headers"))
    estados = it.get("providerStates")
    if estados is None and it.get("providerState"):
        estados = [{"name": it["providerState"]}]
    return {
        "estados": [{"name": e.get("name", ""), "params": e.get("params") or {}} for e in (estados or [])],
        "metodo": str(req.get("method", "")).upper(), "ruta": req.get("path", ""),
        "consulta": _consulta(req.get("query")), "cab_req": h_req,
        "cuerpo_req": _cuerpo(req.get("body"), h_req.get("content-type")),
        "status": res.get("status"), "cab_res": h_res,
        "cuerpo_res": _cuerpo(res.get("body"), h_res.get("content-type")),
        "reglas": _reglas(req.get("matchingRules"), "petición") + _reglas(res.get("matchingRules"), "respuesta"),
    }


def _orden(n):
    return (n["metodo"], n["ruta"], n["status"] if isinstance(n["status"], int) else 0,
            json.dumps(n["cuerpo_req"], sort_keys=True, ensure_ascii=False))


# ------------------------------------------------------------------ Markdown

def _json(v):
    return "```json\n" + json.dumps(v, sort_keys=True, indent=2, ensure_ascii=False) + "\n```"


def _celda(s):
    return str(s).replace("|", "\\|").replace("\n", " ")


def interaccion_md(i, n):
    L = [f"## Interacción {i}", ""]
    if n["estados"]:
        for e in n["estados"]:
            par = f" (parámetros: `{json.dumps(e['params'], sort_keys=True, ensure_ascii=False)}`)" if e["params"] else ""
            L.append(f"**Estado del proveedor:** «{e['name']}»{par}")
    else:
        L.append("**Estado del proveedor:** (ninguno)")
    consulta = "&".join(f"{k}={v}" for k, vs in n["consulta"].items() for v in vs) or "—"
    cab_req = "<br>".join(f"`{k}: {v}`" for k, v in n["cab_req"].items()) or "—"
    cab_res = "<br>".join(f"`{k}: {v}`" for k, v in n["cab_res"].items()) or "—"
    L += ["", "**Petición**", "", "| | |", "|---|---|", f"| Método | `{n['metodo']}` |", f"| Ruta | `{_celda(n['ruta'])}` |",
          f"| Consulta | {_celda(consulta) if consulta == '—' else '`' + _celda(consulta) + '`'} |", f"| Cabeceras | {cab_req} |", ""]
    L += (["Cuerpo:", "", _json(n["cuerpo_req"]), ""] if n["cuerpo_req"] is not None else ["Cuerpo: (sin cuerpo)", ""])
    L += ["**Respuesta**", "", "| | |", "|---|---|", f"| Código | `{n['status']}` |", f"| Cabeceras | {cab_res} |", ""]
    L += (["Cuerpo:", "", _json(n["cuerpo_res"]), ""] if n["cuerpo_res"] is not None else ["Cuerpo: (sin cuerpo)", ""])
    L += ["**Reglas de coincidencia**", ""]
    if n["reglas"]:
        L += ["| Parte | Ruta | Regla |", "|---|---|---|"]
        L += [f"| {_celda(p)} | `{_celda(r)}` | {_celda(t)} |" for p, r, t in n["reglas"]]
    else:
        L.append("Ninguna: todos los valores se comparan de forma exacta.")
    return "\n".join(L + [""])


def paquete_md(id_anon, prov, servicio, op, interacciones):
    metodo, ruta, op_id = op
    L = [f"# {id_anon} · {prov} {servicio} · {op_id}", "",
         f"Operación del OpenAPI: `{metodo} {ruta}` (`validation/microservices/{servicio}/openapi.yaml`).",
         f"Interacciones: {len(interacciones)}.", ""]
    if not interacciones:
        L.append("El contrato no contiene interacciones para esta operación.")
    for i, n in enumerate(sorted(interacciones, key=_orden), 1):
        L.append(interaccion_md(i, n))
    return "\n".join(L).rstrip() + "\n"


# ------------------------------------------------------------------ lectura del espacio de trabajo

def contratos(workspace: Path, prov: str, cond: str):
    """Interacciones del contrato del bloque (todas las *.json de target/pacts con ese proveedor)."""
    nombre = CARPETA[cond].format(p=prov)
    carpetas = [workspace / s / nombre for s in SESIONES if (workspace / s / nombre).is_dir()]
    if not carpetas:
        return None
    if len(carpetas) > 1:
        raise ErrorDeEntrada(f"{nombre} aparece en más de una sesión: {', '.join(str(c) for c in carpetas)}")
    pacts = carpetas[0] / "target" / "pacts"
    archivos = sorted(pacts.glob("*.json")) if pacts.is_dir() else []
    if not archivos:
        raise ErrorDeEntrada(f"{pacts}: no hay contratos (¿se ejecutó mvn test en el bloque?)")
    out = []
    for a in archivos:
        try:
            pacto = json.loads(a.read_text(encoding="utf-8"))
        except ValueError as e:
            raise ErrorDeEntrada(f"{a}: no es JSON ({e})")
        if pacto.get("provider", {}).get("name") not in (None, CORPUS[prov]):
            continue
        for it in pacto.get("interactions", []):
            if it.get("type", "Synchronous/HTTP") != "Synchronous/HTTP":
                continue
            out.append(it)
    return out


def dentro_del_repo(ruta: Path):
    try:
        ruta.resolve().relative_to(REPO)
        return True
    except ValueError:
        return False


# ------------------------------------------------------------------ programa

def anonimizar(workspace, openapi_dir, salida, clave, semilla=SEMILLA, plantilla_rubrica=None, aviso=print):
    workspace, openapi_dir, salida, clave = map(Path, (workspace, openapi_dir, salida, clave))
    if dentro_del_repo(clave):
        raise ErrorDeEntrada(f"--clave debe estar fuera del repositorio ({REPO}): {clave}")
    if salida.exists() and any(salida.iterdir()):
        raise ErrorDeEntrada(f"--salida no está vacía: {salida}")
    plantilla_rubrica = Path(plantilla_rubrica or REPO / "experiment" / "evaluacion" / "rubrica_Qsem.csv")
    cabecera = next(csv.reader(plantilla_rubrica.read_text(encoding="utf-8-sig").splitlines()))

    paquetes, sin_operacion = [], []      # (prov, servicio, op, cond, [normalizadas])
    for prov, servicio in CORPUS.items():
        ops = operaciones(openapi_dir / servicio / "openapi.yaml")
        for cond in CONDICIONES:
            its = contratos(workspace, prov, cond)
            if its is None:
                aviso(f"AVISO: {prov} sin bloque {cond} en {workspace}; se omite")
                continue
            por_op = {o: [] for o in ops}
            sueltas = []
            for it in its:
                n = normalizar(it)
                op = asignar(n["metodo"], n["ruta"], ops)
                (por_op[op] if op else sueltas).append(n)
            for op in ops:
                paquetes.append((prov, servicio, op, cond, por_op[op]))
            if sueltas:
                aviso(f"AVISO: {prov} ({cond}): {len(sueltas)} interacciones sin operación del OpenAPI")
                sin_operacion.append((prov, servicio, ("—", "—", "(sin operación)"), cond, sueltas))

    # Numeración al azar: el orden de partida es fijo y no depende de la condición más que por desempate
    paquetes.sort(key=lambda x: (x[0], x[2][2], x[3]))
    orden = list(range(len(paquetes)))
    random.Random(semilla).shuffle(orden)
    ancho = max(2, len(str(len(paquetes))))
    ids = {pos: f"Q{n + 1:0{ancho}d}" for n, pos in enumerate(orden)}

    salida.mkdir(parents=True, exist_ok=True)
    clave.parent.mkdir(parents=True, exist_ok=True)
    filas_clave, filas_rubrica = [], []
    for pos, (prov, servicio, op, cond, its) in enumerate(paquetes):
        id_anon = ids[pos]
        (salida / f"{id_anon}.md").write_text(paquete_md(id_anon, prov, servicio, op, its), encoding="utf-8")
        filas_clave.append([id_anon, prov, op[2], cond])
        filas_rubrica.append((id_anon, prov, op[2]))
    if sin_operacion:
        rnd = random.Random(semilla + 1)
        rnd.shuffle(sin_operacion)
        (salida / "sin_operacion").mkdir(exist_ok=True)
        for k, (prov, servicio, op, cond, its) in enumerate(sin_operacion, 1):
            id_anon = f"S{k:02d}"
            (salida / "sin_operacion" / f"{id_anon}.md").write_text(paquete_md(id_anon, prov, servicio, op, its), encoding="utf-8")
            filas_clave.append([id_anon, prov, op[2], cond])

    with clave.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id_anonimo", "proveedor", "operationId", "condicion"])
        w.writerows(sorted(filas_clave))
    with (salida / "rubrica_evaluador.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(cabecera)
        for id_anon, prov, op_id in sorted(filas_rubrica):
            fila = {c: "" for c in cabecera}
            fila.update({"id_anonimo": id_anon, "proveedor": prov, "operationId": op_id})
            w.writerow([fila[c] for c in cabecera])
    return {"paquetes": len(paquetes), "sin_operacion": len(sin_operacion)}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--workspace", required=True, help="experiment/workspace (con s1 y s2)")
    ap.add_argument("--openapi-dir", required=True, help="validation/microservices")
    ap.add_argument("--salida", required=True, help="carpeta (vacía) para los paquetes y la hoja del evaluador")
    ap.add_argument("--clave", required=True, help="CSV id_anonimo -> condición, FUERA del repositorio")
    ap.add_argument("--semilla", type=int, default=SEMILLA)
    a = ap.parse_args(argv)
    try:
        r = anonimizar(a.workspace, a.openapi_dir, a.salida, a.clave, a.semilla, aviso=lambda m: print(m, file=sys.stderr))
    except (ErrorDeEntrada, OSError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
    print(f"Paquetes: {r['paquetes']} (esperados 40) | sin operación: {r['sin_operacion']} | salida: {a.salida}")
    print("Clave escrita en --clave (no se muestra).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
