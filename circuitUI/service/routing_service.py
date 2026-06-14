"""
正交避障路由服务 — 纯 Python 实现的连线避障布线引擎。

核心算法流程：
  1. 障碍物注册：将元件包围盒（含缓冲距）注册为障碍矩形
  2. 可见图构建：障碍物角点 + 终端投影点 → 正交连接图
  3. A* 寻路：在正交网格图上搜索最短避障路径
  4. 路径平滑：移除冗余中间拐点，优化路径

兼容 libavoid 的核心概念：
  - Router       → RoutingService（路由引擎）
  - ShapeRef     → add_obstacle() / remove_obstacle()
  - ConnRef      → route() 返回路径点
  - OrthogonalRouting → 固定使用正交模式
"""

from __future__ import annotations
import heapq
import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple, Set


# ---------------------------------------------------------------------------
# 类型别名
# ---------------------------------------------------------------------------
Point = Tuple[float, float]
Rect = Tuple[float, float, float, float]  # x, y, w, h


# ---------------------------------------------------------------------------
# 数据结构
# ---------------------------------------------------------------------------

@dataclass(order=False)
class Obstacle:
    """障碍物（对应 libavoid 的 ShapeRef）。

    表示电路画布上一个不可穿越的矩形区域，
    通常由元件的包围盒加上缓冲距离构成。
    """
    obs_id: str
    rect: Rect
    buffer: float = 8.0

    @property
    def padded_rect(self) -> Rect:
        """返回加了缓冲距后的扩展矩形。"""
        x, y, w, h = self.rect
        b = self.buffer
        return (x - b, y - b, w + 2 * b, h + 2 * b)

    @property
    def corners(self) -> List[Point]:
        """返回扩展矩形的四个角点。"""
        px, py, pw, ph = self.padded_rect
        return [
            (px, py),
            (px + pw, py),
            (px + pw, py + ph),
            (px, py + ph),
        ]

    @property
    def edges(self) -> List[Tuple[Point, Point]]:
        """返回扩展矩形的四条边（有向）。"""
        px, py, pw, ph = self.padded_rect
        return [
            ((px, py), (px + pw, py)),       # 上边（Y=min）
            ((px + pw, py), (px + pw, py + ph)),  # 右边
            ((px, py + ph), (px + pw, py + ph)),  # 下边
            ((px, py), (px, py + ph)),       # 左边
        ]

    def contains_point(self, p: Point) -> bool:
        """检查点是否在扩展矩形内部（含边界）。"""
        px, py, pw, ph = self.padded_rect
        return px <= p[0] <= px + pw and py <= p[1] <= py + ph

    def intersects_segment(self, a: Point, b: Point) -> bool:
        """检查线段是否与扩展矩形内部区域相交。"""
        px, py, pw, ph = self.padded_rect
        # 快速排除
        if (max(a[0], b[0]) < px or min(a[0], b[0]) > px + pw
                or max(a[1], b[1]) < py or min(a[1], b[1]) > py + ph):
            return False
        return _segment_intersects_rect(a, b, (px, py, pw, ph))


@dataclass
class RouteResult:
    """路由计算结果。"""
    points: List[Point] = field(default_factory=list)
    success: bool = True
    cost: float = 0.0


# ---------------------------------------------------------------------------
# 内部几何工具函数
# ---------------------------------------------------------------------------

def _segment_intersects_rect(a: Point, b: Point, rect: Rect) -> bool:
    """检测线段 AB 是否与矩形内部区域相交。"""
    x, y, w, h = rect
    eps = 0.01

    dx = b[0] - a[0]
    dy = b[1] - a[1]

    if abs(dx) < 1e-8 and abs(dy) < 1e-8:
        return x + eps < a[0] < x + w - eps and y + eps < a[1] < y + h - eps

    t_min, t_max = 0.0, 1.0
    for p, d, low, high in [(a[0], dx, x, x + w), (a[1], dy, y, y + h)]:
        if abs(d) < 1e-8:
            if p < low or p > high:
                return False
        else:
            t1 = (low - p) / d
            t2 = (high - p) / d
            if t1 > t2:
                t1, t2 = t2, t1
            t_min = max(t_min, t1)
            t_max = min(t_max, t2)
            if t_min > t_max + eps:
                return False

    # 有内部交集（允许微小边缘接触，但穿过算相交）
    return t_max > t_min + eps


