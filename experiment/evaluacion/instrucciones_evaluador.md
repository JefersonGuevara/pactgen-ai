# Instrucciones para la evaluación de la calidad semántica (Q_sem)

Gracias por participar. Vas a puntuar 40 contratos de prueba entre microservicios. Cada uno corresponde a una operación de una API y se puntúa de 1 a 5 con la rúbrica de abajo (memoria, Anexo C, Tabla 23). Antes de empezar, lee y firma `consentimiento_evaluador.md`.

**Tiempo estimado:** 2–3 horas, con pausas cuando quieras.

## Qué se evalúa

Cada paquete (`Q01.md` … `Q40.md`) contiene el **contrato de consumidor** (Pact V4) de una operación: las interacciones que un servicio consumidor espera de un proveedor. La pregunta es siempre la misma: **¿sirve este contrato al consumidor real y detectaría que el proveedor deja de cumplirle?**

Cada interacción del paquete muestra:
- el **estado del proveedor**, es decir, los datos que el proveedor debe tener preparados;
- la **petición**: método, ruta, consulta, cabeceras y cuerpo;
- la **respuesta** esperada: código, cabeceras y cuerpo;
- las **reglas de coincidencia**.

Las reglas de coincidencia indican qué partes de la respuesta se comprueban solo por su tipo o su forma (por ejemplo, «mismo tipo» o «expresión regular») y cuáles deben coincidir con el valor exacto. Si no hay reglas, todos los valores se comparan de forma exacta.

Ten en cuenta también lo siguiente:
- Cada operación aparece **dos veces**, en dos paquetes con números distintos y escritos de forma independiente. No sabes cuál es cuál, ni hace falta: puntúa cada paquete por sí mismo, sin compararlo con el otro ni intentar adivinar su origen.
- El formato es idéntico en todos los paquetes: claves JSON ordenadas, nombres de cabecera en minúsculas, `content-type` sin parámetros e interacciones ordenadas por método, ruta y código. Esas diferencias de presentación no se valoran.
- Si un paquete dice «El contrato no contiene interacciones para esta operación», puntúalo con un **1**: no tiene valor para detectar cambios.
- Si aparece la carpeta `sin_operacion/`, no se evalúa.

## Rúbrica (Anexo C, Tabla 23)

| Nota | Nivel | Descripción |
|---|---|---|
| 5 | Excelente | Refleja el uso real del consumidor; cubre el caso feliz y al menos dos casos de error o borde relevantes; estados del proveedor coherentes y reproducibles; reglas de coincidencia adecuadas (ni demasiado estrictas ni demasiado laxas). |
| 4 | Buena | Cumple lo anterior con un defecto menor (p. ej., un caso borde poco relevante o una regla de coincidencia mejorable). |
| 3 | Aceptable | Caso feliz correcto y al menos un caso de error relevante; algún estado del proveedor ambiguo o valores exactos innecesarios. |
| 2 | Deficiente | Solo el caso feliz, o casos irrelevantes para el consumidor; estados incoherentes o campos que el consumidor no usa tratados como obligatorios. |
| 1 | Inaceptable | Interacciones incorrectas respecto al OpenAPI o sin valor para detectar cambios incompatibles. |

## Cómo rellenar la hoja

La hoja `rubrica_evaluador.csv` tiene una fila por paquete, ordenada por `id_anonimo`. Las columnas `id_anonimo`, `proveedor` y `operationId` ya vienen rellenas; no las cambies.

| Columna | Qué escribir |
|---|---|
| `evaluador` | Tu identificador (`E1` o `E2`), en todas las filas |
| `puntuacion_1a5` | Un número entero del 1 al 5 |
| `uso_real_consumidor` | `sí`, `parcial` o `no`: ¿las interacciones corresponden a lo que hace el consumidor real con esta operación? |
| `caso_feliz` | `sí`, `parcial` o `no`: ¿está el caso normal y es correcto? |
| `errores_o_bordes` | `sí`, `parcial` o `no`: ¿hay casos de error o de borde relevantes? `sí` = al menos dos; `parcial` = uno |
| `estados_proveedor` | `sí`, `parcial` o `no`: ¿son coherentes y reproducibles? |
| `reglas_coincidencia` | `sí`, `parcial` o `no`: ¿son adecuadas, ni demasiado estrictas ni demasiado laxas? |
| `comentario` | **Obligatorio si la nota es menor que 4**: el motivo principal, en una o dos frases |

Guárdala como CSV, separada por comas y en UTF-8, con el nombre `hoja_E1.csv` o `hoja_E2.csv`.

## Procedimiento

