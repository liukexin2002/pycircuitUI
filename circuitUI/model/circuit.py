"""
电路数据模型 — 电路的根模型，持有所有元件和连线。

属于模型层，不依赖任何 GUI 类型。
"""

from __future__ import annotations
from typing import Dict, List, Optional
from model.component import ComponentModel
from model.wire import WireModel


class CircuitModel:
    """电路根数据模型。

    作为电路数据的顶层容器，持有所有元件实例和连线实例，
    以及电路级别的全局属性（如标题、描述等）。

    Attributes:
        components: 元件字典，以元件 ID 为键
        wires: 连线列表
        properties: 电路全局属性字典
        next_component_id_counter: 元件 ID 自增计数器
    """

    def __init__(self) -> None:
        """初始化空电路。"""
        self.components: Dict[str, ComponentModel] = {}
        self.wires: List[WireModel] = []
        self.properties: Dict[str, object] = {}

    # ---- 元件操作 ----

    def add_component(self, component: ComponentModel) -> None:
        """添加一个元件到电路中。

        Args:
            component: 要添加的元件模型
        """
        self.components[component.id] = component

    def remove_component(self, component_id: str) -> Optional[ComponentModel]:
        """从电路中移除指定元件。

        Args:
            component_id: 要移除的元件 ID

        Returns:
            被移除的元件模型，若不存在返回 None
        """
        return self.components.pop(component_id, None)

    def get_component(self, component_id: str) -> Optional[ComponentModel]:
        """根据 ID 获取元件。

        Args:
            component_id: 元件标识符

        Returns:
            对应的元件模型，未找到返回 None
        """
        return self.components.get(component_id)

    def get_component_by_id(self, comp_id: str) -> Optional[ComponentModel]:
        """根据唯一 ID 查找元件。

        Args:
            comp_id: 元件 ID 字符串（格式: comp_xxxxxxxx）

        Returns:
            匹配的 ComponentModel，未找到返回 None
        """
        return self.get_component(comp_id)

    def get_all_components(self) -> List[ComponentModel]:
        """获取所有元件列表。"""
        return list(self.components.values())

    # ---- 连线操作 ----

    def add_wire(self, wire: WireModel) -> None:
        """添加一条连线到电路中。

        Args:
            wire: 要添加的连线模型
        """
        self.wires.append(wire)

    def remove_wire(self, wire_id: str) -> Optional[WireModel]:
        """从电路中移除指定连线。

        Args:
            wire_id: 要移除的连线 ID

        Returns:
            被移除的连线模型，若不存在返回 None
        """
        for i, wire in enumerate(self.wires):
            if wire.id == wire_id:
                return self.wires.pop(i)
        return None

    def get_wire(self, wire_id: str) -> Optional[WireModel]:
        """根据 ID 获取连线。

        Args:
            wire_id: 连线标识符

        Returns:
            对应的连线模型，未找到返回 None
        """
        for wire in self.wires:
            if wire.id == wire_id:
                return wire
        return None

    def get_wires_for_pin(self, pin_ref: str) -> List[WireModel]:
        """获取连接到某引脚的所有连线。

        Args:
            pin_ref: 引脚引用 "comp_id:pin_id"

        Returns:
            关联的 WireModel 列表
        """
        result = []
        for wire in self.wires:
            if wire.start_pin_id == pin_ref or wire.end_pin_id == pin_ref:
                result.append(wire)
        return result

    # ---- 查询与状态 ----

    @property
    def component_count(self) -> int:
        """当前元件总数。"""
        return len(self.components)

    @property
    def wire_count(self) -> int:
        """当前连线总数。"""
        return len(self.wires)

    @property
    def is_empty(self) -> bool:
        """电路是否为空（无元件且无线）。"""
        return self.component_count == 0 and self.wire_count == 0

    def clear(self) -> None:
        """清空电路中的所有元件和连线。"""
        self.components.clear()
        self.wires.clear()
