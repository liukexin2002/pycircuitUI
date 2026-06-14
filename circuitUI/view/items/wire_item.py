"""
连线图元 — 电路中连接引脚的导线视觉表示。

支持贝塞尔曲线和正交折线两种连线模式。
"""

from __future__ import annotations
from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtWidgets import QGraphicsItem
from PySide6.QtGui import QPen, QColor, QPainter, QPainterPath
from view.items.base_item import BaseCircuitItem
from model.wire import WireModel
from model.enums import WireMode
from utils.geometry import bezier_point, orthogonal_points


class WireItem(BaseCircuitItem):
    """连线图元。

    在画布上绘制一条连接两个引脚的导线，
    支持正交折线和贝塞尔曲线两种渲染模式。

    Attributes:
        wire: 关联的连线数据模型
        wire_mode: 当前连线模式（orthogonal / bezier）
        _pen: 连线画笔
        _path: 缓存的绘制路径
    """

    # 样式常量
    NORMAL_PEN = QPen(QColor("#89dceb"), 2)
    SELECTED_PEN = QPen(QColor("#89b4fa"), 3)
    HOVER_PEN = QPen(QColor("#94e2d5"), 2.5)

    def __init__(self, wire: WireModel | None = None, parent=None) -> None:
        """初始化连线图元。

        Args:
            wire: 关联的连线数据模型（可选）
            parent: 父图元
        """
        super().__init__(parent)
        self.wire = wire or WireModel()
        self.wire_mode = WireMode.ORTHOGONAL
        self._pen = QPen(self.NORMAL_PEN)

        if self.wire.id:
            self.model_id = self.wire.id

        # 连线在元件下层
        self.setZValue(5)

        # 不响应移动操作
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, False)

    def boundingRect(self) -> QRectF:
        """返回连线的包围盒。"""
        if not self.wire.points or len(self.wire.points) < 2:
            return QRectF(0, 0, 1, 1)

        xs = [p[0] for p in self.wire.points]
        ys = [p[1] for p in self.wire.points]
        padding = self._pen.widthF() + 2

        return QRectF(
            min(xs) - padding,
            min(ys) - padding,
            max(xs) - min(xs) + padding * 2,
            max(ys) - min(ys) + padding * 2,
        )

    def paint(self, painter: QPainter, option, widget=None) -> None:
        """绘制连线图形。

        Args:
            painter: Qt 绘制器
            option: 样式选项
            widget: 所属部件
        """
        if len(self.wire.points) < 2:
            return

        # 确定画笔样式
        if self.isSelected():
            pen = QPen(self.SELECTED_PEN)
        elif self._hovered:
            pen = QPen(self.HOVER_PEN)
        else:
            pen = QPen(self.NORMAL_PEN)

        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        # 构建绘制路径
        path = self._build_path()
        painter.drawPath(path)

        # 绘制端点圆点
        self._draw_endpoints(painter)

    def _build_path(self) -> QPainterPath:
        """根据当前模式构建绘制路径。

        Returns:
            完整的绘制路径对象
        """
        path = QPainterPath()
        points = self.wire.points

        if len(points) < 2:
            return path

        start = QPointF(points[0][0], points[0][1])

        if self.wire_mode == WireMode.BEZIER and len(points) >= 4:
            # 贝塞尔曲线：使用首尾两点作为端点，中间作为控制点
            path.moveTo(start)
            p1 = QPointF(points[1][0], points[1][1])
            p2 = QPointF(points[-2][0], points[-2][1])
            end = QPointF(points[-1][0], points[-1][1])
            path.cubicTo(p1, p2, end)

        else:
            # 正交折线 / 直线：依次连接所有点
            path.moveTo(start)
            for i in range(1, len(points)):
                path.lineTo(QPointF(points[i][0], points[i][1]))

        return path

    def _draw_endpoints(self, painter: QPainter) -> None:
        """绘制连线两端的小圆点。

        Args:
            painter: Qt 绘制器
        """
        dot_color = QColor("#f9e2af")
        painter.setBrush(QBrush(dot_color))
        painter.setPen(Qt.PenStyle.NoPen)

        radius = 3
        for point in [self.wire.start_point, self.wire.end_point]:
            if point:
                painter.drawEllipse(QPointF(point[0], point[1]), radius, radius)

    def set_wire_mode(self, mode: WireMode) -> None:
        """设置连线渲染模式并刷新显示。

        Args:
            mode: 新的连线模式
        """
        self.wire_mode = mode
        self.prepareGeometryChange()
        self.update()

    def update_from_model(self) -> None:
        """从关联模型更新图元状态。"""
        self.prepareGeometryChange()
        self.update()

    def hoverEnterEvent(self, event) -> None:
        """鼠标进入 — 高亮显示。"""
        super().hoverEnterEvent(event)

    def hoverLeaveEvent(self, event) -> None:
        """鼠标离开 — 恢复正常样式。"""
        super().hoverLeaveEvent(event)
