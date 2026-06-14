"""
连线数据模型 — 描述电路中两个引脚之间的连接。

属于模型层，不依赖任何 GUI 类型。
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import List, Tuple, Optional
import uuid


@dataclass
class WireModel:
    """连线数据模型。

    表示电路中一条从起始引脚到终止引脚的连线，
    支持存储折线/贝塞尔曲线的中间控制点。

    Attributes:
        id: 连线唯一标识符（UUID 格式）
        start_pin_id: 起始引脚 ID（格式："{component_id}:{pin_id}"）
        end_pin_id: 终止引脚 ID
        points: 连线路径上的所有途经点列表（含起终点）
        selected: 是否被选中（UI 状态标记，非持久化）
    """

    id: str = ""
    start_pin_id: str = ""
    end_pin_id: str = ""
    points: List[Tuple[float, float]] = field(default_factory=list)
    selected: bool = False

    def __post_init__(self) -> None:
        """初始化后自动生成 ID（若未提供）。"""
        if not self.id:
            self.id = self._generate_id()

    @staticmethod
    def _generate_id() -> str:
        """生成全局唯一标识符。"""
        return f"wire_{uuid.uuid4().hex[:8]}"

    @property
    def start_point(self) -> Optional[Tuple[float, float]]:
        """获取连线的起点坐标。"""
        return self.points[0] if self.points else None

    @property
    def end_point(self) -> Optional[Tuple[float, float]]:
        """获取连线的终点坐标。"""
        return self.points[-1] if self.points else None

    def set_points(self, points: List[Tuple[float, float]]) -> None:
        """设置完整的路径点列表。

        Args:
            points: 坐标点列表，至少包含 2 个点
        """
        if len(points) >= 2:
            self.points = list(points)

    def add_waypoint(self, point: Tuple[float, float]) -> None:
        """在路径末尾添加一个中间节点。

        Args:
            point: 新增节点的坐标 (x, y)
        """
        self.points.append(point)

    @staticmethod
    def make_pin_ref(component_id: str, pin_id: str) -> str:
        """构建引脚引用字符串。

        Args:
            component_id: 元件 ID
            pin_id: 引脚 ID

        Returns:
            格式化的引脚引用 "comp_id:pin_id"
        """
        return f"{component_id}:{pin_id}"

    @staticmethod
    def parse_pin_ref(ref: str) -> tuple[str, str]:
        """解析引脚引用字符串。

        Args:
            ref: 引脚引用字符串 "comp_id:pin_id"

        Returns:
            (component_id, pin_id) 元组
        """
        parts = ref.split(":", 1)
        return (parts[0], parts[1]) if len(parts) == 2 else ("", "")
