"""
连线交互工具 — 处理引脚点击、拖拽连线、自动吸附和预览。

使用方式：
  1. 进入连线模式（CircuitView.set_wire_mode(True)）
  2. 点击一个引脚开始连线
  3. 拖拽鼠标，实时显示带避障路由的预览线
  4. 靠近另一个引脚时自动吸附（高亮提示）
  5. 释放鼠标完成连线创建

核心功能：
  - Pin 自动吸附（snap radius 内的引脚自动对齐）
  - 实时路由预览（拖拽时动态计算避障路径）
  - 引脚有效性检查（输出引脚不允许多连）
"""

from __future__ import annotations
import math
import time
from typing import Optional, Tuple, TYPE_CHECKING
from PySide6.QtCore import Qt, QPointF, QRectF, QLineF
from PySide6.QtGui import (QPen, QColor, QPainter, QPainterPath,
                            QBrush)
from PySide6.QtWidgets import QGraphicsItem

if TYPE_CHECKING:
    from view.scene import CircuitScene
    from view.items.pin_item import PinItem
    from view.items.wire_item import WireItem


# ---------------------------------------------------------------------------
# 常量
# ---------------------------------------------------------------------------

# 引脚吸附半径（像素）— 鼠标在此范围内自动吸附到引脚
SNAP_RADIUS = 15.0

# 路由计算节流间隔（毫秒）— 避免鼠标移动时过度频繁重建可见性图
_ROUTE_THROTTLE_MS = 30

# 预览线样式
PREVIEW_PEN = QPen(QColor("#89dceb"), 2.0, Qt.PenStyle.DashLine)
SNAP_HIGHLIGHT_PEN = QPen(QColor("#f9e2af"), 2.5)
SNAP_HIGHLIGHT_BRUSH = QBrush(QColor("#f9e2af"))


# ---------------------------------------------------------------------------
# 辅助函数
# ---------------------------------------------------------------------------

def _collect_all_pin_items(scene: "CircuitScene") -> list:
    """递归收集场景中所有 PinItem（包括子图元）。

    Qt 的 scene.items() 默认只返回顶层图元，
    但 PinItem 是 ComponentItem 的子图元（parent=self），
    所以必须递归遍历 childItems() 才能找到它们。
    """
    from view.items.pin_item import PinItem as _PI
    all_pins = []

    for item in scene.items():
        # 检查顶层图元本身是否是 PinItem
        if isinstance(item, _PI):
            all_pins.append(item)
        # 递归检查子图元
        for child in item.childItems():
            if isinstance(child, _PI):
                all_pins.append(child)
            # 再深一层（通常不需要，但保险起见）
            for grandchild in child.childItems():
                if isinstance(grandchild, _PI):
                    all_pins.append(grandchild)

    return all_pins


def find_nearest_pin(scene_pos: QPointF, scene: "CircuitScene",
                     exclude_pin: "PinItem" = None) -> Optional[Tuple["PinItem", float]]:
    """在场景中查找距离给定点最近的引脚（含子图元）。

    Args:
        scene_pos: 场景坐标点（通常是鼠标位置）
        scene: 电路场景
        exclude_pin: 排除的引脚（起点引脚，避免自己吸附自己）

    Returns:
        (PinItem, distance) 元组，或 None（范围内无引脚）
    """
    best_pin = None
    best_dist = float("inf")

    for item in _collect_all_pin_items(scene):
        if item is exclude_pin:
            continue

        pin_scene_pos = item.get_scene_position()
        dx = pin_scene_pos.x() - scene_pos.x()
        dy = pin_scene_pos.y() - scene_pos.y()
        dist = math.sqrt(dx * dx + dy * dy)

        if dist < SNAP_RADIUS and dist < best_dist:
            best_pin = item
            best_dist = dist

    if best_pin is not None:
        return (best_pin, best_dist)
    return None


def get_all_pins(scene: "CircuitScene") -> list:
    """获取场景中所有 PinItem 的列表（含子图元）。"""
    return _collect_all_pin_items(scene)


