"""
元件库面板 — 左侧 Dock 面板，分类展示可用元件。

使用 QTreeWidget 按类别组织元件列表，
支持拖拽放置和双击放置两种方式。
"""

from __future__ import annotations
import os
import logging
from datetime import datetime

from PySide6.QtWidgets import (
    QDockWidget, QTreeWidget, QTreeWidgetItem, QWidget,
    QVBoxLayout, QLabel,
)
from PySide6.QtCore import Qt, Signal, QPoint, QMimeData
from PySide6.QtGui import (
    QIcon, QColor, QFont, QDrag, QPixmap, QPainter,
)
from model.enums import ComponentType

# 拖放调试日志 — 输出到项目根目录的 drag_drop_debug.log
_LOG_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_LOG_FILE = os.path.join(_LOG_DIR, "drag_drop_debug.log")
_drag_logger = logging.getLogger("DragDrop")
_drag_logger.setLevel(logging.DEBUG)
if not _drag_logger.handlers:
    _fh = logging.FileHandler(_LOG_FILE, mode='w', encoding='utf-8')
    _fh.setFormatter(logging.Formatter(
        '%(asctime)s.%(msecs)03d [%(name)s] %(message)s',
        datefmt='%H:%M:%S'
    ))
    _drag_logger.addHandler(_fh)


