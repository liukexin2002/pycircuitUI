"""
主窗口 — 应用程序的主界面框架。

包含菜单栏、工具栏、状态栏、中央画布区域、
左右 Dock 面板（元件库 + 属性）、底部日志面板。
"""

from __future__ import annotations
import os
import logging

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QMenuBar,
    QToolBar, QStatusBar, QDockWidget, QTextEdit, QSplitter,
    QLabel, QSizePolicy,
)
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QAction, QIcon, QKeySequence, QFont

from view.scene import CircuitScene
from view.view import CircuitView
from ui.component_dock import ComponentDock
from ui.property_dock import PropertyDock
from model.circuit import CircuitModel
from app.application import Application

# 复用拖放日志文件
_LOG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "drag_drop_debug.log")
_mw_logger = logging.getLogger("DragDrop.MainWindow")
_mw_logger.setLevel(logging.DEBUG)
if not _mw_logger.handlers:
    _fh = logging.FileHandler(_LOG_FILE, mode='a', encoding='utf-8')
    _fh.setFormatter(logging.Formatter('%(asctime)s.%(msecs)03d [%(name)s] %(message)s', datefmt='%H:%M:%S'))
    _mw_logger.addHandler(_fh)


class MainWindow(QMainWindow):
    """电路编辑器主窗口。

    布局结构::

        ┌──────────────────────────────────────────────┐
        │  菜单栏 (Menu Bar)                            │
        ├──────────┬─────────────────────┬─────────────┤
        │ 元件库    │                     │  属性面板     │
        │ (Dock)   │   中央画布区域        │  (Dock)      │
        │          │  (CircuitView)       │             │
        ├──────────┴─────────────────────┴─────────────┤
        │  日志面板 (Dock - 底部)                        │
        ├──────────────────────────────────────────────┤
        │  状态栏 (Status Bar)                          │
        └──────────────────────────────────────────────┘

    Attributes:
        app: 全局应用实例引用
        circuit_scene: 电路场景
        circuit_view: 电路视图
        component_dock: 元件库面板
        property_dock: 属性面板
        log_panel: 日志输出面板
        status_label: 状态栏标签
    """

    # 窗口默认尺寸
    DEFAULT_WIDTH = 1280
    DEFAULT_HEIGHT = 800

    def __init__(self, app: Application | None = None) -> None:
        """初始化主窗口。

        Args:
            app: 全局应用实例（可选）
        """
        super().__init__()

        self.app = app or Application.instance()

        # 设置窗口属性
        self.setWindowTitle("CircuitUI — Circuit Editor")
        self.setMinimumSize(900, 600)
        self.resize(self.DEFAULT_WIDTH, self.DEFAULT_HEIGHT)

        # 构建各 UI 组件（先创建中央画布，再构建菜单/工具栏）
        self._setup_central_widget()
        self._setup_menu_bar()
        self._setup_toolbar()
        self._setup_docks()
        self._setup_status_bar()
        self._connect_events()

    def _setup_central_widget(self) -> None:
        """设置中央画布区域。"""
        # 创建场景和视图
        self.circuit_scene = CircuitScene(self.app.circuit)
        self.circuit_view = CircuitView(self.circuit_scene)

        # 设置为中央部件
        self.setCentralWidget(self.circuit_view)

    def _setup_menu_bar(self) -> None:
        """构建菜单栏。"""
        menubar = self.menuBar()

        # === 文件菜单 ===
        file_menu = menubar.addMenu("&File")

        new_action = QAction("&New Project", self)
        new_action.setShortcut(QKeySequence.StandardKey.New)
        new_action.triggered.connect(self._on_new_project)
        file_menu.addAction(new_action)

        open_action = QAction("&Open...", self)
        open_action.setShortcut(QKeySequence.StandardKey.Open)
        open_action.triggered.connect(self._on_open_project)
        file_menu.addAction(open_action)

        save_action = QAction("&Save", self)
        save_action.setShortcut(QKeySequence.StandardKey.Save)
        save_action.triggered.connect(self._on_save_project)
        file_menu.addAction(save_action)

        save_as_action = QAction("Save &As...", self)
        save_as_action.setShortcut(QKeySequence.StandardKey.SaveAs)
        save_as_action.triggered.connect(self._on_save_as)
        file_menu.addAction(save_as_action)

        file_menu.addSeparator()

        export_png = QAction("Export &PNG...", self)
        export_png.triggered.connect(lambda: self._on_export("png"))
        file_menu.addAction(export_png)

        export_svg = QAction("Export S&VG...", self)
        export_svg.triggered.connect(lambda: self._on_export("svg"))
        file_menu.addAction(export_svg)

        export_pdf = QAction("Export P&DF...", self)
        export_pdf.triggered.connect(lambda: self._on_export("pdf"))
        file_menu.addAction(export_pdf)

        file_menu.addSeparator()

        exit_action = QAction("退出(&Q)", self)
        exit_action.setShortcut(QKeySequence.StandardKey.Quit)
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        # === 编辑菜单 ===
        edit_menu = menubar.addMenu("&Edit")

        undo_action = QAction("&Undo", self)
        undo_action.setShortcut(QKeySequence.StandardKey.Undo)
        undo_action.triggered.connect(self._on_undo)
        edit_menu.addAction(undo_action)

        redo_action = QAction("&Redo", self)
        redo_action.setShortcut(QKeySequence.StandardKey.Redo)
        redo_action.triggered.connect(self._on_redo)
        edit_menu.addAction(redo_action)

        edit_menu.addSeparator()

        delete_action = QAction("&Delete", self)
        delete_action.setShortcut(QKeySequence.StandardKey.Delete)
        delete_action.triggered.connect(self._on_delete)
        edit_menu.addAction(delete_action)

        select_all = QAction("Select &All", self)
        select_all.setShortcut(QKeySequence.StandardKey.SelectAll)
        select_all.triggered.connect(self._on_select_all)
        edit_menu.addAction(select_all)

        # === 视图菜单 ===
        view_menu = menubar.addMenu("&View")

        zoom_in = QAction("Zoom &In", self)
        zoom_in.setShortcut(QKeySequence.ZoomIn)
        zoom_in.triggered.connect(self._on_zoom_in)
        view_menu.addAction(zoom_in)

        zoom_out = QAction("缩小(&-)", self)
        zoom_out.setShortcut(QKeySequence.ZoomOut)
        zoom_out.triggered.connect(self._on_zoom_out)
        view_menu.addAction(zoom_out)

        reset_view = QAction("&Reset View", self)
        reset_view.setShortcut(Qt.Key.Key_0 | Qt.KeyboardModifier.ControlModifier)
        reset_view.triggered.connect(self._on_reset_view)
        view_menu.addAction(reset_view)

        fit_all = QAction("适应全部(&F)", self)
        fit_all.triggered.connect(self.circuit_view.fit_all_items)
        view_menu.addAction(fit_all)

        view_menu.addSeparator()

        grid_toggle = QAction("Show &Grid", self)
        grid_toggle.setCheckable(True)
        grid_toggle.setChecked(True)
        grid_toggle.triggered.connect(self._on_toggle_grid)
        view_menu.addAction(grid_toggle)

        snap_toggle = QAction("Snap to &Grid", self)
        snap_toggle.setCheckable(True)
        snap_toggle.setChecked(True)
        snap_toggle.triggered.connect(self._on_toggle_snap)
        view_menu.addAction(snap_toggle)

        # === 工具菜单 ===
        tools_menu = menubar.addMenu("工具(&T)")

        drc_action = QAction("DRC 检查(&D)", self)
        drc_action.triggered.connect(self._on_drc_check)
        tools_menu.addAction(drc_action)

        # === 帮助菜单 ===
        help_menu = menubar.addMenu("&Help")

        about_action = QAction("&About", self)
        about_action.triggered.connect(self._on_about)
        help_menu.addAction(about_action)

    def _setup_toolbar(self) -> None:
        """构建工具栏。"""
        toolbar = QToolBar("主工具栏")
        toolbar.setIconSize(QSize(24, 24))
        toolbar.setMovable(False)
        self.addToolBar(toolbar)

        # 选择工具
        self._select_action = QAction("Select", self)
        self._select_action.setCheckable(True)
        self._select_action.setChecked(True)
        self._select_action.setToolTip("Select/Move components")
        self._select_action.setShortcut(Qt.Key.Key_Escape)
        toolbar.addAction(self._select_action)

        # 连线工具
        self._wire_action = QAction("Wire", self)
        self._wire_action.setCheckable(True)
        self._wire_action.setToolTip("Draw wires between pins (W)")
        self._wire_action.setShortcut(Qt.Key.Key_W)
        toolbar.addAction(self._wire_action)

        toolbar.addSeparator()

        # 撤销/重做按钮
        undo_btn = QAction("Undo", self)
        undo_btn.triggered.connect(self._on_undo)
        toolbar.addAction(undo_btn)

        redo_btn = QAction("Redo", self)
        redo_btn.triggered.connect(self._on_redo)
        toolbar.addAction(redo_btn)

        toolbar.addSeparator()

        # 缩放控件
        zoom_in_btn = QAction("Zoom In", self)
        zoom_in_btn.triggered.connect(self._on_zoom_in)
        toolbar.addAction(zoom_in_btn)

        zoom_out_btn = QAction("Zoom Out", self)
        zoom_out_btn.triggered.connect(self._on_zoom_out)
        toolbar.addAction(zoom_out_btn)

    def _setup_docks(self) -> None:
        """设置 Dock 面板（元件库 + 属性 + 日志）。"""

        # 左侧：元件库面板
        self.component_dock = ComponentDock(self)
        self.component_dock.setWindowTitle("Components")
        self.component_dock.setMinimumWidth(200)
        self.component_dock.setMaximumWidth(280)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self.component_dock)

        # 右侧：属性面板
        self.property_dock = PropertyDock(self)
        self.property_dock.setWindowTitle("Properties")
        self.property_dock.setMinimumWidth(220)
        self.property_dock.setMaximumWidth(320)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.property_dock)

        # 底部：日志面板
        log_dock = QDockWidget("Log", self)
        self.log_panel = QTextEdit()
        self.log_panel.setReadOnly(True)
        self.log_panel.setFont(QFont("Consolas", 9))
        self.log_panel.setStyleSheet(
            "background-color: #1e1e2e; color: #cdd6f4; border: none;"
        )
        log_dock.setWidget(self.log_panel)
        log_dock.setMinimumHeight(120)
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, log_dock)

    def _setup_status_bar(self) -> None:
        """设置状态栏。"""
        status_bar = self.statusBar()

        self.status_label = QLabel("Ready")
        status_bar.addWidget(self.status_label)

        # 缩放级别显示
        self.zoom_label = QLabel("100%")
        status_bar.addPermanentWidget(self.zoom_label)

        # 坐标显示
        self.coord_label = QLabel("(0, 0)")
        status_bar.addPermanentWidget(self.coord_label)

    def _connect_events(self) -> None:
        """连接事件总线信号到 UI 更新。"""
        from infra.event_bus import EventBus
        bus = EventBus.instance()

        bus.subscribe("view_zoom_changed", self._on_zoom_changed)
        bus.subscribe("component_added", lambda **kw: self._log_message(f"Component added: {kw.get('component_id', '')}"))
        bus.subscribe("file_saved", lambda **kw: self._log_message(f"Saved: {kw.get('path', '')}"))
        bus.subscribe("file_loaded", lambda **kw: self._log_message(f"Loaded: {kw.get('path', '')}"))

        # 拖放放置：CircuitView 的 component_dropped 信号
        self.circuit_view.component_dropped.connect(self._on_component_dropped)

        # 双击放置（备用）：ComponentDock 的 component_requested 信号
        self.component_dock.component_requested.connect(self._on_component_requested)

        # 工具栏：选择/连线模式切换（互斥）
        self._select_action.triggered.connect(self._on_select_tool)
        self._wire_action.triggered.connect(self._on_wire_tool)

        # 连线模式变化 → 更新工具栏状态
        self.circuit_view.wire_mode_changed.connect(self._on_wire_mode_changed)

    # ---- 事件处理方法 ----

    def _on_new_project(self) -> None:
        """处理新建项目操作。"""
        from infra.event_bus import EventBus
        EventBus.instance().publish("project_new")

        self.app.circuit.clear()
        self.circuit_scene.clear_circuit_items()
        self.app.project.name = "Untitled"
        self.app.project.path = ""
        self.setWindowTitle("CircuitUI — Untitled *")
        self._log_message("New project created")

    def _on_open_project(self) -> None:
        """处理打开项目操作。"""
        from PySide6.QtWidgets import QFileDialog
        path, _ = QFileDialog.getOpenFileName(
            self, "Open Project", "",
            "CircuitUI Files (*.circuit);;All Files (*)",
        )
        if path:
            result = self.app.file_service.load(path)
            if result:
                project, circuit = result
                self.app.project = project
                self.app.circuit = circuit
                self.circuit_scene.circuit = circuit
                self.setWindowTitle(f"CircuitUI — {project.name}")
                self._log_message(f"Loaded: {path}")

    def _on_save_project(self) -> None:
        """处理保存项目操作。"""
        if not self.app.project.is_saved:
            self._on_save_as()
            return
        success = self.app.file_service.save(
            self.app.project, self.app.circuit, self.app.project.path
        )
        if success:
            self.setWindowTitle(f"CircuitUI — {self.app.project.name}")

    def _on_save_as(self) -> None:
        """处理另存为操作。"""
        from PySide6.QtWidgets import QFileDialog
        path, _ = QFileDialog.getSaveFileName(
            self, "Save As", self.app.project.name + ".circuit",
            "CircuitUI Files (*.circuit)",
        )
        if path:
            success = self.app.file_service.save(
                self.app.project, self.app.circuit, path
            )
            if success:
                self.setWindowTitle(f"CircuitUI — {self.app.project.name}")

    def _on_export(self, fmt: str) -> None:
        """处理导出操作。

        Args:
            fmt: 导出格式（"png" / "svg" / "pdf"）
        """
        from PySide6.QtWidgets import QFileDialog
        ext_map = {"png": "*.png", "svg": "*.svg", "pdf": "*.pdf"}
        filter_str = f"{fmt.upper()} Files ({ext_map.get(fmt, '*')})"
        path, _ = QFileDialog.getSaveFileName(
            self, f"Export {fmt.upper()}", f"Circuit.{fmt}", filter_str,
        )
        if path:
            from service.export_service import ExportService
            exporter = ExportService(self.circuit_scene)
            if fmt == "png":
                exporter.export_png(path)
            elif fmt == "svg":
                exporter.export_svg(path)
            elif fmt == "pdf":
                exporter.export_pdf(path)
            self._log_message(f"已导出 {fmt.upper()}: {path}")

    def _on_undo(self) -> None:
        """处理撤销操作。"""
        from command.command_stack import CommandStack
        CommandStack.instance().undo()
        self._update_status("Undo performed")

    def _on_redo(self) -> None:
        """处理重做操作。"""
        from command.command_stack import CommandStack
        CommandStack.instance().redo()
        self._update_status("Redo performed")

    def _on_delete(self) -> None:
        """处理删除选中项操作。"""
        selected = self.circuit_scene.selectedItems()
        if selected:
            comp_ids = [item.model_id for item in selected if hasattr(item, 'model_id') and item.model_id.startswith('comp_')]
            if comp_ids:
                self.app.circuit_service.delete_components(comp_ids)
                # 删除后清除属性面板
                self.property_dock.clear_properties()

    def _on_select_all(self) -> None:
        """处理全选操作。"""
        from PySide6.QtCore import QRectF
        # 不使用 selection_path，改用遍历方式
        for item in self.circuit_scene.items():
            if isinstance(item, __import__('view.items.base_item', fromlist=['BaseCircuitItem']).BaseCircuitItem):
                item.setSelected(True)

    def _on_zoom_in(self) -> None:
        """放大视图。"""
        self.circuit_view.set_zoom_level(self.circuit_view.zoom_level * 1.2)

    def _on_zoom_out(self) -> None:
        """缩小视图。"""
        self.circuit_view.set_zoom_level(self.circuit_view.zoom_level / 1.2)

    def _on_reset_view(self) -> None:
        """重置视图。"""
        self.circuit_view.reset_view()

    def _on_toggle_grid(self, checked: bool) -> None:
        """切换网格可见性。

        Args:
            checked: 是否勾选
        """
        self.circuit_scene.set_grid_visible(checked)

    def _on_toggle_snap(self, checked: bool) -> None:
        """切换网格吸附。

        Args:
            checked: 是否勾选
        """
        from infra.settings import Settings
        Settings().set_snap_to_grid(checked)

    def _on_drc_check(self) -> None:
        """执行 DRC 检查。"""
        from service.validation_service import ValidationService
        validator = ValidationService(self.app.circuit)
        issues = validator.validate_all()
        if issues:
            msg = "\n".join(f"[{i.severity}] {i.message}" for i in issues)
            self._log_message(f"DRC found {len(issues)} issue(s):\n{msg}")
        else:
            self._log_message("DRC check passed, no issues found")

    def _on_select_tool(self) -> None:
        """切换到选择工具。"""
        self._select_action.setChecked(True)
        self._wire_action.setChecked(False)
        self.circuit_view.set_wire_mode(False)
        self._update_status("Select mode")

    def _on_wire_tool(self) -> None:
        """切换到连线工具。"""
        self._wire_action.setChecked(True)
        self._select_action.setChecked(False)
        self.circuit_view.set_wire_mode(True)
        self._update_status("Wire mode — click a pin to start drawing")

    def _on_wire_mode_changed(self, enabled: bool) -> None:
        """连线模式变化回调 — 同步工具栏按钮状态。

        Args:
            enabled: 是否进入连线模式
        """
        # 防止循环触发（程序化设置时不重新发射）
        self._wire_action.blockSignals(True)
        self._select_action.blockSignals(True)

        self._wire_action.setChecked(enabled)
        self._select_action.setChecked(not enabled)

        self._wire_action.blockSignals(False)
        self._select_action.blockSignals(False)

        if enabled:
            self._update_status("Wire mode — click a pin to start drawing")
        else:
            self._update_status("Select mode")

    def _on_about(self) -> None:
        """显示关于对话框。"""
        from ui.dialogs.about_dialog import AboutDialog
        dialog = AboutDialog(self)
        dialog.exec()

    def _on_component_dropped(self, comp_type, x: float, y: float) -> None:
        """处理从元件库拖放元件到画布的操作。

        通过 CircuitService 放置元件，创建视觉图元并加入场景。

        Args:
            comp_type: 被拖放的元件类型
            x: 场景 X 坐标（已吸附到网格）
            y: 场景 Y 坐标（已吸附到网格）
        """
        _mw_logger.info(
            "[NODE-5 Handler] _on_component_dropped called: type=%s, pos=(%.1f, %.1f)",
            comp_type.name if hasattr(comp_type, 'name') else str(comp_type), x, y
        )

        try:
            component = self.app.circuit_service.place_component(comp_type, x, y)
            _mw_logger.info(
                "[NODE-5 Handler] place_component returned: id=%s, type=%s, pins=%d",
                component.id, component.component_type.name, len(component.pins)
            )
        except Exception as e:
            _mw_logger.error("[NODE-5 Handler] place_component EXCEPTION: %s", e, exc_info=True)
            return

        # 创建视觉图元并添加到场景
        from view.items.component_item import ComponentItem
        item = ComponentItem(component=component)

        _mw_logger.info(
            "[NODE-6 Item] ComponentItem created: model_id=%s, pos=(%.1f, %.1f), boundingRect=%s",
            item.model_id,
            item.pos().x(), item.pos().y(),
            item.boundingRect()
        )

        self.circuit_scene.addItem(item)

        _mw_logger.info(
            "[NODE-6 Item] addItem called. scene.itemCount()=%d, scene.items()=%d",
            len(self.circuit_scene.items()) if hasattr(self.circuit_scene, 'items') else '?',
            self.circuit_scene.items().__len__() if hasattr(self.circuit_scene, 'items') else -1
        )

        self._log_message(f"Placed {comp_type.name} at ({int(x)}, {int(y)})")
        self._update_status(f"Placed {comp_type.name}")

        _mw_logger.info("[NODE-7 Done] === PLACEMENT COMPLETE ===")

    def _on_component_requested(self, comp_type) -> None:
        """处理双击放置操作（备用方式，放置到视图中心）。

        当用户双击元件库中的元件时触发，
        将元件放置到当前视图的可见中心位置。

        Args:
            comp_type: 要放置的元件类型
        """
        center = self.circuit_view.mapToScene(
            self.circuit_view.viewport().rect().center()
        )
        self._on_component_dropped(comp_type, center.x(), center.y())

    def _on_zoom_changed(self, zoom_level: float) -> None:
        """缩放变化回调 — 更新状态栏缩放显示。

        Args:
            zoom_level: 新的缩放值
        """
        self.zoom_label.setText(f"{int(zoom_level * 100)}%")

    def _on_item_selection_changed(self, **kwargs) -> None:
        """处理图元选中状态变化 — 更新属性面板。

        当画布上的 BaseCircuitItem 被选中或取消选中时触发，
        查找对应的 ComponentModel 并传递给 PropertyDock 显示。
        多选时显示第一个选中元件的属性。

        Args:
            **kwargs: 事件参数
                item_id: 图元关联的模型 ID（格式: comp_xxxxxxxx）
                selected: 是否被选中（bool）
        """
        item_id = kwargs.get('item_id', '')
        selected = kwargs.get('selected', False)

        if not selected or not item_id:
            self.property_dock.clear_properties()
            return

        # 多选检测：如果已有其他选中项且当前是新增选中，显示多选提示
        current_selected = self.circuit_scene.selectedItems()
        if len(current_selected) > 1:
            self.property_dock._show_multiple_selection(len(current_selected))
            return

        # 通过 circuit 查找对应的 ComponentModel
        component = self.app.circuit.get_component(item_id)
        if component:
            self.property_dock.show_component_properties(component)
        else:
            self.property_dock.clear_properties()

    def _update_status(self, message: str) -> None:
        """更新状态栏文本。

        Args:
            message: 状态消息
        """
        self.status_label.setText(message)

    def _log_message(self, message: str) -> None:
        """向日志面板追加一条消息。

        Args:
            message: 日志内容
        """
        from datetime import datetime
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_panel.append(f"[{timestamp}] {message}")

    def closeEvent(self, event) -> None:
        """窗口关闭事件 — 提示保存未保存的修改。"""
        if self.app.project.modified:
            from PySide6.QtWidgets import QMessageBox
            ret = QMessageBox.question(
                self, "Confirm Exit",
                "There are unsaved changes. Save them?",
                QMessageBox.StandardButton.Save
                | QMessageBox.StandardButton.Discard
                | QMessageBox.StandardButton.Cancel,
            )
            if ret == QMessageBox.StandardButton.Save:
                self._on_save_project()
            elif ret == QMessageBox.StandardButton.Cancel:
                event.ignore()
                return
        event.accept()
