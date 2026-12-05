param()

$ErrorActionPreference = 'Continue'
$blender = $env:BLENDER

if (-not $blender) {
    $blender = Get-ChildItem -LiteralPath 'C:\Program Files\Blender Foundation' -Filter 'blender.exe' -File -Recurse -ErrorAction SilentlyContinue |
        Where-Object { $_.FullName -match '\\Blender 5\.[^\\]+\\blender\.exe$' } |
        Sort-Object { [version]([regex]::Match($_.Directory.Name, '5\.[0-9]+').Value) } -Descending |
        Select-Object -First 1 -ExpandProperty FullName
}

if ($blender) {
    Write-Host "Blender executable: $blender"
} else {
    Write-Host 'Blender executable: not found under C:\Program Files\Blender Foundation\'
}

$mcpOutput = & claude mcp list 2>&1
$blenderLine = $mcpOutput | Where-Object { $_.ToString() -match 'blender' }
if ($blenderLine) {
    Write-Host "Claude MCP blender entry: $($blenderLine -join ' ')"
} else {
    Write-Host 'Claude MCP blender entry: not found'
    Write-Host 'Register it with: claude mcp add blender -s user -- uvx --python 3.12 mcp-for-blender'
}

if ($blender) {
    $checkScript = Join-Path $PSScriptRoot 'check_blender_connection.py'
    & $blender -b --factory-startup --python $checkScript
}
