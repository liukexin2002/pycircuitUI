# PySide6 Installation & Runtime Guide — Field-Tested Notes

> **Project**: CircuitUI (PySide6 Circuit Editor)  
> **OS**: Windows 10/11  
> **Python**: 3.13.9 (Anaconda base)  
> **PySide6 Target**: 6.9.2 (matches Anaconda global install for stability)  
> **Virtual Environment**: `.venv/` (Python venv, project-isolated)  
> **Date**: 2026-06-07

---

## 1. Installation

### 1.1 Recommended: pip install into virtual environment

```bash
# Step 1: Create venv
python -m venv .venv

# Step 2: Activate (Windows PowerShell)
.\.venv\Scripts\Activate.ps1

# Step 3: Install PySide6
.\.venv\Scripts\pip.exe install PySide6==6.9.2
```

**Why pin to 6.9.2?** This version matches the global Anaconda installation and is known stable on Windows with DirectX 11 backend.

### 1.2 What Gets Installed

```
PySide6-6.9.2
├── PySide6/           # Python package (~80MB)
│   ├── QtCore.pyd     # Core (signals/slots, meta-object)
│   ├── QtGui.pyd      # GUI basics (QPainter, QColor, QFont, events)
│   ├── QtWidgets.pyd  # Widgets (QWidget, QMainWindow, QDockWidget...)
│   ├── QtSvg.pyd      # SVG rendering support
│   └── ...            # ~70+ modules
├── shiboken6/         # Binding runtime (C++↔Python bridge)
└── pyside6-plugins/   # Platform plugins (image formats, styles)
```

Total disk: ~150-200 MB per environment.

### 1.3 Installation Issues Encountered

#### Issue A: pip install fails inside venv — path too long / permission error

**Symptom**:
```
ERROR: Could not install packages due to an EnvironmentError:
[Errno 13] Permission denied: '...\\Lib\\site-packages\\PySide6\\...'
```

**Cause**: On Windows, when the global Anaconda `pip` is used instead of the venv's pip, it tries to write to the read-only Anaconda directory.

**Fix**: Always use the venv's own pip executable:
```bash
# CORRECT — uses .venv's pip
.\.venv\Scripts\pip.exe install PySide6

# WRONG — uses system/global pip (may fail or pollute global env)
pip install PySide6
```

#### Issue B: Version mismatch between global and venv

**Symptom**: App launches but some features behave differently or crash.

**Fix**: Match the venv version to the global version that's known working:
```bash
# Check what's installed globally first
pip show PySide6
# → Version: 6.9.2

# Install same version in venv
.\.venv\Scripts\pip.exe install PySide6==6.9.2
```

### 1.4 Verifying Installation

```python
# Quick verification script
import PySide6
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QT_VERSION_STR, PYQT_VERSION_STR

print(f"PySide6 version:    {PySide6.__version__}")
print(f"Qt version:          {QT_VERSION_STR}")
print(f"Binding version:     {PYQT_VERSION_STR}")

# Should output something like:
# PySide6 version:    6.9.2
# Qt version:          6.9.2
# Binding version:     6.9.2
```

---

## 2. Running the Application

### 2.1 Correct Launch Command (Windows)

```powershell
cd d:\RF\circuitUI

# Method 1: Use venv Python explicitly (RECOMMENDED)
.\.venv\Scripts\python.exe main.py

# Method 2: Activate venv first, then run
.\.venv\Scripts\Activate.ps1
python main.py

# Method 3: Global Anaconda Python (fallback, if venv has issues)
python main.py
```

**Important**: Always use the full path `.\.venv\Scripts\python.exe` rather than just `python` to guarantee you're using the correct interpreter with PySide6 installed.

### 2.2 Common Launch Errors & Solutions

#### Error A: DLL Load Failed (`Qt6Core.dll` or `Qt6Widgets.dll`)

**Symptom**:
```
ImportError: DLL load failed while importing Shiboken_6:
The specified module could not be found.
```
or
```
ImportError: DLL load failed while importing PySide6.QtCore:
...
```

**Cause**: Missing Visual C++ Redistributable, or PATH issue where Python can't find Qt DLLs.

**Solutions (try in order)**:

