"""
JSON 序列化/反序列化器 — 负责模型数据与 JSON 之间的转换。

提供 CircuitModel、ComponentModel 等模型对象的序列化与反序列化能力，
供 FileService 调用以实现项目文件的读写。
"""

import json
from typing import Any, Dict, List
from model.circuit import CircuitModel
from model.component import ComponentModel
from model.wire import WireModel
from model.pin import PinModel
from model.project import ProjectModel


class Serializer:
    """电路数据序列化器。

    将内存中的模型对象转换为 JSON 可存储格式，
    以及将 JSON 数据还原为模型对象实例。
    """

    @staticmethod
    def serialize_project(project: ProjectModel, circuit: CircuitModel) -> str:
        """将项目和电路数据序列化为 JSON 字符串。

        Args:
            project: 项目信息模型
            circuit: 电路数据模型

        Returns:
            格式化的 JSON 字符串
        """
        data: Dict[str, Any] = {
            "version": "1.0",
            "project": Serializer._serialize_project(project),
            "circuit": Serializer._serialize_circuit(circuit),
        }
        return json.dumps(data, indent=2, ensure_ascii=False)

    @staticmethod
    def deserialize_project(json_str: str) -> tuple[ProjectModel, CircuitModel]:
        """从 JSON 字符串还原项目和电路数据。

        Args:
            json_str: JSON 格式的字符串

        Returns:
            (ProjectModel, CircuitModel) 元组
        """
        data = json.loads(json_str)
        project = Serializer._deserialize_project(data.get("project", {}))
        circuit = Serializer._deserialize_circuit(data.get("circuit", {}))
        return project, circuit

    # ---- 内部方法：各模型类型的序列化/反序列化 ----

    @staticmethod
    def _serialize_project(project: ProjectModel) -> Dict[str, Any]:
        """序列化项目信息。"""
        return {
            "name": project.name,
            "path": project.path,
            "version": project.version,
        }

    @staticmethod
    def _deserialize_project(data: Dict[str, Any]) -> ProjectModel:
        """反序列化项目信息。"""
        return ProjectModel(
            name=data.get("name", "未命名项目"),
            path=data.get("path", ""),
            version=data.get("version", "1.0"),
        )

    @staticmethod
    def _serialize_circuit(circuit: CircuitModel) -> Dict[str, Any]:
        """序列化电路数据。"""
        return {
            "components": [Serializer._serialize_component(c) for c in circuit.components],
            "wires": [Serializer._serialize_wire(w) for w in circuit.wires],
            "properties": circuit.properties,
        }

    @staticmethod
    def _deserialize_circuit(data: Dict[str, Any]) -> CircuitModel:
        """反序列化电路数据。"""
        circuit = CircuitModel()
        for comp_data in data.get("components", []):
            component = Serializer._deserialize_component(comp_data)
            circuit.add_component(component)
        for wire_data in data.get("wires", []):
            wire = Serializer._deserialize_wire(wire_data)
            circuit.add_wire(wire)
        circuit.properties = data.get("properties", {})
        return circuit

    @staticmethod
    def _serialize_component(component: ComponentModel) -> Dict[str, Any]:
        """序列化单个元件。"""
        return {
            "id": component.id,
            "component_type": component.component_type.value if hasattr(component.component_type, 'value') else str(component.component_type),
            "position": {"x": component.position[0], "y": component.position[1]},
            "rotation": component.rotation,
            "properties": component.properties,
            "pins": [
                {"id": p.id, "name": p.name, "direction": p.direction.value if hasattr(p.direction, 'value') else str(p.direction),
                 "offset": {"x": p.offset[0], "y": p.offset[1]}}
                for p in component.pins
            ],
        }

    @staticmethod
    def _deserialize_component(data: Dict[str, Any]) -> ComponentModel:
        """反序列化单个元件。"""
        from model.enums import ComponentType, PinType
        pos = data.get("position", {"x": 0, "y": 0})
        component = ComponentModel(
            comp_type=ComponentType(data["component_type"]),
            position=(pos["x"], pos["y"]),
            comp_id=data.get("id"),
        )
        component.rotation = data.get("rotation", 0)
        component.properties = data.get("properties", {})
        for pin_data in data.get("pins", []):
            offset = pin_data.get("offset", {"x": 0, "y": 0})
            pin = PinModel(
                pin_id=pin_data.get("id"),
                name=pin_data.get("name", ""),
                direction=PinType(pin_data["direction"]),
                offset=(offset["x"], offset["y"]),
            )
            component.add_pin(pin)
        return component

    @staticmethod
    def _serialize_wire(wire: WireModel) -> Dict[str, Any]:
        """序列化单条连线。"""
        return {
            "id": wire.id,
            "start_pin_id": wire.start_pin_id,
            "end_pin_id": wire.end_pin_id,
            "points": [{"x": p[0], "y": p[1]} for p in wire.points],
        }

    @staticmethod
    def _deserialize_wire(data: Dict[str, Any]) -> WireModel:
        """反序列化单条连线。"""
        points = data.get("points", [])
        return WireModel(
            wire_id=data.get("id"),
            start_pin_id=data.get("start_pin_id", ""),
            end_pin_id=data.get("end_pin_id", ""),
            points=[(p["x"], p["y"]) for p in points],
        )