def snap_to_pin(pos: QPointF, scene: "CircuitScene",
                exclude_pin: "PinItem" = None) -> Tuple[QPointF, Optional["PinItem"]]:
    """将坐标吸附到最近引脚。

    Args:
        pos: 原始坐标
        scene: 电路场景
        exclude_pin: 排除的引脚

    Returns:
        (吸附后坐标, 吸附到的 PinItem 或 None)
    """
    result = find_nearest_pin(pos, scene, exclude_pin)
    if result is not None:
        pin, _dist = result
        return (pin.get_scene_position(), pin)
    return (pos, None)


# ---------------------------------------------------------------------------
# 连线预览图元
# ---------------------------------------------------------------------------

class WirePreviewItem(QGraphicsItem):
    """连线预览 — 拖拽过程中显示的临时路径。

    绘制从起点到当前鼠标位置的预览线，
    支持正交折线路径并实时更新。
    """

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._start: QPointF = QPointF()
        self._end: QPointF = QPointF()
        self._path_points: list = []  # 路径点列表 [(x,y), ...]
        self._snapped_pin = None  # 当前吸附到的目标引脚
        self.setZValue(100)  # 最顶层显示

    @property
    def start(self) -> QPointF:
        return self._start

    @start.setter
    def start(self, val: QPointF) -> None:
        self._start = val
        self.update()

    @property
    def end(self) -> QPointF:
        return self._end

    @end.setter
    def end(self, val: QPointF) -> None:
        self._end = val
        self.update()

    @property
    def path_points(self) -> list:
        return self._path_points

    @path_points.setter
    def path_points(self, pts: list) -> None:
        self._path_points = pts
        # 更新包围盒
        self.prepareGeometryChange()
        self.update()

    @property
    def snapped_pin(self):
        return self._snapped_pin

    @snapped_pin.setter
    def snapped_pin(self, pin) -> None:
        self._snapped_pin = pin
        self.update()

    def boundingRect(self) -> QRectF:
        """返回预览线的包围盒。"""
        if not self._path_points or len(self._path_points) < 2:
            padding = 10.0
            all_pts = [self._start, self._end]
        else:
            all_pts = [QPointF(p[0], p[1]) for p in self._path_points]
            all_pts.extend([self._start, self._end])

        xs = [p.x() for p in all_pts]
        ys = [p.y() for p in all_pts]
        padding = 10.0
        return QRectF(
            min(xs) - padding,
            min(ys) - padding,
            max(xs) - min(xs) + padding * 2,
            max(ys) - min(ys) + padding * 2,
        )

    def paint(self, painter: QPainter, option, widget=None) -> None:
        """绘制预览线。"""
        # 绘制路径
        pen = QPen(PREVIEW_PEN)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        path = QPainterPath()
        if len(self._path_points) >= 2:
            path.moveTo(QPointF(self._path_points[0][0], self._path_points[0][1]))
            for i in range(1, len(self._path_points)):
                path.lineTo(QPointF(self._path_points[i][0], self._path_points[i][1]))
        elif not self._start.isNull():
            path.moveTo(self._start)
            path.lineTo(self._end)

        painter.drawPath(path)

        # 如果吸附到了引脚，在目标位置画一个高亮圆圈
        if self._snapped_pin is not None:
            sp = self._snapped_pin.get_scene_position()
            painter.setPen(SNAP_HIGHLIGHT_PEN)
            painter.setBrush(SNAP_HIGHLIGHT_BRUSH)
            painter.drawEllipse(sp, 8.0, 8.0)


# ---------------------------------------------------------------------------
# 核心连线工具
# ---------------------------------------------------------------------------

