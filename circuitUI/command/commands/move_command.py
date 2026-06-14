"""
移动命令 — 移动一个或多个元件到新位置。

记录移动前后的位置，支持 Undo/Redo。
"""

from command.base_command import BaseCommand
from model.component import ComponentModel
from typing import TYPE_CHECKING, List, Tuple

if TYPE_CHECKING:
    from model.circuit import CircuitModel


class MoveCommand(BaseCommand):
    """移动元件位置的命令。

    执行 redo() 时将元件移到新位置，
    执行 undo() 时将元件恢复到原始位置。

    Attributes:
        component_ids: 被移动的元件 ID 列表
        old_positions: 移动前的位置字典 {id: (x, y)}
        new_positions: 移动后的位置字典 {id: (x, y)}
    """

    def __init__(
        self,
        circuit: "CircuitModel",
        components: List[ComponentModel],
        new_positions: dict[str, Tuple[float, float]],
    ) -> None:
        """初始化移动命令。

        Args:
            circuit: 目标电路模型
            components: 要移动的元件列表
            new_positions: 目标位置字典 {component_id: (x, y)}
        """
        super().__init__(circuit, f"移动 {len(components)} 个元件")
        self.component_ids = [c.id for c in components]
        self.old_positions: dict[str, Tuple[float, float]] = {
            c.id: c.position for c in components
        }
        self.new_positions = new_positions

    def redo(self) -> None:
        """执行：将所有元件移动到目标位置。"""
        for comp_id, pos in self.new_positions.items():
            comp = self.circuit.get_component(comp_id)
            if comp:
                comp.set_position(pos[0], pos[1])

    def undo(self) -> None:
        """撤销：将所有元件恢复到原始位置。"""
        for comp_id, pos in self.old_positions.items():
            comp = self.circuit.get_component(comp_id)
            if comp:
                comp.set_position(pos[0], pos[1])
