# CircuitUI 架构文档

## 一、分层架构总览

CircuitUI 采用严格的**自底向上分层架构**，共 9 层，依赖方向单向向下：

```
┌─────────────────────────────────────────────┐
│  8. 表现层 (ui/)     — 窗口、对话框、面板    │ ← 最上层，依赖所有下层
├─────────────────────────────────────────────┤
│  7. 视图层 (view/)   — QGraphicsScene/Item   │
├─────────────────────────────────────────────┤
│  6. 服务层 (service/) — 业务逻辑封装          │
├─────────────────────────────────────────────┤
│  5. 命令层 (command/) — Undo/Redo 命令模式    │
├─────────────────────────────────────────────┤
│  4. 模型层 (model/)   — 纯数据，零 GUI 依赖  │ ← 核心数据层
├─────────────────────────────────────────────┤
│  3. 工具层 (utils/)   — 几何计算、日志        │
├─────────────────────────────────────────────┤
│  2. 基础设施层(infra/)— EventBus, Settings   │
├─────────────────────────────────────────────┤
│  1. 应用层 (app/)     — 全局单例协调器        │
└─────────────────────────────────────────────┘
```

## 二、各层职责说明

### 1. 应用层 `app/`
- **职责**: 全局单例，持有 CommandStack、EventBus、ProjectModel、CircuitModel 的引用
- **核心类**: `Application`（单例模式）
- **依赖**: model, command, infra, service, utils
- **规则**: 所有其他层通过此层获取全局状态引用

### 2. 基础设施层 `infra/`
- **职责**: 提供跨层通用能力，无业务逻辑
- **核心类**:
  - `EventBus`: 发布-订阅事件总线（解耦层间通信的唯一通道）
  - `Settings`: 基于 QSettings 的配置持久化
  - `Serializer`: JSON 序列化/反序列化器
- **依赖**: model（仅用于类型标注）
- **规则**: 不导入任何 view/ui 类

### 3. 工具层 `utils/`
- **职责**: 纯函数工具集，零状态、零副作用
- **核心类**:
  - `geometry`: 点线距离计算、包围盒、贝塞尔曲线等几何函数
  - `logger`: 统一日志配置
- **依赖**: 无（纯 Python 标准库 + math）
- **规则**: 禁止任何 import from PySide6 / PyQt

### 4. 模型层 `model/`
- **职责**: 纯数据结构定义，电路的核心领域模型
- **核心类**:
  - `enums.py`: ComponentType, PinType, WireMode 等全部枚举
  - `circuit.py`: CircuitModel — 根容器，持有元件和连线列表
  - `component.py`: ComponentModel — 元件实例（id, type, position, rotation, properties）
  - `wire.py`: WireModel — 连线实例（start_pin, end_pin, points）
  - `pin.py`: PinModel — 引脚实例（name, direction, offset）
  - `project.py`: ProjectModel — 项目元信息
- **依赖**: 无（禁止导入 PySide6）
- **规则**: **绝对不能包含任何 GUI 类型引用**

### 5. 命令层 `command/`
- **职责**: 封装所有对 Model 的修改操作为可撤销命令
- **核心类**:
  - `CommandStack`: QUndoStack 封装的全局命令栈单例
  - `BaseCommand`: QUndoCommand 子类基类
  - `AddComponentCommand`: 添加元件
  - `DeleteCommand`: 删除元件/连线
  - `MoveCommand`: 移动元件
  - `ConnectWireCommand`: 创建连线
  - `PropertyChangeCommand`: 修改属性
- **依赖**: model, PySide6.QtWidgets（QUndoCommand）
- **规则**: 对 CircuitModel 的**任何增删改都必须通过本层**

### 6. 服务层 `service/`
- **职责**: 业务逻辑编排，协调 Model 操作与事件通知
- **核心类**:
  - `CircuitService`: 元件增删查、连线管理、连接验证
  - `FileService`: JSON 格式项目文件读写
  - `ValidationService`: DRC 设计规则检查
  - `ExportService`: PNG/SVG/PDF 导出
- **依赖**: model, command, infra, utils, view（ExportService 需要 QGraphicsScene）
- **规则**: 通过 CommandStack 执行修改操作，通过 EventBus 发布通知

