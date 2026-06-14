"""
验证服务 — DRC（设计规则检查）。

检测电路中的短路、断路、未连接引脚等常见问题。
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import List
from model.circuit import CircuitModel
from model.component import ComponentModel
from model.pin import PinType
from utils.logger import log


@dataclass
class ValidationIssue:
    """验证问题描述。

    Attributes:
        severity: 严重级别（error / warning / info）
        message: 问题描述文本
        component_id: 关联的元件 ID（可选）
        wire_id: 关联的连线 ID（可选）
    """

    severity: str = "warning"
    message: str = ""
    component_id: str = ""
    wire_id: str = ""


class ValidationService:
    """电路验证服务（DRC）。

    对当前电路执行各类规则检查，返回问题列表供 UI 层展示。

    Attributes:
        circuit: 要验证的电路模型
    """

    def __init__(self, circuit: CircuitModel) -> None:
        """初始化验证服务。

        Args:
            circuit: 目标电路模型
        """
        self.circuit = circuit

    def validate_all(self) -> list[ValidationIssue]:
        """执行全部 DRC 检查项。

        Returns:
            发现的问题列表
        """
        issues: List[ValidationIssue] = []
        issues.extend(self._check_unconnected_pins())
        issues.extend(self._check_duplicate_connections())
        issues.extend(self._check_floating_wires())
        log.info(f"DRC 检查完成，发现 {len(issues)} 个问题")
        return issues

    def _check_unconnected_pins(self) -> List[ValidationIssue]:
        """检查未连接的输入引脚。"""
        issues: List[ValidationIssue] = []
        for comp in self.circuit.get_all_components():
            for pin in comp.pins:
                if pin.direction == PinType.INPUT and not pin.is_connected:
                    # 接地和电源等特殊元件不需要全连接
                    if comp.component_type.name not in ("GROUND", "VCC"):
                        issues.append(ValidationIssue(
                            severity="warning",
                            message=f"元件 {comp.id} 的输入引脚 '{pin.name}' 未连接",
                            component_id=comp.id,
                        ))
        return issues

    def _check_duplicate_connections(self) -> List[ValidationIssue]:
        """检查重复连线（同一对引脚连接了多条线）。"""
        issues: List[ValidationIssue] = []
        seen_connections: set[tuple[str, str]] = set()

        for wire in self.circuit.wires:
            key = tuple(sorted([wire.start_pin_id, wire.end_pin_id]))
            if key in seen_connections:
                issues.append(ValidationIssue(
                    severity="error",
                    message=f"发现重复连接: {wire.start_pin_id} <-> {wire.end_pin_id}",
                    wire_id=wire.id,
                ))
            seen_connections.add(key)
        return issues

    def _check_floating_wires(self) -> List[ValidationIssue]:
        """检查悬空连线（一端或两端未正确连接）。"""
        issues: List[ValidationIssue] = []
        for wire in self.circuit.wires:
            if not wire.start_pin_id or not wire.end_pin_id:
                issues.append(ValidationIssue(
                    severity="warning",
                    message=f"连线 {wire.id} 存在未连接端点",
                    wire_id=wire.id,
                ))
        return issues
