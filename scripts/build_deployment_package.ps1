# Builds a domain-independent deployment release package outside the repo.
# Does not attach any domain, purchase hosting, or connect to remote servers.
# Usage (from repo root):  powershell -ExecutionPolicy Bypass -File scripts\build_deployment_package.ps1

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $RepoRoot

$ts = Get-Date -Format "yyyy-MM-dd_HH-mm-ss"
$OutRoot = "D:\HouseThat_Deployment\HouseThat_Release_$ts"
$SrcDir = Join-Path $OutRoot "01_application_source"
$PrivateDir = Join-Path $OutRoot "02_private"
$MediaDir = Join-Path $OutRoot "03_media"
$EnvDir = Join-Path $OutRoot "04_env_templates"
$DeployDir = Join-Path $OutRoot "05_deploy_templates"
$GitDir = Join-Path $OutRoot "06_git"
$DocsDir = Join-Path $OutRoot "07_docs_snapshot"
$VerifyDir = Join-Path $OutRoot "08_verification"

New-Item -ItemType Directory -Force -Path $SrcDir, $PrivateDir, $MediaDir, $EnvDir, $DeployDir, $GitDir, $DocsDir, $VerifyDir | Out-Null

function Get-Sha256([string]$Path) {
    return (Get-FileHash -Algorithm SHA256 -Path $Path).Hash.ToLowerInvariant()
}

Write-Host "Building release package at $OutRoot"

# --- A. Application source (tracked files only; no secrets/media/db) ---
$SourceZip = Join-Path $SrcDir "HouseThat_application_source.zip"
git archive --format=zip -o $SourceZip HEAD

# --- B. Private SQLite backup ---
$DbSrc = Join-Path $RepoRoot "db.sqlite3"
if (-not (Test-Path $DbSrc)) { throw "db.sqlite3 missing" }
$DbDest = Join-Path $PrivateDir "db.sqlite3"
Copy-Item $DbSrc $DbDest
$DbSha = Get-Sha256 $DbDest
Set-Content -Path (Join-Path $PrivateDir "db.sqlite3.sha256") -Value "$DbSha  db.sqlite3"
Set-Content -Path (Join-Path $PrivateDir "README.txt") -Value @"
PRIVATE — do not publish this folder with the public web root.
Contains the working SQLite snapshot at package time.
Sanitize lead/PII before any shared staging import if required by policy.
Update django.contrib.sites Site.domain to the future hostname after migrate.
"@

# --- C. Media transfer package ---
$MediaSrc = Join-Path $RepoRoot "media"
$MediaZip = Join-Path $MediaDir "media_public.zip"
if (-not (Test-Path $MediaSrc)) { throw "media/ missing" }
if (Test-Path $MediaZip) { Remove-Item $MediaZip -Force }
Compress-Archive -Path (Join-Path $MediaSrc "*") -DestinationPath $MediaZip -CompressionLevel Optimal
$MediaManifest = Join-Path $MediaDir "media_file_manifest.sha256"
$MediaStatsJson = Join-Path $MediaDir "media_stats.json"
py (Join-Path $RepoRoot "scripts\hash_media_tree.py") $MediaSrc $MediaManifest $MediaStatsJson
$MediaStats = Get-Content $MediaStatsJson -Raw | ConvertFrom-Json
$MediaCount = [int]$MediaStats.file_count
$MediaBytes = [int64]$MediaStats.uncompressed_bytes
$MediaZipSha = Get-Sha256 $MediaZip
Set-Content (Join-Path $MediaDir "media_public.zip.sha256") "$MediaZipSha  media_public.zip"
Set-Content (Join-Path $MediaDir "README.txt") @"
Public/uploaded media preserving directory structure under media/.
Do not expose private CRM exports or backup folders via Nginx /media/.
File count at package time: $MediaCount
Byte total (uncompressed files): $MediaBytes
"@# --- D/E. Env + deploy templates ---
Copy-Item (Join-Path $RepoRoot ".env.example") (Join-Path $EnvDir ".env.example")
Copy-Item (Join-Path $RepoRoot "deploy\*") $DeployDir -Recurse -Force
Copy-Item (Join-Path $RepoRoot "requirements.txt") (Join-Path $SrcDir "requirements.txt")
Copy-Item (Join-Path $RepoRoot "requirements-prod.txt") (Join-Path $SrcDir "requirements-prod.txt")

