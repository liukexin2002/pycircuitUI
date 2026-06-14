"""
命令栈 — 全局 Undo/Redo 管理器。

封装 QUndoStack，提供全局单例访问。
"""

from PySide6.QtGui import QUndoStack
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from command.base_command import BaseCommand


class CommandStack:
    """全局命令栈单例。

    封装 Qt 的 QUndoStack，作为所有可撤销操作的统一入口。
    所有对 CircuitModel 的增删改操作都必须通过 CommandStack 执行，
    以保证 Undo/Redo 的一致性。

    Attributes:
        _instance: 类级别单例引用
        _stack: Qt 命令栈实例
    """

    _instance: "CommandStack | None" = None

    def __init__(self) -> None:
        self._stack = QUndoStack()

    @classmethod
    def instance(cls) -> "CommandStack":
        """获取 CommandStack 单例。"""
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def push(self, command: "BaseCommand") -> None:
        """将命令压入命令栈并自动执行。

        Args:
            command: 要执行的可撤销命令
        """
        self._stack.push(command)

    def undo(self) -> None:
        """撤销上一个命令。"""
        if self.can_undo():
            self._stack.undo()

    def redo(self) -> None:
        """重做下一个命令。"""
        if self.can_redo():
            self._stack.redo()

    def can_undo(self) -> bool:
        """检查是否可以撤销。"""
        return self._stack.canUndo()

    def can_redo(self) -> bool:
        """检查是否可以重做。"""
        return self._stack.canRedo()

    def undo_text(self) -> str:
        """获取撤销动作的描述文本。"""
        return self._stack.undoText()

    def redo_text(self) -> str:
        """获取重做动作的描述文本。"""
        return self._stack.redoText()

    def clear(self) -> None:
        """清空命令栈（通常在新建/打开项目时调用）。"""
        self._stack.clear()

    @classmethod
    def reset_instance(cls) -> None:
        """重置单例（仅用于测试）。"""
        cls._instance = None