class ComponentDock(QDockWidget):
    """元件库 Dock 面板。

    以树形结构展示所有可用元件，按基础元件、电源等分类组织。
    用户可拖拽或双击元件将其添加到画布。

    Attributes:
        tree: 元件树形列表控件
    """

    # 信号：用户请求放置某类型元件（双击备用）
    component_requested = Signal(object)  # ComponentType

    # 元件分类定义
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

    def __init__(self, parent=None) -> None:
        """初始化元件库面板。

        Args:
            parent: 父窗口
        """
        super().__init__(parent)

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(4, 4, 4, 4)

        # 标题提示
        hint_label = QLabel("Drag component to canvas")
        hint_label.setStyleSheet("color: #6c7086; font-size: 11px; padding: 2px;")
        layout.addWidget(hint_label)

        # 元件树
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setColumnCount(1)
        self.tree.setAnimated(True)
        self.tree.setIndentation(12)
        self.tree.setStyleSheet("""
            QTreeWidget {
                background-color: #181825;
                color: #cdd6f4;
                border: none;
                font-size: 12px;
            }
            QTreeWidget::item {
                padding: 3px;
                border-radius: 2px;
            }
            QTreeWidget::item:selected {
                background-color: #45475a;
                color: #cdd6f4;
            }
            QTreeWidget::item:hover {
                background-color: #313244;
            }
        """)

        self._populate_tree()

        # 双击信号保留为备用放置方式
        self.tree.itemDoubleClicked.connect(self._on_item_double_clicked)

        # 拖拽状态变量（press 记录 + move 阈值启动）
        self._drag_start_pos: QPoint = QPoint()
        self._drag_comp_type: ComponentType | None = None
        self._drag_pending = False

        # 替换 mousePress / mouseMove 为自定义拖拽逻辑
        self.tree.mousePressEvent = self._tree_mouse_press
        self.tree.mouseMoveEvent = self._tree_mouse_move

        layout.addWidget(self.tree)

        self.setWidget(container)

    def _populate_tree(self) -> None:
        """填充元件分类树。"""
        for category_name, components in self.CATEGORIES.items():
            category_item = QTreeWidgetItem(self.tree, [category_name])
            category_item.setExpanded(True)
            category_item.setForeground(0, QColor("#89b4fa"))

            for comp_type, display_name, prefix in components:
                item = QTreeWidgetItem(category_item, [f"{display_name} ({prefix})"])
                item.setData(0, Qt.ItemDataRole.UserRole, comp_type)
                # 启用拖拽标志
                item.setFlags(item.flags() | Qt.ItemFlag.ItemIsDragEnabled)
                item.setToolTip(0, f"Drag or double-click to place {display_name}")

    def _tree_mouse_press(self, event) -> None:
        """鼠标按下 — 仅记录起始位置和目标元件类型，不启动拖拽。

        拖拽延迟到 mouseMoveEvent 中判断移动距离超过阈值后启动，
        避免在 mousePressEvent 内部调用阻塞式 QDrag.exec() 导致事件循环冲突。
        """
        # 先调用原始的 mousePressEvent 处理选中
        original_press = type(self.tree).mousePressEvent
        original_press(self.tree, event)

        if event.button() != Qt.MouseButton.LeftButton:
            return

        # 获取点击位置的项
        item = self.tree.itemAt(event.position().toPoint())
        if item is None:
            return

        comp_type = item.data(0, Qt.ItemDataRole.UserRole)
        if comp_type is None or not isinstance(comp_type, ComponentType):
            return

        # 记录拖拽状态（不启动 QDrag）
        self._drag_start_pos = event.position().toPoint()
        self._drag_comp_type = comp_type
        self._drag_pending = True

        _drag_logger.info(
            "[NODE-1 Press] button=Left, item=%s, pos=(%d,%d), pending=True",
            comp_type.name,
            int(event.position().x()), int(event.position().y())
        )

    def _tree_mouse_move(self, event) -> None:
        """鼠标移动 — 判断是否超过拖拽阈值，超过则启动 QDrag。

        仅在 _drag_pending=True 且移动距离 > DRAG_THRESHOLD 像素时触发。
        """
        if not self._drag_pending or self._drag_comp_type is None:
            # 未处于待拖拽状态，调用原始处理
            original_move = type(self.tree).mouseMoveEvent
            original_move(self.tree, event)
            return

        # 计算移动距离
        delta = (event.position().toPoint() - self._drag_start_pos).manhattanLength()
        DRAG_THRESHOLD = 4  # 最小拖拽距离（像素）

        if delta < DRAG_THRESHOLD:
            return  # 未超过阈值，不启动拖拽

        # 超过阈值 → 启动拖拽
        self._drag_pending = False
        _drag_logger.info(
            "[NODE-1 Move] delta=%dpx >= threshold(%d), starting QDrag for %s",
            delta, DRAG_THRESHOLD, self._drag_comp_type.name
        )
        self._start_drag(self._drag_comp_type)

    def _start_drag(self, comp_type: ComponentType) -> None:
        """启动拖拽操作。

        创建 QDrag 对象并携带 MIME 数据，执行阻塞式拖拽。
        此方法仅在 mouseMoveEvent 中被调用，不在 mousePressEvent 中。

        Args:
            comp_type: 要拖拽的元件类型
        """
        _drag_logger.info("[NODE-2 DragStart] creating QDrag for %s", comp_type.name)

        drag = QDrag(self)
        mime = QMimeData()
        mime.setData("application/x-circuit-component", comp_type.name.encode())
        drag.setMimeData(mime)

        # 创建拖拽光标预览图
        pixmap = self._create_drag_pixmap(comp_type)
        drag.setPixmap(pixmap)
        drag.setHotSpot(pixmap.rect().center())

        # 执行阻塞式拖拽（此时控制权交给 Qt 事件循环）
        result = drag.exec(Qt.DropAction.CopyAction)

        _drag_logger.info(
            "[NODE-2 DragEnd] QDrag finished, result=%s",
            ("Accepted" if result == Qt.DropAction.CopyAction else "Ignored")
        )

    def _create_drag_pixmap(self, comp_type: ComponentType) -> QPixmap:
        """创建拖拽光标的预览位图。

        返回一个 80x40 的 QPixmap，显示元件名称/符号提示。

        Args:
            comp_type: 元件类型

        Returns:
            预览位图
        """
        pixmap = QPixmap(100, 36)
        pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pixmap)
        painter.setRenderHint(painter.RenderHint.Antialiasing)

        # 半透明背景圆角矩形
        from PySide6.QtGui import QColor, QBrush, QPen, QFont, QPainterPath
        bg_color = QColor("#45475a")
        bg_color.setAlpha(200)
        path = QPainterPath()
        path.addRoundedRect(0, 0, 100, 36, 6, 6)
        painter.fillPath(path, QBrush(bg_color))

        # 绘制元件类型文字
        text_color = QColor("#cdd6f4")
        painter.setPen(QPen(text_color))
        font = QFont("Consolas", 10)
        painter.setFont(font)
        name_map = {
            ComponentType.RESISTOR: "R",
            ComponentType.CAPACITOR: "C",
            ComponentType.INDUCTOR: "L",
            ComponentType.GROUND: "GND",
            ComponentType.VCC: "VCC",
        }
        label = name_map.get(comp_type, comp_type.name[:4])
        painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, label)

        painter.end()
        return pixmap

    def _on_item_double_clicked(self, item: QTreeWidgetItem, column: int) -> None:
        """处理元件项双击事件 — 发射信号通知主窗口放置元件。

        作为拖拽放置的备用方式，将元件放置到视图中心。

        Args:
            item: 被双击的树节点
            column: 点击的列号
        """
        comp_type = item.data(0, Qt.ItemDataRole.UserRole)
        if comp_type is not None and isinstance(comp_type, ComponentType):
            self.component_requested.emit(comp_type)
