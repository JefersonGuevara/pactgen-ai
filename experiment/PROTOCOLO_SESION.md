# Guion de cada bloque del experimento

Un **bloque** es un proveedor en una condición (manual o PactGen-AI). Duración máxima: 90 minutos. Pausa mínima entre bloques: 15 minutos. El orden de los bloques está fijado en `asignacion.md` y no se cambia.

## Antes de la sesión (no se cronometra)

- [ ] `git pull` y `git status` limpio. La herramienta está en la etiqueta `experimento-v1` (`git describe --tags`).
- [ ] `mvn -B clean verify` en verde y `pactgen-cli\target\pactgen.jar` generado.
- [ ] Dependencias de Maven descargadas: `mvn -q -f experiment\plantilla-consumidor\pom.xml dependency:resolve`.
- [ ] `$env:ANTHROPIC_API_KEY` definida solo en esta sesión de PowerShell.
- [ ] Notificaciones silenciadas; cronómetro y `datos\registro_tiempos.csv` abiertos.

## Bloque en condición manual

1. Prepara el proyecto: `.\experiment\preparar.ps1 -Sesion <n> -Proveedor <Px> -Condicion manual`.
2. **Anota `hora_inicio`** y abre el OpenAPI del proveedor y el código del consumidor real.
3. Escribe las pruebas de consumidor con Pact JVM y JUnit 5, operación por operación.
4. Ejecuta `mvn -q -f <dir>\pom.xml test` cuando quieras. Cuando **la primera prueba compile y pase**, anota `hora_primera_prueba_verde`.
5. Sigue hasta cubrir todas las operaciones del OpenAPI o hasta los 90 minutos. Anota `hora_todas_las_operaciones` (o déjala vacía si no se alcanzó).
6. Registra `operaciones_cubiertas`, `pruebas_totales`, `pruebas_verdes` y las pausas en minutos.
7. `git add experiment && git commit -m "Experimento s<n> <Px> manual"`.

## Bloque en condición PactGen-AI

