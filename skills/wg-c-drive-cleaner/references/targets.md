# Cleanup Targets & Risk Levels

## GREEN — always safe to clean (still show in report; dry-run then execute)

| Path | What it is | Notes |
|---|---|---|
| `%TEMP%` (e.g. `C:\Users\<u>\AppData\Local\Temp`) | User temp files | Skip files in use; optional `-OlderThanDays` filter |
| `C:\Windows\Temp` | System temp | Needs admin; skip locked |
| `C:\Windows\SoftwareDistribution\Download` | Windows Update leftovers | Safe; stop wuauserv not required, locked files just skip |
| `%LOCALAPPDATA%\CrashDumps` | App crash dumps | Safe |
| `%LOCALAPPDATA%\Microsoft\Windows\INetCache` (IE/legacy) | Legacy web cache | Skip locked |

## YELLOW — safe after user confirms (explain side effect)

| Path | What it is | Side effect |
|---|---|---|
| `%LOCALAPPDATA%\pip\cache` | pip download cache | Packages re-download on next install |
| `%LOCALAPPDATA%\npm-cache` (npm >= 10) / `%APPDATA%\npm-cache` (legacy) | npm cache | `npm cache verify` afterwards; safe |
| `%LOCALAPPDATA%\Yarn\Cache` | Yarn cache | Re-download |
| `%USERPROFILE%\.gradle\caches` | Gradle caches | Next build re-downloads deps |
| `%USERPROFILE%\.m2\repository` | Maven local repo | Re-download; confirm user still uses Maven |
| `%USERPROFILE%\.nuget\packages` | NuGet cache | Restore re-downloads |
| `%USERPROFILE%\.cargo\registry` | Rust crates cache | Re-download |
| `%LOCALAPPDATA%\Google\Chrome\User Data\*\Cache*`, `Code Cache`, `GPUCache` | Chrome caches | Browser MUST be closed; logins/history untouched |
| `%LOCALAPPDATA%\Microsoft\Edge\User Data\*\Cache*`, `Code Cache`, `GPUCache` | Edge caches | Same as Chrome |
| `%LOCALAPPDATA%\Microsoft\Windows\Explorer\thumbcache_*.db` | Thumbnail caches | Explorer re-generates; needs Explorer restart |
| Recycle Bin (`C:\$Recycle.Bin`) | Deleted files pending removal | Only after explicit confirmation; permanently destroys restore option |
| `%LOCALAPPDATA%\Temp` of OTHER users (admin only) | Other profiles' temp | Confirm if machine is shared |

## RED — report only, NEVER auto-delete

| Path / item | Why |
|---|---|
| Large files found by search (Downloads, Desktop, Videos, project dirs) | Could be user's important data; handle file-by-file, move to Recycle Bin or user-chosen backup |
| `hiberfil.sys` | Removing requires `powercfg /h off` — suggest only; kills Fast Startup + hibernation |
| `pagefile.sys` / `swapfile.sys` | System-managed virtual memory; only suggest moving via System Settings |
| `C:\Windows\Installer` | MSI/MSP cache; deleting breaks uninstall/repair of installed apps |
| `C:\Windows\WinSxS` | Component store; only via `Dism /StartComponentCleanup`, never delete manually |
| `C:\System Volume Information` | System Restore points; only suggest reducing via System Protection settings |
| OneDrive folders (`OneDriveTemp` aside) | May contain placeholders / only cloud copies — do not touch |
| Junctions / symlinks (`AppData\Local\Application Data`, `My Documents`, etc.) | Legacy junctions loop forever; never recurse into them |
| `C:\Users\<u>\AppData\Roaming\*` app data | Contains app settings and user data, not junk |
| `Program Files`, `Program Files (x86)`, `ProgramData` | Installed apps; uninstall via Settings instead |
| Anything the agent cannot classify | Ask the user; when unsure, don't delete |

## System-level reclaim options (suggest, require explicit approval, never run silently)

- `cleanmgr /sageset` / Storage Sense — GUI-driven, safe.
- `Dism /Online /Cleanup-Image /StartComponentCleanup` — shrinks WinSxS; do NOT use `/ResetBase` unless user accepts losing uninstall ability for updates.
- `powercfg /h off` — removes `hiberfil.sys` (≈40% of RAM size); disables hibernation & Fast Startup.
- Compact OS: `compact /compactos:always` — saves a few GB on small drives.
- Uninstall large unused apps via Settings > Apps (agent may list candidates by scanning `HKLM\...\Uninstall` DisplayVersion/EstimatedSize).
