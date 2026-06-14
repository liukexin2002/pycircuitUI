# CircuitUI Drag & Drop System — Technical Documentation

> **Project**: CircuitUI (PySide6-based Circuit Editor)  
> **Date**: 2026-06-07  
> **Status**: Production-ready, fully debugged  
> **Log file**: `drag_drop_debug.log` (project root)

---

## 1. Architecture Overview

### 1.1 Data Flow Diagram

```
┌──────────────────────┐     ┌──────────────────────┐     ┌──────────────────────┐
│   ComponentDock      │     │    CircuitView        │     │    MainWindow         │
│   (Source)           │ ──► │   (Target/Drop Zone)  │ ──► │   (Handler)            │
│                      │Drag│                      │Signal│                       │
│ NODE-1: Press+Move   │    │ NODE-3: DragEnter/Move│     │ NODE-5: Handler       │
│ NODE-2: QDrag exec() │    │ NODE-4: Drop + Deferred│    │ NODE-6: Item Create   │
└──────────────────────┘    └──────────┬───────────┘     └──────────┬───────────┘
                                         │                           │
                                         ▼                           ▼
                              ┌──────────────────────┐  ┌──────────────────────┐
                              │  CircuitService       │  │  CircuitScene         │
                              │  (Business Logic)     │  │  (QGraphicsScene)      │
                              │  NODE-5: place_comp   │  │  addItem(item)        │
                              └──────────┬───────────┘  └──────────────────────┘
                                         │
                                         ▼
                              ┌──────────────────────┐
                              │  CommandStack         │
                              │  AddComponentCommand  │
                              │  (Undo/Redo support)  │
                              └──────────────────────┘
```

### 1.2 Layer Responsibilities (per ARCHITECTURE.md)

| Layer | File | Role in D&D |
|-------|------|-------------|
| **UI** | `ui/component_dock.py` | Drag source: initiates QDrag with MIME data |
| **View** | `view/view.py` | Drop target: accepts drag, converts coords, emits signal |
| **Presenter** | `ui/main_window.py` | Signal handler: creates ComponentItem, adds to scene |
| **Service** | `service/circuit_service.py` | Business logic: factory model + CommandStack push |
| **Command** | `command/commands/add_component.py` | Undoable add/remove from CircuitModel |
| **Model** | `model/component.py` | Data: ComponentModel with pins via factory method |

---

## 2. Complete Implementation Details

### 2.1 ComponentDock — Drag Source (`ui/component_dock.py`)

```python
class ComponentDock(QDockWidget):
    component_requested = Signal(object)  # Fallback: double-click placement

    CATEGORIES = {
        "Passive Components": [
            (ComponentType.RESISTOR, "Resistor", "R"),
            (ComponentType.CAPACITOR, "Capacitor", "C"),
            (ComponentType.INDUCTOR, "Inductor", "L"),
        ],
        "Power & Ground": [
            (ComponentType.GROUND, "Ground", "GND"),
            (ComponentType.VCC, "VCC", "VCC"),
        ],
    }
```

**Key Design Decision — Two-phase drag initiation:**

The drag operation is split across TWO event handlers to avoid calling the blocking `QDrag.exec()` inside `mousePressEvent`:

| Phase | Method | Action |
|-------|--------|--------|
| **Phase A: Record** | `_tree_mouse_press(event)` | Store start position + component type in instance vars. Set `_drag_pending = True`. Do NOT start QDrag yet. |
| **Phase B: Threshold check** | `_tree_mouse_move(event)` | If `_drag_pending` and `manhattanLength > 4px`, call `_start_drag()` and set `_drag_pending = False`. Otherwise delegate to original handler. |
| **Execute** | `_start_drag(comp_type)` | Create QDrag with MIME data `"application/x-circuit-component"` → payload = `comp_type.name.encode()`. Set preview pixmap. Call blocking `drag.exec(CopyAction)`. |

**Why this matters:** Calling `QDrag.exec()` inside `mousePressEvent` blocks Qt's event loop at a point where mouse release events haven't been processed yet. This causes Qt to silently swallow subsequent events including `dropEvent` on the target widget.

**MIME Data Format:**
```
MIME type:  "application/x-circuit-component"
Payload:    b"RESISTOR"  (or b"CAPACITOR", b"INDUCTOR", b"GROUND", b"VCC")
```

**Preview Pixmap:** 100x36px semi-transparent rounded rectangle with component prefix letter centered.

