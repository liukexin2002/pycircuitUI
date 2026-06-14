"""
元件数据模型 — 描述电路中的一个元件实例。

属于模型层，不依赖任何 GUI 类型。
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple
from model.enums import ComponentType, PinType
from model.pin import PinModel
import uuid


@dataclass
class ComponentModel:
    """元件数据模型。

    表示电路画布上的一个元件实例，包含类型、位置、旋转角度、
    属性字典和引脚列表。每个元件拥有全局唯一的 ID。

    Attributes:
        id: 元件唯一标识符（UUID 格式）
        component_type: 元件类型枚举值
        position: 元件在电路中的位置坐标 (x, y)
        rotation: 旋转角度（0/90/180/270 度）
        properties: 自定义属性字典（如电阻值、电容值等）
        pins: 该元件拥有的引脚列表
        selected: 是否被选中（UI 状态标记，非持久化）
    """

    id: str = ""
    component_type: ComponentType = ComponentType.RESISTOR
    position: Tuple[float, float] = (0.0, 0.0)
    rotation: int = 0
    properties: Dict[str, object] = field(default_factory=dict)
    pins: List[PinModel] = field(default_factory=list)
    selected: bool = False

    def __post_init__(self) -> None:
        """初始化后自动生成 ID（若未提供）。"""
        if not self.id:
            self.id = self._generate_id()

    @staticmethod
    def _generate_id() -> str:
        """生成全局唯一标识符。"""
        return f"comp_{uuid.uuid4().hex[:8]}"

    @property
    def x(self) -> float:
        """获取 x 坐标。"""
        return self.position[0]

    @property
    def y(self) -> float:
        """获取 y 坐标。"""
        return self.position[1]

    def set_position(self, x: float, y: float) -> None:
        """设置元件位置。

        Args:
            x: 新的 x 坐标
            y: 新的 y 坐标
        """
        self.position = (x, y)

    def add_pin(self, pin: PinModel) -> None:
        """向元件添加一个引脚。

        Args:
            pin: 要添加的引脚模型
        """
        if not pin.id:
            pin.id = f"pin_{uuid.uuid4().hex[:8]}"
        self.pins.append(pin)

    def get_pin_by_id(self, pin_id: str) -> PinModel | None:
        """根据 ID 查找引脚。

        Args:
            pin_id: 引脚标识符

        Returns:
            匹配的引脚模型，未找到返回 None
        """
        for pin in self.pins:
            if pin.id == pin_id:
                return pin
        return None

    def get_pin_absolute_position(self, pin: PinModel) -> Tuple[float, float]:
        """计算引脚在电路坐标系中的绝对位置。

        Args:
            pin: 此元件上的某个引脚

        Returns:
            引脚绝对坐标 (x, y)，已考虑元件位置和旋转
        """
        ox, oy = pin.offset
        # TODO: 根据 rotation 做坐标旋转变换
        return (self.position[0] + ox, self.position[1] + oy)

    def set_property(self, key: str, value: object) -> None:
        """设置自定义属性。

        Args:
            key: 属性名
            value: 属性值
        """
        self.properties[key] = value

    def get_property(self, key: str, default: object = None) -> object:
        """获取自定义属性。

        Args:
            key: 属性名
            default: 未找到时的默认值

        Returns:
            属性值或默认值
        """
        return self.properties.get(key, default)

    @property
    def symbol_size(self) -> Tuple[float, float]:
        """获取元件符号的推荐尺寸 (width, height)。

        Returns:
            根据元件类型返回对应尺寸元组
        """
        _size_map = {
            ComponentType.RESISTOR: (80, 40),
            ComponentType.CAPACITOR: (60, 40),
            ComponentType.INDUCTOR: (90, 40),
            ComponentType.GROUND: (30, 20),
            ComponentType.VCC: (30, 24),
        }
        return _size_map.get(self.component_type, (60, 40))

    @classmethod
    def create_with_default_pins(cls, comp_type: ComponentType, x: float, y: float) -> "ComponentModel":
        """根据元件类型创建带有默认引脚的元件实例。

        Args:
            comp_type: 元件类型枚举值
            x: 元件的 x 坐标
            y: 元件的 y 坐标

        Returns:
            已配置好默认引脚的 ComponentModel 实例
        """
        # 引脚定义：(名称, 方向, 偏移量)
        _pin_defs = {
            ComponentType.RESISTOR: [
                ("1", PinType.INPUT, (-30, 0)),
                ("2", PinType.OUTPUT, (30, 0)),
            ],
            ComponentType.CAPACITOR: [
                ("1", PinType.INPUT, (-25, 0)),
                ("2", PinType.OUTPUT, (25, 0)),
            ],
            ComponentType.INDUCTOR: [
                ("1", PinType.INPUT, (-35, 0)),
                ("2", PinType.OUTPUT, (35, 0)),
            ],
            ComponentType.GROUND: [
                ("GND", PinType.INPUT, (0, -15)),
            ],
            ComponentType.VCC: [
                ("VCC", PinType.OUTPUT, (0, 18)),
            ],
        }

        comp = cls(component_type=comp_type, position=(x, y))
        for name, direction, offset in _pin_defs.get(comp_type, []):
            pin = PinModel(name=name, direction=direction, offset=offset)
            comp.add_pin(pin)
        return comp

    def clone(self) -> "ComponentModel":
        """创建此元件的深拷贝（新 ID）。

        Returns:
            新的 ComponentModel 实例，ID 不同但其他属性相同
        """
        new_pins = [PinModel(
            id="",  # 将在 add_pin 中重新生成
            name=p.name,
            direction=p.direction,
            offset=p.offset,
        ) for p in self.pins]

        new_comp = ComponentModel(
            component_type=self.component_type,
            position=self.position,
            rotation=self.rotation,
            properties=dict(self.properties),
        )
        for pin in new_pins:
            new_comp.add_pin(pin)
        return new_comp
