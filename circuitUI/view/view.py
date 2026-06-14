"""
电路视图 — 画布视口，处理缩放、平移和鼠标交互。

继承 QGraphicsView，作为用户与电路场景交互的主窗口。
"""

from __future__ import annotations
import os
import logging

from PySide6.QtWidgets import QGraphicsView
from PySide6.QtCore import Qt, QPointF, QRectF, Signal
from PySide6.QtGui import QWheelEvent, QMouseEvent, QPainter, QPen, QColor
from PySide6.QtGui import QPainter as _QP
from typing import TYPE_CHECKING
from view.scene import CircuitScene
from infra.event_bus import EventBus

# 复用 ComponentDock 的日志文件（同一链路）
_LOG_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "drag_drop_debug.log")
_view_logger = logging.getLogger("DragDrop.View")
_view_logger.setLevel(logging.DEBUG)
if not _view_logger.handlers:
    _fh = logging.FileHandler(_LOG_FILE, mode='a', encoding='utf-8')
    _fh.setFormatter(logging.Formatter('%(asctime)s.%(msecs)03d [%(name)s] %(message)s', datefmt='%H:%M:%S'))
    _view_logger.addHandler(_fh)


class CircuitView(QGraphicsView):
    """电路画布视图。

    提供以下交互能力：
    - 鼠标滚轮缩放（以光标位置为中心）
    - 中键/右键拖拽平移视图
    - 连线模式：点击引脚拖拽创建连线（含自动吸附和避障路由）
    - 缩放级别限制

    Attributes:
        scene: 关联的电路场景
        _zoom_factor: 当前缩放因子
        _min_zoom: 最小缩放限制
        _max_zoom: 最大缩放限制
        _pan_start: 平移起始点
        _panning: 是否正在平移
        _wire_mode: 是否处于连线模式
        _wire_tool: 连线工具实例
    """

    # 缩放范围
    MIN_ZOOM = 0.1
    MAX_ZOOM = 10.0
    ZOOM_STEP = 1.15

    # 信号：元件从 Dock 面板拖放到画布
    component_dropped = Signal(object, float, float)  # ComponentType, x, y

    # 信号：连线模式切换
    wire_mode_changed = Signal(bool)  # bool: 是否进入连线模式

    def __init__(self, scene: CircuitScene | None = None, parent=None) -> None:
        """初始化电路视图。"""
        super().__init__(scene or CircuitScene(), parent)
        self._zoom_factor = 1.0
        self._pan_start: QPointF = QPointF()
        self._panning = False

        # 连线模式
        self._wire_mode = False
        self._wire_tool = None  # 懒加载

        # 启用拖放接收
        self.setAcceptDrops(True)

        # 视图设置
        self.setRenderHints(
            self.renderHints()
            | _QP.RenderHint.Antialiasing
            | _QP.RenderHint.SmoothPixmapTransform
        )
        self.setDragMode(QGraphicsView.DragMode.NoDrag)
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.FullViewportUpdate)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setBackgroundRole(self.backgroundRole())

    @property
    def wire_mode(self) -> bool:
        """是否处于连线模式。"""
        return self._wire_mode

    def set_wire_mode(self, enabled: bool) -> None:
        """设置连线模式。

        Args:
            enabled: True 进入连线模式，False 退出
        """
        self._wire_mode = enabled
        if enabled:
            self.wire_tool.activate()
        else:
            if self._wire_tool is not None:
                self.wire_tool.deactivate()
        self.wire_mode_changed.emit(enabled)

    @property
    def wire_tool(self):
        """懒加载连线工具实例。"""
        if self._wire_tool is None:
            from view.tools.wire_tool import WireTool
            self._wire_tool = WireTool(self, self.scene())
        return self._wire_tool

    def wheelEvent(self, event: QWheelEvent) -> None:
        """鼠标滚轮事件 — 以光标为中心缩放。

        Args:
            event: 滚轮事件对象
        """
        angle = event.angleDelta().y()
        factor = self.ZOOM_STEP if angle > 0 else 1.0 / self.ZOOM_STEP

        new_zoom = self._zoom_factor * factor
        if self.MIN_ZOOM <= new_zoom <= self.MAX_ZOOM:
            self.scale(factor, factor)
            self._zoom_factor = new_zoom

            # 发布缩放事件
            EventBus.instance().publish("view_zoom_changed", zoom_level=self._zoom_factor)

        event.accept()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        """鼠标按下事件。

        优先级：连线模式 > 平移 > 默认行为
        """
        # 连线模式优先处理
        if self._wire_mode and event.button() == Qt.MouseButton.LeftButton:
            _view_logger.info("[VIEW] wire_mode=True, delegating to wire_tool.mouse_press")
            handled = self.wire_tool.mouse_press(event)
            _view_logger.info("[VIEW] wire_tool.mouse_press returned=%s", handled)
            if handled:
                event.accept()
                return

        # 中键/Shift+左键平移
        if event.button() == Qt.MouseButton.MiddleButton or \
           (event.button() == Qt.MouseButton.LeftButton and event.modifiers() & Qt.KeyboardModifier.ShiftModifier):
            self._panning = True
            self._pan_start = event.position()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()
            return

        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        """鼠标移动事件 — 连线拖拽 / 平移。"""
        # 连线模式下拖拽
        if self._wire_mode:
            if self.wire_tool.mouse_move(event):
                event.accept()
                return

        # 平移
        if self._panning:
            delta = event.position() - self._pan_start
            self.horizontalScrollBar().setValue(
                int(self.horizontalScrollBar().value() - delta.x())
            )
            self.verticalScrollBar().setValue(
                int(self.verticalScrollBar().value() - delta.y())
            )
            self._pan_start = event.position()
            event.accept()
            return

        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        """鼠标释放事件 — 完成连线 / 结束平移。"""
        # 连线模式释放
        if self._wire_mode and event.button() == Qt.MouseButton.LeftButton:
            if self.wire_tool.mouse_release(event):
                event.accept()
                return

        # 结束平移
        if self._panning:
            self._panning = False
            self.setCursor(Qt.CursorShape.ArrowCursor)
            event.accept()
            return

        super().mouseReleaseEvent(event)

    @property
    def zoom_level(self) -> float:
        """获取当前缩放级别。"""
        return self._zoom_factor

    def set_zoom_level(self, level: float) -> None:
        """设置缩放级别。

        Args:
            level: 目标缩放值（会在 min/max 范围内钳制）
        """
        level = max(self.MIN_ZOOM, min(self.MAX_ZOOM, level))
        scale_factor = level / self._zoom_factor
        self.scale(scale_factor, scale_factor)
        self._zoom_factor = level

    def reset_view(self) -> None:
        """重置视图到默认状态（原始大小、居中）。"""
        self.resetTransform()
        self._zoom_factor = 1.0
        self.centerOn(0, 0)

    def fit_all_items(self) -> None:
        """自动调整视图以显示所有图元。"""
        self.fitInView(self.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)

    # ---- 拖放事件处理 ----

    def dragEnterEvent(self, event) -> None:
        """接受从元件库面板发起的元件拖拽。

        Args:
            event: 拖拽进入事件
        """
        has_format = event.mimeData().hasFormat("application/x-circuit-component")
        _view_logger.info(
            "[NODE-3 DragEnter] format=%s, will_accept=%s",
            "x-circuit-component" if has_format else "OTHER",
            has_format
        )
        if has_format:
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event) -> None:
        """跟踪拖拽在画布上的位置。

        Args:
            event: 拖拽移动事件
        """
        if event.mimeData().hasFormat("application/x-circuit-component"):
            scene_pos = self.mapToScene(event.position().toPoint())
            _view_logger.debug(
                "[NODE-3 DragMove] viewport=(%.0f,%.0f) -> scene=(%.0f,%.0f)",
                event.position().x(), event.position().y(),
                scene_pos.x(), scene_pos.y()
            )
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dropEvent(self, event) -> None:
        """处理元件放置到画布上的操作。

        Qt 最佳实践：dropEvent 中仅提取数据并接受事件，
        将所有业务逻辑（坐标转换、信号发射等）通过
        QTimer.singleShot(0, ...) 延迟到事件循环下一帧执行。
        这避免了在 Qt C++ 事件分发回调中执行 Python 代码
        可能导致的静默异常问题。

        Args:
            event: 放置事件
        """
        from PySide6.QtCore import QTimer

        mime = event.mimeData()

        _view_logger.info("[NODE-4 Drop] === DROP EVENT FIRED ===")
        _view_logger.info(
            "[NODE-4 Drop] formats=%s",
            list(mime.formats()) if mime else []
        )

        if not mime.hasFormat("application/x-circuit-component"):
            _view_logger.warning("[NODE-4 Drop] REJECTED — wrong MIME format")
            super().dropEvent(event)
            return

        # 从 MIME 数据中获取元件类型名称
        raw_data = mime.data("application/x-circuit-component")
        type_name = bytes(raw_data).decode()
        _view_logger.info("[NODE-4 Drop] MIME data raw=%s", type_name)

        from model.enums import ComponentType
        try:
            comp_type = ComponentType[type_name]
        except KeyError:
            _view_logger.error("[NODE-4 Drop] ERROR — unknown type: %s", type_name)
            event.ignore()
            return

        _view_logger.info("[NODE-4 Drop] parsed type=%s OK", comp_type.name)

        # ★ 关键：立即接受 drop 事件，让 QDrag.exec() 正常返回
        event.setDropAction(Qt.DropAction.CopyAction)
        event.accept()

        # 捕获当前需要的数据（在 dropEvent 栈帧仍然有效时）
        viewport_pos = event.position()

        _view_logger.info(
            "[NODE-4 Drop] accepted. viewport_pos=(%.1f, %.1f), scheduling deferred work...",
            viewport_pos.x(), viewport_pos.y()
        )

        # ★ 延迟到事件循环下一帧执行所有业务逻辑
        # 这样做的原因：
        # 1. 避免 mapToScene 等操作在 dropEvent 回调栈中异常
        # 2. 确保 QDrag.exec() 在此函数返回后能正确完成
        # 3. 信号发射和 Item 创建在正常的 Qt 事件上下文中执行
        def _deferred_drop_processing():
            """延迟执行的放置逻辑（在 dropEvent 返回后运行）。"""
            try:
                # ★ 关键修复：PySide6 的 mapToScene 不接受 QPointF，
                # 只接受 QPoint 或 (x:int, y:int)，必须用 toPoint() 转换
                scene_pos = self.mapToScene(viewport_pos.toPoint())
                _view_logger.info(
                    "[NODE-4 Deferred] viewport=(%.1f,%.1f) -> scene=(%.1f,%.1f)",
                    viewport_pos.x(), viewport_pos.y(),
                    scene_pos.x(), scene_pos.y()
                )

                # 吸附到网格
                if hasattr(self.scene(), 'snap_point'):
                    snapped = self.scene().snap_point(scene_pos)
                else:
                    snapped = scene_pos

                _view_logger.info(
                    "[NODE-4 Deferred] snapped=(%.1f, %.1f), emitting signal...",
                    snapped.x(), snapped.y()
                )

                # 发射信号，由主窗口处理实际放置逻辑
                self.component_dropped.emit(comp_type, snapped.x(), snapped.y())

                _view_logger.info(
                    "[NODE-4 Deferred] signal emitted -> component_dropped(%s, %.1f, %.1f) ✅",
                    comp_type.name, snapped.x(), snapped.y()
                )

            except Exception as e:
                import traceback
                _view_logger.error(
                    "[NODE-4 Deferred] EXCEPTION in deferred processing: %s\n%s",
                    e, traceback.format_exc(),
                    exc_info=False
                )

        QTimer.singleShot(0, _deferred_drop_processing)
