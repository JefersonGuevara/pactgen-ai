# Análisis del experimento

`analizar.py` calcula todas las métricas y pruebas estadísticas de la sección 3.4.7 de la memoria y escribe `resultados/informe.md` (tablas listas para el 4.3) y `resultados/resultados.json`. Solo usa la biblioteca estándar de Python 3.8 o superior.

```powershell
python experiment\analisis\analizar.py        # desde la raíz del repositorio
```

Cada análisis se hace dos veces: con el corpus completo y sin P1 (conjunto de desarrollo).

## Datos que hay que rellenar

| Archivo | Una fila por | Cuándo se rellena |
|---|---|---|
| `experiment/datos/registro_tiempos.csv` | bloque y ejecución | durante cada bloque (ya existe) |
| `experiment/datos/operaciones.csv` | operación, condición y ejecución (80 filas ya creadas) | al terminar cada bloque |
| `validation/breaking-changes/resultados/manual-P?.csv` y `pactgen-P?.csv` | mutante | después de la sesión 2, con `mutar.ps1 -Salida ...` |
| `experiment/evaluacion/rubrica_Qsem.csv` | evaluador y conjunto de pruebas anonimizado | durante la evaluación de Q_sem |
| `experiment/evaluacion/clave_anonimizacion.csv` | conjunto anonimizado (`id_anonimo` → condición) | **solo cuando los dos evaluadores hayan terminado** |

Columnas de `operaciones.csv`:

- `cubierta`: 1 si la operación tiene al menos una interacción en el contrato; 0 si no. Las filas con `cubierta` vacía se ignoran.
- `pruebas`: número de pruebas (interacciones) de la operación.
- `pruebas_verdes_sin_edicion`: en la condición PactGen-AI, las que compilan y pasan **antes** de la revisión humana; en la manual, las que pasan al terminar el bloque.
- `interacciones`, `costo_usd`: en la condición PactGen-AI, del manifiesto de la ejecución (costo por operación). En la manual, `costo_usd` = 0.

## Qué calcula

| Métrica | Unidad | Prueba |
|---|---|---|
| COV_op, TC_rate | operación (n = 20) | McNemar exacta sobre los pares discordantes |
| Q_sem | operación (n = 20) | Wilcoxon de rangos con signo exacta (rangos medios en empates), r = Z/√N; por evaluador y media; kappa ponderado cuadrático entre evaluadores |
| BC_recall | mutante incompatible (n = 25) | McNemar exacta; valor relativo frente a la manual (umbral 70 %) y aviso de efecto techo |
| FP_rate | mutante compatible (n = 10) | descriptiva |
| T_gen | microservicio (n = 5) | descriptiva: medianas, reducción de la mediana y por proveedor (Wilcoxon solo informativo) |
| Costo y variabilidad | ejecuciones 1–3 | media y desviación típica |

La comparación usa la ejecución 1 (la revisada). El veredicto se da frente a los umbrales de la Tabla 9.

Las funciones estadísticas se contrastaron con SciPy 1.18 y scikit-learn (Wilcoxon exacta, McNemar y kappa ponderado coinciden; con empates, Wilcoxon se comprobó por enumeración completa).
