"""
事件总线 — 发布-订阅模式的事件分发中心。

用于解耦各层之间的通信，所有跨层消息均通过 EventBus 传递，
禁止直接跨层函数调用。
"""

from typing import Any, Callable, Dict, List


class EventBus:
    """全局事件总线单例。

    采用发布-订阅（Publish-Subscribe）模式，支持：
    - 按事件类型订阅/取消订阅
    - 发布事件并携带任意数据
    - 支持同一事件的多个监听器

    使用示例::

        bus = EventBus.instance()
        bus.subscribe("component_added", my_handler)
        bus.publish("component_added", component_id="R1")
    """

    _instance: "EventBus | None" = None

    def __init__(self) -> None:
        self._listeners: Dict[str, List[Callable]] = {}

    @classmethod
    def instance(cls) -> "EventBus":
        """获取 EventBus 单例。"""
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def subscribe(self, event_type: str, callback: Callable) -> None:
        """订阅指定类型的事件。

        Args:
            event_type: 事件类型标识字符串
            callback: 回调函数，签名应为 callback(**kwargs)
        """
        if event_type not in self._listeners:
            self._listeners[event_type] = []
        self._listeners[event_type].append(callback)

    def unsubscribe(self, event_type: str, callback: Callable) -> None:
        """取消订阅指定事件。

        Args:
            event_type: 事件类型标识字符串
            callback: 要移除的回调函数
        """
        if event_type in self._listeners:
            try:
                self._listeners[event_type].remove(callback)
            except ValueError:
                pass

    def publish(self, event_type: str, **kwargs: Any) -> None:
        """发布事件，通知所有订阅者。

        Args:
            event_type: 事件类型标识字符串
            **kwargs: 随事件传递的数据
        """
        listeners = self._listeners.get(event_type, [])
        for listener in listeners:
            try:
                listener(**kwargs)
            except Exception:
                # 订阅者异常不应阻断事件分发
                pass

    def clear(self) -> None:
        """清除所有事件订阅（主要用于测试）。"""
        self._listeners.clear()

    @classmethod
    def reset_instance(cls) -> None:
        """重置单例（仅用于测试）。"""
        cls._instance = None
