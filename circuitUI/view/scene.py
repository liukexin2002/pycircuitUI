"""
电路场景 — 管理所有图元、网格背景、坐标系统。

继承 QGraphicsScene，作为电路画布的数据容器和渲染根节点。
"""

from __future__ import annotations
from PySide6.QtWidgets import QGraphicsScene
from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import QPen, QBrush, QColor, QFont, QPainterPath
from typing import Optional, List
from model.circuit import CircuitModel
from infra.settings import Settings
from utils.geometry import snap_to_grid


class CircuitScene(QGraphicsScene):
    """电路图形场景。

    管理电路画布上的所有可视元素（元件、连线、引脚等），
    负责绘制网格背景、处理场景级事件、维护坐标系。

    Attributes:
        circuit: 关联的电路数据模型
        settings: 应用配置引用
        grid_size: 当前网格大小（像素）
        grid_visible: 网格是否可见
        router: 正交避障路由服务实例
        _grid_item: 网格背景图元
    """

    def __init__(self, circuit: CircuitModel | None = None, parent=None) -> None:
        """初始化电路场景。"""
        super().__init__(parent)
        self.circuit = circuit or CircuitModel()
        self.settings = Settings()
        self.grid_size: int = self.settings.get_grid_size()
        self.grid_visible: bool = self.settings.get_grid_visible()

        # 路由服务（延迟导入避免循环依赖）
        self._router = None

        # 设置场景范围
        self.setSceneRect(-2000, -1500, 4000, 3000)

        # 背景颜色
        self.setBackgroundBrush(QColor("#1e1e2e"))

    @property
    def router(self):
        """懒加载路由服务实例。"""
        if self._router is None:
            from service.routing_service import RoutingService
            self._router = RoutingService(buffer=8.0)
        return self._router

    def sync_router_from_scene(self) -> None:
        """从场景中所有元件图元同步障碍物到路由器。

        在布线/重布线前调用，确保路由器知道当前所有元件位置。
        """
        component_items = []
        for item in self.items():
            if hasattr(item, 'component') and hasattr(item, 'boundingRect'):
                try:
                    comp = item.component
                    br = item.boundingRect()
                    pos = item.scenePos()
                    component_items.append(item)
                except Exception:
                    continue
        self.router.sync_from_scene(component_items)

    def get_obstacle_rects(self) -> List[tuple]:
        """获取当前场景中所有元件的障碍物矩形列表。

        Returns:
            [(x, y, w, h), ...] 场景坐标矩形列表
        """
        rects = []
        for item in self.items():
            if hasattr(item, 'component') and hasattr(item, 'boundingRect'):
                try:
                    br = item.boundingRect()
                    pos = item.scenePos()
                    rects.append((
                        pos.x() + br.x(),
                        pos.y() + br.y(),
                        br.width(),
                        br.height(),
                    ))
                except Exception:
                    continue
        return rects

    def drawBackground(self, painter, rect: QRectF) -> None:
        """绘制场景背景和网格。

        Args:
            painter: Qt 绘制器
            rect: 需要重绘的区域
        """
        super().drawBackground(painter, rect)

        if not self.grid_visible:
            return

        # 绘制网格线
        pen = QPen(QColor("#313244"), 0.5)
        painter.setPen(pen)

        left = int(rect.left()) - (int(rect.left()) % self.grid_size)
        top = int(rect.top()) - (int(rect.top()) % self.grid_size)

        # 次网格线
        for x in range(left, int(rect.right()) + 1, self.grid_size):
            painter.drawLine(x, int(rect.top()), x, int(rect.bottom()))

        for y in range(top, int(rect.bottom()) + 1, self.grid_size):
            painter.drawLine(int(rect.left()), y, int(rect.right()), y)

        # 原点十字标记
        origin_pen = QPen(QColor("#89b4fa"), 1.5)
        painter.setPen(origin_pen)
        painter.drawLine(0, int(rect.top()), 0, int(rect.bottom()))
        painter.drawLine(int(rect.left()), 0, int(rect.right()), 0)

    def set_grid_size(self, size: int) -> None:
        """设置网格大小并刷新显示。

        Args:
            size: 新的网格像素值
        """
        self.grid_size = size
        self.settings.set_grid_size(size)
        self.update()

    def set_grid_visible(self, visible: bool) -> None:
        """切换网格可见性。

        Args:
            visible: 是否显示网格
        """
        self.grid_visible = visible
        self.settings.set_grid_visible(visible)
        self.update()

    def snap_point(self, point: QPointF) -> QPointF:
        """将场景坐标吸附到网格。

        Args:
            point: 原始场景坐标

        Returns:
            吸附后的坐标
        """
        if self.settings.get_snap_to_grid():
            snapped = snap_to_grid((point.x(), point.y()), self.grid_size)
            return QPointF(snapped[0], snapped[1])
        return point

    def clear_circuit_items(self) -> None:
        """清除场景中所有电路相关图元（保留背景）。"""
        # 只移除自定义的电路图元类型，不清理全部
        items_to_remove = []
        for item in self.items():
            if hasattr(item, 'model_id'):
                items_to_remove.append(item)
        for item in items_to_remove:
            self.removeItem(item)