def _manhattan(a: Point, b: Point) -> float:
    """曼哈顿距离。"""
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def _in_any_obstacle(p: Point, obstacles: List[Obstacle]) -> bool:
    """检查点是否在任何障碍物内部。"""
    return any(obs.contains_point(p) for obs in obstacles)


def _crosses_obstacle(a: Point, b: Point,
                      obstacles: List[Obstacle],
                      exclude_id: str = "") -> bool:
    """检查线段是否穿过任何障碍物内部。

    注意：沿障碍物边界的正交线段不算穿过（允许贴边绕行）。
    """
    for obs in obstacles:
        if obs.obs_id == exclude_id:
            continue
        px, py, pw, ph = obs.padded_rect
        # 快速排除：线段包围盒与矩形不重叠
        if (max(a[0], b[0]) < px or min(a[0], b[0]) > px + pw
                or max(a[1], b[1]) < py or min(a[1], b[1]) > py + ph):
            continue
        # 正交线段沿边界的情况 → 不算穿过
        is_h = abs(a[1] - b[1]) < 1.0
        is_v = abs(a[0] - b[0]) < 1.0
        if is_h and (abs(a[1] - py) < 1.0 or abs(a[1] - (py + ph)) < 1.0):
            continue  # 沿上下边滑动
        if is_v and (abs(a[0] - px) < 1.0 or abs(a[0] - (px + pw)) < 1.0):
            continue  # 沿左右边滑动
        # 其他情况用精确相交检测
        if obs.intersects_segment(a, b):
            return True
    return False


def _snap(p: Point, grid: float = 0.5) -> Point:
    """坐标吸附到亚像素网格。"""
    return (round(p[0] / grid) * grid, round(p[1] / grid) * grid)


# ---------------------------------------------------------------------------
# 可视图构建器 — 核心改进版
# ---------------------------------------------------------------------------

