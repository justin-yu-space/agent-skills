# Safety Rules — Detailed

## 1. No-go zones (never delete, never recurse for deletion)

- `C:\Windows` EXCEPT the whitelisted sub-paths: `C:\Windows\Temp`, `C:\Windows\SoftwareDistribution\Download`.
- `C:\Program Files`, `C:\Program Files (x86)`, `C:\ProgramData`.
- User content folders: `Desktop`, `Documents`, `Downloads`, `Pictures`, `Videos`, `Music`, `OneDrive*`.
- Source code / project directories (any folder containing `.git`, `.svn`, `package.json`, `pom.xml`, `*.sln`, `.workbuddy`, `venv`, `node_modules` — node_modules may only be cleaned inside a project the user names explicitly).
- `C:\Users\<u>\AppData\Roaming` (app settings/data), except nothing — treat all of Roaming as off-limits.
- Database files (`*.db`, `*.sqlite`, `*.mdf`), virtual disks (`*.vhd`, `*.vhdx`), disk images, archives the user can't identify.

## 2. Never delete (system files)

`hiberfil.sys`, `pagefile.sys`, `swapfile.sys`, `win.sys`(? any file the OS reports as in-use system file), contents of `C:\Boot`, `C:\EFI`, `C:\System Volume Information`, `C:\Recovery`, `C:\DumpStack.log.tmp`.

## 3. Deletion mechanics

- Default mode is **DryRun**: enumerate targets, print path + size, delete nothing.
- Real deletion requires `-Execute` AND prior user confirmation of the dry-run list.
- Delete file-by-file with `-ErrorAction SilentlyContinue`; collect and report skipped (locked) files — never force with `-Force` on in-use system handles.
- Respect `-OlderThanDays` when offered; use file `LastWriteTime`.
- Junctions/symlinks: enumerate but never follow for deletion (use `-Attributes !ReparsePoint` filtering or skip `LinkType -ne $null`).
- Long paths: use `\\?\` prefix handling via `-LiteralPath` where needed.
- After deletion, verify: target path may remain (empty dirs fine), report freed bytes vs before/after free space.

## 4. Confirmation protocol

1. Present scan report with per-category sizes and risk colors.
2. User selects categories (or specific files for RED items).
3. Show dry-run list (path + size + count).
4. Explicit user confirmation ("确认"/"yes" or selecting in a question UI).
5. Execute, then report per-category reclaimed space and total free space before/after.

If the user says "clean everything" — still walk through confirmation for YELLOW/RED categories; GREEN categories may proceed together.

## 5. Edge cases

- **Browser open**: if chrome/msedge processes are running, skip browser-cache category with a notice instead of partially deleting.
- **Shared machine**: other users' profiles require admin and explicit confirmation.
- **Small system drive with big D/E drives**: also suggest relocating caches (`pip cache dir`, `npm config set cache`, `GRADLE_USER_HOME`) and user folders — prevention beats repeated cleanup.
- **Company/managed PCs**: some paths are policy-protected; report access-denied results instead of retrying aggressively.

## 6. Escalation

Any file or directory not in `targets.md`: classify as RED, show to user, wait for per-item instruction. If the user insists on deleting something the rules forbid (e.g. inside `C:\Windows` outside whitelist), warn that it can break Windows and require them to perform it manually — do not execute.
