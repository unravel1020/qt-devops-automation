"""事件系统 - 支持流水线事件通知"""

from typing import Dict, Any, Callable, List
from dataclasses import dataclass
from datetime import datetime


@dataclass
class Event:
    """事件对象"""
    name: str
    data: Dict[str, Any]
    timestamp: datetime
    source: str = ""


class EventEmitter:
    """事件发射器"""
    
    def __init__(self):
        self._handlers: Dict[str, List[Callable[[Event], None]]] = {}
    
    def on(self, event_name: str, handler: Callable[[Event], None]) -> None:
        "注册事件处理器"
        if event_name not in self._handlers:
            self._handlers[event_name] = []
        self._handlers[event_name].append(handler)
    
    def off(self, event_name: str, handler: Callable[[Event], None]) -> None:
        "移除事件处理器"
        if event_name in self._handlers:
            self._handlers[event_name] = [
                h for h in self._handlers[event_name] if h != handler
            ]
    
    def emit(self, event_name: str, data: Dict[str, Any], source: str = "") -> None:
        "触发事件"
        event = Event(
            name=event_name,
            data=data,
            timestamp=datetime.now(),
            source=source
        )
        
        # 调用所有注册的处理器
        handlers = self._handlers.get(event_name, [])
        for handler in handlers:
            try:
                handler(event)
            except Exception as e:
                # 处理器错误不影响其他处理器
                pass
