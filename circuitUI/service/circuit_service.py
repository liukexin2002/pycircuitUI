"""
电路服务 — 电路核心操作的统一入口。

封装元件增删查、连线管理、选择操作等业务逻辑，
通过 CommandStack 执行所有修改操作，通过 EventBus 发布事件通知。
"""

from __future__ import annotations
import os
import logging
from typing import List, Optional, Tuple
from model.circuit import CircuitModel
from model.component import ComponentModel
from model.enums import ComponentType, PinType
from model.pin import PinModel
from model.wire import WireModel
from command.command_stack import CommandStack
from command.commands.add_component import AddComponentCommand
from command.commands.delete_command import DeleteCommand
from command.commands.move_command import MoveCommand
from command.commands.connect_wire import ConnectWireCommand
from infra.event_bus import EventBus
from utils.logger import log

# 复用拖放日志文件
_LOG_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "drag_drop_debug.log")
_svc_logger = logging.getLogger("DragDrop.Service")
_svc_logger.setLevel(logging.DEBUG)
if not _svc_logger.handlers:
    _fh = logging.FileHandler(_LOG_FILE, mode='a', encoding='utf-8')
    _fh.setFormatter(logging.Formatter('%(asctime)s.%(msecs)03d [%(name)s] %(message)s', datefmt='%H:%M:%S'))
    _svc_logger.addHandler(_fh)