1. Prepara el proyecto: `.\experiment\preparar.ps1 -Sesion <n> -Proveedor <Px> -Condicion pactgen`.
2. **Anota `hora_inicio`** y abre el OpenAPI y el código del consumidor real.
3. Ejecuta el comando `generate` que muestra el script. Registra `t_herramienta_s` (duración de la ejecución).
4. Ejecuta `mvn -q -f <dir>\pom.xml test`. Si la primera prueba pasa, anota `hora_primera_prueba_verde`.
5. **Revisión humana**: lee las pruebas generadas contra el consumidor real. Corrige solo lo necesario para que compilen, pasen y reflejen el uso real. Cuenta cada archivo modificado en `ediciones_manuales` y describe los cambios en `observaciones`.
6. Anota `hora_todas_las_operaciones` cuando todas las operaciones tengan pruebas verdes y revisadas.
7. Completa el `NOTAS.md` de la carpeta creada en `experiment\datos\runs\` y haz commit.

**Ejecuciones 2 y 3** (variabilidad del modelo): al terminar la sesión, sin cronometrar ni revisar, ejecuta `preparar.ps1` con `-Ejecucion 2` y `-Ejecucion 3`, lanza `generate` y `mvn test`, y registra solo las métricas automáticas (`ejecucion` = 2 o 3; columnas de tiempo vacías).

## Convención de redacción de los estados del proveedor (ambas condiciones)

El arnés de verificación de piggymetrics simula los errores que dependen del servicio (cuenta inexistente, usuario duplicado…) a partir del texto del `providerState`. Para que la verificación no dependa de la redacción, en la condición manual escribe los estados con estas expresiones (en español o en inglés):

| Situación | Expresiones |
|---|---|
| El recurso no existe | «no existe», «inexistente», «not found», «does not exist», «no encontrado», «no está registrado», «sin cuenta» |
| El recurso ya existe | «ya existe», «duplicado», «already exists», «existente», «ya está registrado», «en uso» |
| Caso normal | cualquier otra redacción, p. ej. «existe la cuenta demo» |

En el caso normal no uses la palabra «existente», porque el arnés la lee como «ya existe». Escribe, por ejemplo, «existe la cuenta demo» en lugar de «una cuenta existente».

Las expresiones se reconocen sin distinguir mayúsculas y en cualquier parte del estado, también en femenino («no encontrada», «ya está registrada»). Solo se aplican cuando el contrato espera el código de error correspondiente: 400 en account-service y 500 en auth-service. La tabla y el arnés (`validation/provider-verification/piggymetrics/.../ProviderStates.java`) se comprueban entre sí con `ProviderStatesTest`. Las tres últimas expresiones de cada fila se añadieron el 21 nov, porque el arnés ya las reconocía.

La convención se fijó antes de la sesión 1 y coincide con la que reconoce el arnés para los contratos generados. Si en un bloque se usa otra redacción, se anota en `observaciones` y la interacción se verifica tal cual, sin reescribir el estado.

## Reglas que no se rompen

- Nada de la herramienta cambia entre la sesión 1 y la 2: ni el código, ni el prompt (v1.1), ni el filtro (activo), ni el modelo (`claude-haiku-4-5-20251001`, temperatura 0,2).
- Las pruebas no se modifican después de conocer los cambios incompatibles (mutantes).
- Si un bloque se interrumpe, se anota la pausa; si se pierde, se repite al día siguiente y se documenta.
- Cualquier desviación del protocolo se anota en `observaciones` y se reporta en la memoria.

## Después de la sesión 2

Fase 3 del experimento: la medición automática y la evaluación de Q_sem. No se cronometra. Antes de empezar, comprueba lo siguiente:
- las pruebas de los diez bloques ya están confirmadas en git;
- cada bloque tiene su contrato en `target\pacts`, producido por `mvn test` durante la sesión.

A partir de aquí ya no rige el ciego de la regla 1. Aun así, **no se modifica ninguna prueba**: los fallos se anotan y se analizan tal cual.

Todos los comandos se ejecutan desde la raíz del repositorio, en una ventana con `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`.

Carpeta de cada bloque (según `asignacion.md`):

| Proveedor | Manual | PactGen-AI (ejecución 1, revisada) |
|---|---|---|
| P1 | `experiment\workspace\s2\P1-manual` | `experiment\workspace\s1\P1-pactgen-run1` |
| P2 | `experiment\workspace\s1\P2-manual` | `experiment\workspace\s2\P2-pactgen-run1` |
| P3 | `experiment\workspace\s1\P3-manual` | `experiment\workspace\s2\P3-pactgen-run1` |
| P4 | `experiment\workspace\s2\P4-manual` | `experiment\workspace\s1\P4-pactgen-run1` |
| P5 | `experiment\workspace\s1\P5-manual` | `experiment\workspace\s2\P5-pactgen-run1` |

```powershell
$bloques = @{
  P1 = @{ manual = 's2\P1-manual'; pactgen = 's1\P1-pactgen-run1' }
  P2 = @{ manual = 's1\P2-manual'; pactgen = 's2\P2-pactgen-run1' }
  P3 = @{ manual = 's1\P3-manual'; pactgen = 's2\P3-pactgen-run1' }
  P4 = @{ manual = 's2\P4-manual'; pactgen = 's1\P4-pactgen-run1' }
  P5 = @{ manual = 's1\P5-manual'; pactgen = 's2\P5-pactgen-run1' }
}
```

1. **Línea base de cada contrato.** Verifica los diez contratos contra el proveedor sin mutar. Si una interacción falla en la línea base, anótalo en `observaciones`; en el paso 2 esa interacción no cuenta.
   ```powershell
   foreach ($p in 'P1','P2','P3','P4','P5') { foreach ($cond in 'manual','pactgen') {
     .\validation\provider-verification\verificar.ps1 -Proveedor $p -Pacts "experiment\workspace\$($bloques[$p][$cond])\target\pacts"
   } }
   ```
2. **Mutantes** (35, prerregistrados en `validation/breaking-changes/README.md`). Se ejecuta una vez por proveedor y condición, y cada ejecución escribe el CSV que lee `analizar.py`:
   ```powershell
   foreach ($p in 'P1','P2','P3','P4','P5') { foreach ($cond in 'manual','pactgen') {
     .\validation\breaking-changes\mutar.ps1 -Proveedor $p -Pacts "experiment\workspace\$($bloques[$p][$cond])\target\pacts" `
       -Salida "validation\breaking-changes\resultados\$cond-$p.csv"
   } }
   ```
3. **Ablación de los filtros.** Regenera cada proveedor en *replay* desde las respuestas crudas de su ejecución 1 (`experiment\datos\runs`), con filtros y sin ellos (`--no-filters`). Ejecuta las pruebas en una carpeta temporal y escribe las interacciones y el TC_rate de cada variante en `experiment\datos\ablacion.csv`:
   ```powershell
   .\experiment\ablacion.ps1
   ```
4. **Paquetes ciegos de Q_sem** (40: 20 operaciones × 2 condiciones). La clave y los paquetes se guardan **fuera del repositorio**:
   ```powershell
   $privado = "$env:USERPROFILE\pactgen-privado"
   python experiment\evaluacion\anonimizar.py --workspace experiment\workspace --openapi-dir validation\microservices `
     --salida "$privado\paquetes" --clave "$privado\clave.csv" --semilla 20261207
   ```
   No abras `clave.csv` hasta el paso 6.
5. **Entrega al evaluador.** Envía:
   - la carpeta `paquetes`, con los 40 paquetes y su hoja `rubrica_evaluador.csv`;
   - `experiment\evaluacion\instrucciones_evaluador.md`;
   - `experiment\evaluacion\calibracion\`;
   - `experiment\evaluacion\consentimiento_evaluador.md`.

   Los dos paquetes de calibración se puntúan juntos antes de empezar y no cuentan. Cada evaluador escribe su identificador (`E1`, `E2`) en la columna `evaluador` de su hoja.
6. **Al recibir las dos hojas.** Únelas en `rubrica_Qsem.csv`, copia la clave a `clave_anonimizacion.csv` y ejecuta el análisis:
   ```powershell
   $hojas = @(Import-Csv "$privado\hoja_E1.csv") + @(Import-Csv "$privado\hoja_E2.csv")
   $hojas | Export-Csv experiment\evaluacion\rubrica_Qsem.csv -NoTypeInformation -Encoding UTF8
   Copy-Item "$privado\clave.csv" experiment\evaluacion\clave_anonimizacion.csv
   python experiment\analisis\analizar.py
   ```
   El informe queda en `experiment\analisis\resultados\informe.md`. Confirma en git las hojas, la clave, `ablacion.csv` y los CSV de mutantes.
