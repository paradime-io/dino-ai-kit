<#
.SYNOPSIS
  Paradime DinoAI Kit installer (Windows PowerShell).

.DESCRIPTION
  Checks what the kit needs and adds the plugin to the coding agents you name.
  It never asks for, reads or stores a Paradime API key.
  The kit's hooks run under bash, so Git for Windows (Git Bash) is required.

.EXAMPLE
  .\install.ps1
  .\install.ps1 -Check
  .\install.ps1 -WithClaude -WithCodex
  .\install.ps1 -WithClaude -McpUrl https://mcp-<region>.paradime.io/company/<company-token>/mcp
  .\install.ps1 -WithCli
#>
param(
  [switch]$Check,
  [switch]$WithClaude,
  [switch]$WithCodex,
  [switch]$WithCli,
  [string]$McpUrl = "",
  [switch]$Help
)

$ErrorActionPreference = "Stop"
$Repo = "paradime-io/paradime-dino-ai-kit"
$Marketplace = "paradime-dino-ai-kit"
$Plugin = "paradime-dino-ai"
$Docs = "https://github.com/$Repo#readme"

if ($Help) { Get-Help $PSCommandPath -Detailed; exit 0 }
if ($McpUrl -and $McpUrl -notmatch '^https://[A-Za-z0-9.-]+\.paradime\.io/') {
  Write-Error "-McpUrl must be your Paradime MCP server URL from Settings > MCP Access (https://...paradime.io/...)"
  exit 64
}

function Ok($m)   { Write-Host "  [ok]   $m" }
function Warn($m) { Write-Host "  [warn] $m" }
function Fail($m) { Write-Host "  [fail] $m"; $script:Failed = 1 }
function Step($m) { Write-Host "`n$m" }
function Have($c) { [bool](Get-Command $c -ErrorAction SilentlyContinue) }

$script:Failed = 0
$Python = $null
$PythonArgs = @()

function Test-Python($exe, $prefix, $minor) {
  if (-not (Have $exe)) { return $false }
  & $exe @prefix -c "import sys; raise SystemExit(0 if sys.version_info >= (3, $minor) else 1)" 2>$null
  return $LASTEXITCODE -eq 0
}

Step "Prerequisites"
foreach ($candidate in @(@("python3", @()), @("python", @()), @("py", @("-3")))) {
  if (Test-Python $candidate[0] $candidate[1] 9) { $Python = $candidate[0]; $PythonArgs = $candidate[1]; break }
}
if ($Python) { Ok "Python found ($Python)" } else { Fail "Python 3.9 or later is required for the kit's scripts and hooks." }
if (Have "bash") { Ok "bash (Git Bash)" } else { Fail "bash not found. Install Git for Windows: the kit's hooks run in Git Bash." }
if (Have "git") { Ok "git" } else { Warn "git not found (needed to install from this repository)" }

Step "Paradime connection"
$CredentialsFile = Join-Path $HOME ".paradime\credentials"
if ($env:PARADIME_API_ENDPOINT -and $env:PARADIME_API_SECRET) {
  Ok "API credentials found in the environment"
} elseif (Test-Path $CredentialsFile) {
  Ok "API credentials found in $CredentialsFile"
} else {
  Warn "No Paradime API credentials found. This is fine if you use the Paradime MCP server."
  Write-Host "         To add them, ask your agent to run the paradime-setup skill, or see $Docs"
}
if (Have "paradime") {
  Ok "Paradime CLI installed"
} elseif ($WithCli -and -not $Check) {
  if ($Python -and (Test-Python $Python $PythonArgs 11)) {
    & $Python @PythonArgs -m pip install --upgrade paradime-io
    if ($LASTEXITCODE -eq 0) { Ok "Paradime CLI installed" } else { Fail "pip install paradime-io failed" }
  } else {
    Fail "The Paradime CLI needs Python 3.11 or later."
  }
} else {
  Warn "Paradime CLI not installed (optional; -WithCli installs it)"
}

Step "Coding agents"
if (Have "claude") {
  if ($WithClaude -and -not $Check) {
    & claude plugin marketplace add $Repo
    $Config = @()
    if ($McpUrl) { $Config = @("--config", "paradime_mcp_url=$McpUrl") }
    & claude plugin install "$Plugin@$Marketplace" @Config
    if ($LASTEXITCODE -eq 0) {
      Ok "Claude Code: plugin installed"
      if ($McpUrl) { Write-Host "         Paradime MCP server added. In Claude Code run /mcp and authenticate plugin:${Plugin}:paradime." }
      else { Write-Host "         To add the Paradime MCP server: /plugin configure $Plugin@$Marketplace in Claude Code." }
    } else { Fail "Claude Code: plugin install failed" }
  } else {
    Ok "Claude Code found (-WithClaude adds the plugin)"
  }
} elseif ($WithClaude) {
  Fail "Claude Code CLI not found. Install it from https://claude.com/claude-code and run this again."
}
if (Have "codex") {
  if ($WithCodex -and -not $Check) {
    & codex plugin marketplace add $Repo
    if ($LASTEXITCODE -eq 0) { Ok "Codex: marketplace added. Open /plugins in Codex and install Paradime DinoAI." } else { Fail "Codex: could not add the marketplace" }
  } else {
    Ok "Codex found (-WithCodex adds the kit's marketplace)"
  }
} elseif ($WithCodex) {
  Fail "Codex CLI not found. Install it and run this again."
}

Step "Next"
Write-Host "  Cursor and Grok: see the install steps in $Docs"
Write-Host "  Then ask your agent: `"Set up Paradime`" or `"What is the state of our data pipelines?`""
exit $script:Failed
