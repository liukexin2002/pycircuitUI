# PySide6 Development Notes — Pitfalls & Solutions

> **Project**: CircuitUI (PySide6 Circuit Editor)  
> **PySide6 Version**: 6.9.2 (installed via pip in venv)  
> **Python Version**: 3.13.9  
> **Date**: 2026-06-07  
> **Status**: Field-tested, production-verified

---

## 1. `mapToScene()` Does NOT Accept `QPointF`

### The Problem

```python
# This CRASHES in PySide6:
pos = event.position()  # returns QPointF
scene_pos = self.mapToScene(pos)
# TypeError: mapToScene(QPointF) not supported
```

### Why It Happens

PySide6's Shiboken2 binding for `QGraphicsView.mapToScene()` exposes these C++ overloads:

| C++ Signature | Bound in PySide6? |
|:---|:---:|
| `mapToScene(const QPoint &point)` | **Yes** |
| `mapToScene(const QRect &rect)` | Yes |
| `mapToScene(const QPolygon &polygon)` | Yes |
| `mapToScene(const QPainterPath &path)` | Yes |
| `mapToScene(int x, int y)` | Yes |
| `mapToScene(int x, int y, int w, int h)` | Yes |
| `mapToScene(const QPointF &point)` | **NO** (unlike PyQt6 and C++) |

`event.position()` returns a `QPointF`. Passing it directly to `mapToScene()` fails.

### The Fix

```python
# Option A: Convert to QPoint before calling
viewport_pos = event.position()
scene_pos = self.mapToScene(viewport_pos.toPoint())  # .toPoint() is key!

# Option B: Pass x,y as integers
scene_pos = self.mapToScene(int(event.position().x()), int(event.position().y()))
```

### Rule of Thumb

**Always call `.toPoint()` on any value from `event.position()` before passing it to `mapToScene()`, `mapFromScene()`, or any QGraphicsView coordinate method that takes point-like arguments.**

---

## 2. `event.position()` Returns `QPointF`, Not `QPoint`

### The Problem

In Qt5, `QMouseEvent::pos()` returned `QPoint`. In Qt6/PySide6:

```python
event.position()   # → QPointF  (float precision)
event.pos()        # → QPoint    (integer, deprecated in Qt6)
event.scenePosition()  # → QPointF  (scene coords)
```

Most older tutorials use `event.pos()` which returns `QPoint` and works with `mapToScene()`. But `event.pos()` is **deprecated** in Qt6. Using the recommended `event.position()` gives you a `QPointF` that breaks methods expecting `QPoint`.

### The Fix Pattern

```python
def dropEvent(self, event):
    # Capture position while event is still valid
    vp = event.position()           # QPointF - keep this for later
    
    # When calling Qt API methods:
    scene_pos = self.mapToScene(vp.toPoint())  # Always convert!
    
    # For your own calculations, QPointF is fine:
    x, y = vp.x(), vp.y()
```

---

## 3. Never Call `QDrag.exec()` Inside `mousePressEvent`

### The Problem

```python
def mousePressEvent(self, event):
    # ... identify item ...
    drag = QDrag(self)
    drag.setMimeData(mime)
    drag.exec(Qt.DropAction.CopyAction)  # ← BLOCKS HERE
```

Calling the blocking `QDrag.exec()` inside `mousePressEvent` blocks Qt's event loop at a point where:
- `mouseReleaseEvent` hasn't been dispatched yet
- Internal drag state machine expects press → move → release sequence
- Result: drop events may fire but signals get lost; `QDrag.exec()` returns `Ignored`

### The Fix — Two-Phase Drag Initiation

```python
class MyWidget:
    def __init__(self):
        self._drag_start_pos = QPoint()
        self._drag_target = None
        self._drag_pending = False
        
        # Replace event handlers
        self.widget.mousePressEvent = self._on_press
        self.widget.mouseMoveEvent = self._on_move
    
    def _on_press(self, event):
        """Phase A: Record only. Do NOT start drag."""
        type(self.widget).mousePressEvent(self.widget, event)
        
        if event.button() != Qt.MouseButton.LeftButton:
            return
            
        item = self.widget.itemAt(event.position().toPoint())
        if item and item.data(0, UserRole):
            self._drag_start_pos = event.position().toPoint()
            self._drag_target = item.data(0, UserRole)
            self._drag_pending = True
    
    def _on_move(self, event):
        """Phase B: Start drag only after threshold."""
        if not self._drag_pending:
            type(self.widget).mouseMoveEvent(self.widget, event)
            return
        
        delta = (event.position().toPoint() - self._drag_start_pos).manhattanLength()
        if delta < 4:  # Threshold in pixels
            return
        
        # Threshold exceeded → safe to start blocking drag now
        self._drag_pending = False
        self._start_drag(self._drag_target)
    
    def _start_drag(self, target):
        """Now safe: called from mouseMove, not mousePress."""
        drag = QDrag(self)
        mime = QMimeData()
        mime.setData("application/x-custom", str(target).encode())
        drag.setMimeData(mime)
        result = drag.exec(Qt.DropAction.CopyAction)  # OK to block here
```

