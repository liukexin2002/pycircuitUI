"""
命令基类 — 所有可撤销操作的基类。

继承 QUndoCommand，定义统一的命令接口规范。
"""

from __future__ import annotations
from PySide6.QtGui import QUndoCommand
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from model.circuit import CircuitModel


class BaseCommand(QUndoCommand):
    """命令基类。

    所有修改 CircuitModel 的操作都必须继承此类，
    通过 CommandStack.push() 执行以保证 Undo/Redo 支持。

    子类必须实现：
    - ``redo()``：执行操作
    - ``undo()``：撤销操作（回滚 redo 的所有副作用）

    Attributes:
        circuit: 操作目标电路模型引用
        _undone: 内部标记，追踪当前是否处于已撤销状态
    """

    def __init__(self, circuit: "CircuitModel", text: str = "", parent: QUndoCommand | None = None) -> None:
        """初始化命令基类。

        Args:
            circuit: 要操作的电路模型
            text: 命令的描述文本（显示在编辑菜单中）
            parent: 父命令（用于复合命令）
        """
        super().__init__(text, parent)
        self.circuit = circuit
        self._undone = False

    def redo(self) -> None:
        """执行操作。子类必须实现。"""
        raise NotImplementedError("子类必须实现 redo() 方法")

    def undo(self) -> None:
        """撤销操作。子类必须实现。"""
        raise NotImplementedError("子类必须实现 undo() 方法")
