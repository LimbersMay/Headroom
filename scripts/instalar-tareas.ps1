# Crea las dos tareas programadas de Headroom. Se puede repetir: solo crea lo que falta.
#   Headroom - Escaneo:    con permisos de administrador y sin horario. Solo ejecuta WizTree.
#   Headroom - Recolector: sin permisos. Al iniciar sesión o desbloquear, lanza la anterior y guarda
#                          el resumen. Solo la primera vez de cada día.
param(
    # Uso interno: la parte que se repite con permisos
    [switch]$SoloEscaneo,
    [string]$Usuario = "$env:USERDOMAIN\$env:USERNAME",
    [string]$Csv = "$env:LOCALAPPDATA\Headroom\escaneo.csv"
)
$ErrorActionPreference = 'Stop'
$escaneo, $recolector = 'Headroom - Escaneo', 'Headroom - Recolector'
$ajustes = @{ AllowStartIfOnBatteries = $true; DontStopIfGoingOnBatteries = $true; MultipleInstances = 'IgnoreNew' }

function Test-Tarea($nombre) { [bool](Get-ScheduledTask -TaskName $nombre -ErrorAction Ignore) }

if ($SoloEscaneo) {
    # En Archivos de programa: ahí solo un administrador puede cambiar el ejecutable
    $wiztree = "$env:ProgramFiles\WizTree\WizTree64.exe"
    if (-not (Test-Path $wiztree)) { throw "No se encontró $wiztree" }
    Register-ScheduledTask -TaskName $escaneo `
        -Description 'Exporta las carpetas de C: con WizTree. La lanza el recolector de Headroom.' `
        -Action (New-ScheduledTaskAction -Execute $wiztree -Argument "`"C:\`" /export=`"$Csv`" /admin=1 /exportfolders=1 /exportfiles=0 /exportmaxdepth=5") `
        -Principal (New-ScheduledTaskPrincipal -UserId $Usuario -LogonType Interactive -RunLevel Highest) `
        -Settings (New-ScheduledTaskSettingsSet @ajustes -ExecutionTimeLimit (New-TimeSpan -Minutes 30)) | Out-Null
    return
}

if (Test-Tarea $escaneo) { "Ya existe: $escaneo" }
else {
    $motor = (Get-Process -Id $PID).Path
    Start-Process $motor -Verb RunAs -Wait -WindowStyle Hidden -ArgumentList '-NoProfile', '-ExecutionPolicy', 'Bypass',
        '-File', "`"$PSCommandPath`"", '-SoloEscaneo', '-Usuario', "`"$Usuario`"", '-Csv', "`"$Csv`""
    if (-not (Test-Tarea $escaneo)) { throw "No se pudo crear: $escaneo" }
    "Creada: $escaneo"
}

if (Test-Tarea $recolector) { "Ya existe: $recolector" }
else {
    $raiz = Split-Path $PSScriptRoot
    $python = "$raiz\.venv\Scripts\pythonw.exe"
    if (-not (Test-Path $python)) { throw "No se encontró $python. Crea antes el entorno, como indica el README" }
    # Abrir la tapa no es un inicio de sesión: para eso está el desbloqueo.
    # La espera deja que Windows termine de arrancar.
    $alIniciar = New-ScheduledTaskTrigger -AtLogOn -User $Usuario
    $alIniciar.Delay = 'PT2M'
    $alDesbloquear = New-CimInstance -ClientOnly `
        -CimClass (Get-CimClass -Namespace Root/Microsoft/Windows/TaskScheduler -ClassName MSFT_TaskSessionStateChangeTrigger) `
        -Property @{ StateChange = [uint32]8; UserId = $Usuario; Delay = 'PT1M'; Enabled = $true }
    Register-ScheduledTask -TaskName $recolector -Description 'Guarda cada día cuánto ocupa cada carpeta.' `
        -Action (New-ScheduledTaskAction -Execute $python -Argument '-m headroom recolectar --una-vez-al-dia' -WorkingDirectory $raiz) `
        -Trigger $alIniciar, $alDesbloquear `
        -Principal (New-ScheduledTaskPrincipal -UserId $Usuario -LogonType Interactive -RunLevel Limited) `
        -Settings (New-ScheduledTaskSettingsSet @ajustes -ExecutionTimeLimit (New-TimeSpan -Minutes 45)) | Out-Null
    "Creada: $recolector"
}