class WireTool:
    """连线交互工具。

    管理连线模式下的完整交互生命周期：
    状态机：IDLE → DRAGGING → (完成/取消) → IDLE

    Usage::

        tool = WireTool(view, scene)
        view.set_wire_mode(True)   # 启用连线模式
        # ... 用户交互由工具自动处理 ...
        view.set_wire_mode(False)  # 退出连线模式
    """

    def __init__(self, view, scene: "CircuitScene") -> None:
        """
        Args:
            view: CircuitView 实例
            scene: CircuitScene 实例
        """
        self.view = view
        self.scene = scene

        # 状态
        self._active: bool = False
        self._dragging: bool = False
        self._start_pin: Optional["PinItem"] = None
        self._start_pos: QPointF = QPointF()
        self._preview: Optional[WirePreviewItem] = None
        self._current_end_pos: QPointF = QPointF()
        self._snapped_target_pin: Optional["PinItem"] = None

        # 路由节流：记录上次路由计算时间
        self._last_route_time_ms: float = 0.0

    @property
    def is_active(self) -> bool:
        """工具是否处于激活状态。"""
        return self._active

    @property
    def is_dragging(self) -> bool:
        """是否正在拖拽连线。"""
        return self._dragging

    def activate(self) -> None:
        """激活连线工具。"""
        self._active = True
        self.view.setCursor(Qt.CursorShape.CrossCursor)

    def deactivate(self) -> None:
        """停用连线工具，清理所有状态。"""
        self._cancel_dragging()
        self._active = False
        self.view.setCursor(Qt.CursorShape.ArrowCursor)

    # ---- 事件处理 ----

    def mouse_press(self, event) -> bool:
        """处理鼠标按下事件。

        Returns:
            是否消费了该事件（True=已处理，不再传递）
        """
        if not self._active:
            print(f"[DEBUG-WIRE] mouse_press: _active=False, 忽略")
            return False

        if event.button() != Qt.MouseButton.LeftButton:
            return False

        scene_pos = self.view.mapToScene(event.position().toPoint())
        print(f"[DEBUG-WIRE] mouse_press: scene_pos=({scene_pos.x():.1f}, {scene_pos.y():.1f})")

        # 检查是否点击了某个引脚
        clicked_pin = self._pin_at(scene_pos)
        print(f"[DEBUG-WIRE] mouse_press: clicked_pin={clicked_pin}")

        if clicked_pin is not None:
            # 检查引脚是否可连接
            if not clicked_pin.is_connectable:
                print(f"[DEBUG-WIRE] mouse_press: 引脚不可连接 is_connectable={clicked_pin.is_connectable}")
                return False  # 不允许连接（如已连接的输出引脚）

            print(f"[DEBUG-WIRE] mouse_press: → _start_drag")
            self._start_drag(clicked_pin, scene_pos)
            return True

        # 点击空白区域 → 取消当前操作
        if self._dragging:
            self._cancel_dragging()
            return True

        print(f"[DEBUG-WIRE] mouse_press: 未点击引脚，返回 False")
        return False

    def mouse_move(self, event) -> bool:
        """处理鼠标移动事件。

        Returns:
            是否消费了该事件
        """
        if not self._active:
            return False

        if not self._dragging:
            return False

        scene_pos = self.view.mapToScene(event.position().toPoint())
        self._update_drag(scene_pos)
        return True

    def mouse_release(self, event) -> bool:
        """处理鼠标释放事件。

        Returns:
            是否消费了该事件
        """
        if not self._active:
            return False

        if event.button() != Qt.MouseButton.LeftButton:
            return False

        if not self._dragging:
            return False

        scene_pos = self.view.mapToScene(event.position().toPoint())
        self._finish_drag(scene_pos)
        return True

    # ---- 内部状态方法 ----

    def _pin_at(self, scene_pos: QPointF) -> Optional["PinItem"]:
        """检测指定场景坐标处是否有引脚（含子图元）。"""
        from view.items.pin_item import PinItem as _PI

        # 递归收集所有 PinItem
        all_pins = _collect_all_pin_items(self.scene)
        print(f"[DEBUG-WIRE] _pin_at: scene_pos=({scene_pos.x():.1f}, {scene_pos.y():.1f}), 找到 {len(all_pins)} 个引脚")

        # 找到距离最近的且在搜索范围内的引脚
        best_pin = None
        best_dist = float("inf")
        search_radius = 12.0

        for pin in all_pins:
            pin_pos = pin.get_scene_position()
            dx = abs(pin_pos.x() - scene_pos.x())
            dy = abs(pin_pos.y() - scene_pos.y())
            dist = math.sqrt(dx * dx + dy * dy)
            print(f"[DEBUG-WIRE] _pin_at:   pin@({pin_pos.x():.1f},{pin_pos.y():.1f}) dist={dist:.1f}")
            if dx <= search_radius and dy <= search_radius:
                if dist < best_dist:
                    best_dist = dist
                    best_pin = pin

        print(f"[DEBUG-WIRE] _pin_at: 结果={best_pin}, best_dist={best_dist:.1f}")
        return best_pin

    def _start_drag(self, start_pin: "PinItem", scene_pos: QPointF) -> None:
        """开始拖拽连线。

        Args:
            start_pin: 起点引脚
            scene_pos: 鼠标按下时的场景坐标
        """
        self._dragging = True
        self._start_pin = start_pin
        self._start_pos = start_pin.get_scene_position()
        self._current_end_pos = scene_pos
        self._snapped_target_pin = None

        # 创建预览图元
        self._preview = WirePreviewItem()
        self._preview.start = self._start_pos
        self._preview.end = scene_pos
        self.scene.addItem(self._preview)

        # 初始路由预览
        self._route_and_update_preview(scene_pos)

    def _update_drag(self, scene_pos: QPointF) -> None:
        """更新拖拽过程中的预览。

        Args:
            scene_pos: 当前鼠标场景坐标
        """
        self._current_end_pos = scene_pos

        # 尝试吸附到附近引脚
        snapped_pos, snapped_pin = snap_to_pin(
            scene_pos, self.scene, exclude_pin=self._start_pin
        )
        self._snapped_target_pin = snapped_pin

        if snapped_pin is not None:
            self._current_end_pos = snapped_pos

        # 更新预览
        if self._preview:
            self._preview.end = self._current_end_pos
            self._preview.snapped_pin = snapped_pin
            self._route_and_update_preview(self._current_end_pos)

    def _finish_drag(self, scene_pos: QPointF) -> None:
        """完成拖拽，创建或取消连线。

        P1 修复：连线完成后完全释放所有状态。
        P2 改善：通过状态栏反馈操作结果。

        Args:
            scene_pos: 释放时的场景坐标
        """
        target_pin = self._snapped_target_pin

        # 移除预览
        if self._preview:
            self.scene.removeItem(self._preview)
            self._preview = None

        # 判断是否有效完成
        if target_pin is not None and target_pin != self._start_pin:
            # 检查目标引脚是否可连接
            if target_pin.is_connectable:
                self._create_wire(target_pin)
                # P2: 成功提示（在 _create_wire 内部处理）
            else:
                # P2: 目标引脚不可连接
                self._show_status("目标引脚已占用，无法连线")
        else:
            # 未吸附到引脚 — 静默取消即可，不干扰用户
            pass

        # ★ P1: 完整状态重置（释放所有引用）
        self._dragging = False
        self._start_pin = None
        self._start_pos = QPointF()
        self._snapped_target_pin = None
        self._current_end_pos = QPointF()
        self._last_route_time_ms = 0.0

    def _cancel_dragging(self) -> None:
        """取消当前拖拽操作。

        P1 修复：完整清理所有状态，避免残留。
        """
        if self._preview:
            self.scene.removeItem(self._preview)
            self._preview = None
        # ★ P1: 完整重置
        self._dragging = False
        self._start_pin = None
        self._start_pos = QPointF()
        self._snapped_target_pin = None
        self._current_end_pos = QPointF()
        self._last_route_time_ms = 0.0

    def _route_and_update_preview(self, end_pos: QPointF) -> None:
        """计算路由路径并更新预览线。

        P0 修复：路由前先将场景中的元件注册为障碍物。
        P4 优化：节流控制，避免鼠标移动时过度频繁重建可见性图。
        """
        if self._preview is None:
            return

        # P4: 节流 — 限制路由计算频率
        now_ms = time.monotonic() * 1000
        if now_ms - self._last_route_time_ms < _ROUTE_THROTTLE_MS:
            # 节流期间只做简单的 L 型预览（不重建可见性图）
            start = (self._start_pos.x(), self._start_pos.y())
            end = (end_pos.x(), end_pos.y())
            sx, sy = start
            ex, ey = end
            if abs(sy - ey) < 1:
                pts = [start, end]
            elif abs(sx - ex) < 1:
                pts = [start, end]
            else:
                pts = [start, (ex, sy), end]
            self._preview.path_points = pts
            return

        self._last_route_time_ms = now_ms

        start = (self._start_pos.x(), self._start_pos.y())
        end = (end_pos.x(), end_pos.y())

        try:
            router = self.scene.router

            # ★ P0 关键修复：将场景中所有元件注册为路由器障碍物
            obstacles = self.scene.get_obstacle_rects()
            router.clear_obstacles()
            for idx, rect in enumerate(obstacles):
                router.add_obstacle(f"obs_{idx}", rect)

            result = router.route(start, end, smooth=True)
            if result.success and len(result.points) >= 2:
                self._preview.path_points = result.points
            else:
                # fallback: L 型
                from utils.geometry import orthogonal_points
                pts = orthogonal_points(start, end, obstacles=obstacles)
                self._preview.path_points = pts
        except Exception:
            # 路由异常时用简单 L 型
            from utils.geometry import orthogonal_points
            obs = self.scene.get_obstacle_rects()
            pts = orthogonal_points(start, end, obstacles=obs)
            self._preview.path_points = pts

    def _create_wire(self, end_pin: "PinItem") -> None:
        """创建最终的连线。

        P0 修复：路由前同步场景障碍物到路由器。
        P2 改善：创建成功后通过状态栏反馈。

        Args:
            end_pin: 目标引脚
        """
        import uuid
        from model.wire import WireModel
        from view.items.wire_item import WireItem
        from command.commands.connect_wire import ConnectWireCommand

        start = (self._start_pos.x(), self._start_pos.y())
        end_pos = end_pin.get_scene_position()
        end = (end_pos.x(), end_pos.y())

        # ★ P0 关键修复：将场景中所有元件注册为路由器障碍物后再计算路径
        try:
            router = self.scene.router
            obstacles = self.scene.get_obstacle_rects()
            router.clear_obstacles()
            for idx, rect in enumerate(obstacles):
                router.add_obstacle(f"obs_{idx}", rect)

            result = router.route(start, end, smooth=True)
            if result.success and len(result.points) >= 2:
                route_points = result.points
            else:
                from utils.geometry import orthogonal_points
                route_points = orthogonal_points(start, end, obstacles=obstacles)
        except Exception:
            from utils.geometry import orthogonal_points
            obs = self.scene.get_obstacle_rects()
            route_points = orthogonal_points(start, end, obstacles=obs)

        # 创建 WireModel（只传实际存在的字段）
        wire_id = f"wire_{uuid.uuid4().hex[:8]}"
        wire_model = WireModel(
            id=wire_id,
            points=route_points,
        )

        # 通过命令栈执行（支持 Undo）
        circuit = self.scene.circuit
        cmd = ConnectWireCommand(circuit, wire_model)
        from command.command_stack import CommandStack
        CommandStack.instance().push(cmd)

        # 创建 WireItem 并添加到场景
        wire_item = WireItem(wire=wire_model)
        self.scene.addItem(wire_item)

        # 更新引脚连接状态
        if self._start_pin:
            self._start_pin.pin.connect(wire_id)
            self._start_pin.pin.is_connected = True
            self._start_pin.update()
        end_pin.pin.connect(wire_id)
        end_pin.pin.is_connected = True
        end_pin.update()

        # P2: 状态栏反馈
        self._show_status(f"连线已创建: {wire_id} ({len(route_points)} 个路径点)")

        # 发布连线创建事件
        from infra.event_bus import EventBus
        EventBus.instance().publish("wire_created", wire=wire_model)

    def _show_status(self, message: str) -> None:
        """通过主窗口状态栏显示操作反馈。

        Args:
            message: 要显示的消息文本
        """
        try:
            main_win = self.view.window()
            if main_win and hasattr(main_win, 'statusBar'):
                main_win.statusBar().showMessage(message, 3000)  # 显示 3 秒
        except Exception:
            pass  # 状态栏不可用时静默忽略

    def __repr__(self) -> str:
        status = "ACTIVE" if self._active else "INACTIVE"
        drag = "DRAGGING" if self._dragging else "idle"
        return f"WireTool({status}, {drag})"
