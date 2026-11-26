<#
.SYNOPSIS
  Ablación de los filtros deterministas (memoria, 3.4.7): regenera cada proveedor desde las respuestas crudas de su
  ejecución 1, con filtros y sin ellos (--no-filters), ejecuta las pruebas y registra interacciones y TC_rate.
.DESCRIPTION
  Solo usa --replay: no llama al modelo ni tiene coste. La ejecución 1 de cada proveedor es su carpeta más antigua
  en -Runs (las ejecuciones 2 y 3 se archivan después). Las dos variantes parten de las mismas respuestas crudas;
  la variante con filtros debe reproducir la ejecución 1.
  Los proyectos se crean en -Temp (fuera del repositorio) y en pantalla solo aparecen totales.
  Ejecutar después de la sesión 2: los contratos del grupo A (P2, P3, P5) no deben verse antes.
.EXAMPLE
  .\experiment\ablacion.ps1                                       # los cinco proveedores, experiment\datos\runs
  .\experiment\ablacion.ps1 -Proveedor P4 -Runs runs -Salida $env:TEMP\ablacion-prueba.csv   # prueba con desarrollo
  Ejecutar desde la raíz del repositorio (pactgen-ai), con pactgen-cli\target\pactgen.jar compilado.
#>
param(
  [ValidateSet('P1','P2','P3','P4','P5')][string[]]$Proveedor = @('P1','P2','P3','P4','P5'),
  [string]$Runs = 'experiment\datos\runs',
  [string]$Salida = 'experiment\datos\ablacion.csv',
  [string]$Temp = (Join-Path $env:TEMP 'pactgen-ablacion')
)
$ErrorActionPreference = 'Stop'
$corpus = @{
  P1 = @{ provider = 'customers-service';  consumer = 'api-gateway' }
  P2 = @{ provider = 'visits-service';     consumer = 'api-gateway' }
  P3 = @{ provider = 'account-service';    consumer = 'notification-service' }
  P4 = @{ provider = 'statistics-service'; consumer = 'account-service' }
  P5 = @{ provider = 'auth-service';       consumer = 'account-service' }
}
$jar = 'pactgen-cli\target\pactgen.jar'
if (-not (Test-Path $jar)) { Write-Error "Falta $jar (mvn -B clean verify)"; exit 2 }
if (-not (Test-Path $Runs)) { Write-Error "No existe la carpeta de ejecuciones archivadas $Runs"; exit 2 }
$plantilla = Get-Content experiment\plantilla-consumidor\pom.xml -Raw
New-Item -ItemType Directory -Force $Temp | Out-Null

$filas = @()
foreach ($p in $Proveedor) {
  $c = $corpus[$p]
  $run = Get-ChildItem $Runs -Directory |
    Where-Object { $_.Name -match ('^\d{4}-\d{2}-\d{2}_\d{2}-\d{2}-\d{2}_' + [regex]::Escape($c.provider) + '_') } |
    Sort-Object Name | Select-Object -First 1
  if (-not $run) { Write-Warning "$p ($($c.provider)): no hay ejecuciones archivadas en $Runs"; continue }
  $raw = Join-Path $run.FullName 'raw'
  Write-Host "$p ($($c.provider)): ejecución 1 = $($run.Name)" -ForegroundColor Cyan

  foreach ($modo in 'con_filtros', 'sin_filtros') {
    $out = Join-Path $Temp "$p-$modo"
    if (Test-Path $out) { Remove-Item -Recurse -Force $out }
    New-Item -ItemType Directory -Force $out | Out-Null
    $plantilla -replace '__ARTIFACT__', "ablacion-$p-$modo".ToLower() | Set-Content -Encoding utf8 (Join-Path $out 'pom.xml')

    $a = @('-jar', $jar, 'generate', '--openapi', "validation\microservices\$($c.provider)\openapi.yaml",
           '--consumer', $c.consumer, '--provider', $c.provider, '--out', $out, '--replay', $raw)
    if ($modo -eq 'sin_filtros') { $a += '--no-filters' }
    $ErrorActionPreference = 'Continue'
    & java @a *> (Join-Path $out 'generate.log')
    mvn -q -f (Join-Path $out 'pom.xml') test *> (Join-Path $out 'mvn-test.log')
    $ErrorActionPreference = 'Stop'

    # Interacciones y operaciones, del manifiesto; pruebas y pruebas verdes, de los informes de Surefire
    $manifest = Get-ChildItem (Join-Path $out 'pactgen') -Filter 'manifest-*.json' -ErrorAction SilentlyContinue | Select-Object -First 1
    $ops = 0; $gen = 0; $inter = 0
    if ($manifest) {
      $m = Get-Content $manifest.FullName -Raw -Encoding UTF8 | ConvertFrom-Json
      $ops = @($m.operations).Count
      $gen = @($m.operations | Where-Object { $_.status -eq 'generated' }).Count
      $inter = ($m.operations | Measure-Object -Property interactions -Sum).Sum
    }
    $tests = 0; $verdes = 0
    foreach ($x in Get-ChildItem (Join-Path $out 'target\surefire-reports') -Filter 'TEST-*.xml' -ErrorAction SilentlyContinue) {
      [xml]$r = Get-Content $x.FullName
      $t = [int]$r.testsuite.tests
      $tests += $t
      $verdes += $t - [int]$r.testsuite.failures - [int]$r.testsuite.errors - [int]$r.testsuite.skipped
    }
    $tc = if ($tests -gt 0) { [math]::Round(100 * $verdes / $tests, 1) } else { '' }
    $filas += [pscustomobject]@{ proveedor = $p; ejecucion_1 = $run.Name; modo = $modo; operaciones = $ops
                                 operaciones_generadas = $gen; interacciones = $inter; pruebas = $tests
                                 pruebas_verdes = $verdes; tc_rate = $tc }
  }
}

if ($filas.Count -eq 0) { Write-Error 'No se procesó ningún proveedor'; exit 2 }
if (-not [IO.Path]::IsPathRooted($Salida)) { $Salida = Join-Path (Get-Location) $Salida }
New-Item -ItemType Directory -Force (Split-Path -Parent $Salida) | Out-Null
$filas | Export-Csv -Path $Salida -NoTypeInformation -Encoding UTF8
$filas | Format-Table proveedor, modo, operaciones, operaciones_generadas, interacciones, pruebas, pruebas_verdes, tc_rate -AutoSize | Out-String | Write-Host
Write-Host "CSV: $Salida  |  proyectos y registros: $Temp"