class CircuitService:
    """电路业务服务。

    作为电路操作的门面（Facade），所有对 CircuitModel 的修改都应
    通过本服务的方法进行，以确保命令模式和事件通知的一致性。

    Attributes:
        circuit: 当前操作的电路模型引用
        command_stack: 命令栈实例
        event_bus: 事件总线实例
    """

    def __init__(self, circuit: CircuitModel) -> None:
        """初始化电路服务。

        Args:
            circuit: 要管理的电路模型
        """
        self.circuit = circuit
        self.command_stack = CommandStack.instance()
        self.event_bus = EventBus.instance()

    # ---- 元件操作 ----

    def add_component(
        self,
        comp_type: ComponentType,
        position: Tuple[float, float],
        rotation: int = 0,
    ) -> ComponentModel:
        """在指定位置添加一个新元件。

        通过 AddComponentCommand 执行，支持 Undo/Redo。

        Args:
            comp_type: 元件类型枚举值
            position: 放置位置坐标 (x, y)
            rotation: 初始旋转角度

        Returns:
            新创建的 ComponentModel 实例
        """
        component = ComponentModel(
            comp_type=comp_type,
            position=position,
        )
        component.rotation = rotation

        # 根据类型自动创建默认引脚
        self._setup_default_pins(component)

        cmd = AddComponentCommand(self.circuit, component)
        self.command_stack.push(cmd)

        self.event_bus.publish("component_added", component_id=component.id)
        log.info(f"已添加元件: {component.id} ({comp_type.name})")
        return component

    def place_component(self, comp_type: ComponentType, x: float, y: float) -> ComponentModel:
        """在画布上放置一个新元件（通过 CommandStack，支持撤销）。

        使用 ComponentModel 工厂方法创建带有默认引脚的元件实例，
        通过 AddComponentCommand 执行可撤销操作，
        并发布事件通知视图层创建对应的视觉图元。

        Args:
            comp_type: 要放置的元件类型
            x: 场景 X 坐标（应已吸附到网格）
            y: 场景 Y 坐标（应已吸附到网格）

        Returns:
            新创建的 ComponentModel 实例
        """
        _svc_logger.info(
            "[NODE-5 Service] place_component(%s, %.1f, %.1f) called",
            comp_type.name, x, y
        )

        # 使用工厂方法创建带默认引脚的元件
        component = ComponentModel.create_with_default_pins(comp_type, x, y)

        _svc_logger.info(
            "[NODE-5 Service] model created: id=%s, pins=%d",
            component.id, len(component.pins)
        )

        # 推入命令栈以支持 Undo/Redo
        cmd = AddComponentCommand(self.circuit, component)
        CommandStack.instance().push(cmd)

        _svc_logger.info(
            "[NODE-5 Service] command pushed. circuit.components count=%d",
            len(self.circuit.components)
        )

        # 发布事件通知视图层创建视觉图元
        from infra.event_bus import EventBus
        EventBus.instance().publish("component_added", component_id=component.id)

        return component

    def delete_components(self, component_ids: List[str]) -> None:
        """删除指定的一个或多个元件及其关联连线。

        Args:
            component_ids: 要删除的元件 ID 列表
        """
        components = []
        wires_to_delete: list[WireModel] = []

        for cid in component_ids:
            comp = self.circuit.get_component(cid)
            if comp:
                components.append(comp)
                # 收集关联的连线
                for pin in comp.pins:
                    pin_ref = WireModel.make_pin_ref(cid, pin.id)
                    for wire in self.circuit.get_wires_for_pin(pin_ref):
                        if wire not in wires_to_delete:
                            wires_to_delete.append(wire)

        if components or wires_to_delete:
            cmd = DeleteCommand(self.circuit, components=components, wires=wires_to_delete)
            self.command_stack.push(cmd)
            self.event_bus.publish("components_deleted", component_ids=component_ids)
            log.info(f"已删除 {len(components)} 个元件, {len(wires_to_delete)} 条连线")

    def move_components(
        self,
        components: List[ComponentModel],
        new_positions: dict[str, Tuple[float, float]],
    ) -> None:
        """移动一组元件到新位置。

        Args:
            components: 要移动的元件列表
            new_positions: 目标位置字典 {component_id: (x, y)}
        """
        cmd = MoveCommand(self.circuit, components, new_positions)
        self.command_stack.push(cmd)
        self.event_bus.publish("components_moved", component_ids=[c.id for c in components])

    # ---- 连线操作 ----

    def connect_pins(
        self,
        start_comp_id: str,
        start_pin_id: str,
        end_comp_id: str,
        end_pin_id: str,
        points: list[Tuple[float, float]] | None = None,
    ) -> Optional[WireModel]:
        """在两个引脚之间创建连线。

        执行连接合法性验证后，通过 ConnectWireCommand 创建连线。

        Args:
            start_comp_id: 起始元件 ID
            start_pin_id: 起始引脚 ID
            end_comp_id: 终止元件 ID
            end_pin_id: 终止引脚 ID
            points: 连线路径点列表（可选）

        Returns:
            新创建的 WireModel，验证失败返回 None
        """
        if not self._validate_connection(start_comp_id, start_pin_id, end_comp_id, end_pin_id):
            log.warning("连线验证失败，取消连接")
            return None

        start_ref = WireModel.make_pin_ref(start_comp_id, start_pin_id)
        end_ref = WireModel.make_pin_ref(end_comp_id, end_pin_id)

        wire = WireModel(
            start_pin_id=start_ref,
            end_pin_id=end_ref,
            points=points or [],
        )

        cmd = ConnectWireCommand(self.circuit, wire)
        self.command_stack.push(cmd)

        # 更新引脚的连接状态
        start_pin_model = self._find_pin_model(start_comp_id, start_pin_id)
        end_pin_model = self._find_pin_model(end_comp_id, end_pin_id)
        if start_pin_model:
            start_pin_model.connect(wire.id)
        if end_pin_model:
            end_pin_model.connect(wire.id)

        self.event_bus.publish("wire_connected", wire_id=wire.id)
        log.info(f"已创建连线: {wire.id}")
        return wire

    # ---- 查询操作 ----

    def find_component_at(self, x: float, y: float, tolerance: float = 10.0) -> Optional[ComponentModel]:
        """查找位于指定坐标处的元件。

        Args:
            x: x 坐标
            y: y 坐标
            tolerance: 匹配容差（像素）

        Returns:
            命中的元件模型，未找到返回 None
        """
        for comp in self.circuit.get_all_components():
            cx, cy = comp.position
            if abs(cx - x) <= tolerance and abs(cy - y) <= tolerance:
                return comp
        return None

    def find_components_in_rect(
        self,
        x: float, y: float, width: float, height: float,
    ) -> List[ComponentModel]:
        """查找矩形区域内的所有元件。

        Args:
            x: 矩形左上角 x
            y: 矩形左上角 y
            width: 矩形宽度
            height: 矩形高度

        Returns:
            区域内元件列表
        """
        result = []
        for comp in self.circuit.get_all_components():
            cx, cy = comp.position
            if x <= cx <= x + width and y <= cy <= y + height:
                result.append(comp)
        return result

    def get_component_by_id(self, component_id: str) -> Optional[ComponentModel]:
        """根据 ID 查找元件。"""
        return self.circuit.get_component(component_id)

    # ---- 内部辅助方法 ----

    def _setup_default_pins(self, component: ComponentModel) -> None:
        """根据元件类型自动创建默认引脚配置。

        Args:
            component: 目标元件
        """
        pin_configs = {
            ComponentType.RESISTOR: [
                ("1", PinType.INPUT, (-30, 0)),
                ("2", PinType.OUTPUT, (30, 0)),
            ],
            ComponentType.CAPACITOR: [
                ("+", PinType.INPUT, (-20, 0)),
                ("-", PinType.OUTPUT, (20, 0)),
            ],
            ComponentType.GROUND: [
                ("GND", PinType.OUTPUT, (0, 15)),
            ],
            ComponentType.VCC: [
                ("VCC", PinType.OUTPUT, (0, -15)),
            ],
            ComponentType.NOT_GATE: [
                ("IN", PinType.INPUT, (-25, 0)),
                ("OUT", PinType.OUTPUT, (25, 0)),
            ],
            ComponentType.AND_GATE: [
                ("A", PinType.INPUT, (-25, -10)),
                ("B", PinType.INPUT, (-25, 10)),
                ("OUT", PinType.OUTPUT, (25, 0)),
            ],
            ComponentType.OR_GATE: [
                ("A", PinType.INPUT, (-25, -10)),
                ("B", PinType.INPUT, (-25, 10)),
                ("OUT", PinType.OUTPUT, (25, 0)),
            ],
            ComponentType.OPAMP: [
                ("V+", PinType.INPUT, (0, -30)),
                ("V-", PinType.INPUT, (0, 30)),
                ("IN+", PinType.INPUT, (-30, -12)),
                ("IN-", PinType.INPUT, (-30, 12)),
                ("OUT", PinType.OUTPUT, (35, 0)),
            ],
        }

        config = pin_configs.get(component.component_type, [])
        for name, direction, offset in config:
            pin = PinModel(name=name, direction=direction, offset=offset)
            component.add_pin(pin)

    def _validate_connection(
        self,
        start_comp_id: str, start_pin_id: str,
        end_comp_id: str, end_pin_id: str,
    ) -> bool:
        """验证连线的合法性。

        检查规则：
        - 不能连接到自身
        - 不能重复连接同一对引脚
        - 输出不能连输出、输入不能连输入

        Args:
            start_comp_id: 起始元件 ID
            start_pin_id: 起始引脚 ID
            end_comp_id: 终止元件 ID
            end_pin_id: 终止引脚 ID

        Returns:
            验证通过返回 True
        """
        if start_comp_id == end_comp_id and start_pin_id == end_pin_id:
            return False

        start_pin = self._find_pin_model(start_comp_id, start_pin_id)
        end_pin = self._find_pin_model(end_comp_id, end_pin_id)

        if start_pin and end_pin:
            # 同向引脚不能直接相连
            if start_pin.direction == end_pin.direction:
                return False

        # 检查是否已存在相同连接
        start_ref = WireModel.make_pin_ref(start_comp_id, start_pin_id)
        end_ref = WireModel.make_pin_ref(end_comp_id, end_pin_id)
        for wire in self.circuit.wires:
            if (wire.start_pin_id == start_ref and wire.end_pin_id == end_ref) or \
               (wire.start_pin_id == end_ref and wire.end_pin_id == start_ref):
                return False

        return True

    def _find_pin_model(self, comp_id: str, pin_id: str) -> Optional[PinModel]:
        """根据元件 ID 和引脚 ID 查找引脚模型。

        Args:
            comp_id: 元件 ID
            pin_id: 引脚 ID

        Returns:
            对应的 PinModel，未找到返回 None
        """
        comp = self.circuit.get_component(comp_id)
        if comp:
            return comp.get_pin_by_id(pin_id)
        return None
