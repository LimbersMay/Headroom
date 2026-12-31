# Crea en la carpeta Inicio un acceso directo que abre el widget al iniciar sesión.
# Con -Quitar, lo borra.
param([switch]$Quitar)
$ErrorActionPreference = 'Stop'
$enlace = Join-Path ([Environment]::GetFolderPath('Startup')) 'Headroom.lnk'

if ($Quitar) {
    if (Test-Path $enlace) { Remove-Item $enlace; 'El widget ya no se abrirá solo' } else { 'No estaba activado' }
    return
}

$raiz = Split-Path $PSScriptRoot
$python = "$raiz\.venv\Scripts\pythonw.exe"
if (-not (Test-Path $python)) { throw "No se encontró $python. Crea antes el entorno, como indica el README" }

$acceso = (New-Object -ComObject WScript.Shell).CreateShortcut($enlace)
$acceso.TargetPath = $python
$acceso.Arguments = '-m headroom'
$acceso.WorkingDirectory = $raiz
$acceso.Description = 'Widget de espacio en disco'
$acceso.Save()
"Creado: $enlace"
