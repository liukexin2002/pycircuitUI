"""
属性修改命令 — 修改元件或电路的属性值。

记录修改前后的属性状态，支持 Undo/Redo。
"""

from command.base_command import BaseCommand
from model.component import ComponentModel
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from model.circuit import CircuitModel


class PropertyChangeCommand(BaseCommand):
    """修改属性的命令。

    执行 redo() 时将属性设为新值，
    执行 undo() 时恢复为旧值。

    Attributes:
        target: 被修改的目标对象（元件或电路）
        property_key: 被修改的属性名
        old_value: 修改前的原始值
        new_value: 修改后的新值
    """

    def __init__(
        self,
        circuit: "CircuitModel",
        target: ComponentModel | "CircuitModel",
        property_key: str,
        old_value: Any,
        new_value: Any,
    ) -> None:
        """初始化属性修改命令。

        Args:
            circuit: 目标电路模型（用于命令栈管理）
            target: 属性所属对象（ComponentModel 或 CircuitModel）
            property_key: 要修改的属性名
            old_value: 修改前的旧值
            new_value: 修改后的新值
        """
        super().__init__(circuit, f"修改属性 {property_key}")
        self.target = target
        self.property_key = property_key
        self.old_value = old_value
        self.new_value = new_value

    def redo(self) -> None:
        """执行：将属性设置为新值。"""
        if isinstance(self.target, ComponentModel):
            self.target.set_property(self.property_key, self.new_value)
        else:
            # CircuitModel 的 properties 字典
            self.target.properties[self.property_key] = self.new_value

    def undo(self) -> None:
        """撤销：将属性恢复为旧值。"""
        if isinstance(self.target, ComponentModel):
            self.target.set_property(self.property_key, self.old_value)
        else:
            self.target.properties[self.property_key] = self.old_value