### Why This Works

By the time `_start_drag` runs from `mouseMoveEvent`:
- `mousePressEvent` has already completed normally
- Qt has processed the initial click state transition
- The move threshold confirms user intent (not just a click)
- `QDrag.exec()` now blocks at a safe point in the event cycle

**Threshold recommendation**: 4 pixels (`manhattanLength`). This matches Qt's default start drag distance.

---

## 4. `acceptProposedAction()` Is Not Enough — Must Call `setDropAction()` First

### The Problem

```python
def dropEvent(self, event):
    if event.mimeData().hasFormat("application/x-custom"):
        event.acceptProposedAction()  # ← Seems correct...
        self.my_signal.emit(...)      # ...but signal never arrives!
```

Even though you call `acceptProposedAction()`, Qt may still reject the drop internally. Evidence: `QDrag.exec()` returns `Ignored` instead of `CopyAction`.

### The Fix

```python
def dropEvent(self, event):
    mime = event.mimeData()
    if not mime.hasFormat("application/x-custom"):
        super().dropEvent(event)
        return
    
    # Step 1: Explicitly set the action FIRST
    event.setDropAction(Qt.DropAction.CopyAction)
    
    # Step 2: Then accept
    event.accept()
    
    # Step 3: NOW do business logic (or defer it)
    self.handle_drop(mime)
```

### Why Both Are Needed

| Call | Effect |
|------|--------|
| `setDropAction(CopyAction)` | Tells Qt "I want CopyAction as the result" |
| `acceptProposedAction()` | Accepts whatever action was proposed (may be None/Ignore) |
| `accept()` | Confirms "I accept this drop" (without specifying action) |

The safest pattern: **`setDropAction()` + `accept()`** together.

---

## 5. Exceptions Inside Qt Event Callbacks Are Silently Swallowed

### The Problem

```python
def dropEvent(self, event):
    data = do_something_that_crashes()  # TypeError!
    event.accept()
    # No traceback printed. No crash dialog.
    # Code after this line simply doesn't execute.
    # You'll spend hours wondering why your signal never fires.
```

When Python code inside a Qt C++ callback (`dropEvent`, `mousePressEvent`, `paintEvent`, etc.) raises an exception, Qt's C++ dispatcher catches it internally. The exception is logged to stderr (sometimes) but **does not propagate to Python's normal exception handler**. Your code just silently stops executing at the crash point.

### The Fix — Deferred Execution Pattern

```python
from PySide6.QtCore import QTimer

def dropEvent(self, event):
    # === SYNCHRONOUS PHASE: Only extract data, accept immediately ===
    mime = event.mimeData()
    if not mime.hasFormat("application/x-custom"):
        super().dropEvent(event)
        return
    
    comp_type = parse_type_from_mime(mime)
    
    # Accept RIGHT AWAY — don't hold up Qt's event processing
    event.setDropAction(Qt.DropAction.CopyAction)
    event.accept()
    
    # Capture data needed by deferred function
    viewport_pos = event.position()
    
    # === ASYNCHRONOUS PHASE: Run in next event loop iteration ===
    def _deferred():
        try:
            scene_pos = self.mapToScene(viewport_pos.toPoint())
            snapped = self.scene().snap_point(scene_pos)
            self.component_dropped.emit(comp_type, snapped.x(), snapped.y())
        except Exception as e:
            import traceback
            logger.error("Deferred drop failed: %s\n%s", e, traceback.format_exc())
    
    QTimer.singleShot(0, _deferred)  # Schedule for next frame
```

### Benefits of This Pattern

1. **Exceptions are visible**: Code runs in normal Python context, try/except works
2. **Qt gets fast response**: `dropEvent` returns immediately, `QDrag.exec()` completes cleanly
3. **Signal fires reliably**: Emitted from normal event context, not buried in callback stack
4. **Debuggable**: Full traceback in log file when something goes wrong

### When to Use This Pattern

Use `QTimer.singleShot(0, deferred_fn)` whenever your event handler does **any of the following**:
- Coordinate conversions (`mapToScene`, `mapFromScene`, etc.)
- Signal emissions that trigger downstream UI updates
- File I/O or network calls
- Complex business logic with multiple steps
- Anything that might raise an exception

---

## 6. Method Signature Mismatch — The Most Common PySide6 Bug Class

### The Pattern

