"""
引脚图元 — 元件上的输入/输出引脚视觉表示。

作为 ComponentItem 的子图元，在引脚偏移位置绘制彩色圆点，
支持悬停放大/发光效果和连接状态变色显示。
"""

from __future__ import annotations
from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtWidgets import QGraphicsItem
from PySide6.QtGui import (QPen, QColor, QPainter,
                            QBrush, QRadialGradient)
from view.items.base_item import BaseCircuitItem
from model.pin import PinModel
from model.enums import PinType


class PinItem(BaseCircuitItem):
    """引脚视觉图元 — 渲染为引脚位置处的彩色小圆点。

    作为 ComponentItem 的子 QGraphicsItem，跟随父元件移动。
    根据引脚方向（输入/输出）使用不同颜色标识，
    悬停时放大并添加发光效果，已连接时变为紫色。

    Attributes:
        pin: 关联的引脚数据模型（PinModel）
        _radius: 当前绘制半径（悬停时变大）
        _base_radius: 基础绘制半径
    """

    # 基础绘制半径
    BASE_RADIUS = 5.0
    HOVER_RADIUS = 7.0

    # Catppuccin Mocha 调色板
    COLOR_INPUT_FILL = QColor("#a6e3a1")       # 输入引脚填充色（绿）
    COLOR_INPUT_BORDER = QColor("#94d82d")      # 输入引脚边框色
    COLOR_OUTPUT_FILL = QColor("#f38ba8")       # 输出引脚填充色（红）
    COLOR_OUTPUT_BORDER = QColor("#eba0ac")     # 输出引脚边框色
    COLOR_CONNECTED = QColor("#cba6f7")         # 已连接状态颜色（紫）

    # 双向引脚备用色
    COLOR_BIDIR_FILL = QColor("#f9e2af")
    COLOR_BIDIR_BORDER = QColor("#dcb26a")

    def __init__(self, pin: PinModel | None = None,
                 parent=None) -> None:
        """初始化引脚图元。

        Args:
            pin: 关联的引脚数据模型（可选）
            parent: 父元件图元（ComponentItem）
        """
        super().__init__(parent)
        self.pin = pin or PinModel()
        self._radius = self.BASE_RADIUS

        if self.pin.id:
            self.model_id = self.pin.id

        # 将图元定位到引脚偏移量处（相对于父元件中心）
        if self.pin.offset:
            self.setPos(self.pin.offset[0], self.pin.offset[1])

        # 引脚不独立移动，随父元件一起移动
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, False)

        # 启用几何变更通知（用于碰撞检测更新）
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges,
                     True)

        # 高 Z 值确保可点击交互
        self.setZValue(20)

    def boundingRect(self) -> QRectF:
        """返回引脚的包围盒矩形。

        返回以引脚位置为中心的 12×12 正方形区域，
        为悬停放大预留足够空间。

        Returns:
            包围盒矩形（中心对齐）
        """
        r = 6.0  # 半径 + 余量
        return QRectF(-r, -r, r * 2, r * 2)

    def paint(self, painter: QPainter, option,
              widget=None) -> None:
        """绘制引脚图形 — 彩色实心圆点。

        绘制规则：
        - 输入引脚：绿色填充 + 绿色边框
        - 输出引脚：红色填充 + 浅红边框
        - 已连接：紫色填充（覆盖方向颜色）
        - 悬停态：半径增大至 7px + 径向渐变发光效果

        Args:
            painter: Qt 绘制器
            option: 样式选项
            widget: 所属部件
        """
        # 先调用基类处理选中框
        super().paint(painter, option, widget)

        # 确定当前绘制半径
        radius = self.HOVER_RADIUS if self._hovered else self.BASE_RADIUS

        # 确定填充色和边框色
        if self.pin.is_connected:
            # 已连接状态统一使用紫色
            fill_color = QColor(self.COLOR_CONNECTED)
            border_color = self.COLOR_CONNECTED.darker(130)
        elif self.pin.direction == PinType.INPUT:
            fill_color = QColor(self.COLOR_INPUT_FILL)
            border_color = QColor(self.COLOR_INPUT_BORDER)
        elif self.pin.direction == PinType.OUTPUT:
            fill_color = QColor(self.COLOR_OUTPUT_FILL)
            border_color = QColor(self.COLOR_OUTPUT_BORDER)
        else:
            # 双向引脚使用黄色系
            fill_color = QColor(self.COLOR_BIDIR_FILL)
            border_color = QColor(self.COLOR_BIDIR_BORDER)

        # 悬停时加亮并添加发光效果
        if self._hovered:
            fill_color = fill_color.lighter(115)

            # 使用径向渐变实现发光效果
            gradient = QRadialGradient(0, 0, radius * 1.8)
            glow_color = QColor(fill_color)
            glow_color.setAlpha(60)  # 外圈半透明发光
            gradient.setColorAt(0.0, fill_color)
            gradient.setColorAt(0.55, fill_color)
            gradient.setColorAt(1.0, glow_color)
            painter.setBrush(QBrush(gradient))
        else:
            painter.setBrush(QBrush(fill_color))

        # 绘制边框和填充圆
        pen = QPen(border_color, 1.2)
        painter.setPen(pen)
        painter.drawEllipse(QPointF(0, 0), radius, radius)

    def hoverEnterEvent(self, event) -> None:
        """鼠标进入引脚区域 — 放大并重绘。

        将绘制半径从 5px 增大到 7px，
        触发重绘以显示发光效果。

        Args:
            event: 鼠标进入事件
        """
        self._hovered = True
        self.update()
        super().hoverEnterEvent(event)

    def hoverLeaveEvent(self, event) -> None:
        """鼠标离开引脚区域 — 恢复原始大小。

        将绘制半径恢复为 5px 并重绘。

        Args:
            event: 鼠标离开事件
        """
        self._hovered = False
        self.update()
        super().hoverLeaveEvent(event)

    @property
    def pin_type(self) -> PinType:
        """获取此引脚的方向类型。

        Returns:
            引脚方向枚举值（INPUT / OUTPUT / BIDIR）
        """
        return self.pin.direction

    @property
    def is_connectable(self) -> bool:
        """检查此引脚是否可以接受新的连线连接。

        输出引脚只能有一条连线，若已连接则返回 False。
        输入引脚允许多条连线。

        Returns:
            是否可连接新线
        """
        if self.pin.is_output and self.pin.is_connected:
            return False
        return True

    def get_scene_position(self) -> QPointF:
        """获取引脚在场景坐标系中的绝对位置。

        通过 scenePos() 获取考虑父元件变换后的世界坐标。

        Returns:
            场景坐标系中的绝对位置点
        """
        return self.scenePos()

    def update_from_model(self) -> None:
        """从关联的引脚数据模型同步更新视觉状态。

        当引脚的连接状态或属性发生变化时调用，
        触发重绘以反映最新状态。
        """
        self.update()
