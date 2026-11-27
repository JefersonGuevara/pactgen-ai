"""Pruebas de anonimizar.py con contratos sintéticos (nunca con datos de P2, P3 ni P5).

  python experiment/evaluacion/test_anonimizar.py -v      (desde la raíz del repositorio)
"""
import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import anonimizar as A  # noqa: E402

OPENAPI_DIR = A.REPO / "validation" / "microservices"
CLASE = "SaveAccountStatisticsPactTest"


def interaccion(desc, metodo, ruta, status, estado, cuerpo_req=None, cuerpo_res=None, charset=False):
    ct = "application/json; charset=UTF-8" if charset else "application/json"
    req = {"method": metodo, "path": ruta, "headers": {"Content-Type": [ct]}}
    if cuerpo_req is not None:
        req["body"] = {"content": cuerpo_req, "contentType": ct, "encoded": False}
    res = {"status": status}
    if cuerpo_res is not None:
        res["body"] = {"content": cuerpo_res, "contentType": "application/json", "encoded": False}
        res["matchingRules"] = {"body": {"$[*].id.date": {"combine": "AND", "matchers": [{"match": "regex", "regex": r"\d{4}"}]}}}
    return {"type": "Synchronous/HTTP", "key": f"clave-{desc}", "description": desc, "pending": False,
            "providerStates": [{"name": estado}], "request": req, "response": res,
            "comments": {"testname": f"pactgen.generated.{CLASE}.{desc}", "text": [f"{desc} pactgen"]}}


def pacto(interacciones, consumidor="consumidor-secreto-manual"):
    return {"consumer": {"name": consumidor}, "provider": {"name": "statistics-service"},
            "interactions": interacciones,
            "metadata": {"pactSpecification": {"version": "4.0"}, "pact-jvm": {"version": "4.6.17"},
                         "generador": "pactgen generated"}}


def escribir(ws, sesion, carpeta, p):
    d = ws / sesion / carpeta / "target" / "pacts"
    d.mkdir(parents=True)
    (d / "consumidor-statistics-service.json").write_text(json.dumps(p), encoding="utf-8")


SERIE = [{"id": {"account": "ana", "date": "2026-11-18T00:00:00.000+0000"}, "incomes": [], "expenses": []}]
CUENTA = {"incomes": [], "expenses": [], "saving": {"amount": 1, "currency": "USD", "interest": 0, "deposit": True,
                                                    "capitalization": False}}


