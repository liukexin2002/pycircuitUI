"""
几何工具函数 — 提供点、线段、矩形相关的几何计算。

所有函数均为纯函数，无副作用，不依赖任何 GUI 框架。
"""

from typing import Tuple, Optional
import math


# 类型别名
Point = Tuple[float, float]
Rect = Tuple[float, float, float, float]  # x, y, width, height


def distance(p1: Point, p2: Point) -> float:
    """计算两点之间的欧氏距离。

    Args:
        p1: 起点坐标 (x, y)
        p2: 终点坐标 (x, y)

    Returns:
        两点间的距离值
    """
    return math.sqrt((p2[0] - p1[0]) ** 2 + (p2[1] - p1[1]) ** 2)


def distance_to_segment(point: Point, seg_start: Point, seg_end: Point) -> float:
    """计算点到线段的最近距离。

    Args:
        point: 目标点坐标
        seg_start: 线段起点
        seg_end: 线段终点

    Returns:
        点到线段的垂直距离（若垂足在线段内）或端点距离
    """
    dx = seg_end[0] - seg_start[0]
    dy = seg_end[1] - seg_start[1]
    length_sq = dx * dx + dy * dy

    if length_sq == 0:
        return distance(point, seg_start)

    # 计算投影参数 t
    t = max(0.0, min(1.0,
                     ((point[0] - seg_start[0]) * dx + (point[1] - seg_start[1]) * dy) / length_sq))

    # 垂足坐标
    proj_x = seg_start[0] + t * dx
    proj_y = seg_start[1] + t * dy

    return distance(point, (proj_x, proj_y))


def point_on_segment(point: Point, seg_start: Point, seg_end: Point, threshold: float = 3.0) -> bool:
    """检测点是否在线段上（带容差）。

    Args:
        point: 待检测点
        seg_start: 线段起点
        seg_end: 线段终点
        threshold: 判定阈值（像素）

    Returns:
        若点在阈值范围内返回 True
    """
    return distance_to_segment(point, seg_start, seg_end) <= threshold


def point_in_rect(point: Point, rect: Rect) -> bool:
    """检测点是否在矩形内部（含边界）。

    Args:
        point: 待检测点 (x, y)
        rect: 矩形 (x, y, w, h)

    Returns:
        点在矩形内返回 True
    """
    rx, ry, rw, rh = rect
    return rx <= point[0] <= rx + rw and ry <= point[1] <= ry + rh


def rects_intersect(rect1: Rect, rect2: Rect) -> bool:
    """检测两个矩形是否相交。

    Args:
        rect1: 第一个矩形 (x, y, w, h)
        rect2: 第二个矩形 (x, y, w, h)

    Returns:
        两矩形有重叠区域返回 True
    """
    r1x, r1y, r1w, r1h = rect1
    r2x, r2y, r2w, r2h = rect2
    return not (r1x + r1w < r2x or r2x + r2w < r1x or
                r1y + r1h < r2y or r2y + r2h < r1y)


def snap_to_grid(point: Point, grid_size: int) -> Point:
    """将坐标吸附到最近的网格交点。

    Args:
        point: 原始坐标 (x, y)
        grid_size: 网格大小（像素）

    Returns:
        吸附后的网格对齐坐标
    """
    x = round(point[0] / grid_size) * grid_size
    y = round(point[1] / grid_size) * grid_size
    return (x, y)


def bounding_box(points: list[Point]) -> Optional[Rect]:
    """计算一组点的轴对齐包围盒。

    Args:
        points: 点列表

    Returns:
        包围盒 (x, y, w, h)，若点集为空则返回 None
    """
    if not points:
        return None
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    return (min_x, min_y, max_x - min_x, max_y - min_y)


def bezier_point(t: float, p0: Point, p1: Point, p2: Point, p3: Point) -> Point:
    """计算三次贝塞尔曲线上的点。

    Args:
        t: 参数 [0, 1]
        p0: 起点
        p1: 控制点1
        p2: 控制点2
        p3: 终点

    Returns:
        曲线上的坐标点
    """
    u = 1.0 - t
    x = u**3 * p0[0] + 3 * u**2 * t * p1[0] + 3 * u * t**2 * p2[0] + t**3 * p3[0]
    y = u**3 * p0[1] + 3 * u**2 * t * p1[1] + 3 * u * t**2 * p2[1] + t**3 * p3[1]
    return (x, y)


def orthogonal_points(start: Point, end: Point,
                      obstacles: list = None) -> list[Point]:
    """生成正交折线路径的中间节点。

    当提供障碍物列表时，使用避障路由引擎计算路径；
    否则回退到简单 L 型折线。

    Args:
        start: 起点坐标
        end: 终点坐标
        obstacles: 障碍物矩形列表 [(x,y,w,h), ...]，可选

    Returns:
        包含起终点的完整路径点列表
    """
    # 有障碍物时使用路由引擎
    if obstacles:
        try:
            from service.routing_service import RoutingService
            router = RoutingService(buffer=6.0)
            for idx, rect in enumerate(obstacles):
                router.add_obstacle(f"obs_{idx}", rect)
            result = router.route(start, end)
            if result.success and len(result.points) >= 2:
                return result.points
        except Exception:
            pass  # 回退到简单路径

    # 无障碍物时的简单 L 型路径
    sx, sy = start
    ex, ey = end

    if abs(sx - ex) < 5 or abs(sy - ey) < 5:
        return [start, end]

    # 选择中间转折点：优先水平再垂直
    mid1 = (ex, sy)
    return [start, mid1, end]


def normalize_angle(angle: float) -> float:
    """将角度归一化到 [0, 360) 范围。

    Args:
        angle: 输入角度（可为负数或超过 360）

    Returns:
        归一化后的角度
    """
    return angle % 360
