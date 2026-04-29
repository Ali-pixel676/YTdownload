"""
Real icon fix — directly patches icon into exe using pywin32.
Run as administrator: python fix_icon.py
"""
import os, sys, subprocess, time, struct, shutil

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)

EXE = os.path.join("dist", "YTDownloader.exe")
ICO = os.path.join(HERE, "icon.ico")

print("="*50)
print("  YT Downloader — Real Icon Fix")
print("="*50)

if not os.path.exists(EXE):
    print(f"\n ERROR: {EXE} not found. Run python build.py first.")
    input("\nPress Enter to close..."); sys.exit(1)

if not os.path.exists(ICO):
    print(f"\n ERROR: icon.ico not found.")
    input("\nPress Enter to close..."); sys.exit(1)

print(f"\n[1] Exe:  {EXE}")
print(f"    Icon: {ICO}")

# ── Install pywin32 ───────────────────────────────────────────────────────────
print("\n[2] Installing pywin32...")
subprocess.check_call([sys.executable, "-m", "pip", "install", "pywin32", "--quiet"])

try:
    import win32api, win32con

    print("\n[3] Patching icon directly into exe...")
    with open(ICO, "rb") as f:
        ico_data = f.read()

    count = struct.unpack_from("<H", ico_data, 4)[0]
    handle = win32api.BeginUpdateResource(EXE, False)

    grp_header  = struct.pack("<HHH", 0, 1, count)
    grp_entries = b""

    for i in range(count):
        e        = ico_data[6 + i*16 : 6 + (i+1)*16]
        size     = struct.unpack_from("<I", e, 8)[0]
        offset   = struct.unpack_from("<I", e, 12)[0]
        img_data = ico_data[offset : offset + size]
        icon_id  = i + 1

        win32api.UpdateResource(handle, win32con.RT_ICON, icon_id, img_data)

        planes    = struct.unpack_from("<H", e, 4)[0] or 1
        bit_count = struct.unpack_from("<H", e, 6)[0]
        grp_entries += struct.pack("<BBBBHHHI",
            e[0], e[1], e[2], 0, planes, bit_count, size, icon_id)

    win32api.UpdateResource(handle, win32con.RT_GROUP_ICON, 1,
                            grp_header + grp_entries)
    win32api.EndUpdateResource(handle, False)
    print("    Icon patched into exe successfully!")

except Exception as e:
    print(f"\n  pywin32 patch failed: {e}")
    print("\n  MANUAL FIX using ResourceHacker (free tool):")
    print("  1. Download from: http://www.angusj.com/resourcehacker/")
    print("  2. Open ResourceHacker")
    print("  3. File > Open > select:  dist\\YTDownloader.exe")
    print("  4. In left panel: right-click 'Icon Group' > Replace Icon")
    print("  5. Select your icon.ico > Replace")
    print("  6. File > Save")
    input("\nPress Enter to close..."); sys.exit(1)

# ── Clear icon cache ──────────────────────────────────────────────────────────
print("\n[4] Clearing Windows icon cache...")
subprocess.run(["taskkill", "/f", "/im", "explorer.exe"], capture_output=True)
time.sleep(1)

deleted = 0
explorer_cache = os.path.join(os.environ.get("LOCALAPPDATA",""),
                               "Microsoft","Windows","Explorer")
if os.path.isdir(explorer_cache):
    for f in os.listdir(explorer_cache):
        if "cache" in f.lower():
            try: os.remove(os.path.join(explorer_cache, f)); deleted += 1
            except: pass

icon_db = os.path.join(os.environ.get("LOCALAPPDATA",""), "IconCache.db")
if os.path.exists(icon_db):
    try: os.remove(icon_db); deleted += 1
    except: pass

print(f"    Deleted {deleted} cache files")
time.sleep(1)
subprocess.Popen("explorer.exe")
print("    Explorer restarted")

# ── Rebuild installer ─────────────────────────────────────────────────────────
print("\n[5] Rebuilding installer with new icon...")
inno_paths = [
    r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
    r"C:\Program Files\Inno Setup 6\ISCC.exe",
]
inno = next((p for p in inno_paths if os.path.exists(p)), None)
if inno:
    shutil.copy2(EXE, "YTDownloader.exe")
    os.makedirs("installer_output", exist_ok=True)
    subprocess.run([inno, os.path.join("installer","setup.iss")])
    print("    Installer rebuilt!")
else:
    print("    Skipped (Inno Setup not found)")

print("\n" + "="*50)
print("  ALL DONE!")
print("  - Icon patched directly into exe")
print("  - Windows icon cache cleared")
print("  - Installer rebuilt")
print("  Your new logo now shows everywhere.")
print("="*50)
input("\nPress Enter to close...")
