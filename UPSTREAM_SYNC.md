# Upstream sync and JARVIS conversion

The repository has two local branches:

- `upstream-mirror` points to the untouched upstream revision. The update wrapper advances this branch ref to the selected fetched tag or branch; it never runs the converter on that ref.
- `jarvis-conversion` contains OpenJARVIS changes. Run updates from this branch (or `main` if that is your chosen conversion branch).

The configured `upstream` remote is `https://github.com/codeWithNitish01/OpenUltron.git`. The existing `origin` remote is left unchanged. Fetching is read-only; the wrapper never pushes and never creates a commit.

## Pull a tagged update

Start from a clean working tree. The current initial conversion is uncommitted, so review and commit it before the first sync, or stash it and restore it after a clean baseline is established. Then run:

```powershell
.\scripts\update-from-upstream.ps1 -Tag ultron-v1.2.0
```

For a moving branch instead of a tag:

```powershell
.\scripts\update-from-upstream.ps1 -Branch main
```

The wrapper fetches upstream branches and tags, advances `upstream-mirror` to the selected raw upstream ref, merges with `--no-commit --no-ff`, runs the standard-library conversion, and audits converted text. Review the resulting diff before making any commit yourself.

## Resolve conflicts

The wrapper stops before conversion when Git reports conflicts. Resolve each path in your editor. To take the incoming upstream version for one file, use:

```powershell
git checkout --theirs -- path\to\file
git add path\to\file
```

Repeat as needed, then resume conversion and audit without fetching or merging again:

```powershell
.\scripts\update-from-upstream.ps1 -Resume
```

`-Resume` requires an active merge and no remaining unmerged index entries. It does not make a merge commit. Review the converted result; finish the merge with your normal Git review/commit process when ready.

## Run the converter directly

Preview proposed changes without writing files, and audit the current text tree:

```powershell
python .\scripts\sync-and-convert.py --dry-run --audit
```

Apply the conversion and audit:

```powershell
python .\scripts\sync-and-convert.py --audit
```

The converter uses only Python's standard library. The wrapper passes the pre-merge revision as `--upstream-base`, so only raster assets changed by that upstream update are reported for visual review; direct local runs do not re-flag existing images. It skips `.git`, virtual environments, `node_modules`, lockfiles, binary files, itself, and this guide. It preserves source line endings and reports changed image assets for manual visual review; it does not edit image bytes. The audit excludes this guide because it intentionally documents upstream names and tag commands.

## Verify the project

The sync pipeline does not install dependencies or run builds. After reviewing the merge, use the repository's documented checks for your platform. For example, when the local Python and frontend toolchains are already installed:

```powershell
python -m pytest
cd frontend
npm run build
```

No dependency installation is part of this workflow.
