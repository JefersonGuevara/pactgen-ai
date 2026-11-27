#!/usr/bin/env python3
"""Genera los dos paquetes de calibración (C1, C2) con el mismo formato neutro que anonimizar.py.

API ajena al corpus: GET /vets de vets-service (spring-petclinic-microservices v3.4.1, VetResource), que devuelve
[{id, firstName, lastName, specialties: [{id, name}], nrOfSpecialties}]. Los paquetes son sintéticos y se
puntúan juntos antes de empezar; no cuentan en Q_sem.

  python experiment/evaluacion/calibracion/generar.py      (desde la raíz del repositorio)
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import anonimizar as A  # noqa: E402

OP = ("GET", "/vets", "showResourcesVetList")
ORIGEN = ("Operación: `GET /vets` de vets-service (spring-petclinic-microservices v3.4.1, "
          "`VetResource.showResourcesVetList`). **API ajena al corpus: solo para calibración.**")
JSON = {"Content-Type": ["application/json"]}


def reglas(d):
    return {"body": {ruta: {"combine": "AND", "matchers": m} for ruta, m in d.items()}}


def it(estado, status, cuerpo, mr=None):
    res = {"status": status, "headers": JSON, "body": {"content": cuerpo, "contentType": "application/json", "encoded": False}}
    if mr:
        res["matchingRules"] = reglas(mr)
    return {"type": "Synchronous/HTTP", "providerStates": [{"name": estado}],
            "request": {"method": "GET", "path": "/vets", "headers": {"Accept": ["application/json"]}}, "response": res}


TIPO = [{"match": "type"}]
ENTERO = [{"match": "integer"}]
VET = {"id": 1, "firstName": "James", "lastName": "Carter", "specialties": [{"id": 1, "name": "radiology"}],
       "nrOfSpecialties": 1}

BUENO = [
    it("existen veterinarios con especialidades", 200, [VET],
       {"$": [{"match": "type", "min": 1}], "$[*].id": ENTERO, "$[*].firstName": TIPO, "$[*].lastName": TIPO,
        "$[*].specialties": TIPO, "$[*].specialties[*].id": ENTERO, "$[*].specialties[*].name": TIPO}),
    it("existe un veterinario sin especialidades", 200,
       [{"id": 2, "firstName": "Helen", "lastName": "Leary", "specialties": [], "nrOfSpecialties": 0}],
       {"$": [{"match": "type", "min": 1}], "$[*].id": ENTERO, "$[*].firstName": TIPO, "$[*].lastName": TIPO}),
    it("no hay veterinarios registrados", 200, []),
]
FLOJO = [
    it("datos", 200, [VET, {"id": 2, "firstName": "Helen", "lastName": "Leary", "specialties": [], "nrOfSpecialties": 0}]),
]

for id_anon, its in (("C1", BUENO), ("C2", FLOJO)):
    texto = A.paquete_md(id_anon, "Calibración", "vets-service", OP, [A.normalizar(x) for x in its])
    lineas = texto.splitlines()
    lineas[2] = ORIGEN                      # la línea del OpenAPI del corpus no aplica
    (HERE / f"{id_anon}.md").write_text("\n".join(lineas) + "\n", encoding="utf-8")
    print(HERE / f"{id_anon}.md")