class VisibilityGraphBuilder:
    """正交可见性图构建器。

    关键改进：
    - 不仅用障碍物角点，还生成终端投影点
    - 投影点确保每个终端至少能连到图中若干节点
    """

    def __init__(self, obstacles: List[Obstacle]):
        self.obstacles = obstacles

    def build(self, start: Point, end: Point,
              exclude_start: str = "",
              exclude_end: str = "") -> Dict[Point, List[Tuple[Point, float]]]:
        """构建完整的正交可见性邻接表。

        节点来源：
          1. 起点、终点
          2. 所有障碍物扩展矩形的 4 个角点
          3. 起/终点的水平/垂直投影到各障碍物边的交点
        """
        s = _snap(start)
        e = _snap(end)

        # ---- 收集所有节点 ----
        node_set: Set[Point] = {s, e}

        # 障碍物角点（始终保留——路由需要在边界绕行）
        for obs in self.obstacles:
            for c in obs.corners:
                p = _snap(c)
                node_set.add(p)

        # 终端投影点：从起点/终点向各障碍物边做水平/垂直投影
        proj_points = self._projection_points(s, e)
        node_set.update(proj_points)

        nodes = list(node_set)

        # ---- 构建邻接表 ----
        adj: Dict[Point, List[Tuple[Point, float]]] = {n: [] for n in nodes}

        n_count = len(nodes)
        for i in range(n_count):
            for j in range(i + 1, n_count):
                a, b = nodes[i], nodes[j]
                if self._can_connect(a, b, exclude_start, exclude_end):
                    cost = _manhattan(a, b)
                    adj[a].append((b, cost))
                    adj[b].append((a, cost))

        return adj

    def _projection_points(self, start: Point,
                            end: Point) -> List[Point]:
        """生成终端的投影点集。

        策略：
        1. 终端向各障碍物四边做正交投影（线与边的交点）
        2. 终端水平/垂直延伸线与障碍物边界的切点
        3. 障碍物角点的 X/Y 延伸到终端坐标线的交点
        """
        projections: Set[Point] = set()

        for terminal in [start, end]:
            tx, ty = terminal
            for obs in self.obstacles:
                px, py, pw, ph = obs.padded_rect
                x_min, x_max = px, px + pw
                y_min, y_max = py, py + ph

                # --- 策略1：终端坐标落在障碍物边范围内时的投影 ---
                # 垂直投影到上/下边：(tx, y_min) 或 (tx, y_max)
                if x_min - 0.5 <= tx <= x_max + 0.5:
                    for edge_y in [y_min, y_max]:
                        pt = _snap((tx, edge_y))
                        if not _in_any_obstacle(pt, self.obstacles):
                            projections.add(pt)
                # 水平投影到左/右边：(x_min, ty) 或 (x_max, ty)
                if y_min - 0.5 <= ty <= y_max + 0.5:
                    for edge_x in [x_min, x_max]:
                        pt = _snap((edge_x, ty))
                        if not _in_any_obstacle(pt, self.obstacles):
                            projections.add(pt)

                # --- 策略2：终端延伸线与障碍物的切点 ---
                # 从终端出发的水平线 ty 与障碍物左右边界交点
                if ty < y_max and ty > y_min:
                    for bx in [x_min, x_max]:
                        pt = _snap((bx, ty))
                        if not _in_any_obstacle(pt, self.obstacles):
                            projections.add(pt)
                # 从终端出发的垂直线 tx 与障碍物上下边界交点
                if tx < x_max and tx > x_min:
                    for by in [y_min, y_max]:
                        pt = _snap((tx, by))
                        if not _in_any_obstacle(pt, self.obstacles):
                            projections.add(pt)

                # --- 策略3：障碍物角点延伸到终端坐标线 ---
                # 角点的 X 坐标 + 终端的 Y 坐标
                for cx in [x_min, x_max]:
                    pt = _snap((cx, ty))
                    if not _in_any_obstacle(pt, self.obstacles):
                        projections.add(pt)
                # 角点的 Y 坐标 + 终端的 X 坐标
                for cy in [y_min, y_max]:
                    pt = _snap((tx, cy))
                    if not _in_any_obstacle(pt, self.obstacles):
                        projections.add(pt)

        return list(projections)

    def _can_connect(self, a: Point, b: Point,
                     excl1: str, excl2: str) -> bool:
        """判断两点能否建立正交可见连接。"""
        # 必须水平或垂直共线
        is_h = abs(a[1] - b[1]) < 1.0
        is_v = abs(a[0] - b[0]) < 1.0
        if not is_h and not is_v:
            return False
        # 不穿过障碍物
        if _crosses_obstacle(a, b, self.obstacles, exclude_id=excl1):
            return False
        if _crosses_obstacle(a, b, self.obstacles, exclude_id=excl2):
            return False
        return True


# ---------------------------------------------------------------------------
# A* 寻路器
# ---------------------------------------------------------------------------

