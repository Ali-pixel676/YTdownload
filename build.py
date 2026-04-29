"""
YT Downloader - Build Script (fixed for Tkinter TCL/TK issue)
Run with: python build.py
"""

import subprocess
import sys
import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)

def title(text):
    print("\n" + "="*50)
    print(f"  {text}")
    print("="*50)

def step(num, text):
    print(f"\n[{num}] {text}...")

def ok(msg="Done"):
    print(f"    OK: {msg}")

def fail(msg, fix=""):
    print(f"\n  ERROR: {msg}")
    if fix:
        print(f"  FIX:   {fix}")
    input("\n  Press Enter to close...")
    sys.exit(1)

def run(cmd, error_msg, fix=""):
    result = subprocess.run(cmd)
    if result.returncode != 0:
        fail(error_msg, fix)

title("YT Downloader - Build Script")

# Step 1: Install packages
step(1, "Installing packages")
run(
    [sys.executable, "-m", "pip", "install",
     "pyinstaller", "yt-dlp", "pillow", "--quiet"],
    "pip install failed. Check internet connection.",
    "Try: pip install pyinstaller yt-dlp pillow"
)
ok("Packages installed")

# Step 2: Generate icons
step(2, "Setting up icons")
try:
    from PIL import Image, ImageDraw
    import io, struct

    # Use logo.png if present (your custom logo), else generate default
    if os.path.exists("logo.png"):
        print("    Using your custom logo.png")
        img = Image.open("logo.png").convert("RGBA")
    else:
        print("    No logo.png found — using default icon")
        img = Image.new("RGBA", (256,256), (0,0,0,0))
        d = ImageDraw.Draw(img)
        d.ellipse([0,0,255,255], fill=(220,0,0,255))
        d.polygon([(97,64),(97,192),(199,128)], fill=(255,255,255,255))

    os.makedirs("chrome_extension", exist_ok=True)
    for size in [16, 48, 128]:
        img.resize((size,size), Image.LANCZOS).save(
            f"chrome_extension/icon{size}.png", format="PNG")

    # Build proper ICO with all sizes
    sizes, png_list = [16,32,48,64,128,256], []
    for s in sizes:
        buf = io.BytesIO()
        img.resize((s,s), Image.LANCZOS).save(buf, format="PNG")
        png_list.append(buf.getvalue())
    offset = 6 + len(sizes)*16
    with open("icon.ico","wb") as f:
        f.write(struct.pack("<HHH",0,1,len(sizes)))
        for s,data in zip(sizes,png_list):
            w=0 if s==256 else s; h=0 if s==256 else s
            f.write(struct.pack("<BBBBHHII",w,h,0,0,1,32,len(data),offset))
            offset+=len(data)
        for data in png_list:
            f.write(data)

    print(f"    icon.ico: {os.path.getsize('icon.ico'):,} bytes")
    ok("Icons ready")
except Exception as e:
    fail(f"Icon setup failed: {e}", "pip install pillow --upgrade")

# Step 3: Create LICENSE if missing
if not os.path.exists("LICENSE.txt"):
    with open("LICENSE.txt", "w") as f:
        f.write("YT Downloader - Free to use.\n")

# Step 4: Build exe
step(3, "Building exe (2-4 minutes, please wait)")

# Clean old build artifacts first
for folder in ["dist", "build"]:
    if os.path.isdir(folder):
        shutil.rmtree(folder)
        print(f"    Cleaned old {folder}/ folder")

# Find TCL/TK path to pass explicitly
tcl_path = os.path.join(sys.prefix, "tcl")
tk_path  = os.path.join(sys.prefix, "Lib", "tkinter")

print("    Building with TCL/TK fix...")

# Build command — explicitly include TCL/TK paths
build_cmd = [
    sys.executable, "-m", "PyInstaller",
    "yt_downloader.py",
    "--onefile",
    "--windowed",
    "--name", "YTDownloader",
    "--icon", "icon.ico",
    "--noconfirm",
    "--clean",
    # Hidden imports for tkinter
    "--hidden-import", "tkinter",
    "--hidden-import", "tkinter.ttk",
    "--hidden-import", "tkinter.filedialog",
    "--hidden-import", "tkinter.messagebox",
    "--hidden-import", "_tkinter",
    # Hidden imports for yt-dlp
    "--hidden-import", "yt_dlp",
    "--hidden-import", "yt_dlp.extractor",
    "--hidden-import", "yt_dlp.downloader",
    "--hidden-import", "yt_dlp.postprocessor",
    # Bundle chrome extension and icon
    "--add-data", f"chrome_extension{os.pathsep}chrome_extension",
    "--add-data", f"icon.ico{os.pathsep}.",
]

# Add logo files if they exist
for logo_file in ["logo.png","logo_24.png","logo_32.png","logo_48.png"]:
    if os.path.exists(logo_file):
        build_cmd += ["--add-data", f"{logo_file}{os.pathsep}."]
        print(f"    Including {logo_file}")

# Add TCL folder if it exists (fixes the tcl_findLibrary error)
if os.path.isdir(tcl_path):
    build_cmd += ["--add-data", f"{tcl_path}{os.pathsep}tcl"]
    print(f"    Including TCL from: {tcl_path}")
else:
    print("    WARNING: TCL folder not found — trying without it")

result = subprocess.run(build_cmd)

exe_path = os.path.join("dist", "YTDownloader.exe")
if result.returncode != 0 or not os.path.exists(exe_path):
    fail(
        "PyInstaller build failed.",
        "Check the output above. Common fix: pip install pyinstaller --upgrade"
    )

ok(f"Exe created: {exe_path}")

# Step 5: Inno Setup installer
step(4, "Building installer with Inno Setup")

inno_paths = [
    r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
    r"C:\Program Files\Inno Setup 6\ISCC.exe",
    r"C:\Program Files (x86)\Inno Setup 5\ISCC.exe",
]
inno_exe = next((p for p in inno_paths if os.path.exists(p)), None)

if not inno_exe:
    print("\n  Inno Setup not found.")
    print("  Download: https://jrsoftware.org/isdl.php")
    print("  Install it, then run build.py again.")
    print(f"\n  Your exe is ready at: {os.path.abspath(exe_path)}")
else:
    shutil.copy2(exe_path, "YTDownloader.exe")
    os.makedirs("installer_output", exist_ok=True)
    iss = os.path.join("installer", "setup.iss")
    if not os.path.exists(iss):
        fail("installer\\setup.iss not found.")
    run([inno_exe, iss], "Inno Setup failed.")
    installer = os.path.join("installer_output", "YTDownloader_Setup_v1.0.exe")
    if os.path.exists(installer):
        ok(f"Installer: {installer}")

title("BUILD COMPLETE!")
print(f"\n  Exe:       {os.path.abspath(exe_path)}")
if inno_exe:
    print(f"  Installer: installer_output\\YTDownloader_Setup_v1.0.exe")
print(f"  Extension: {os.path.abspath('chrome_extension')}")
print()
input("  Press Enter to close...")