class AnonimizarTest(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.ws = base / "workspace"
        # Bloque PactGen-AI (sesión 1) y manual (sesión 2) de P4, con todo lo que podría delatar la condición
        escribir(self.ws, "s1", "P4-pactgen-run1", pacto([
            interaccion("una petición pactgen generada de la serie actual", "GET", "/statistics/current", 200,
                        "el usuario ana tiene datos", cuerpo_res=SERIE),
            interaccion("una petición pactgen para guardar", "PUT", "/statistics/ana", 200, "existe la cuenta ana",
                        cuerpo_req=CUENTA, charset=True),
            interaccion("una petición pactgen a una ruta inventada", "DELETE", "/statistics/ana", 204, "existe la cuenta ana"),
        ], consumidor="account-service-pactgen"))
        escribir(self.ws, "s2", "P4-manual", pacto([
            interaccion("prueba manual de la serie de ana", "GET", "/statistics/ana", 200, "ana tiene historial",
                        cuerpo_res=SERIE),
            interaccion("prueba manual del guardado", "PUT", "/statistics/ana", 200, "existe la cuenta ana", cuerpo_req=CUENTA),
            interaccion("prueba manual de la serie actual", "GET", "/statistics/current", 200, "ana tiene datos", cuerpo_res=[]),
        ]))
        # Ensayo (sesión 0): debe ignorarse
        escribir(self.ws, "s0", "P1-manual", pacto([interaccion("SEÑUELO DEL ENSAYO", "GET", "/owners/1", 200, "señuelo")]))
        self.salida = base / "paquetes"
        self.clave = base / "privado" / "clave.csv"
        self.avisos = []
        self.r = A.anonimizar(self.ws, OPENAPI_DIR, self.salida, self.clave, aviso=self.avisos.append)

    def tearDown(self):
        self.tmp.cleanup()

    def textos(self):
        return {p.relative_to(self.salida).as_posix(): p.read_text(encoding="utf-8") for p in self.salida.rglob("*") if p.is_file()}

    def clave_filas(self):
        with self.clave.open(encoding="utf-8") as f:
            return list(csv.DictReader(f))

    def test_un_paquete_por_operacion_y_condicion(self):
        self.assertEqual(self.r["paquetes"], 6)          # P4: 3 operaciones × 2 condiciones
        paquetes = sorted(p.name for p in self.salida.glob("Q*.md"))
        self.assertEqual(paquetes, [f"Q{i:02d}.md" for i in range(1, 7)])
        filas = [f for f in self.clave_filas() if f["id_anonimo"].startswith("Q")]
        por_op = {}
        for f in filas:
            por_op.setdefault(f["operationId"], []).append(f["condicion"])
        self.assertEqual(sorted(por_op), ["getCurrentAccountStatistics", "getStatisticsByAccountName", "saveAccountStatistics"])
        for op, conds in por_op.items():
            self.assertEqual(sorted(conds), ["manual", "pactgen"], op)

    def test_nada_identifica_la_condicion(self):
        for nombre, texto in self.textos().items():
            bajo = texto.lower()
            for prohibido in ("manual", "pactgen", "generated", "generada", "prueba ", "petición pactgen", CLASE.lower(),
                              "consumidor-secreto", "account-service-pactgen", "pact-jvm", "4.6.17", "charset",
                              "clave-", "testname", "pending"):
                self.assertNotIn(prohibido, bajo, f"«{prohibido}» en {nombre}")

    def test_contenido_que_se_evalua_si_aparece(self):
        texto = "\n".join(self.textos().values())
        self.assertIn("«el usuario ana tiene datos»", texto)
        self.assertIn("`GET /statistics/current`", texto)
        self.assertIn("expresión regular (regex = `\\d{4}`)", texto)
        self.assertIn("`content-type: application/json`", texto)
        self.assertIn("Ninguna: todos los valores se comparan de forma exacta.", texto)

    def test_ensayo_ignorado_y_sin_operacion_aparte(self):
        texto = "\n".join(self.textos().values())
        self.assertNotIn("SEÑUELO", texto)
        self.assertNotIn("señuelo", texto)
        self.assertEqual(self.r["sin_operacion"], 1)
        self.assertTrue((self.salida / "sin_operacion" / "S01.md").exists())
        self.assertTrue(any("sin operación del OpenAPI" in a for a in self.avisos))
        self.assertTrue(any("P1 sin bloque" in a for a in self.avisos))

    def test_hoja_del_evaluador(self):
        with (self.salida / "rubrica_evaluador.csv").open(encoding="utf-8") as f:
            filas = list(csv.reader(f))
        plantilla = (A.REPO / "experiment/evaluacion/rubrica_Qsem.csv").read_text(encoding="utf-8-sig").splitlines()[0]
        self.assertEqual(",".join(filas[0]), plantilla)
        self.assertEqual([f[filas[0].index("id_anonimo")] for f in filas[1:]], [f"Q{i:02d}" for i in range(1, 7)])
        self.assertNotIn("condicion", filas[0])
        self.assertTrue(all(f[filas[0].index("puntuacion_1a5")] == "" for f in filas[1:]))

    def test_clave_fuera_del_repositorio(self):
        with self.assertRaises(A.ErrorDeEntrada):
            A.anonimizar(self.ws, OPENAPI_DIR, Path(self.tmp.name) / "otra", A.REPO / "clave_prohibida.csv", aviso=lambda m: None)
        self.assertFalse((A.REPO / "clave_prohibida.csv").exists())
        self.assertFalse((Path(self.tmp.name) / "otra").exists())

    def test_numeracion_reproducible_con_la_semilla(self):
        otra = Path(self.tmp.name) / "repeticion"
        A.anonimizar(self.ws, OPENAPI_DIR, otra, Path(self.tmp.name) / "c2.csv", aviso=lambda m: None)
        self.assertEqual((Path(self.tmp.name) / "c2.csv").read_text(), self.clave.read_text())
        distinta = Path(self.tmp.name) / "semilla"
        A.anonimizar(self.ws, OPENAPI_DIR, distinta, Path(self.tmp.name) / "c3.csv", semilla=1, aviso=lambda m: None)
        self.assertNotEqual((Path(self.tmp.name) / "c3.csv").read_text(), self.clave.read_text())

    def test_orden_normalizado_de_interacciones(self):
        # El orden del archivo no influye: las dos condiciones salen ordenadas por método, ruta y código
        for f in self.clave_filas():
            if f["operationId"] == "getCurrentAccountStatistics":
                texto = (self.salida / f"{f['id_anonimo']}.md").read_text(encoding="utf-8")
                self.assertIn("Interacciones: 1.", texto)

    def test_bloque_en_dos_sesiones_es_error(self):
        escribir(self.ws, "s2", "P4-pactgen-run1", pacto([]))
        with self.assertRaises(A.ErrorDeEntrada):
            A.anonimizar(self.ws, OPENAPI_DIR, Path(self.tmp.name) / "dup", Path(self.tmp.name) / "c4.csv", aviso=lambda m: None)

    def test_salida_no_vacia_es_error(self):
        with self.assertRaises(A.ErrorDeEntrada):
            A.anonimizar(self.ws, OPENAPI_DIR, self.salida, Path(self.tmp.name) / "c5.csv", aviso=lambda m: None)


if __name__ == "__main__":
    unittest.main()