1. **Calibración** (unos 15 minutos, con el otro evaluador). Puntuad por separado `calibracion/C1.md` y `calibracion/C2.md`. Después comparad vuestras notas con `calibracion/referencia.md` y comentad las diferencias. La calibración no cuenta.
2. **Evaluación.** Sigue el orden de la hoja, de Q01 a Q40, y evalúa por tu cuenta, sin comentar los paquetes con el otro evaluador ni con el autor. Si tienes dudas sobre el procedimiento, pregúntalas; sobre el contenido, no.
3. Para cada paquete:
   - abre la operación en el OpenAPI del proveedor (la ruta del archivo está en la cabecera del paquete);
   - mira el código cliente del consumidor (tabla de abajo);
   - puntúa.

   No vuelvas atrás para igualar notas entre paquetes.
4. Entrega la hoja al autor.

## Consumidores reales

En la tabla de abajo está, para cada proveedor, el consumidor que lo llama y el código cliente donde se ve qué operaciones usa y qué campos lee. Los proyectos originales están en el commit fijado del experimento.

Algunas operaciones no las llama el consumidor de la tabla, sino la interfaz web a través del gateway. Para esas, juzga el uso real por lo que describe el OpenAPI en su `info.description` y en la operación.

| Proveedor | Consumidor | Operación que usa el consumidor | Código cliente (commit fijado) |
|---|---|---|---|
| P1 customers-service | api-gateway | `GET /owners/{ownerId}` | [CustomersServiceClient.java](https://github.com/spring-petclinic/spring-petclinic-microservices/blob/f9fd559361f11b79e622ee0c0c660f42980a36ac/spring-petclinic-api-gateway/src/main/java/org/springframework/samples/petclinic/api/application/CustomersServiceClient.java); campos que lee: [OwnerDetails.java](https://github.com/spring-petclinic/spring-petclinic-microservices/blob/f9fd559361f11b79e622ee0c0c660f42980a36ac/spring-petclinic-api-gateway/src/main/java/org/springframework/samples/petclinic/api/dto/OwnerDetails.java), [PetDetails.java](https://github.com/spring-petclinic/spring-petclinic-microservices/blob/f9fd559361f11b79e622ee0c0c660f42980a36ac/spring-petclinic-api-gateway/src/main/java/org/springframework/samples/petclinic/api/dto/PetDetails.java), [PetType.java](https://github.com/spring-petclinic/spring-petclinic-microservices/blob/f9fd559361f11b79e622ee0c0c660f42980a36ac/spring-petclinic-api-gateway/src/main/java/org/springframework/samples/petclinic/api/dto/PetType.java) |
| P2 visits-service | api-gateway | `GET /pets/visits?petId=…` | [VisitsServiceClient.java](https://github.com/spring-petclinic/spring-petclinic-microservices/blob/f9fd559361f11b79e622ee0c0c660f42980a36ac/spring-petclinic-api-gateway/src/main/java/org/springframework/samples/petclinic/api/application/VisitsServiceClient.java); campos que lee: [Visits.java](https://github.com/spring-petclinic/spring-petclinic-microservices/blob/f9fd559361f11b79e622ee0c0c660f42980a36ac/spring-petclinic-api-gateway/src/main/java/org/springframework/samples/petclinic/api/dto/Visits.java), [VisitDetails.java](https://github.com/spring-petclinic/spring-petclinic-microservices/blob/f9fd559361f11b79e622ee0c0c660f42980a36ac/spring-petclinic-api-gateway/src/main/java/org/springframework/samples/petclinic/api/dto/VisitDetails.java) |
| P3 account-service | notification-service | `GET /accounts/{accountName}` | [AccountServiceClient.java](https://github.com/sqshq/piggymetrics/blob/6bb2cf9ddbca980b664d3edbb6ff775d75369278/notification-service/src/main/java/com/piggymetrics/notification/client/AccountServiceClient.java) (recibe la cuenta como texto JSON para adjuntarla a la notificación de copia de seguridad) |
| P4 statistics-service | account-service | `PUT /statistics/{accountName}` | [StatisticsServiceClient.java](https://github.com/sqshq/piggymetrics/blob/6bb2cf9ddbca980b664d3edbb6ff775d75369278/account-service/src/main/java/com/piggymetrics/account/client/StatisticsServiceClient.java) |
| P5 auth-service | account-service | `POST /uaa/users` | [AuthServiceClient.java](https://github.com/sqshq/piggymetrics/blob/6bb2cf9ddbca980b664d3edbb6ff775d75369278/account-service/src/main/java/com/piggymetrics/account/client/AuthServiceClient.java) |

Los OpenAPI de los cinco proveedores están en el repositorio, en `validation/microservices/<servicio>/openapi.yaml`. Cada uno explica en `info.description` quién usa cada operación y las decisiones de redacción, por ejemplo qué devuelve el proveedor cuando un recurso no existe.
