"""
全局枚举定义 — 电路编辑器中使用的所有枚举类型。

本文件属于模型层，不依赖任何 GUI 框架。
"""

from enum import Enum, auto


class ComponentType(Enum):
    """元件类型枚举。

    定义电路编辑器支持的所有基础元件、数字元件和信号源类型。
    """

    # === 基础无源元件 ===
    RESISTOR = auto()          # 电阻
    CAPACITOR = auto()         # 电容
    INDUCTOR = auto()          # 电感

    # === 信号源与电源 ===
    GROUND = auto()            # 接地
    VCC = auto()               # 电源正极


class PinType(Enum):
    """引脚方向/类型枚举。"""

    INPUT = auto()     # 输入引脚
    OUTPUT = auto()    # 输出引脚
    BIDIR = auto()     # 双向引脚（如数据总线）


class WireMode(Enum):
    """连线模式枚举。"""

    ORTHOGONAL = auto()   # 正交折线（水平+垂直）
    BEZIER = auto()       # 贝塞尔曲线
    STRAIGHT = auto()     # 直线连接


class GridSize(Enum):
    """网格大小预设枚举。"""

    SMALL = 5       # 小网格
    MEDIUM = 10     # 中网格（默认）
    LARGE = 20      # 大网格
    XLARGE = 40     # 超大网格


class SelectionMode(Enum):
    """选择模式枚举。"""

    SINGLE = auto()     # 单选
    RECTANGLE = auto()  # 框选


class ToolMode(Enum):
    """当前工具模式枚举。"""

    SELECT = auto()     # 选择/移动工具
    WIRE = auto()       # 连线工具
    COMPONENT = auto()  # 放置元件工具
    PAN = auto()        # 平移视图
    ZOOM = auto()       # 缩放区域
