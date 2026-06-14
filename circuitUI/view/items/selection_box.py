"""
框选矩形 — 鼠标拖拽时的区域选择框。

用于多选操作时显示当前选择范围。
"""

from __future__ import annotations
from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QPen, QColor, QPainter, QBrush
from PySide6.QtWidgets import QGraphicsRectItem


class SelectionBox(QGraphicsRectItem):
    """框选矩形图元。

    在用户按下鼠标并拖拽时显示一个半透明矩形，
    用于指示当前框选范围。

    Attributes:
        _start_point: 框选起始点（场景坐标）
    """

    # 样式常量
    BORDER_PEN = QPen(QColor("#89b4fa"), 1, Qt.PenStyle.DashLine)
    FILL_BRUSH = QBrush(QColor(137, 180, 250, 30))

    def __init__(self, start_point=None, parent=None) -> None:
        """初始化框选矩形。

        Args:
            start_point: 框选起始点 (QPointF)
            parent: 父图元
        """
        super().__init__(parent)

        self._start_point = start_point or QPointF(0, 0)
        self.setRect(QRectF(self._start_point, self._start_point))

        # 样式设置
        self.setPen(self.BORDER_PEN)
        self.setBrush(self.FILL_BRUSH)

        # 不参与碰撞检测和选中
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, False)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, False)
        self.setZValue(-10)  # 在所有元素之下

    def update_endpoint(self, end_point: QPointF) -> None:
        """更新框选终点，重绘矩形范围。

        Args:
            end_point: 当前鼠标位置（场景坐标）
        """
        rect = QRectF(self._start_point, end_point).normalized()
        self.setRect(rect)

    def get_selection_rect(self) -> QRectF:
        """获取当前框选的矩形区域（场景坐标）。

        Returns:
            规范化的矩形区域
        """
        return self.rect().normalized()

    def set_start_point(self, point: QPointF) -> None:
        """设置新的框选起点。

        Args:
            point: 起始场景坐标
        """
        self._start_point = point
