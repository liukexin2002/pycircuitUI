"""
添加元件命令 — 向电路中添加一个新元件。

通过 CommandStack.push() 调用，支持 Undo（移除元件）和 Redo（重新添加）。
"""

from command.base_command import BaseCommand
from model.component import ComponentModel
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from model.circuit import CircuitModel


class AddComponentCommand(BaseCommand):
    """添加元件到电路的命令。

    执行 redo() 时将元件加入电路，
    执行 undo() 时将元件从电路中移除。

    Attributes:
        component: 被添加的元件模型
    """

    def __init__(self, circuit: "CircuitModel", component: ComponentModel) -> None:
        """初始化添加元件命令。

        Args:
            circuit: 目标电路模型
            component: 要添加的元件实例
        """
        super().__init__(circuit, f"添加元件 {component.component_type.name}")
        self.component = component

    def redo(self) -> None:
        """执行：将元件添加到电路中。"""
        self.circuit.add_component(self.component)

    def undo(self) -> None:
        """撤销：从电路中移除该元件。"""
        self.circuit.remove_component(self.component.id)
