#Requires -Version 7.0
[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidateSet('ted', 'pncp', 'find-a-tender')][string]$Source,
    [Parameter(Mandatory)][string]$Date,
    [string]$EnvFile = '.env',
    [ValidateRange(30, 300)][int]$TimeoutSeconds = 120,
    [switch]$UseExistingImage
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
$project = 'eiradar-source-pilots'
$repository = Split-Path -Parent $PSScriptRoot
$job = $null
$result = $null
$container = $null
$artifact = $null
$previousCollections = [Environment]::GetEnvironmentVariable('EXTERNAL_COLLECTIONS')
$previousSchedule = [Environment]::GetEnvironmentVariable('EXTERNAL_SCHEDULE')

function Invoke-Compose {
    param([string[]]$Arguments)
    & docker compose @composeOptions @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Docker Compose falhou com código $LASTEXITCODE." }
}

Push-Location -LiteralPath $repository
try {
    $parsedDate = [datetime]::MinValue
    if (-not [datetime]::TryParseExact(
        $Date, 'yyyy-MM-dd', [cultureinfo]::InvariantCulture,
        [System.Globalization.DateTimeStyles]::None, [ref]$parsedDate
    ) -or $parsedDate.Date -ge [datetime]::UtcNow.Date) {
        throw 'Informe um dia UTC já concluído no formato AAAA-MM-DD.'
    }
    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
        throw 'Docker Desktop com Docker Compose v2 é necessário.'
    }
    $envPath = (Resolve-Path -LiteralPath $EnvFile).Path
    $composeOptions = @('--project-name', $project, '--env-file', $envPath)
    $env:EXTERNAL_COLLECTIONS = 'false'
    $env:EXTERNAL_SCHEDULE = 'false'

    Invoke-Compose -Arguments @('version')
    Invoke-Compose -Arguments @('config', '--quiet')
    if (-not $UseExistingImage) { Invoke-Compose -Arguments @('build', 'api') }
    Invoke-Compose -Arguments @('up', '-d', '--wait', '--wait-timeout', '90', 'db')
    Invoke-Compose -Arguments @('run', '--rm', '-T', '--no-deps', 'migrate')

    $admin = @('run', '--rm', '-T', '--no-deps', 'worker', 'python', '-m', 'eiradar.evidence.admin')
    $enqueue = @('run', '--rm', '-T', '--no-deps', '-e', 'EXTERNAL_COLLECTIONS=true',
        '-e', 'EXTERNAL_SCHEDULE=false', 'worker', 'python', '-m', 'eiradar.evidence.admin')
    $reservation = Invoke-Compose -Arguments ($enqueue + @('enqueue', $Source, $Date, $Date, '--pilot')) |
        ConvertFrom-Json
    $job = ([guid]$reservation.id).ToString()
    $container = "eiradar-pilot-$job"
    $artifact = Join-Path $repository "artifacts/pilots/$Source-$job.json"
    New-Item -Force -ItemType Directory -Path (Split-Path -Parent $artifact) | Out-Null
    Write-Host "Tarefa $job. Use Ctrl+C para solicitar cancelamento."
    Invoke-Compose -Arguments @('run', '--rm', '-d', '-T', '--no-deps', '--name', $container,
        '-e', 'EXTERNAL_COLLECTIONS=true', '-e', 'EXTERNAL_SCHEDULE=false',
        'worker', 'python', '-m', 'eiradar.evidence.worker', '--pilot-job', $job) | Out-Null

    $clock = [System.Diagnostics.Stopwatch]::StartNew()
    while ($clock.Elapsed.TotalSeconds -lt $TimeoutSeconds) {
        $result = Invoke-Compose -Arguments ($admin + @('inspect', $job)) | ConvertFrom-Json
        if ($result.state -in @('succeeded', 'failed', 'cancelled')) { break }
        Start-Sleep -Seconds 2
    }
    if ($null -eq $result -or $result.state -notin @('succeeded', 'failed', 'cancelled')) {
        throw "Tempo de espera esgotado para a tarefa $job."
    }
}
finally {
    try {
        if ($job) {
            if ($null -eq $result -or $result.state -notin @('succeeded', 'failed', 'cancelled')) {
                try { Invoke-Compose -Arguments ($admin + @('cancel', $job)) | Out-Null }
                catch { Write-Warning "Cancelamento automático não confirmado para $job." }
            }
            if ($container) { & docker stop --time 20 $container 2>$null | Out-Null }
            try {
                $report = Invoke-Compose -Arguments ($admin + @('inspect', $job))
                $report | Set-Content -LiteralPath $artifact -Encoding utf8NoBOM
                $report
                Write-Host "Relatório: $artifact"
            }
            catch { Write-Warning "Relatório indisponível. Consulte a tarefa $job com admin inspect." }
        }
    }
    finally {
        [Environment]::SetEnvironmentVariable('EXTERNAL_COLLECTIONS', $previousCollections)
        [Environment]::SetEnvironmentVariable('EXTERNAL_SCHEDULE', $previousSchedule)
        Pop-Location
    }
}

if ($null -eq $result -or $result.state -ne 'succeeded' -or $result.valid_responses -lt 1) {
    throw 'O piloto não obteve uma resposta de coleta válida. Consulte o relatório.'
}
