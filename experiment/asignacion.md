# Asignación y orden de las sesiones

Diseño contrabalanceado (memoria, sección 3.4.3).

> **Ajuste del protocolo (18 nov 2026, antes de recoger datos).** P1 y P2 intercambian grupo respecto a la versión de la Entrega 2. Motivo: las pruebas generadas para P1 (customers-service) se revisaron durante el desarrollo (17 nov) y el prompt se ajustó con ellas; con P1 en el grupo A, la condición manual de P1 se escribiría después de haber visto la salida de la herramienta. En el grupo B esa exposición previa es la que el diseño contrabalanceado ya contempla. Además, el reparto de operaciones queda más equilibrado (A: 9, B: 11; antes A: 14, B: 6). Los resultados se reportan también sin P1 (análisis de sensibilidad, 12 operaciones), porque P1 se usó para ajustar el prompt. Semilla registrada: **20261128** (`aleatorizar.py`).

> **Ajuste del protocolo (26 nov 2026, antes de recoger datos): qué se evalúa en Q_sem.**
> - **Se evalúa el contrato resultante, no el código Java.** Las clases manuales pueden agrupar varias operaciones y tienen el estilo del autor. En cambio, el contrato Pact V4 que producen las dos condiciones con `mvn test` es comparable y contiene todo lo que mide la rúbrica (Anexo C, Tabla 23): estados del proveedor, peticiones, respuestas y reglas de coincidencia.
> - `experiment/evaluacion/anonimizar.py` prepara un paquete Markdown neutro por operación y condición (40). Los paquetes se numeran al azar con la semilla **20261207**, y la clave se guarda fuera del repositorio hasta que los dos evaluadores entregan.
> - **Normalización.** Para que la forma no delate la condición, se omiten las descripciones, los comentarios con nombres de clase, los nombres de consumidor y proveedor, los metadatos y los generadores. Además, `Content-Type` se reduce al tipo de medio, porque la herramienta añade `charset=UTF-8`, y las claves JSON y las interacciones se ordenan.

> **Ajuste del protocolo (27 nov 2026, antes de recoger datos): perfil del segundo evaluador.** La memoria pedía «al menos tres años de experiencia en Java y Spring». Como Q_sem evalúa contratos de API desde el punto de vista del consumidor (ajuste del 26 nov) y no código Spring, el requisito pasa a ser **al menos tres años de experiencia en Java y en pruebas de APIs REST**, sin participación en el diseño ni en el desarrollo de la herramienta. El evaluador seleccionado es un ingeniero de automatización de pruebas que, según su perfil profesional, trabaja con Java desde 2019 y valida APIs REST desde 2018 (Postman, Karate); su perfil no recoge experiencia con Spring Boot. Los datos exactos constan en el consentimiento firmado, que se conserva fuera del repositorio.

> **Ajuste del protocolo (27 nov 2026, antes de recoger datos): fecha de la sesión 1.** Por motivos personales del autor, la sesión 1, prevista para el 28 y el 29 de noviembre, se celebra el **lunes 30 de noviembre** con los cinco bloques en el mismo orden sorteado. La sesión 2 se mantiene el 5 y el 6 de diciembre para no comprometer la evaluación de Q_sem (7 dic) ni la Entrega 3 (9 dic). Por ello, la separación entre las dos condiciones de un mismo proveedor baja de 7 a **5 días** (P3, P4 y P5) y **6 días** (P1 y P2). El riesgo de aprendizaje aumenta ligeramente, pero por igual en los dos grupos del diseño contrabalanceado; se declara como amenaza a la validez en la memoria.

| Grupo | Proveedores | Sesión 1 | Sesión 2 |
|---|---|---|---|
| A | P2, P3, P5 | Manual | PactGen-AI |
| B | P1, P4 | PactGen-AI | Manual |

Salida de `python aleatorizar.py`:

```
Sesión 1: P3 (manual), P4 (pactgen), P5 (manual), P2 (manual), P1 (pactgen)
Sesión 2: P4 (manual), P5 (pactgen), P3 (pactgen), P1 (manual), P2 (pactgen)
```

## Calendario

Cada bloque (un proveedor en una condición) dura como máximo 90 minutos, con al menos 15 minutos de pausa entre bloques.

| Fecha | Sesión | Bloques en orden |
|---|---|---|
| ~~Sáb 28 nov 2026~~ **Lun 30 nov 2026** | 1 | P3 manual · P4 PactGen-AI · P5 manual · P2 manual · P1 PactGen-AI |
| Sáb 5 dic 2026 | 2 | P4 manual · P5 PactGen-AI · P3 PactGen-AI |
| Dom 6 dic 2026 | 2 | P1 manual · P2 PactGen-AI |

Separación entre condiciones de un mismo proveedor: prevista de 7 días; tras el ajuste del 27 nov, 5 días para P3, P4 y P5 (30 nov → 5 dic) y 6 días para P1 y P2 (30 nov → 6 dic).

| # | Proveedor | Consumidor real | Ops. |
|---|---|---|---|
| P1 | customers-service | api-gateway | 8 |
| P2 | visits-service | api-gateway | 3 |
| P3 | account-service | notification-service | 4 |
| P4 | statistics-service | account-service | 3 |
| P5 | auth-service | account-service | 2 |
