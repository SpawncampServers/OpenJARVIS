[CmdletBinding(DefaultParameterSetName = 'Tag')]
param(
    [Parameter(Mandatory = $true, ParameterSetName = 'Tag')]
    [string] $Tag,

    [Parameter(Mandatory = $true, ParameterSetName = 'Branch')]
    [string] $Branch,

    [Parameter(Mandatory = $true, ParameterSetName = 'Resume')]
    [switch] $Resume
)

$ErrorActionPreference = 'Stop'
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Push-Location $repoRoot
try {
    function Invoke-Git {
        param([Parameter(ValueFromRemainingArguments = $true)][string[]] $GitArgs)
        & git @GitArgs
        if ($LASTEXITCODE -ne 0) {
            throw "git $($GitArgs -join ' ') failed with exit code $LASTEXITCODE"
        }
    }

    function Test-MergeInProgress {
        return (Test-Path -LiteralPath (Join-Path $repoRoot '.git\MERGE_HEAD'))
    }

    $current = (& git branch --show-current).Trim()
    if ($LASTEXITCODE -ne 0) { throw 'Could not determine the current branch.' }
    if (-not $current) { throw 'Detached HEAD is not supported; check out the conversion branch first.' }
    if ($current -eq 'upstream-mirror') { throw 'Run this from jarvis-conversion (or main), never from upstream-mirror.' }

    $mergeHead = Test-MergeInProgress
    if ($Resume) {
        if (-not $mergeHead) { throw 'Resume requested, but no merge is in progress.' }
        $unmerged = & git ls-files -u
        if ($LASTEXITCODE -ne 0) { throw 'Could not inspect merge conflicts.' }
        if ($unmerged) {
            Write-Error 'Conflicts remain. Resolve and stage them, then run this command again with -Resume.'
            $unmerged | ForEach-Object { Write-Host $_ }
            exit 2
        }
        $syncBase = (& git rev-parse --verify ORIG_HEAD).Trim()
        if ($LASTEXITCODE -ne 0 -or -not $syncBase) { throw 'Could not determine the upstream merge base for image review.' }
        Write-Host 'Continuing with the resolved, uncommitted merge.' -ForegroundColor Cyan
    }
    else {
        if ($mergeHead) { throw 'A merge is already in progress. Resolve conflicts, then use -Resume.' }
        $status = & git status --porcelain
        if ($LASTEXITCODE -ne 0) { throw 'Could not inspect working tree status.' }
        if ($status) {
            throw 'Working tree must be clean before an upstream update. Commit or stash the current conversion first; nothing was fetched or merged.'
        }

        $remote = & git remote get-url upstream 2>$null
        if ($LASTEXITCODE -ne 0 -or -not $remote) {
            throw 'Remote upstream is not configured. Add the source remote first; see UPSTREAM_SYNC.md.'
        }

        $syncBase = (& git rev-parse --verify HEAD).Trim()
        if ($LASTEXITCODE -ne 0 -or -not $syncBase) { throw 'Could not determine the current branch revision.' }
        Invoke-Git fetch upstream --prune --tags

        if ($PSCmdlet.ParameterSetName -eq 'Tag') {
            $targetRef = "refs/tags/$Tag"
            & git show-ref --verify --quiet $targetRef
            if ($LASTEXITCODE -ne 0) { throw "Fetched tag not found: $Tag" }
        }
        else {
            $targetRef = "refs/remotes/upstream/$Branch"
            & git show-ref --verify --quiet $targetRef
            if ($LASTEXITCODE -ne 0) { throw "Fetched upstream branch not found: $Branch" }
        }

        & git show-ref --verify --quiet refs/heads/upstream-mirror
        if ($LASTEXITCODE -ne 0) { throw 'Local upstream-mirror branch is missing; see UPSTREAM_SYNC.md.' }
        Invoke-Git branch -f upstream-mirror $targetRef

        & git merge --no-commit --no-ff $targetRef
        $mergeCode = $LASTEXITCODE
        if ($mergeCode -ne 0) {
            $unmerged = & git ls-files -u
            if ($unmerged) {
                Write-Host ''
                Write-Host 'Merge conflicts need resolution. Resolve each path, stage it, then resume:' -ForegroundColor Yellow
                Write-Host '  git checkout --theirs -- <path>   # take the incoming upstream version for that path'
                Write-Host '  git add <path>'
                Write-Host '  .\scripts\update-from-upstream.ps1 -Resume'
                Write-Host 'The wrapper will convert and audit the resolved working tree; it will not create a merge commit.'
                exit 2
            }
            throw "git merge failed with exit code $mergeCode"
        }
    }

    Write-Host 'Applying the JARVIS conversion...' -ForegroundColor Cyan
    & python scripts/sync-and-convert.py --audit --upstream-base $syncBase
    if ($LASTEXITCODE -ne 0) { throw "Conversion helper failed with exit code $LASTEXITCODE" }

    $needle = 'ult' + 'ron'
    if (Get-Command rg -ErrorAction SilentlyContinue) {
        $rgOutput = & rg -n -i $needle . --glob '!**/.git/**' --glob '!scripts/sync-and-convert.py' --glob '!UPSTREAM_SYNC.md' 2>&1
        $rgCode = $LASTEXITCODE
        if ($rgCode -eq 0) {
            $rgOutput | ForEach-Object { Write-Host $_ }
            throw 'Upstream branding audit found remaining references.'
        }
        if ($rgCode -gt 1) { throw "ripgrep audit failed with exit code $rgCode`n$rgOutput" }
        Write-Host 'ripgrep audit passed: no upstream branding in converted files.' -ForegroundColor Green
    }
    else {
        Write-Host 'ripgrep was unavailable; the standard-library audit in sync-and-convert.py passed.' -ForegroundColor Yellow
    }
    Write-Host 'Update is staged in the working tree. Review it, then commit explicitly when ready.' -ForegroundColor Green
}
finally {
    Pop-Location
}
