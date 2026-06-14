"""
应用配置管理 — 基于 QSettings 的持久化配置存储。

管理网格大小、主题、快捷键等用户偏好设置。
"""

from PySide6.QtCore import QSettings
from typing import Any, Optional


class Settings:
    """应用全局配置管理器。

    使用 QSettings 实现跨会话的设置持久化，
    所有配置项均通过属性访问器读写。

    Attributes:
        DEFAULT_GRID_SIZE: 默认网格大小（像素）
        DEFAULT_ZOOM_LEVEL: 默认缩放级别
        DEFAULT_WIRE_MODE: 默认连线模式
    """

    DEFAULT_GRID_SIZE = 10
    DEFAULT_ZOOM_LEVEL = 1.0
    DEFAULT_WIRE_MODE = "orthogonal"

    def __init__(self, organization: str = "CircuitUI", app_name: str = "CircuitEditor") -> None:
        """初始化配置管理器。

        Args:
            organization: 组织名称，用于 QSettings 命名空间
            app_name: 应用程序名称
        """
        self._settings = QSettings(organization, app_name)

    # ---- 网格相关 ----

    def get_grid_size(self) -> int:
        """获取当前网格大小。"""
        return self._settings.value("grid_size", self.DEFAULT_GRID_SIZE, type=int)

    def set_grid_size(self, size: int) -> None:
        """设置网格大小。

        Args:
            size: 网格像素值，建议为 5/10/20
        """
        self._settings.setValue("grid_size", size)

    def get_grid_visible(self) -> bool:
        """获取网格是否可见。"""
        return self._settings.value("grid_visible", True, type=bool)

    def set_grid_visible(self, visible: bool) -> None:
        """设置网格可见性。"""
        self._settings.setValue("grid_visible", visible)

    def get_snap_to_grid(self) -> bool:
        """获取是否吸附到网格。"""
        return self._settings.value("snap_to_grid", True, type=bool)

    def set_snap_to_grid(self, snap: bool) -> None:
        """设置是否吸附到网格。"""
        self._settings.setValue("snap_to_grid", snap)

    # ---- 视图相关 ----

    def get_zoom_level(self) -> float:
        """获取上次保存的缩放级别。"""
        return self._settings.value("zoom_level", self.DEFAULT_ZOOM_LEVEL, type=float)

    def set_zoom_level(self, level: float) -> None:
        """保存缩放级别。"""
        self._settings.setValue("zoom_level", level)

    # ---- 连线模式 ----

    def get_wire_mode(self) -> str:
        """获取默认连线模式（bezier / orthogonal）。"""
        return self._settings.value("wire_mode", self.DEFAULT_WIRE_MODE, type=str)

    def set_wire_mode(self, mode: str) -> None:
        """设置默认连线模式。"""
        self._settings.setValue("wire_mode", mode)

    # ---- 最近文件 ----

    def get_recent_files(self) -> list[str]:
        """获取最近打开的文件列表。"""
        return self._settings.value("recent_files", [], type=list)

    def add_recent_file(self, path: str) -> None:
        """添加最近文件记录。"""
        recent = self.get_recent_files()
        if path in recent:
            recent.remove(path)
        recent.insert(0, path)
        recent = recent[:10]  # 最多保留 10 条
        self._settings.setValue("recent_files", recent)

    # ---- 通用键值存取 ----

    def get_value(self, key: str, default: Any = None) -> Any:
        """通用读取配置项。"""
        return self._settings.value(key, default)

    def set_value(self, key: str, value: Any) -> None:
        """通用写入配置项。"""
        self._settings.setValue(key, value)

    def sync(self) -> None:
        """强制将设置写入磁盘。"""
        self._settings.sync()
