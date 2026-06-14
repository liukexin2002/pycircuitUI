"""
文件服务 — 项目文件的读写操作。

支持 JSON 格式的电路文件保存与加载。
"""

from __future__ import annotations
from pathlib import Path
from typing import Optional, Tuple
from model.circuit import CircuitModel
from model.project import ProjectModel
from infra.serializer import Serializer
from infra.event_bus import EventBus
from utils.logger import log


class FileService:
    """文件读写服务。

    负责将 ProjectModel + CircuitModel 序列化为 JSON 文件，
    以及从 JSON 文件反序列化恢复模型数据。

    Attributes:
        event_bus: 事件总线实例
        _current_path: 当前打开的文件路径
    """

    # 支持的文件扩展名
    FILE_EXTENSION = ".circuit"
    FILTER_NAME = "CircuitUI 电路文件 (*.circuit)"

    def __init__(self) -> None:
        """初始化文件服务。"""
        self.event_bus = EventBus.instance()
        self._current_path: str = ""

    def save(self, project: ProjectModel, circuit: CircuitModel, path: str) -> bool:
        """保存项目到指定路径。

        Args:
            project: 项目信息模型
            circuit: 电路数据模型
            path: 目标文件路径

        Returns:
            保存成功返回 True，失败返回 False
        """
        try:
            json_str = Serializer.serialize_project(project, circuit)
            file_path = Path(path)
            file_path.parent.mkdir(parents=True, exist_ok=True)
            file_path.write_text(json_str, encoding="utf-8")

            project.path = path
            project.mark_saved()
            self._current_path = path

            self.event_bus.publish("file_saved", path=path)
            log.info(f"项目已保存到: {path}")
            return True

        except Exception as e:
            log.error(f"保存文件失败: {e}")
            return False

    def load(self, path: str) -> Optional[Tuple[ProjectModel, CircuitModel]]:
        """从指定路径加载项目。

        Args:
            path: 源文件路径

        Returns:
            (ProjectModel, CircuitModel) 元组，加载失败返回 None
        """
        try:
            file_path = Path(path)
            if not file_path.exists():
                log.error(f"文件不存在: {path}")
                return None

            json_str = file_path.read_text(encoding="utf-8")
            project, circuit = Serializer.deserialize_project(json_str)

            project.path = path
            project.mark_saved()
            self._current_path = path

            self.event_bus.publish("file_loaded", path=path)
            log.info(f"已从 {path} 加载项目")
            return (project, circuit)

        except Exception as e:
            log.error(f"加载文件失败: {e}")
            return None

    @property
    def current_path(self) -> str:
        """获取当前文件路径。"""
        return self._current_path
