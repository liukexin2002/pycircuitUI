"""
项目数据模型 — 描述当前打开的项目信息。

属于模型层，不依赖任何 GUI 类型。
"""

from dataclasses import dataclass


@dataclass
class ProjectModel:
    """项目信息模型。

    存储项目的元数据，包括名称、文件路径和版本号。
    每个已保存的电路文件对应一个 ProjectModel 实例。

    Attributes:
        name: 项目/文件名称
        path: 项目文件的完整磁盘路径
        version: 项目格式版本号
        modified: 是否有未保存的修改
    """

    name: str = "未命名项目"
    path: str = ""
    version: str = "1.0"
    modified: bool = False

    @property
    def is_saved(self) -> bool:
        """检查项目是否已有存储路径。"""
        return bool(self.path)

    def mark_modified(self) -> None:
        """标记项目为已修改状态。"""
        self.modified = True

    def mark_saved(self) -> None:
        """标记项目为已保存状态。"""
        self.modified = False
