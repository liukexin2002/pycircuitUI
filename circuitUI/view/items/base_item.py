"""
图元基类 — 所有电路图元的公共基类。

定义选中等通用行为和属性，供 ComponentItem、WireItem、PinItem 等继承。
"""

from __future__ import annotations
from PySide6.QtWidgets import QGraphicsItem
from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import QPen, QColor, QPainter, QPainterPath


class BaseCircuitItem(QGraphicsItem):
    """电路图元基类。

    提供所有电路可视元素的公共能力：
    - 选中高亮绘制
    - 悬停效果
    - 统一的包围盒计算接口
    - 关联模型 ID（用于 View-Model 同步）

    Attributes:
        model_id: 对应的数据模型 ID
        _selected: 是否被选中
        _hovered: 鼠标是否悬停
    """

    # 样式常量
    SELECTION_PEN = QPen(QColor("#89b4fa"), 1.5, Qt.PenStyle.DashLine)
    HOVER_BRUSH = QColor(255, 255, 255, 20)

    def __init__(self, parent: QGraphicsItem | None = None) -> None:
        """初始化图元基类。

        Args:
            parent: 父图元（可选）
        """
        super().__init__(parent)
        self.model_id: str = ""
        self._selected = False
        self._hovered = False

        # 启用交互标志
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)
        self.setAcceptHoverEvents(True)

    def set_model_id(self, model_id: str) -> None:
        """设置关联的模型 ID。

        Args:
            model_id: 数据模型的唯一标识符
        """
        self.model_id = model_id

    def paint(self, painter: QPainter, option, widget=None) -> None:
        """基类绘制 — 处理选中和悬停的高亮边框。

        子类应调用 super().paint() 后再绘制自身内容，
        或自行处理选中状态。

        Args:
            painter: Qt 绘制器
            option: 样式选项
            widget: 所属部件
        """
        # 选中时绘制圆角虚线边框
        if self.isSelected():
            painter.setPen(self.SELECTION_PEN)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            rect = self.boundingRect().adjusted(-3, -3, 3, 3)
            path = QPainterPath()
            path.addRoundedRect(rect, 6, 6)
            painter.drawPath(path)

    def hoverEnterEvent(self, event) -> None:
        """鼠标进入图元区域。"""
        self._hovered = True
        self.update()
        super().hoverEnterEvent(event)

    def hoverLeaveEvent(self, event) -> None:
        """鼠标离开图元区域。"""
        self._hovered = False
        self.update()
        super().hoverLeaveEvent(event)

    @property
    def is_hovered(self) -> bool:
        """当前鼠标是否悬停在此图元上。"""
        return self._hovered

    def itemChange(self, change, value):
        """图元属性变更回调 — 同步选中状态到模型。"""
        if change == QGraphicsItem.GraphicsItemChange.ItemSelectedHasChanged:
            self._selected = bool(value)
            # 通过 EventBus 通知选中状态变化
            from infra.event_bus import EventBus
            EventBus.instance().publish(
                "item_selection_changed",
                item_id=self.model_id,
                selected=self._selected,
            )
        return super().itemChange(change, value)
