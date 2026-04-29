# YT Downloader — Full App

A professional Windows desktop app with Chrome extension, packaged as an installer.

---

## 📁 Files in this package

```
YTDownloader/
├── yt_downloader.py          ← Python source code
├── yt_downloader.spec        ← PyInstaller build config
├── version_info.txt          ← Windows exe version info
├── build.bat                 ← ONE-CLICK build script (run this!)
├── chrome_extension/
│   ├── manifest.json
│   ├── popup.html
│   └── popup.js
└── installer/
    └── setup.iss             ← Inno Setup installer script
```

---

## 🚀 How to build the installer (Step by Step)

### Requirements
- **Python 3.8+** — https://python.org
- **Inno Setup 6** — https://jrsoftware.org/isdl.php

### Build
1. Install Inno Setup from the link above (free)
2. Double-click **`build.bat`**
3. Wait ~2-3 minutes
4. Your installer appears in `installer_output\YTDownloader_Setup_v1.0.exe`

That's it! The build script handles everything else automatically.

---

## 📦 What the installer does

When users run `YTDownloader_Setup_v1.0.exe`:

- ✅ Setup wizard with Next/Back/Install buttons
- ✅ Installs to `C:\Program Files\YT Downloader\`
- ✅ Creates Start Menu entry
- ✅ Optional Desktop shortcut
- ✅ Bundles the Chrome extension folder
- ✅ After install, shows instructions for loading the Chrome extension
- ✅ Full uninstaller included

---

## 🔧 Manual build steps (if build.bat doesn't work)

```bat
pip install pyinstaller yt-dlp pillow
pyinstaller yt_downloader.spec --noconfirm --clean
"C:\Program Files (x86)\Inno Setup 6\ISCC.exe" installer\setup.iss
```

---

## 🧩 Chrome Extension Setup

After installing, users load the extension manually (Chrome limitation — extensions
cannot be auto-installed by desktop apps):

1. Chrome → `chrome://extensions/`
2. Enable **Developer mode**
3. Click **Load unpacked**
4. Select: `C:\Program Files\YT Downloader\chrome_extension\`

The installer shows these steps automatically after finishing.

---

## ❓ Troubleshooting

| Problem | Fix |
|---|---|
| `build.bat` says Python not found | Install Python and tick "Add to PATH" |
| PyInstaller fails | Run `pip install pyinstaller --upgrade` |
| Inno Setup not found | Install from jrsoftware.org/isdl.php |
| Exe crashes on launch | Run from CMD to see error: `dist\YTDownloader.exe` |
| Extension says "app offline" | Launch YTDownloader.exe first |
