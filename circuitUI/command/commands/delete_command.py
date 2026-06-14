"""
删除命令 — 从电路中删除元件和/或连线。

支持同时删除多个元件及其关联连线的复合操作。
"""

from command.base_command import BaseCommand
from model.component import ComponentModel
from model.wire import WireModel
from typing import TYPE_CHECKING, List

if TYPE_CHECKING:
    from model.circuit import CircuitModel


class DeleteCommand(BaseCommand):
    """删除元件/连线的命令。

    执行 redo() 时从电路中移除目标对象，
    执行 undo() 时恢复被移除的对象。

    Attributes:
        components: 被删除的元件列表
        wires: 被删除的连线列表
    """

    def __init__(
        self,
        circuit: "CircuitModel",
        components: List[ComponentModel] | None = None,
        wires: List[WireModel] | None = None,
    ) -> None:
        """初始化删除命令。

        Args:
            circuit: 目标电路模型
            components: 要删除的元件列表（可选）
            wires: 要删除的连线列表（可选）
        """
        comp_count = len(components) if components else 0
        wire_count = len(wires) if wires else 0
        desc_parts = []
        if comp_count > 0:
            desc_parts.append(f"{comp_count} 个元件")
        if wire_count > 0:
            desc_parts.append(f"{wire_count} 条连线")
        text = f"删除 {', '.join(desc_parts)}" if desc_parts else "删除"

        super().__init__(circuit, text)
        self.components: List[ComponentModel] = list(components or [])
        self.wires: List[WireModel] = list(wires or [])

    def redo(self) -> None:
        """执行：从电路中移除所有目标元件和连线。"""
        for comp in self.components:
            self.circuit.remove_component(comp.id)
        for wire in self.wires:
            self.circuit.remove_wire(wire.id)

    def undo(self) -> None:
        """撤销：将所有被删除的对象恢复到电路中。"""
        for comp in self.components:
            self.circuit.add_component(comp)
        for wire in self.wires:
            self.circuit.add_wire(wire)