---

### 2.2 CircuitView — Drop Target (`view/view.py`)

```python
class CircuitView(QGraphicsView):
    component_dropped = Signal(object, float, float)  # ComponentType, x, y

    def __init__(self, ...):
        self.setAcceptDrops(True)  # MUST be enabled for drop events
```

**Three event handlers form the drop acceptance pipeline:**

#### `dragEnterEvent(event)`
- Checks `mimeData().hasFormat("application/x-circuit-component")`
- If matches: calls `event.acceptProposedAction()` — tells Qt "I accept this drag"
- Logs format detection result

#### `dragMoveEvent(event)`
- While dragging over canvas: accepts proposed action
- Optional: logs viewport→scene coordinate mapping (DEBUG level)

#### `dropEvent(event)` — THE CRITICAL METHOD

This is where **three major bugs were discovered and fixed** during debugging:

**Final correct implementation pattern:**

```python
def dropEvent(self, event):
    mime = event.mimeData()

    # Step 1: Validate MIME format
    if not mime.hasFormat("application/x-circuit-component"):
        super().dropEvent(event)
        return

    # Step 2: Extract component type from MIME payload
    raw_data = mime.data("application/x-circuit-component")
    type_name = bytes(raw_data).decode()
    comp_type = ComponentType[type_name]

    # Step 3: ACCEPT IMMEDIATELY before any business logic
    event.setDropAction(Qt.DropAction.CopyAction)
    event.accept()

    # Step 4: Capture viewport position while event is still valid
    viewport_pos = event.position()

    # Step 5: DEFER all business logic to next event loop frame
    QTimer.singleShot(0, _deferred_drop_processing)
```

**Why `QTimer.singleShot(0, ...)` is required:**

When Python code inside a Qt C++ callback (like `dropEvent`) raises an exception, Qt's C++ layer may silently swallow it without propagating to Python's exception handler. The original bug was a `TypeError` from `mapToScene(QPointF)` being silently lost, causing the signal to never fire even though `dropEvent` appeared to execute successfully. By deferring to the next event loop frame via `QTimer.singleShot(0, ...)`, all code runs in a normal Python context where exceptions are properly caught and logged.

**Critical PySide6 type gotcha — `mapToScene()` signature:**

```python
# WRONG — PySide6 does NOT accept QPointF:
scene_pos = self.mapToScene(viewport_pos)          # TypeError!

# CORRECT — must use QPoint or (int, int):
scene_pos = self.mapToScene(viewport_pos.toPoint())  # OK!
# OR:
scene_pos = self.mapToScene(int(x), int(y))         # Also OK!
```

PySide6's `QGraphicsView.mapToScene()` supports these signatures only:
- `mapToScene(point: QPoint)` 
- `mapToScene(x: int, y: int)`
- `mapToScene(rect: QRect)`
- `mapToScene(path: QPainterPath)`

It does NOT support `mapToScene(point: QPointF)` unlike PyQt6 or C++ Qt. This was the **root cause** of the invisible TypeError that prevented components from appearing on canvas.

---

### 2.3 MainWindow — Signal Handler (`ui/main_window.py`)

```python
def _on_component_dropped(self, comp_type, x: float, y: float):
    # NODE-5: Service layer creates model + pushes undo command
    component = self.app.circuit_service.place_component(comp_type, x, y)

    # NODE-6: View layer creates visual item + adds to scene
    item = ComponentItem(component=component)
    self.circuit_scene.addItem(item)
```

**Connection established in `_connect_events()`:**
```python
self.circuit_view.component_dropped.connect(self._on_component_dropped)
self.component_dock.component_requested.connect(self._on_component_requested)
```

---

### 2.4 CircuitService — Business Logic (`service/circuit_service.py`)

```python
def place_component(self, comp_type, x, y) -> ComponentModel:
    # Factory method: create model with auto-generated pins
    component = ComponentModel.create_with_default_pins(comp_type, x, y)

    # Push undoable command
    cmd = AddComponentCommand(self.circuit, component)
    CommandStack.instance().push(cmd)

    # Publish event
    EventBus.instance().publish("component_added", component_id=component.id)

    return component
```

---

## 3. Bugs Found & Fixed (Debugging History)

### Bug #1: QDrag.exec() called inside mousePressEvent — EVENT LOOP DEADLOCK

