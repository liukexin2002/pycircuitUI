"""
属性面板 — 右侧 Dock 面板，显示/编辑选中元件的属性。

当选中画布上的元件时，展示其类型、位置、旋转角度和自定义属性。
通过 EventBus 监听选择变化，自动更新面板内容。
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QDockWidget, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton,
)
from PySide6.QtCore import Qt
from model.component import ComponentModel


class PropertyDock(QDockWidget):
    """属性编辑 Dock 面板。

    显示并编辑当前选中元件的属性。当用户在画布上点击选中/取消选中元件时，
    通过 EventBus 接收 item_selection_changed 事件自动更新面板内容。

    Attributes:
        _current_component: 当前正在编辑的 ComponentModel 引用
        _property_widgets: 动态创建的属性输入控件字典 {key: QLineEdit}
        _form_container: 表单区域容器（用于动态清空/重建）
        _placeholder_label: 无选中时的占位提示标签
        _header_label: 顶部标题标签（显示元件类型和名称）
    """

    # 可编辑属性定义：(key, display_name, type, default_hint)
    PROPERTY_SCHEMA = {
        "common": [
            ("label", "Label", "str", ""),
            ("value", "Value", "str", ""),
            ("position_x", "Position X", "float", "0"),
            ("position_y", "Position Y", "float", "0"),
            ("rotation", "Rotation", "int", "0"),
        ],
    }

    def __init__(self, parent=None) -> None:
        """初始化属性面板。

        Args:
            parent: 父窗口
        """
        super().__init__(parent)

        # 外层容器
        container = QWidget()
        container.setStyleSheet(self._container_style())
        self._main_layout = QVBoxLayout(container)
        self._main_layout.setContentsMargins(12, 12, 12, 12)
        self._main_layout.setSpacing(10)

        # === 顶部标题区 ===
        self._header_label = QLabel("")
        self._header_label.setStyleSheet(self._header_style())
        self._header_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._main_layout.addWidget(self._header_label)

        # === 占位提示（无选中时显示）===
        self._placeholder_label = QLabel("Select a component to edit properties")
        self._placeholder_label.setStyleSheet(self._placeholder_style())
        self._placeholder_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter | Qt.AlignmentFlag.AlignVCenter
        )
        self._main_layout.addWidget(self._placeholder_label)

        # === 动态表单容器 ===
        self._form_container = QWidget()
        self._form_layout = QVBoxLayout(self._form_container)
        self._form_layout.setContentsMargins(0, 0, 0, 0)
        self._form_layout.setSpacing(8)
        self._main_layout.addWidget(self._form_container)

        # === 底部按钮区 ===
        self._btn_container = QWidget()
        btn_layout = QHBoxLayout(self._btn_container)
        btn_layout.setContentsMargins(0, 0, 0, 0)
        btn_layout.setSpacing(8)

        self._apply_btn = QPushButton("Apply")
        self._apply_btn.setStyleSheet(self._btn_style())
        self._apply_btn.clicked.connect(self._on_apply)

        self._reset_btn = QPushButton("Reset")
        self._reset_btn.setStyleSheet(self._btn_style())
        self._reset_btn.clicked.connect(self._on_reset)

        btn_layout.addWidget(self._apply_btn)
        btn_layout.addWidget(self._reset_btn)
        self._main_layout.addWidget(self._btn_container)

        # 弹性空间
        self._main_layout.addStretch()

        # 初始状态：隐藏表单和按钮，只显示占位提示
        self._form_container.hide()
        self._btn_container.hide()
        self._header_label.hide()

        self.setWidget(container)

        # 状态
        self._current_component: ComponentModel | None = None
        self._property_widgets: dict[str, QLineEdit] = {}

    # ---- 公共接口 ----

    def show_component_properties(self, component_model: ComponentModel) -> None:
        """用给定 ComponentModel 的数据填充属性表单。

        清除旧控件后，根据 PROPERTY_SCHEMA 创建新的表单行，
        并从 component_model.properties 中读取值填入。

        Args:
            component_model: 要显示/编辑属性的元件模型
        """
        self._current_component = component_model

        # 隐藏占位提示，显示表单区域
        self._placeholder_label.hide()
        self._form_container.show()
        self._btn_container.show()
        self._header_label.show()

        # 设置标题
        comp_type = component_model.component_type.name.replace("_", " ").title()
        label_val = str(component_model.get_property("label", ""))
        display_name = f"{comp_type} ({label_val})" if label_val else comp_type
        self._header_label.setText(display_name)

        # 清除旧表单控件
        self._clear_form_widgets()

        # 根据 schema 创建新的表单行
        for key, display_name, prop_type, default_hint in self.PROPERTY_SCHEMA["common"]:
            row_widget = QWidget()
            row_layout = QHBoxLayout(row_widget)
            row_layout.setContentsMargins(0, 0, 0, 0)
            row_layout.setSpacing(8)

            name_label = QLabel(display_name)
            name_label.setStyleSheet(self._label_style())
            name_label.setMinimumWidth(80)

            edit = QLineEdit()
            edit.setStyleSheet(self._input_style())
            edit.setPlaceholderText(default_hint)

            # 从模型中读取当前值
            if key == "position_x":
                edit.setText(str(component_model.position[0]))
            elif key == "position_y":
                edit.setText(str(component_model.position[1]))
            elif key == "rotation":
                edit.setText(str(component_model.rotation))
            else:
                val = component_model.get_property(key, "")
                edit.setText(str(val) if val is not None else "")

            row_layout.addWidget(name_label)
            row_layout.addWidget(edit, 1)

            self._form_layout.addWidget(row_widget)
            self._property_widgets[key] = edit

        self.setEnabled(True)

    def clear_properties(self) -> None:
        """清除表单内容并显示"无选中"占位提示。"""
        self._current_component = None

        # 隐藏表单和按钮，显示占位提示
        self._form_container.hide()
        self._btn_container.hide()
        self._header_label.hide()
        self._placeholder_label.show()

        # 清除旧控件
        self._clear_form_widgets()

    def _show_multiple_selection(self, count: int) -> None:
        """显示多选状态提示。

        当画布上同时选中多个元件时，显示多选信息并隐藏编辑表单。

        Args:
            count: 当前选中的元件数量
        """
        self._current_component = None

        # 隐藏表单和按钮
        self._form_container.hide()
        self._btn_container.hide()

        # 显示多选提示标题
        self._header_label.setText(f"{count} items selected")
        self._header_label.show()

        # 显示多选占位文本
        self._placeholder_label.setText("Multiple items selected\nShowing first item's properties is disabled")
        self._placeholder_label.show()

        # 清除旧控件
        self._clear_form_widgets()

    # ---- 内部方法 ----

    def _clear_form_widgets(self) -> None:
        """清除所有动态创建的表单控件。"""
        while self._form_layout.count():
            item = self._form_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._property_widgets.clear()

    def _on_apply(self) -> None:
        """应用按钮回调 — 将表单中的值写入模型并发布事件。"""
        if not self._current_component:
            return

        comp = self._current_component
        changed = False

        for key, edit in self._property_widgets.items():
            new_value = edit.text().strip()

            if key == "position_x":
                try:
                    comp.set_position(float(new_value), comp.position[1])
                    changed = True
                except ValueError:
                    pass
            elif key == "position_y":
                try:
                    comp.set_position(comp.position[0], float(new_value))
                    changed = True
                except ValueError:
                    pass
            elif key == "rotation":
                try:
                    comp.rotation = int(new_value)
                    changed = True
                except ValueError:
                    pass
            else:
                old_value = str(comp.get_property(key, ""))
                if new_value != old_value:
                    comp.set_property(key, new_value)
                    changed = True

        if changed:
            from infra.event_bus import EventBus
            EventBus.instance().publish(
                "component_properties_changed",
                component_id=comp.id,
            )

    def _on_reset(self) -> None:
        """重置按钮回调 — 重新从当前模型加载值到表单。"""
        if self._current_component:
            self.show_component_properties(self._current_component)

    # ---- 样式定义（Catppuccin Mocha 暗色主题）----

    @staticmethod
    def _container_style() -> str:
        """返回主容器的样式字符串。"""
        return """
            QWidget {
                background-color: #1e1e2e;
            }
        """

    @staticmethod
    def _header_style() -> str:
        """返回顶部标题的样式字符串。"""
        return """
            QLabel {
                color: #89b4fa;
                font-size: 13px;
                font-weight: bold;
                padding: 4px 0 8px 0;
                background-color: transparent;
            }
        """

    @staticmethod
    def _placeholder_style() -> str:
        """返回无选中占位提示的样式字符串。"""
        return """
            QLabel {
                color: #6c7086;
                font-size: 12px;
                padding: 40px 8px;
                background-color: transparent;
            }
        """

    @staticmethod
    def _label_style() -> str:
        """返回表单标签的样式字符串。"""
        return """
            QLabel {
                color: #bac2de;
                font-size: 11px;
                background-color: transparent;
            }
        """

    @staticmethod
    def _input_style() -> str:
        """返回输入框的样式字符串。"""
        return """
            QLineEdit {
                background-color: #313244;
                color: #cdd6f4;
                border: 1px solid #45475a;
                border-radius: 4px;
                padding: 5px 8px;
                font-size: 11px;
                font-family: Consolas, monospace;
            }
            QLineEdit:focus {
                border: 1px solid #89b4fa;
            }
            QLineEdit:hover {
                border: 1px solid #585b70;
            }
        """

    @staticmethod
    def _btn_style() -> str:
        """返回按钮的样式字符串。"""
        return """
            QPushButton {
                background-color: #313244;
                color: #cdd6f4;
                border: 1px solid #45475a;
                border-radius: 4px;
                padding: 6px 16px;
                font-size: 11px;
            }
            QPushButton:hover {
                background-color: #45475a;
                border: 1px solid #585b70;
            }
            QPushButton:pressed {
                background-color: #585b70;
            }
        """
