param([string]$Calculator = (Join-Path $PSScriptRoot '钢材重量.exe'))
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if (!(Test-Path -LiteralPath $Calculator -PathType Leaf) -or [IO.Path]::GetExtension($Calculator) -ne '.exe') {
    throw '安装包只含接口。请自备兼容的钢材重量.exe 并放在此处，或用 -Calculator 指定其路径。'
}
$exe = (Resolve-Path -LiteralPath $Calculator).Path
$py = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (!(Test-Path -LiteralPath $py)) {
    python -m venv .venv
    if ($LASTEXITCODE) { throw '创建虚拟环境失败，请检查 Python 3.11 至 3.13。' }
}
& $py -m pip install -r requirements.txt
if ($LASTEXITCODE) { throw '依赖安装失败，请检查网络和 Python 版本。' }
& $py -c "import steel_weight_mcp"
if ($LASTEXITCODE) { throw '接口依赖导入失败。' }
$entry = [ordered]@{command=$py; args=@((Join-Path $PSScriptRoot 'steel_weight_mcp.py')); env=@{STEEL_WEIGHT_EXE=$exe; PYTHONUTF8='1'}}
$cfg = @{mcpServers=@{steel_weight=$entry}} | ConvertTo-Json -Depth 6
[IO.File]::WriteAllText((Join-Path $PSScriptRoot 'mcp.local.json'), $cfg, [Text.UTF8Encoding]::new($false))
Write-Output '已生成 mcp.local.json。请将 steel_weight 这一项合并到支持 stdio 的 MCP 客户端配置中。'