This is the **same root cause** behind bugs #3 and #4 in our project:

```python
# Scene method defined as:
def snap_point(self, point: QPointF) -> QPointF:
    ...

# Called incorrectly as:
scene.snap_point(x, y)          # TypeError: takes 2 args, got 3 (including self)
scene.snap_point(new_pos.x(), new_pos.y())  # Same error
```

Or the inverse:

```python
# View method accepts only QPoint:
def mapToScene(self, point: QPoint):  # PySide6 binding limitation
    ...

# Called with QPointF:
self.mapToScene(qpointf_value)     # TypeError
```

### Prevention Checklist

Before calling any PySide6 method with arguments:

1. **Check the signature** — hover over the method in IDE, or read the PySide6 docs
2. **Check what `event.position()` gives you** — it's always `QPointF`; convert if target needs `QPoint`
3. **Don't assume C++ Qt == PySide6** — bindings often omit overloads
4. **Unit-test the call** — one-line test saves hours of debugging

### Quick Reference: Common Type Mismatches

| Source | Returns | Methods That Need Conversion |
|--------|--------|-------------------------------|
| `event.position()` | `QPointF` | `mapToScene()`, `mapFromScene()`, `itemAt()` |
| `event.scenePosition()` | `QPointF` | Same as above (already in scene coords) |
| `event.globalPosition()` | `QPointF` | `mapFromGlobal()` |
| `QCursor.pos()` | `QPoint` | Usually fine as-is |
| `widget.pos()` | `QPoint` | Usually fine as-is |

---

## 7. Replacing Built-in Event Handlers via Monkey-Patching

### The Problem

You need custom behavior for `QTreeWidget.mousePressEvent` / `mouseMoveEvent`, but subclassing QTreeWidget is cumbersome when using `.ui` files or composition.

### The Approach Used (and Verified Working)

```python
class ComponentDock(QDockWidget):
    def __init__(self):
        self.tree = QTreeWidget()
        
        # Store original for delegation
        self._original_press = type(self.tree).mousePressEvent
        self._original_move = type(self.tree).mouseMoveEvent
        
        # Replace with custom handlers
        self.tree.mousePressEvent = self._custom_press
        self.tree.mouseMoveEvent = self._custom_move
    
    def _custom_press(self, event):
        """Custom handler — calls original first, then adds logic."""
        self._original_press(self.tree, event)  # Maintain default behavior
        # ... your custom logic here ...
    
    def _custom_move(self, event):
        """Custom handler — conditionally calls original."""
        if self._should_handle_move:
            # ... your custom drag logic ...
            return  # Don't call original
        self._original_move(self.tree, event)  # Delegate back
```

### Critical Rules

1. **Always store the original** `type(widget).methodName` before replacing
2. **Call original first** in press handlers (for proper focus/selection)
3. **Return early without calling original** when you fully handle the event
4. **Delegate to original** when your custom condition isn't met
5. **Don't forget** `super().__init__()` must complete before monkey-patching

---

## 8. Logging Configuration for Multi-Module Shared Log File

### The Pattern Used

Multiple modules write to the same log file for end-to-end tracing:

```python
# In each module:
import logging, os

_LOG_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "debug.log")
logger = logging.getLogger("ModuleName")
logger.setLevel(logging.DEBUG)

if not logger.handlers:
    fh = logging.FileHandler(_LOG_FILE, mode='a', encoding='utf-8')
    fh.setFormatter(logging.Formatter(
        '%(asctime)s.%(msecs)03d [%(name)s] %(message)s',
        datefmt='%H:%M:%S'
    ))
    logger.addHandler(fh)
```

### Key Points

- **`mode='w'`** in the first/primary module (overwrites old logs)
- **`mode='a'`** in all subsequent modules (appends)
- **`if not logger.handlers:` guard** prevents duplicate handlers on re-import
- **Unique logger name per module** via `logging.getLogger("ModuleName")`
- **Timestamp with milliseconds** for precise timing analysis

---

## Summary: The PySide6 Development Checklist

Before shipping any PySide6 code that involves:

- [ ] **Mouse/drag/drop events** → Verify no `QDrag.exec()` inside `mousePressEvent`
- [ ] **Coordinate conversion** → Call `.toPoint()` on `event.position()` before `mapToScene()`
- [ ] **Drop targets** → Call `setDropAction()` BEFORE `accept()`
- [ ] **Complex event handler logic** → Wrap in `QTimer.singleShot(0, ...)`
- [ ] **Any method call** → Verify argument types match PySide6 binding signatures
- [ ] **Monkey-patched events** → Store and delegate to original properly
- [ ] **Silent failures** → Add structured `[NODE-N]` logging at every step

---

*Last updated: 2026-06-07 during CircuitUI drag-and-drop implementation.*
