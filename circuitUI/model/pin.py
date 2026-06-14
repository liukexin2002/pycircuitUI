"""
引脚数据模型 — 描述元件上的单个引脚。

属于模型层，不依赖任何 GUI 类型。
"""

from dataclasses import dataclass, field
from typing import Tuple
from model.enums import PinType


@dataclass
class PinModel:
    """引脚数据模型。

    表示元件上的一个输入/输出/双向引脚，
    包含引脚标识、名称、方向和相对于元件原点的偏移量。

    Attributes:
        id: 引脚唯一标识符
        name: 引脚显示名称（如 "A", "B", "OUT"）
        direction: 引脚方向（输入/输出/双向）
        offset: 相对于元件中心的偏移坐标 (dx, dy)
        connected_wire_id: 已连接的连线 ID，未连接时为 None
    """

    id: str = ""
    name: str = ""
    direction: PinType = PinType.INPUT
    offset: Tuple[float, float] = (0.0, 0.0)
    connected_wire_id: str | None = None

    @property
    def is_input(self) -> bool:
        """是否为输入类型引脚。"""
        return self.direction == PinType.INPUT

    @property
    def is_output(self) -> bool:
        """是否为输出类型引脚。"""
        return self.direction == PinType.OUTPUT

    @property
    def is_connected(self) -> bool:
        """是否有连线连接到此引脚。"""
        return self.connected_wire_id is not None

    def connect(self, wire_id: str) -> None:
        """将此引脚连接到指定连线。

        Args:
            wire_id: 连线的唯一标识符
        """
        self.connected_wire_id = wire_id

    def disconnect(self) -> None:
        """断开当前连接。"""
        self.connected_wire_id = None