class AStarRouter:
    """A* 最短路径搜索（正交版，带拐角惩罚）。"""

    TURN_PENALTY = 3.0

    def find_path(
        self,
        adj: Dict[Point, List[Tuple[Point, float]]],
        start: Point,
        goal: Point,
    ) -> Optional[List[Point]]:
        """在邻接表上执行 A* 搜索，返回原始坐标路径。"""
        s = _snap(start)
        g = _snap(goal)

        if _manhattan(s, g) < 1.0:
            return [start, goal]

        # 确保节点存在
        if s not in adj:
            adj[s] = []
        if g not in adj:
            adj[g] = []

        # 检查直接可达
        for nbr, _ in adj.get(s, []):
            if _manhattan(nbr, g) < 1.0:
                return [start, goal]

        counter = 0
        open_heap: list = []
        came_from: Dict[Point, Tuple[Point, str]] = {}
        g_score: Dict[Point, float] = {s: 0.0}

        h0 = self._chebyshev(s, g)
        heapq.heappush(open_heap, (h0, counter, s))
        open_set: Set[Point] = {s}
        closed_set: Set[Point] = set()

        while open_heap:
            _, _, current = heapq.heappop(open_heap)
            open_set.discard(current)

            if current in closed_set:
                continue
            closed_set.add(current)

            # 到达目标（宽松匹配）
            if _manhattan(current, g) < 1.0:
                return self._reconstruct(came_from, current, start, goal)

            cur_g = g_score.get(current, float("inf"))

            for neighbor, base_cost in adj.get(current, []):
                if neighbor in closed_set:
                    continue

                direction = "H" if abs(neighbor[1] - current[1]) < 1.0 else "V"
                turn_cost = 0.0
                if current in came_from:
                    prev_dir = came_from[current][1]
                    if prev_dir and prev_dir != direction:
                        turn_cost = self.TURN_PENALTY

                tentative_g = cur_g + base_cost + turn_cost

                if tentative_g < g_score.get(neighbor, float("inf")):
                    came_from[neighbor] = (current, direction)
                    g_score[neighbor] = tentative_g
                    f_score = tentative_g + self._chebyshev(neighbor, g)

                    if neighbor not in open_set:
                        counter += 1
                        heapq.heappush(open_heap, (f_score, counter, neighbor))
                        open_set.add(neighbor)

        return None

    @staticmethod
    def _chebyshev(a: Point, b: Point) -> float:
        return max(abs(a[0] - b[0]), abs(a[1] - b[1]))

    @staticmethod
    def _reconstruct(came_from: Dict, current: Point,
                     orig_start: Point, orig_goal: Point) -> List[Point]:
        """回溯重建路径（避免重复端点）。"""
        path = []
        node = current
        while node in came_from:
            path.append(node)
            node = came_from[node][0]
        path.append(node)
        path.reverse()

        # 替换首尾为原始坐标
        if path:
            path[0] = orig_start
            path[-1] = orig_goal
        return path


# ---------------------------------------------------------------------------
# 路径平滑器
# ---------------------------------------------------------------------------

class PathSmoother:
    """路径后处理：消除冗余拐点。"""

    @staticmethod
    def smooth(path: List[Point],
               obstacles: List[Obstacle]) -> List[Point]:
        """跳跃式平滑：跳过可直达的中间点。"""
        if len(path) <= 2:
            return list(path)

        result = [path[0]]
        i = 0
        while i < len(path) - 1:
            best_j = i + 1
            for j in range(i + 1, len(path)):
                if PathSmoother._see(result[-1], path[j], obstacles):
                    best_j = j
                else:
                    break
            result.append(path[best_j])
            i = best_j
        return result

    @staticmethod
    def _see(a: Point, b: Point, obstacles: List[Obstacle]) -> bool:
        is_h = abs(a[1] - b[1]) < 1.0
        is_v = abs(a[0] - b[0]) < 1.0
        if not is_h and not is_v:
            return False
        return not _crosses_obstacle(a, b, obstacles)


# ---------------------------------------------------------------------------
# 主路由服务
# ---------------------------------------------------------------------------

