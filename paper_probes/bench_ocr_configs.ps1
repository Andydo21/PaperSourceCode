# Runs scratch/bench_ocr.py under each llama-server configuration (label = parallel/ctx/crop/extra args).
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$py = 'D:\Django_project\Contract_DL\Contract_DL\.venv\Scripts\python.exe'
$configs = @(
    @{label='p4_ctx32k'; parallel='4'; ctx='32768'; crop='4'; extra=''},
    @{label='p8_kvu32k'; parallel='8'; ctx='32768'; crop='8'; extra='--kv-unified'},
    @{label='p6_kvu32k'; parallel='6'; ctx='32768'; crop='6'; extra='--kv-unified'},
    @{label='p4_kvu32k'; parallel='4'; ctx='32768'; crop='4'; extra='--kv-unified'}
)
function Stop-Runtime {
    Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'uvicorn extraction|llama-server' } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    Start-Sleep 3
}
foreach ($c in $configs) {
    Stop-Runtime
    $env:SURYA_INFERENCE_PARALLEL = $c.parallel; $env:SURYA_INFERENCE_CTX_SIZE = $c.ctx
    $env:SURYA_CROP_CONCURRENCY = $c.crop; $env:SURYA_INFERENCE_EXTRA_ARGS = $c.extra
    $job = Start-Process powershell -ArgumentList '-File', 'scratch/start-mmae-runtime.ps1' -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput "scratch/bench_ocr_$($c.label).runtime.log" -RedirectStandardError "scratch/bench_ocr_$($c.label).runtime.err"
    foreach ($i in 1..120) { try { Invoke-WebRequest http://127.0.0.1:8010/rag/structure_health -UseBasicParsing | Out-Null; break } catch { Start-Sleep 2 } }
    $peak = 0
    $sampler = Start-Job { while ($true) { nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits; Start-Sleep 1 } }
    & $py -X utf8 scratch/bench_ocr.py $c.label
    $peak = (Receive-Job $sampler | ForEach-Object { [int]$_ } | Measure-Object -Maximum).Maximum
    Stop-Job $sampler; Remove-Job $sampler
    "$($c.label) peak VRAM $peak MiB"
}
Stop-Runtime
& $py -X utf8 scratch/bench_ocr.py compare
