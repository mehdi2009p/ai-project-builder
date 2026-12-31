# OneDrive Rescue

A cautious Windows helper for inspecting OneDrive Files On-Demand placeholders and requesting that selected files be kept locally.

## What it does
- Scans a user-selected OneDrive data folder.
- Detects files carrying Windows cloud recall attributes.
- Shows a rough logical-size estimate and available disk space.
- On explicit confirmation, runs Windows `attrib +P -U` for detected files to request **Always keep on this device**.

## What it deliberately does not do
- Does not delete, move, rename, or overwrite files.
- Does not unlink the Microsoft account.
- Does not disable OneDrive backup or synchronization.
- Does not edit OneDrive's internal settings files.
- Does not bypass the need to download cloud-only content.

## Requirements
- Windows 10/11
- Python 3.9+ (Tkinter is normally included)
- OneDrive running and connected to the internet for cloud files to download

## Run
```powershell
python OneDriveRescue.py
```

## Important limitations
The placeholder size reported by Windows may be a logical size and is only an estimate. A successful `attrib` command means the pin request was accepted, not that the file has finished downloading. Keep OneDrive running, wait for sync to finish, then inspect files in File Explorer. Do not unlink OneDrive or delete its folder until important files have been verified as available offline.

If free disk space is insufficient, do not pin everything at once. Free space safely or work with smaller folders in a future version.