### 7. 视图层 `view/`
- **职责**: 将 Model 数据渲染为可视图形元素，处理用户交互
- **核心类**:
  - `CircuitScene(QGraphicsScene)`: 场景管理、网格背景绘制
  - `CircuitView(QGraphicsView)`: 视口控制、缩放平移交互
  - `BaseCircuitItem(QGraphicsItem)`: 图元基类（选中/悬停行为）
  - `ComponentItem`: 元件符号绘制
  - `WireItem`: 连线绘制（贝塞尔/正交）
  - `PinItem`: 引脚节点绘制
  - `SelectionBox`: 框选矩形
- **依赖**: model, infra, utils, PySide6.QtWidgets
- **规则**: View 是 Model 的视觉表示，通过 EventBus 保持同步

### 8. 表现层 `ui/`
- **职责**: 组装窗口框架、菜单、工具栏、Dock 面板、对话框
- **核心类**:
  - `MainWindow(QMainWindow)`: 主窗口框架
  - `ComponentDock(QDockWidget)`: 左侧元件库面板
  - `PropertyDock(QDockWidget)`: 右侧属性编辑面板
  - `AboutDialog(QDialog)`: 关于对话框
- **依赖**: view, service, command, app, model, infra, PySide6.QtWidgets
- **规则**: 仅负责 UI 组装与事件绑定，不直接操作 Model 数据

## 三、调用规则

### ✅ 允许的调用方式

```
ui → view → command → model          （正常链路）
ui → service → command → model       （通过服务层编排）
service → infra.event_bus.publish()   （发布事件通知）
view → infra.event_bus.subscribe()    （订阅事件更新）
command → model.*                     （命令执行时修改模型）
```

### ❌ 禁止的违规示例

```python
# 违规 1: model 层导入 GUI 类型
# ❌ model/component.py 中: from PySide6.QtCore import QPointF
# ✅ 使用 tuple[float, float] 替代坐标表示

# 违规 2: 跳过 Command 直接修改 Model
# ❌ ui/main_window.py 中: self.circuit.add_component(comp)
# ✅ self.app.circuit_service.add_component(...)

# 违规 3: 下层反向依赖上层
# ❌ model/circuit.py 中: from ui.main_window import MainWindow
# ✅ 通过 EventBus 解耦通信

# 违规 4: View 层直接调用 Service
# ❌ view/items/component_item.py 中: circuit_service.delete(...)
# ✅ 通过 EventBus 发布事件，由 UI 层的 handler 调用 Service
```

## 四、事件驱动通信协议

| 事件名 | 发送方 | 参数 | 说明 |
|--------|--------|------|------|
| `component_added` | CircuitService | component_id | 新元件已添加 |
| `components_deleted` | CircuitService | component_ids | 元件已删除 |
| `components_moved` | MoveCommand | component_ids | 元件已移动 |
| `wire_connected` | ConnectWireCommand | wire_id | 新连线已创建 |
| `component_properties_changed` | PropertyDock | component_id | 属性已修改 |
| `item_selection_changed` | BaseCircuitItem | item_id, selected | 选中状态变化 |
| `view_zoom_changed` | CircuitView | zoom_level | 缩放级别变化 |
| `file_saved` | FileService | path | 文件已保存 |
| `file_loaded` | FileService | path | 文件已加载 |
| `project_new` | Application | project_name | 新建项目 |

## 五、文件统计

| 层级 | 文件数 | 核心职责 |
|------|--------|----------|
| app/ | 2 | 全局单例 |
| infra/ | 4 | 事件总线、配置、序列化 |
| utils/ | 3 | 几何工具、日志 |
| model/ | 7 | 枚举、电路、元件、连线、引脚、项目 |
| command/ | 8 | 命令栈 + 5 个具体命令 |
| service/ | 4 | 电路、文件、验证、导出 |
| view/ | 9 | 场景、视图 + 5 种图元 |
| ui/ | 6 | 主窗口、两个 Dock、对话框 |
| 根目录 | 4 | 入口、架构文档、许可证、依赖 |
| **合计** | **47** | |