# --- F. Git bundle ---
$Bundle = Join-Path $GitDir "housethat-local.bundle"
git bundle create $Bundle --all
$BundleSha = Get-Sha256 $Bundle
Set-Content (Join-Path $GitDir "housethat-local.bundle.sha256") "$BundleSha  housethat-local.bundle"
$Head = (git rev-parse HEAD).Trim()
$Tag = (git rev-list -n 1 "v1.0.0-local-stable").Trim()
Set-Content (Join-Path $GitDir "REFS.txt") @"
HEAD=$Head
v1.0.0-local-stable=$Tag
Recover: git clone housethat-local.bundle HouseThat-Realtors
"@

# --- Docs snapshot (key runbooks) ---
$DocNames = @(
    "DOMAIN_INDEPENDENT_DEPLOYMENT.md",
    "FINAL_DEPLOYMENT_PACKAGE.md",
    "NEW_DOMAIN_SETUP_GUIDE.md",
    "QUICK_DEPLOYMENT_GUIDE.md",
    "DEPLOYMENT_PACKAGE_MANIFEST.md",
    "DEPLOYMENT_GUIDE.md",
    "POSTGRESQL_MIGRATION_GUIDE.md",
    "PRODUCTION_BACKUP_GUIDE.md",
    "DEPLOYMENT_ROLLBACK.md",
    "SERVER_REQUIREMENTS.md",
    "PRODUCTION_LAUNCH_CHECKLIST.md"
)
foreach ($d in $DocNames) {
    $p = Join-Path $RepoRoot "docs\$d"
    if (Test-Path $p) { Copy-Item $p $DocsDir }
}

# --- G. Manifest ---
function SizeOf([string]$p) {
    if (Test-Path $p) { return (Get-Item $p).Length } else { return 0 }
}

$manifest = [ordered]@{
    release_id = "HouseThat_Release_$ts"
    created_at = (Get-Date).ToString("o")
    package_root = $OutRoot
    git_head = $Head
    stable_tag = "v1.0.0-local-stable"
    stable_tag_commit = $Tag
    migration_tip = "realty.0049_location_sector_cms"
    domain_attachment = "NONE"
    remote_deployment = "NOT_DEPLOYED"
    application_source_zip = @{ path = $SourceZip; bytes = (SizeOf $SourceZip); sha256 = (Get-Sha256 $SourceZip) }
    database_backup = @{ path = $DbDest; bytes = (SizeOf $DbDest); sha256 = $DbSha }
    media_zip = @{ path = $MediaZip; bytes = (SizeOf $MediaZip); sha256 = $MediaZipSha; file_count = $MediaCount; uncompressed_bytes = $MediaBytes }
    git_bundle = @{ path = $Bundle; bytes = (SizeOf $Bundle); sha256 = $BundleSha }
    notes = @(
        "Placeholders use example.com only.",
        "Configure DJANGO_ALLOWED_HOSTS / CSRF / Nginx server_name / Sites.domain after domain selection.",
        "External APIs disabled. SMTP is a future prerequisite for password-reset email."
    )
}

$ManifestPath = Join-Path $OutRoot "MANIFEST.json"
($manifest | ConvertTo-Json -Depth 6) | Set-Content -Path $ManifestPath -Encoding utf8
Copy-Item $ManifestPath (Join-Path $VerifyDir "MANIFEST.json")

# Total size
$total = (Get-ChildItem $OutRoot -Recurse -File | Measure-Object Length -Sum).Sum
Add-Content (Join-Path $VerifyDir "package_size.txt") "total_bytes=$total"
Write-Host "PACKAGE_OK root=$OutRoot total_bytes=$total"
Write-Output $OutRoot
