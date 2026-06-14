"""
连线命令 — 在两个引脚之间创建连接。

支持 Undo（移除连线）和 Redo（重新创建连线）。
"""

from command.base_command import BaseCommand
from model.wire import WireModel
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from model.circuit import CircuitModel


class ConnectWireCommand(BaseCommand):
    """创建连线的命令。

    执行 redo() 时在电路中添加一条连线，
    执行 undo() 时移除该连线。

    Attributes:
        wire: 被创建的连线模型
    """

    def __init__(self, circuit: "CircuitModel", wire: WireModel) -> None:
        """初始化连线命令。

        Args:
            circuit: 目标电路模型
            wire: 要添加的连线实例
        """
        super().__init__(circuit, "连接导线")
        self.wire = wire

    def redo(self) -> None:
        """执行：将连线添加到电路中。"""
        self.circuit.add_wire(self.wire)

    def undo(self) -> None:
        """撤销：从电路中移除该连线。"""
        self.circuit.remove_wire(self.wire.id)
