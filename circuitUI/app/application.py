"""
应用全局单例 — 持有 CommandStack、EventBus、ProjectModel、CircuitModel 等核心引用。

作为各层之间的协调中心，提供统一的全局状态访问点。
"""

from __future__ import annotations
from typing import Optional

from model.circuit import CircuitModel
from model.project import ProjectModel
from command.command_stack import CommandStack
from infra.event_bus import EventBus
from infra.settings import Settings
from service.circuit_service import CircuitService
from service.file_service import FileService


class Application:
    """全局应用单例。

    持有以下核心组件的引用，供 UI 层和各服务层访问：
    - circuit: 当前电路数据模型
    - project: 当前项目信息模型
    - event_bus: 事件总线实例
    - settings: 应用配置管理器
    - circuit_service: 电路业务服务
    - file_service: 文件读写服务

    Attributes:
        _instance: 类级别单例引用
    """

    _instance: "Application | None" = None

    def __init__(self) -> None:
        """初始化应用实例，创建所有核心组件。"""
        # 基础设施
        self.event_bus = EventBus.instance()
        self.settings = Settings()

        # 数据模型
        self.project = ProjectModel(name="Untitled")
        self.circuit = CircuitModel()

        # 服务层
        self.circuit_service = CircuitService(self.circuit)
        self.file_service = FileService()

        # 日志
        from utils.logger import log
        log.info("Application initialized")

    @classmethod
    def instance(cls) -> "Application":
        """获取 Application 单例。

        Returns:
            全局唯一的 Application 实例
        """
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def new_project(self, name: str = "Untitled") -> None:
        """创建新项目 — 重置电路和命令栈。

        Args:
            name: 新项目的名称
        """
        self.circuit.clear()
        CommandStack.instance().clear()
        self.project = ProjectModel(name=name)
        self.event_bus.publish("project_new", project_name=name)

    def get_command_stack(self) -> CommandStack:
        """获取全局命令栈。

        Returns:
            CommandStack 单例
        """
        return CommandStack.instance()

    @classmethod
    def reset_instance(cls) -> None:
        """重置单例（仅用于测试）。"""
        cls._instance = None
        CommandStack.reset_instance()
        EventBus.reset_instance()
