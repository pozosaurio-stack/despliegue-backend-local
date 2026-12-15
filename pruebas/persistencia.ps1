param([string]$Api = 'http://127.0.0.1:8000')

$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)

function Invoke-Compose {
    param([string[]]$DockerArguments)
    & docker compose @DockerArguments
    if ($LASTEXITCODE -ne 0) { throw "Docker Compose falló: $DockerArguments" }
}

$datos = @{
    nombre = 'Persistencia Docker ' + [guid]::NewGuid().ToString('N').Substring(0, 8)
    precio = 3.25
    stock = 1
} | ConvertTo-Json
$producto = Invoke-RestMethod -Method Post -Uri "$Api/api/productos" -ContentType 'application/json' -Body $datos
Write-Output "[OK] Registro temporal creado: id=$($producto.id), nombre=$($producto.nombre)"
$anterior = (& docker compose ps -q postgres).Trim()
if ($LASTEXITCODE -ne 0 -or -not $anterior) { throw 'No se pudo identificar PostgreSQL.' }

# Se recrean únicamente los servicios de este proyecto; no se eliminan volúmenes.
Invoke-Compose -DockerArguments @('down')
Invoke-Compose -DockerArguments @('up', '-d', '--wait', '--wait-timeout', '240')

try {
    $nuevo = (& docker compose ps -q postgres).Trim()
    if ($LASTEXITCODE -ne 0 -or -not $nuevo -or $nuevo -eq $anterior) {
        throw 'No se confirmó la recreación del contenedor de PostgreSQL.'
    }
    $recuperado = Invoke-RestMethod -Uri "$Api/api/productos/$($producto.id)"
    if ($recuperado.id -ne $producto.id -or $recuperado.nombre -ne $producto.nombre -or
        $recuperado.precio -ne $producto.precio -or $recuperado.stock -ne $producto.stock) {
        throw 'El registro no conserva sus valores después de recrear los contenedores.'
    }
    Write-Output "[OK] PostgreSQL recreado: $anterior -> $nuevo"
    Write-Output '[OK] El mismo ID, nombre, precio y stock permanecen en el volumen.'
    $recuperado | ConvertTo-Json -Compress
    Invoke-Compose -DockerArguments @('ps')
}
finally {
    Invoke-RestMethod -Method Delete -Uri "$Api/api/productos/$($producto.id)" | Out-Null
    Write-Output '[OK] Eliminado únicamente el registro temporal de esta prueba.'
}
