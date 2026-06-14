"""
元件图元 — 电路元件的视觉表示。

将 ComponentModel 渲染为 IEC 标准电路符号，无背景矩形，
仅绘制符号线条在透明背景上，并在引脚位置显示标记圆点。
"""

from __future__ import annotations
from PySide6.QtCore import Qt, QRectF, QPointF, QSizeF
from PySide6.QtGui import (QPen, QBrush, QColor, QPainter,
                            QPainterPath, QFont)
from view.items.base_item import BaseCircuitItem
from model.component import ComponentModel
from model.enums import ComponentType


class ComponentItem(BaseCircuitItem):
    """元件图元。

    在画布上绘制一个电路元件的 IEC 标准可视化符号（电阻锯齿、电容平行线、电感线圈等），
    无背景矩形，仅绘制符号线条。同时管理其引脚子图元的创建与布局。

    Attributes:
        component: 关联的元件数据模型
        _pin_items: 引脚图元列表
        _symbol_sizes: 各类型元件默认符号尺寸映射
    """

    # 各类型元件默认包围盒尺寸（宽, 高）
    _SYMBOL_SIZES: dict[ComponentType, tuple[float, float]] = {
        ComponentType.RESISTOR: (80.0, 40.0),
        ComponentType.CAPACITOR: (60.0, 40.0),
        ComponentType.INDUCTOR: (90.0, 40.0),
        ComponentType.GROUND: (30.0, 20.0),
        ComponentType.VCC: (30.0, 24.0),
    }

    # Catppuccin Mocha 调色板
    COLOR_BLUE = QColor("#89b4fa")       # 符号线条颜色
    COLOR_RED = QColor("#f38ba8")         # 输出/电源颜色
    COLOR_GREEN = QColor("#a6e3a1")      # 输入引脚颜色
    COLOR_TEXT = QColor("#cdd6f4")        # 文字标签颜色

    # 引脚标记颜色
    PIN_INPUT_FILL = QColor("#a6e3a1")
    PIN_INPUT_BORDER = QColor("#94d82d")
    PIN_OUTPUT_FILL = QColor("#f38ba8")
    PIN_OUTPUT_BORDER = QColor("#eba0ac")

    def __init__(self, component: ComponentModel | None = None,
                 parent=None) -> None:
        """初始化元件图元。

        Args:
            component: 关联的元件模型（可选）
            parent: 父图元
        """
        super().__init__(parent)
        self.component = component or ComponentModel()
        self._pin_items: list = []
        self.setPos(self.component.position[0],
                    self.component.position[1])
        if self.component.id:
            self.model_id = self.component.id

        # 设置 Z 值（元件在连线之上）
        self.setZValue(10)

        # 为每个引脚模型创建 PinItem 子图元（可交互的引脚）
        self._create_pin_items()

    def _create_pin_items(self) -> None:
        """为元件模型中的每个引脚创建 PinItem 子图元。

        PinItem 作为 ComponentItem 的子图元，
        自动跟随父元件移动，并支持独立的鼠标交互（悬停、点击）。
        """
        from view.items.pin_item import PinItem

        for pin_model in self.component.pins:
            pin_item = PinItem(pin=pin_model, parent=self)
            self._pin_items.append(pin_item)

    def _get_symbol_size(self) -> QSizeF:
        """获取当前元件类型的符号尺寸。

        优先读取模型中的 symbol_size 属性，否则使用默认值。

        Returns:
            元件符号的包围盒尺寸
        """
        comp_type = self.component.component_type
        # 尝试从模型属性中获取自定义尺寸
        custom_size = self.component.get_property("symbol_size")
        if custom_size and isinstance(custom_size, (tuple, list)) \
                and len(custom_size) == 2:
            return QSizeF(float(custom_size[0]), float(custom_size[1]))
        # 使用默认尺寸
        default = self._SYMBOL_SIZES.get(comp_type, (60.0, 40.0))
        return QSizeF(default[0], default[1])

    def boundingRect(self) -> QRectF:
        """返回元件的包围盒矩形。

        根据元件类型动态计算包围盒大小。
        """
        size = self._get_symbol_size()
        return QRectF(-size.width() / 2,
                      -size.height() / 2,
                      size.width(),
                      size.height())

    def paint(self, painter: QPainter, option, widget=None) -> None:
        """绘制元件图形。

        绘制流程：
        1. 先调用基类绘制选中框（圆角虚线）
        2. 绘制 IEC 标准电路符号（无背景矩形）
        3. 在每个引脚位置绘制标记圆点

        Args:
            painter: Qt 绘制器
            option: 样式选项
            widget: 所属部件
        """
        # 基类选中框绘制
        super().paint(painter, option, widget)

        rect = self.boundingRect()
        cx, cy = rect.center().x(), rect.center().y()

        # 绘制元件类型特定的 IEC 符号（透明背景，无矩形底色）
        self._draw_symbol(painter, cx, cy)

        # 在引脚位置绘制标记圆点
        self._draw_pin_markers(painter)

    def _draw_symbol(self, painter: QPainter,
                     cx: float, cy: float) -> None:
        """根据元件类型绘制 IEC 标准电路符号。

        所有符号均不包含背景矩形，仅绘制线条和文字标签。

        Args:
            painter: Qt 绘制器
            cx: 元件中心 X 坐标
            cy: 元件中心 Y 坐标
        """
        comp_type = self.component.component_type

        if comp_type == ComponentType.RESISTOR:
            self._draw_resistor(painter, cx, cy)
        elif comp_type == ComponentType.CAPACITOR:
            self._draw_capacitor(painter, cx, cy)
        elif comp_type == ComponentType.INDUCTOR:
            self._draw_inductor(painter, cx, cy)
        elif comp_type == ComponentType.GROUND:
            self._draw_ground(painter, cx, cy)
        elif comp_type == ComponentType.VCC:
            self._draw_vcc(painter, cx, cy)
        else:
            # 其他类型绘制通用标签
            self._draw_generic_symbol(painter, cx, cy)

    def _draw_resistor(self, painter: QPainter,
                       cx: float, cy: float) -> None:
        """绘制电阻符号 — 锯齿线。

        从左 (-35) 到右 (35)，Y=0 水平线上绘制标准锯齿图案。
        锯齿模式：右7→上8→右7→下8→右7→上8→右7→下8→右7→上8→右7

        Args:
            painter: Qt 绘制器
            cx: 中心 X（通常为 0）
            cy: 中心 Y（通常为 0）
        """
        pen = QPen(self.COLOR_BLUE, 2.0)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        path = QPainterPath()

        # 左侧引线
        path.moveTo(-35.0, cy)
        path.lineTo(-28.0, cy)

        # 锯齿主体：6 个半周期
        x = -28.0
        zigzag_points = [
            (-21.0, cy - 8),   # 上
            (-14.0, cy + 8),   # 下
            (-7.0, cy - 8),    # 上
            (0.0, cy + 8),     # 下
            (7.0, cy - 8),     # 上
            (14.0, cy + 8),    # 下
            (21.0, cy - 8),    # 上
            (28.0, cy),        # 回到中线
        ]
        for pt_x, pt_y in zigzag_points:
            path.lineTo(pt_x + cx, pt_y + cy)

        # 右侧引线
        path.lineTo(35.0, cy)

        painter.drawPath(path)

        # 标签 "R1"
        label = self.component.get_property("label", "R1")
        painter.setPen(QPen(self.COLOR_TEXT))
        font = QFont("Consolas", 9)
        painter.setFont(font)
        painter.drawText(QPointF(cx - 10, cy + 22), label)

    def _draw_capacitor(self, painter: QPainter,
                        cx: float, cy: float) -> None:
        """绘制电容符号 — 两条垂直平行线。

        左线：(cx-4, cy-12) 到 (cx-4, cy+12)
        右线：(cx+4, cy-12) 到 (cx+4, cy+12)
        配合水平引线连接到两侧端点。

        Args:
            painter: Qt 绘制器
            cx: 中心 X
            cy: 中心 Y
        """
        pen = QPen(self.COLOR_BLUE, 2.0)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        # 左侧引线
        painter.drawLine(int(cx - 25), int(cy), int(cx - 10), int(cy))

        # 两条垂直极板
        painter.drawLine(int(cx - 4), int(cy - 12),
                         int(cx - 4), int(cy + 12))
        painter.drawLine(int(cx + 4), int(cy - 12),
                         int(cx + 4), int(cy + 12))

        # 右侧引线
        painter.drawLine(int(cx + 10), int(cy), int(cx + 25), int(cy))

        # 标签 "C1"
        label = self.component.get_property("label", "C1")
        painter.setPen(QPen(self.COLOR_TEXT))
        font = QFont("Consolas", 9)
        painter.setFont(font)
        painter.drawText(QPointF(cx - 10, cy + 22), label)

    def _draw_inductor(self, painter: QPainter,
                       cx: float, cy: float) -> None:
        """绘制电感符号 — 线圈弧形。

        使用 QPainterPath.arcTo 绘制 4 个半圆形线圈环，
        每个环约 14px 宽、12px 高。两端配有水平引线。

        Args:
            painter: Qt 绘制器
            cx: 中心 X
            cy: 中心 Y
        """
        pen = QPen(self.COLOR_BLUE, 2.0)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        path = QPainterPath()

        # 左侧引线
        path.moveTo(-38.0, cy)
        path.lineTo(-31.0, cy)

        # 4 个半圆线圈环（每个 14x12 的半圆）
        loop_width = 14.0
        loop_height = 12.0
        start_x = -31.0
        for i in range(4):
            loop_cx = start_x + i * loop_width + loop_width / 2
            # 半圆：从左侧开始，逆时针画上半圆再下半圆
            path.arcTo(loop_cx - loop_width / 2,
                       cy - loop_height / 2,
                       loop_width, loop_height,
                       180, -180)

        # 右侧引线
        current_x = start_x + 4 * loop_width
        path.lineTo(current_x + 7, cy)

        painter.drawPath(path)

        # 标签 "L1"
        label = self.component.get_property("label", "L1")
        painter.setPen(QPen(self.COLOR_TEXT))
        font = QFont("Consolas", 9)
        painter.setFont(font)
        painter.drawText(QPointF(cx - 10, cy + 22), label)

    def _draw_ground(self, painter: QPainter,
                     cx: float, cy: float) -> None:
        """绘制接地符号 — 三条递减宽度横线。

        自上而下三条水平线，宽度依次减小：
        - 顶线：(cx-12, cy-2) 到 (cx+12, cy-2)
        - 中线：(cx-8, cy+4) 到 (cx+8, cy+4)
        - 底线：(cx-4, cy+10) 到 (cx+4, cy+10)
        配合顶部竖直连接线。

        Args:
            painter: Qt 绘制器
            cx: 中心 X
            cy: 中心 Y
        """
        pen = QPen(self.COLOR_BLUE, 1.5)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        # 竖直连接线
        painter.drawLine(int(cx), int(cy - 12), int(cx), int(cy - 2))

        # 三条递减宽度横线
        painter.drawLine(int(cx - 12), int(cy - 2),
                         int(cx + 12), int(cy - 2))     # 顶线
        painter.drawLine(int(cx - 8), int(cy + 4),
                         int(cx + 8), int(cy + 4))       # 中线
        painter.drawLine(int(cx - 4), int(cy + 10),
                         int(cx + 4), int(cy + 10))      # 底线

        # 标签 "GND" 在右侧
        painter.setPen(QPen(self.COLOR_TEXT))
        font = QFont("Consolas", 8)
        painter.setFont(font)
        painter.drawText(QPointF(cx + 16, cy + 3), "GND")

    def _draw_vcc(self, painter: QPainter,
                  cx: float, cy: float) -> None:
        """绘制 VCC 电源符号 — 竖线 + 顶部横杠。

        竖直线从 (cx, cy-18) 到 (cx, cy+6)，
        顶部小横杠 (cx-6, cy-18) 到 (cx+6, cy-18)，
        旁注加粗文字 "VCC"。

        颜色使用红色系 (#f38ba8) 表示电源。

        Args:
            painter: Qt 绘制器
            cx: 中心 X
            cy: 中心 Y
        """
        pen = QPen(self.COLOR_RED, 1.5)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        # 竖直线
        painter.drawLine(int(cx), int(cy - 18), int(cx), int(cy + 6))

        # 顶部横杠
        painter.drawLine(int(cx - 6), int(cy - 18),
                         int(cx + 6), int(cy - 18))

        # 加粗 VCC 文字
        font = QFont("Consolas", 8, QFont.Weight.Bold)
        painter.setFont(font)
        painter.drawText(QPointF(cx + 9, int(cy - 15)), "VCC")

    def _draw_generic_symbol(self, painter: QPainter,
                             cx: float, cy: float) -> None:
        """绘制通用元件符号 — 类型名称文字。

        用于未专门实现符号绘制的元件类型，
        仅在中心位置显示元件类型名称缩写。

        Args:
            painter: Qt 绘制器
            cx: 中心 X
            cy: 中心 Y
        """
        painter.setPen(QPen(self.COLOR_TEXT))
        font = QFont("Consolas", 9)
        painter.setFont(font)
        name = self.component.component_type.name[:4]
        label = self.component.get_property("label", name)
        painter.drawText(QPointF(cx - 12, cy + 4), label)

    def _draw_pin_markers(self, painter: QPainter) -> None:
        """在每个引脚偏移位置绘制标记圆点。

        输入引脚：绿色填充 (#a6e3a1)、绿色边框 (#94d82d)
        输出引脚：红色填充 (#f38ba8)、浅红边框 (#eba0ac)
        圆点半径为 4 像素。

        Args:
            painter: Qt 绘制器
        """
        from model.enums import PinType

        for pin_model in self.component.pins:
            ox, oy = pin_model.offset
            pos = QPointF(ox, oy)

            # 根据引脚方向选择颜色
            if pin_model.direction == PinType.INPUT:
                fill_color = self.PIN_INPUT_FILL
                border_color = self.PIN_INPUT_BORDER
            elif pin_model.direction == PinType.OUTPUT:
                fill_color = self.PIN_OUTPUT_FILL
                border_color = self.PIN_OUTPUT_BORDER
            else:
                fill_color = QColor("#f9e2af")
                border_color = QColor("#dcb26a")

            # 绘制实心圆点
            painter.setPen(QPen(border_color, 1.0))
            painter.setBrush(QBrush(fill_color))
            painter.drawEllipse(pos, 4.0, 4.0)

    def mouseMoveEvent(self, event) -> None:
        """鼠标拖拽移动事件 — 吸附网格并更新模型位置。

        拖拽时将位置对齐到场景网格（若场景支持 snap_point 方法），
        并同步新位置到关联的数据模型。

        Args:
            event: 鼠标移动事件
        """
        super().mouseMoveEvent(event)

        new_pos = self.scenePos()

        # 尝试吸附到网格
        # ★ snap_point() 接受 QPointF 参数，不是两个 float
        scene = self.scene()
        if scene and hasattr(scene, 'snap_point'):
            snapped = scene.snap_point(new_pos)
            if snapped:
                new_pos = snapped
                self.setPos(new_pos)

        # 同步位置到模型
        self.component.set_position(new_pos.x(), new_pos.y())

    def update_from_model(self) -> None:
        """从关联的数据模型同步更新图元的视觉状态。

        更新位置坐标并触发重绘。
        """
        self.setPos(self.component.position[0],
                    self.component.position[1])
        self.update()