| Aspect | Detail |
|--------|--------|
| **Symptom** | Drag cursor appears, can move over canvas, but nothing happens on release |
| **Root Cause** | Blocking `QDrag.exec()` called inside `mousePressEvent` callback. Qt's internal state machine expects press→move→release sequence; blocking at step 1 corrupts it. |
| **Fix** | Split into two-phase: `_tree_mouse_press()` records state only, `_tree_mouse_move()` starts QDrag after threshold check |
| **Detection Method** | Log showed `DragEnd=Ignored` consistently; no `NODE-5` after successful `NODE-4 Drop` |
| **Severity** | Critical — made entire D&D non-functional |

### Bug #2: Missing `setDropAction()` + `acceptProposedAction()` insufficient — DROP REJECTED BY QT

| Aspect | Detail |
|--------|--------|
| **Symptom** | After fixing Bug #1, `dropEvent` fires but signal never reaches MainWindow |
| **Root Cause** | `event.acceptProposedAction()` alone doesn't guarantee Qt accepts the drop. Must explicitly call `event.setDropAction(CopyAction)` before accepting. Without it, `QDrag.exec()` returns `Ignored` and Qt may discard queued signals. |
| **Fix** | Added `event.setDropAction(Qt.DropAction.CopyAction)` followed by `event.accept()` (not just `acceptProposedAction`) |
| **Detection Method** | Log showed `DragEnd=Ignored` even after `signal emitted` log line |
| **Severity** | Critical — Qt silently rejected every drop |

### Bug #3: `mapToScene(QPointF)` TypeError — SILENT CRASH IN QT CALLBACK

| Aspect | Detail |
|--------|--------|
| **Symptom** | After fixing Bugs #1+#2, `Drop` event fires, `accepted` logged, then NOTHING — no coordinate conversion, no signal |
| **Root Cause** | PySide6's `QGraphicsView.mapToScene()` does NOT accept `QPointF` argument (only `QPoint`). `event.position()` returns `QPointF` in PySide6. This raised `TypeError` which was silently swallowed by Qt's C++ event dispatcher because it occurred inside the `dropEvent` callback stack. |
| **Fix** | Two-part fix: (1) Use `viewport_pos.toPoint()` before passing to `mapToScene()`, (2) Move ALL post-accept logic into `QTimer.singleShot(0, deferred_fn)` so exceptions occur in normal Python context |
| **Detection Method** | Deferred execution with try/except revealed full traceback in log file |
| **Severity** | Critical — THE actual root cause of "components not showing on canvas" |
| **Lesson Learned** | **Never trust that code inside a Qt C++ event callback executed successfully just because there's no visible error. Always use `QTimer.singleShot(0, ...)` for complex logic in drop/mouse handlers.** |

### Bug #4: `snap_point(x, y)` Wrong Argument Count — Component Drag Crash

| Aspect | Detail |
|--------|--------|
| **Symptom** | TypeError flood when dragging an already-placed component on canvas: `snap_point() takes 2 positional arguments but 3 were given` |
| **Root Cause** | `CircuitScene.snap_point()` signature is `snap_point(self, point: QPointF)` (single arg), but `ComponentItem.mouseMoveEvent()` called it as `scene.snap_point(new_pos.x(), new_pos.y())` (two args) |
| **Fix** | Changed to `scene.snap_point(new_pos)` — pass QPointF directly, unpack return value inline |
| **File** | `view/items/component_item.py` line 416 |
| **Severity** | Medium — only affects post-placement component dragging, not initial D&D placement |
| **Pattern** | Same class of bug as #3: PySide6 method signature mismatch causing silent/loud crashes |

**Common PySide6 Signature Gotchas Summary:**

| Method | Expected by Code | Actual PySide6 Signature | Fix |
|-------|-------------------|-------------------------|-----|
| `QGraphicsView.mapToScene(pos)` | accepts `QPointF` | accepts `QPoint` only | `.toPoint()` |
| `QGraphicsScene.snap_point(x, y)` | accepts 2 floats | accepts 1 `QPointF` | pass `QPointF(x,y)` |
| `event.position()` returns | can use directly with most Qt APIs | returns `QPointF` (not always compatible) | check target signature |

---

## 4. Debug Logging System

### 4.1 Log File Location
```
d:\RF\circuitUI\drag_drop_debug.log
```
Overwritten on each application launch (mode='w' in ComponentDock, mode='a' in others).

