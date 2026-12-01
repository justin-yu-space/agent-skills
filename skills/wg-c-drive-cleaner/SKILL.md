---
name: wg-c-drive-cleaner
description: "Safely analyze and free up disk space on the Windows C: drive. This skill should be used when the user reports low disk space on C:, asks to clean up temp files, caches, or junk files on Windows, or wants a disk usage report. It enforces a scan-first, confirm-then-delete workflow with strict safety rules to never touch user documents, code, or system-critical files."
metadata:
  agent_created: true
---

# wg-C Drive Cleaner (Windows)

Safely reclaim disk space on the Windows C: drive. Core philosophy: **scan first, report, get explicit confirmation, then delete — and only ever delete from a verified whitelist of junk locations.** When in doubt, do not delete.

## Requirements

- Windows 10 or later with Windows PowerShell 5.1 (no extra modules needed).
- `C:\Windows\Temp` and `windows-update` categories need an Administrator shell; without elevation those targets are silently skipped (report shows them as empty/small) — never attempt to bypass.
- `Clear-RecycleBin` (recyclebin category) requires Windows 10+.

## Cautious first-run recommendation

For a first-ever cleanup on an unfamiliar machine, run the temp category with `-OlderThanDays 1` so only files untouched for 24h+ are deleted; running apps' fresh temp files are excluded. Locked/in-use files are always skipped and reported — never force them.

## Safety Rules (NON-NEGOTIABLE)

Apply these rules on every run, regardless of what the user asks:

1. **Scan is read-only.** Always run `scripts/scan_space.ps1` first and present the report before deleting anything. Never delete during a scan-only request.
2. **Whitelist only.** Deletion is only allowed for paths/categories listed in `references/targets.md` as GREEN or YELLOW. Anything else requires the user to confirm that exact path, file by file.
3. **No-go zones.** NEVER delete or recursively empty: user documents (`Documents`, `Desktop`, `Pictures`, `Videos`, `Music`, `Downloads`), source code and project directories, `C:\Windows` (except the whitelisted sub-paths in targets.md), `Program Files` / `Program Files (x86)` / `ProgramData`, `AppData\Roaming` app data (except whitelisted cache sub-paths), any `.git`, database files, or files the user cannot identify. See `references/safety-rules.md`.
4. **Never delete these system files:** `hiberfil.sys`, `pagefile.sys`, `swapfile.sys`, anything in `C:\Boot`, `C:\EFI`, `C:\System Volume Information`, `C:\Recovery`. Report them as informational only. Disabling hibernation (`powercfg /h off`) may only be suggested, never executed without explicit user approval of the consequences.
5. **Dry-run by default.** `scripts/clean_space.ps1` runs in DryRun mode unless `-Execute` is passed. In DryRun mode it lists exactly what would be deleted with sizes. Always dry-run first, show the list, then execute with user confirmation.
6. **Trash before delete for personal-looking files.** Files found via "large files" search (not in whitelisted junk paths) must be moved to the Recycle Bin or a user-confirmed backup location, never hard-deleted. Batch max 10 files, verify each batch.
7. **Report before and after.** Record free space before and after cleanup and tell the user exactly how much was reclaimed, per category.

## Workflow

1. **Baseline**: read free space of C: (`Get-PSDrive C`).
2. **Scan** (read-only): run
   `powershell -ExecutionPolicy Bypass -File scripts/scan_space.ps1`
   It prints a table of known cleanup targets with sizes, top directories under `AppData\Local`, and optionally large user files (pass `-LargeFiles`).
3. **Report & confirm**: present the report grouped by risk level (GREEN = always safe, YELLOW = safe after user confirms, RED = report only, never auto-delete). Ask the user which categories to clean. Do not proceed without an explicit answer.
4. **Dry-run**: run `scripts/clean_space.ps1 -Categories <chosen>` (default dry-run) and show what would be deleted.
5. **Execute**: after user confirms the dry-run list, run `scripts/clean_space.ps1 -Categories <chosen> -Execute`. For browser cache categories, warn that browsers must be closed first; skip locked files gracefully.
6. **Verify**: re-read free space, report reclaimed space per category and total. List anything skipped (locked files).
7. **System-level suggestions** (only suggest, never auto-run): Disk Cleanup (`cleanmgr`), Storage Sense, `Dism /Online /Cleanup-Image /StartComponentCleanup`, moving `pagefile` or user folders to another drive, uninstalling large unused apps.

## WorkBuddy deletion approval and interruptions

- WorkBuddy may ask for a separate batch-deletion approval. The user's confirmation in chat authorizes the agreed cleanup scope. The user must still decide in WorkBuddy's approval dialog.
- Keep the host's deletion command and approval flow intact. On cancellation, a policy block, or an unclassified error, stop. Do not retry automatically, split batches to avoid a threshold, or switch deletion mechanisms.
- A reported file lock or access error on an individual file can be skipped. Use the summary to report skipped paths and reasons, the interrupted category, and categories not run. If the host stops the process before a summary, verify remaining sizes read-only and report the run as interrupted. Separate estimated deleted file sizes from the observed change in free space.

## Scripts

Run with: `powershell -ExecutionPolicy Bypass -File <script> [params]`

- `scripts/scan_space.ps1` — read-only C: drive scan. Params: `-LargeFiles` (also list files > 500 MB under user profile), `-TopN <n>` (top dirs under AppData\Local, default 15).
- `scripts/clean_space.ps1` — category-based C: drive cleaner. Params: `-Categories temp,caches,dev-caches,browser-cache,windows-update,crashdumps,thumbnails,recyclebin` (comma-separated), `-Execute` (required for real deletion; otherwise dry-run), `-OlderThanDays <n>` (optional age filter for temp categories, default 0).

This skill is **C: drive only** by design: all whitelisted cleanup targets live in the Windows system and per-user profile locations on C:. When a user asks about other drives, explain the skill does not touch them; a manual read-only size scan can still be done with generic PowerShell if the user explicitly asks for a report.

Category mapping (authoritative list in `references/targets.md`):

| Category | Risk | Typical contents |
|---|---|---|
| temp | GREEN | `%TEMP%`, `C:\Windows\Temp` |
| windows-update | GREEN | `C:\Windows\SoftwareDistribution\Download` |
| dev-caches | YELLOW | pip / npm / yarn / gradle / maven / nuget caches (re-downloadable) |
| browser-cache | YELLOW | Chrome / Edge `Cache` dirs (require browsers closed) |
| crashdumps | GREEN | `%LOCALAPPDATA%\CrashDumps` |
| thumbnails | YELLOW | thumbcache files in `%LOCALAPPDATA%\Microsoft\Windows\Explorer` |
| recyclebin | YELLOW | empty Recycle Bin (explicit confirmation — permanently removes restore option) |
| large-files | RED | report only; handled manually file-by-file with user |

## References

- `references/targets.md` — full whitelist of cleanup targets with risk levels, paths (incl. per-user variants), and what must never be touched.
- `references/safety-rules.md` — detailed safety rules, no-go zones, edge cases (OneDrive placeholders, junctions/symlinks, files in use), and escalation policy when unsure.