class RoutingService:
    """正交避障路由服务（libavoid Python 替代实现）。

    Usage::

        router = RoutingService(buffer=8.0)
        router.add_obstacle("R1", (100, 50, 80, 40))  # x,y,w,h
        router.add_obstacle("C1", (250, 120, 60, 40))

        result = router.route((20, 70), (380, 140))
        if result.success:
            for pt in result.points:
                print(f"  ({pt[0]:.0f}, {pt[1]:.0f})")
    """

    def __init__(self, buffer: float = 8.0):
        self.buffer = buffer
        self.obstacles: Dict[str, Obstacle] = {}

    # ---- 障碍物管理 ----

    def add_obstacle(self, obs_id: str, rect: Rect,
                     buffer: Optional[float] = None) -> None:
        """注册一个障碍物。rect = (x, y, width, height)。"""
        b = buffer if buffer is not None else self.buffer
        self.obstacles[obs_id] = Obstacle(obs_id=obs_id, rect=rect, buffer=b)

    def remove_obstacle(self, obs_id: str) -> None:
        """移除指定障碍物。"""
        self.obstacles.pop(obs_id, None)

    def update_obstacle(self, obs_id: str, rect: Rect) -> None:
        """更新障碍物位置/尺寸。"""
        if obs_id in self.obstacles:
            self.obstacles[obs_id].rect = rect

    def clear_obstacles(self) -> None:
        """清空所有障碍物。"""
        self.obstacles.clear()

    # ---- 核心路由 ----

    def route(self, start: Point, end: Point,
              start_obs_id: str = "",
              end_obs_id: str = "",
              smooth: bool = True) -> RouteResult:
        """计算两点间的正交避障路径。"""
        # 无障碍物快速路径
        if not self.obstacles:
            pts = self._direct_orthogonal(start, end)
            return RouteResult(points=pts, success=True,
                               cost=_manhattan(start, end))

        obs_list = list(self.obstacles.values())

        # 处理起终点在障碍物内的情况
        s, e = start, end
        if _in_any_obstacle(s, obs_list) and not start_obs_id:
            s = self._push_out(s, obs_list)
        if _in_any_obstacle(e, obs_list) and not end_obs_id:
            e = self._push_out(e, obs_list)

        # 构建可见性图
        builder = VisibilityGraphBuilder(obs_list)
        graph = builder.build(s, e, start_obs_id, end_obs_id)

        # A* 寻路
        astar = AStarRouter()
        raw_path = astar.find_path(graph, s, e)

        if raw_path is None or len(raw_path) < 2:
            pts = self._direct_orthogonal(start, end)
            return RouteResult(points=pts, success=False,
                               cost=_manhattan(start, end))

        # 路径平滑
        final = PathSmoother.smooth(raw_path, obs_list) if smooth else raw_path

        cost = sum(_manhattan(final[i], final[i + 1])
                   for i in range(len(final) - 1))
        return RouteResult(points=final, success=True, cost=cost)

    def batch_route(self, connections: List[Tuple[Point, Point, str, str]]
                    ) -> Dict[int, RouteResult]:
        """批量路由多条连线。"""
        return {i: self.route(s, e, sid, eid)
                for i, (s, e, sid, eid) in enumerate(connections)}

    # ---- 场景同步接口 ----

    def sync_from_scene(self, component_items: list) -> None:
        """从场景中的 ComponentItem 列表同步障碍物。"""
        self.clear_obstacles()
        for item in component_items:
            try:
                comp = item.component
                br = item.boundingRect()
                pos = item.scenePos()
                self.add_obstacle(comp.id, (
                    pos.x() + br.x(),
                    pos.y() + br.y(),
                    br.width(),
                    br.height(),
                ))
            except Exception:
                pass

    # ---- 内部方法 ----

    def _direct_orthogonal(self, start: Point, end: Point) -> List[Point]:
        """简单 L 型 fallback 路径。"""
        if _manhattan(start, end) < 3:
            return [start, end]
        sx, sy = start
        ex, ey = end
        # 同行或同列 → 直连
        if abs(sy - ey) < 1:
            return [start, end]
        if abs(sx - ex) < 1:
            return [start, end]
        # 否则 L 型：先水平后垂直
        mid = (ex, sy)
        return [start, mid, end]

    def _push_out(self, p: Point, obs_list: List[Obstacle]) -> Point:
        """将障碍物内的点推到最近边界。"""
        for obs in obs_list:
            if obs.contains_point(p):
                px, py, pw, ph = obs.padded_rect
                cands = [
                    (abs(p[0] - px), (px, p[1])),
                    (abs(p[0] - (px + pw)), (px + pw, p[1])),
                    (abs(p[1] - py), (p[0], py)),
                    (abs(p[1] - (py + ph)), (p[0], py + ph)),
                ]
                cands.sort(key=lambda x: x[0])
                return cands[0][1]
        return p

    # ---- 属性 ----

    @property
    def obstacle_count(self) -> int:
        return len(self.obstacles)

    def get_obstacle_info(self, obs_id: str) -> Optional[Dict]:
        obs = self.obstacles.get(obs_id)
        if not obs:
            return None
        return {"id": obs.obs_id, "rect": obs.rect,
                "padded_rect": obs.padded_rect, "corners": obs.corners}

    def __repr__(self) -> str:
        return f"RoutingService(obstacles={len(self.obstacles)}, buffer={self.buffer})"