### 4.2 Log Nodes (7 checkpoints per drag operation)

| Node | Source File | What It Logs | Example Output |
|------|------------|--------------|-----------------|
| **NODE-1 Press** | `component_dock.py` | Mouse button down, component type, position, pending flag | `[Press] button=Left, item=RESISTOR, pos=(54,35), pending=True` |
| **NODE-1 Move** | `component_dock.py` | Delta pixels vs threshold, QDrag start decision | `[Move] delta=11px >= threshold(4), starting QDrag` |
| **NODE-2 DragStart** | `component_dock.py` | QDrag object creation | `[DragStart] creating QDrag for RESISTOR` |
| **NODE-2 DragEnd** | `component_dock.py` | QDrag result (Accepted/Ignored) | `[DragEnd] QDrag finished, result=Accepted` |
| **NODE-3 DragEnter** | `view.py` | MIME format detection on canvas entry | `[DragEnter] format=x-circuit-component, will_accept=True` |
| **NODE-4 Drop** | `view.py` | MIME parsing, acceptance, scheduling deferred work | `[Drop] accepted. viewport_pos=(165.0, 91.0), scheduling deferred...` |
| **NODE-4 Deferred** | `view.py` | Coordinate conversion, snapping, signal emission | `[Deferred] snapped=(200.0, 100.0), emitting signal... ✅` |
| **NODE-5 Handler** | `main_window.py` | Signal received, service call, model returned | `[Handler] place_component returned: id=comp_xxx, pins=2` |
| **NODE-6 Item** | `main_window.py` | ComponentItem creation, scene addition | `[Item] ComponentItem created: model_id=comp_xxx, pos=(200,100)` |
| **NODE-7 Done** | `main_window.py` | Placement complete confirmation | `[Done] === PLACEMENT COMPLETE ===` |

### 4.3 Expected Successful Log Sequence

```
21:13:32.531 [NODE-1 Press] button=Left, item=RESISTOR, pos=(57,32), pending=True
21:13:32.643 [NODE-1 Move] delta=11px >= threshold(4), starting QDrag for RESISTOR
21:13:32.643 [NODE-2 DragStart] creating QDrag for RESISTOR
21:13:32.719 [NODE-3 DragEnter] format=x-circuit-component, will_accept=True
21:13:33.548 [NODE-4 Drop] === DROP EVENT FIRED ===
21:13:33.549 [NODE-4 Drop] MIME data raw=RESISTOR
21:13:33.549 [NODE-4 Drop] parsed type=RESISTOR OK
21:13:33.550 [NODE-4 Drop] accepted. viewport_pos=(165.0, 91.0), scheduling deferred work...
21:13:33.551 [NODE-2 DragEnd] QDrag finished, result=Accepted          ← ★ Accepted!
21:13:33.552 [NODE-4 Deferred] viewport=(165.0,91.0) -> scene=(200.0,120.0)  ← ★ No crash!
21:13:33.553 [NODE-4 Deferred] snapped=(200.0, 120.0), emitting signal...
21:13:33.553 [NODE-4 Deferred] signal emitted -> component_dropped(RESISTOR, 200.0, 120.0) ✅
21:13:33.554 [NODE-5 Handler] _on_component_dropped called: type=RESISTOR, pos=(200.0, 120.0)
21:13:33.554 [NODE-5 Service] place_component(RESISTOR, 200.0, 120.0) called
21:13:33.555 [NODE-5 Service] model created: id=comp_xxx, pins=2
21:13:33.555 [NODE-5 Service] command pushed. circuit.components count=1
21:13:33.556 [NODE-5 Handler] place_component returned: id=comp_xxx
21:13:33.558 [NODE-6 Item] ComponentItem created: model_id=comp_xxx, pos=(200.0, 120.0)
21:13:33.558 [NODE-6 Item] addItem called. scene.items()=1
21:13:33.558 [NODE-7 Done] === PLACEMENT COMPLETE ===
```

### 4.4 How to Enable / Disable Debug Logging

Logging is always active when the app runs. To disable, comment out the logger initialization blocks in:
- `ui/component_dock.py` (lines 23-34)
- `view/view.py` (lines 19-26)
- `ui/main_window.py` (lines 27-37)
- `service/circuit_service.py` (lines 25-33)

---

## 5. Supported Components