1. **Install Visual C++ Redistributable** (most common fix):
   - Download: [Microsoft Visual C++ Redistributable](https://aka.ms/vs/17/release/vc_redist.x64.exe)
   - Install both x64 and x86 versions
   - Restart computer after installation

2. **Reinstall PySide6 cleanly**:
   ```bash
   # Remove existing
   .\.venv\Scripts\pip.exe uninstall PySide6 -y
   
   # Delete venv completely
   Remove-Item -Recurse -Force .venv
   
   # Recreate and reinstall
   python -m venv .venv
   .\.venv\Scripts\pip.exe install PySide6==6.9.2
   ```

3. **Check PATH doesn't have conflicting Qt installations**:
   ```bash
   $env:PATH -split ";" | Select-String "Qt"
   ```
   If you see other Qt paths (e.g., from Anaconda, Qt Creator), they may interfere. The venv's PySide6 should be self-contained.

#### Error B: ModuleNotFoundError: No module named 'PySide6'

**Symptom**:
```
ModuleNotFoundError: No module named 'PySide6'
```

**Cause**: Running with wrong Python interpreter (system Python instead of venv).

**Fix**: Verify which Python you're using:
```bash
which python        # Linux/Mac
where python        # Windows CMD
Get-Command python  # Windows PowerShell
```

Expected output should point to your `.venv`:
```
D:\RF\circuitUI\.venv\Scripts\python.exe   # ← Correct
C:\ProgramData\anaconda3\python.exe        # ← Wrong (no PySide6 here)
```

#### Error C: Application window appears but immediately closes

**Symptom**: Window flashes briefly then disappears; no error message.

**Cause**: Unhandled exception during initialization, or the event loop exits immediately.

**Fix**: Run from terminal (not by double-clicking) so you can see stderr output:
```powershell
.\.venv\Scripts\python.exe main.py
# Watch terminal output for traceback
```

If no output, add this at the very top of `main.py`:
```python
import sys
import traceback

def excepthook(etype, value, tb):
    print("=== UNHANDLED EXCEPTION ===")
    traceback.print_exception(etype, value, tb)
    sys.exit(1)

sys.excepthook = excepthook
```

#### Error D: "This application failed to start because no Qt platform plugin could be initialized"

**Symptom**:
```
This application failed to start because no Qt platform plugin could be initialized.
Reinstalling the application may fix this problem.

Available platform plugins are: minimal, offscreen, windows, webgl
```

**Cause**: Qt can't find its platform plugins (usually `qwindows.dll`). Happens when:
- Application is packaged (PyInstaller) but plugins aren't included
- Working directory was changed before QApplication creation
- `QT_QPA_PLATFORM_PLUGIN_PATH` environment variable is wrong

**Fix for development (not packaged)**:
```python
import os
import sys

# Ensure we can find Qt plugins (needed in some edge cases)
if hasattr(sys, 'frozen'):
    # PyInstaller case — not covered here
    pass
else:
    # Development: let Qt auto-detect (should work out of the box)
    pass
```

For **our project**, this error did NOT occur because `pyside6-assistant` handles plugin discovery automatically. If it does occur, try:
```bash
set QT_DEBUG_PLUGINS=1
.\.venv\Scripts\python.exe main.py
# This will show detailed plugin loading info
```

---

## 3. Import Patterns & Best Practices

### 3.1 Standard Import Style

```python
# === GOOD: Explicit, readable imports ===
from PySide6.QtWidgets import (
    QWidget, QMainWindow, QDockWidget,
    QPushButton, QLabel, QVBoxLayout,
)
from PySide6.QtCore import Qt, Signal, Slot, QTimer, QPointF, QPoint
from PySide6.QtGui import (
    QPainter, QColor, QFont, QPen, QBrush,
    QPixmap, QIcon, QMouseEvent, QWheelEvent,
)

# === BAD: Star imports (pollutes namespace) ===
from PySide6.QtWidgets import *     # Don't do this
from PySide6.QtCore import *        # Don't do this
```

### 3.2 Lazy Imports (Avoid Circular Dependencies)

Our project architecture enforces unidirectional dependencies (ui→view→command→model). When lower layers need to reference upper-layer types, use lazy imports inside methods:

```python
# model/component.py — must NOT import from view/ at module level
class ComponentModel:
    def method_that_needs_view_type(self):
        # Import INSIDE method, not at top of file
        from view.items.component_item import ComponentItem  # OK here
        ...
```

**Why**: Module-level imports from upper layers would create circular dependency chains that cause `ImportError` at startup.

### 3.3 Conditional / Feature-Guarded Imports

Some PySide6 modules may not be available on all platforms:

```python
def _export_to_pdf(self):
    """Export canvas to PDF — requires Qt PrintSupport."""
    try:
        from PySide6.QtPrintSupport import QPrinter, QPdfWriter
        # ... PDF export logic ...
    except ImportError:
        logger.warning("PDF export unavailable: QtPrintSupport not installed")
```

### 3.4 Import Troubleshooting

| Error | Cause | Fix |
|-------|-------|-----|
| `ImportError: cannot import name 'QMimeData' from 'PySide6.QtGui'` | `QMimeData` lives in `QtCore`, not `QtGui` | `from PySide6.QtCore import QMimeData` |
| `ImportError: cannot import name 'QGraphicsItem' from 'PySide6.QtWidgets'` | `QGraphicsItem` is in `QtWidgets` in PySide6 (unlike PyQt5) | Check spelling; it IS in QtWidgets |
| `ModuleNotFoundError: No module named 'PySide6'` | Wrong Python interpreter | Use venv's python.exe |
| `ImportError: DLL load failed` | Missing VC++ runtime | Install Visual C++ Redistributable |

---

## 4. Virtual Environment Management

### 4.1 Project Structure

```
d:\RF\circuitUI\
├── .venv/                    # Virtual environment (gitignored)
│   ├── Scripts/
│   │   ├── python.exe       # Interpreter with PySide6 installed
│   │   ├── pip.exe          # Package manager for this env
│   │   └── Activate.ps1     # Activation script
│   ├── Lib/
│   │   └── site-packages/
│   │       └── PySide6/     # Installed packages
│   └── pyvenv.cfg
├── .gitignore                # Contains .venv/ entry
├── requirements.txt          # PySide6>=6.6.0
└── main.py                   # Entry point
```

### 4.2 Rebuilding the Venv (when things break)

```powershell
# 1. Stop any running processes using the venv

# 2. Delete old venv
Remove-Item -Recurse -Force .venv

# 3. Create fresh venv
python -m venv .venv

# 4. Install dependencies
.\.venv\Scripts\pip.exe install -r requirements.txt

# 5. Verify
.\.venv\Scripts\python.exe -c "import PySide6; print(PySide6.__version__)"
```

### 4.3 Freezing Requirements (for reproducibility)

```bash
# Generate exact versions of everything installed
.\.venv\Scripts\pip.exe freeze > requirements-lock.txt

# Later, someone can recreate exactly:
.\.venv\Scripts\pip.exe install -r requirements-lock.txt
```

Typical output for a PySide6 project:
```
PySide6==6.9.2
shiboken6==6.9.2
```

That's it — PySide6 has no required Python-level dependencies beyond itself and shiboken6.

---

## 5. Performance & Rendering Backend

### 5.1 Default Rendering Backend (Auto-Detected)

PySide6 automatically selects the best rendering API for each OS:

| OS | Default Backend | Notes |
|----|---------------|-------|
| **Windows 10+** | DirectX 11 | Best performance, hardware acceleration |
| **macOS** | Metal | Native GPU API |
| **Linux** | OpenGL 3.x | Requires GPU drivers |

**No configuration needed** — PySide6 picks the right one automatically via `pyside6-assistant`.

### 5.2 Forcing a Backend (if needed)

```python
import os
# Force DirectX 11 on Windows (usually not needed)
os.environ["QT_OPENGL"] = "angle"

# Or force software rendering (for debugging/driver issues)
os.environ["QT_QPA_PLATFORM"] = "offscreen"  # Headless mode
```

### 5.3 Performance Characteristics Observed

| Operation | Performance | Notes |
|-----------|:-----------:|-------|
| Scene with <1000 items | Excellent | Smooth 60fps even on integrated graphics |
| Scene with 1000-5000 items | Good | May need spatial indexing optimization |
| Scene with >5000 items | Degrades | Consider BSP tree, item clustering, LOD |
| Frequent repaints (animation) | Good | GPU-accelerated; CPU only does logic |
| Large pixmap images | Depends on size | >4096x4096 may cause lag; tile if needed |

---

## 6. Debugging PySide6 Applications

### 6.1 Enabling Qt Internal Logging

```python
import os
os.environ["QT_LOGGING_RULES"] = "qt.qpa.*=true"

# Now run app — Qt will print plugin loading, platform init details
```

### 6.2 Enabling Plugin Debug Info

```powershell
# Set before running:
$env:QT_DEBUG_PLUGINS="1"
.\.venv\Scripts\python.exe main.py
```

Shows every plugin Qt tries to load, success/failure, and why.

### 6.3 Detecting Memory Leaks (Basic)

```python
import gc
import sys

def check_objects():
    """Call periodically to track QGraphicsItem count."""
    from PySide6.QtWidgets import QGraphicsItem
    items = [obj for obj in gc.get_objects() if isinstance(obj, QGraphicsItem)]
    print(f"[MEM] QGraphicsItems alive: {len(items)}, total objects: {len(gc.get_objects())}")

# Call in timer:
timer = QTimer()
timer.timeout.connect(check_objects)
timer.start(5000)  # Every 5 seconds
```

### 6.4 Common Runtime Warnings (Safe to Ignore)

```
# These appear frequently and are harmless:
QBackingStore::flush() called for non-exposed window
QPainter::begin: Paint device returned engine == 0
```

These happen during window resize/minimize operations and don't affect functionality.

### 6.5 Runtime Errors That Need Attention

```
# This means you're calling a Qt C++ method from wrong thread:
QObject::setParent: Cannot set parent, new parent is in a different thread
# Fix: Only access Qt objects from the main/GUI thread

# This means a QGraphicsItem was deleted while scene still references it:
Assertion failed: Item scene != 0
# Fix: Always call scene.removeItem(item) before deleting, or rely on Qt's ownership
```

---

## 7. Packaging for Distribution (Future Reference)

When ready to distribute the circuit editor as a standalone `.exe`:

### 7.1 Using PyInstaller (Recommended for PySide6)

```bash
# Install PyInstaller
.\.venv\Scripts\pip.exe install pyinstaller

# Build
.\.venv\Scripts\pyinstaller.exe --noconfirm --windowed \
    --name "CircuitEditor" \
    --hidden-import=PySide6.QtCore \
    --hidden-import=PySide6.QtGui \
    --hidden-import=PySide6.QtWidgets \
    --collect-all PySide6 \
    main.py
```

Key flags for PySide6 apps:
- `--collect-all PySide6`: Includes ALL PySide6 modules and plugins (essential for image formats, platform plugins)
- `--windowed`: No console window (use `--console` during debugging)
- `--hidden-import`: Ensures lazy-loaded modules are included

### 7.2 Expected Output Size

| Content | Size |
|---------|-----|
| Base Python runtime | ~30 MB |
| PySide6 + plugins | ~80 MB |
| Your code + data | ~1-5 MB |
| **Total (uncompressed)** | **~110-120 MB** |
| **Total (compressed ZIP)** | **~45-60 MB** |

### 7.3 Post-Build Testing Checklist

- [ ] Launches without DLL errors on clean Windows 10 machine
- [ ] Drag-and-drop works (tests Qt plugin inclusion)
- [ ] Fonts render correctly (tests font embedding)
- [ ] Icons/images display (tests resource packing)
- [ ] File save/load works (tests data directory resolution)

---

## 8. Quick Reference Card

### Commands Cheat Sheet

```bash
# Install
python -m venv .venv && .\.venv\Scripts\pip.exe install PySide6==6.9.2

# Run
.\.venv\Scripts\python.exe main.py

# Check version
.\.venv\Scripts\python.exe -c "import PySide6; print(PySide6.__version__)"

# Rebuild venv
Remove-Item -Recurse -Force .venv; python -m venv .venv; .\.venv\Scripts\pip.exe install PySide6==6.9.2

# Freeze deps
.\.venv\Scripts\pip.exe freeze > requirements-lock.txt

# Debug mode
$env:QT_DEBUG_PLUGINS="1"; .\.venv\Scripts\python.exe main.py
```

### Import Cheat Sheet

```python
# What you need 90% of the time:
from PySide6.QtWidgets import *
from PySide6.QtCore import Qt, Signal, Slot, QTimer, QPointF, QPoint
from PySide6.QtGui import *

# Common gotchas:
from PySide6.QtCore import QMimeData     # NOT in QtGui!
from PySide6.QtWidgets import QGraphicsScene, QGraphicsView, QGraphicsItem
```

### First Things to Check When Something Breaks

| Symptom | First Check |
|---------|------------|
| `ImportError: DLL load failed` | VC++ Redist installed? Try `pip reinstall PySide6` |
| `No module named 'PySide6'` | Which python? Must be venv's |
| Window won't appear | Run from terminal to see stderr |
| Drag/drop doesn't work | See PYSIDE6_NOTES.md bugs #1-#5 |
| Items invisible on canvas | `boundingRect()` returns valid rect? `paint()` called? |
| Crashes on mouse move | `snap_point()` / `mapToScene()` signature mismatch? |

---

*Last updated: 2026-06-07. Based on real development experience building CircuitUI.*
