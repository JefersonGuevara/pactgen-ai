# Calibración: puntuaciones de referencia

Puntúa C1 y C2 sin leer esta hoja. Después compara tu puntuación con la de referencia y comentadla juntos antes de empezar con los paquetes Q. Estas puntuaciones no cuentan en Q_sem.

API: `GET /vets` de vets-service (spring-petclinic-microservices v3.4.1). Está fuera del corpus del experimento y devuelve la lista de veterinarios, `[{id, firstName, lastName, specialties: [{id, name}], nrOfSpecialties}]`. La usa la interfaz web, a través del gateway, para la pantalla de veterinarios.

| Paquete | Puntuación | uso_real_consumidor | caso_feliz | errores_o_bordes | estados_proveedor | reglas_coincidencia |
|---|---|---|---|---|---|---|
| C1 | **5** | sí | sí | sí | sí | sí |
| C2 | **2** | parcial | sí | no | no | no |

**C1 (5, excelente).**
- Cubre el caso feliz y dos bordes que la pantalla necesita: un veterinario sin especialidades y la lista vacía. Esta operación no declara códigos de error, así que dos bordes bastan.
- Los estados son claros y se pueden reproducir.
- Las reglas son por tipo y con `min = 1`, sin fijar valores que el consumidor no necesita fijos. No exigir `nrOfSpecialties` es razonable porque se puede deducir de `specialties`.

**C2 (2, deficiente).**
- Solo tiene el caso feliz.
- El estado «datos» no dice qué datos hay que preparar.
- Sin reglas de coincidencia, el contrato exige nombres, ids y número de elementos exactos. Cualquier dato distinto en el proveedor lo rompería, aunque la interfaz siga siendo compatible, y eso no ayuda a detectar cambios incompatibles reales.