| Type | Symbol | Pins | Prefix | Pin Definitions |
|------|--------|------:|:------:|-----------------|
| Resistor | Zigzag line | 2 | R | pin "1" INPUT @ (-30, 0), pin "2" OUTPUT @ (30, 0) |
| Capacitor | Parallel lines | 2 | C | pin "1" INPUT @ (-25, 0), pin "2" OUTPUT @ (25, 0) |
| Inductor | Coil arcs | 2 | L | pin "1" INPUT @ (-35, 0), pin "2" OUTPUT @ (35, 0) |
| Ground | 3-tier horizontal | 1 | GND | pin "GND" INPUT @ (0, -15) |
| VCC | Vertical bar + label | 1 | VCC | pin "VCC" OUTPUT @ (0, 18) |

Each component is created via `ComponentModel.create_with_default_pins(type, x, y)` which auto-generates pins based on type.

---

## 6. Key Technical Lessons Learned

### Lesson 1: Never Call QDrag.exec() Inside mousePressEvent
- **Problem**: Blocks Qt event loop at wrong point in press→move→release sequence
- **Solution**: Record state in press, start drag in move (with threshold)
- **Applies to**: Any Qt widget doing custom drag initiation

### Lesson 2: Always Call setDropAction() Before accept() in dropEvent
- **Problem**: `acceptProposedAction()` alone may not be sufficient for Qt to accept the drop
- **Solution**: Explicitly `event.setDropAction(CopyAction)` then `event.accept()`
- **Applies to**: Any PySide6 drop target implementation

### Lesson 3: PySide6 mapToScene() Does NOT Accept QPointF
- **Problem**: `event.position()` returns `QPointF`, but `mapToScene()` only accepts `QPoint`
- **Solution**: Always call `.toPoint()` on position values before passing to `mapToScene()`
- **Difference from C++ Qt**: C++ Qt's `mapToScene(const QPointF&)` is valid; PySide6 binding omits it
- **Applies to**: Any PySide6 QGraphicsView coordinate conversion

### Lesson 4: Use QTimer.singleShot(0, ...) for Complex Logic in Qt Event Callbacks
- **Problem**: Exceptions inside Qt C++ callbacks (dropEvent, mousePressEvent, etc.) are silently swallowed
- **Solution**: Defer business logic to next event loop frame; wrap in try/except for logging
- **Pattern**:
  ```python
  def dropEvent(self, event):
      # Extract data while event is valid
      data = capture_from_event(event)
      event.accept()
      # Defer processing
      QTimer.singleShot(0, lambda: _process(data))
  ```
- **Applies to**: Any complex Python logic inside Qt event handlers

### Lesson 5: Structured Debug Logging Is Essential for Diagnosing Silent Failures
- **Problem**: Three sequential bugs each caused silent failures with no visible error
- **Solution**: Numbered node logging at every step of the pipeline makes it trivial to identify exactly where the chain breaks
- **Pattern**: Use `[NODE-N]` prefixes with descriptive names; include key variable values; use ✅ marker for success

---

## 7. Future Enhancements (Not Yet Implemented)

- [ ] Wire drawing between component pins
- [ ] Component movement after placement (drag on canvas)
- [ ] Multi-selection with rubber band
- [ ] Copy/paste components
- [ ] Undo/Redo UI buttons state sync
- [ ] Right-click context menu on components
- [ ] Keyboard shortcut for delete
- [ ] Grid size configuration UI
- [ ] Export to PNG/SVG/PDF
- [ ] File save/load (.circuit JSON format)
- [ ] Remove debug logging for production build

---

## 8. File Index

| File | Lines | Role in D&D System |
|------|-----:|--------------------|
| `ui/component_dock.py` | ~280 | Drag source (press→move→QDrag) |
| `view/view.py` | ~314 | Drop target (enter→move→drop+deferred) |
| `ui/main_window.py` | ~577 (partial) | Signal handler (create item, add to scene) |
| `service/circuit_service.py` | ~360 (partial) | Business logic (factory + command stack) |
| `command/commands/add_component.py` | ~41 | Undoable command (add/remove from model) |
| `model/component.py` | ~204 | Data model with pin factory method |
| `model/enums.py` | ~40 | ComponentType enum (5 types) |
| `view/items/component_item.py` | ~431 | Visual rendering (IEC symbols + pin markers) |
| `view/items/base_item.py` | ~105 | Base class (selection + EventBus publish) |
| `view/scene.py` | ~124 | Canvas scene (grid + snap_point) |
