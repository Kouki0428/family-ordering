"""WebSocket 连接管理与消息广播"""
from typing import Dict, Set
from fastapi import WebSocket

from app.auth import decode_access_token


class ConnectionManager:
    """WebSocket 连接管理器"""

    def __init__(self):
        self.active_connections: Set[WebSocket] = set()
        # user_id -> 该用户的连接集合（一个用户可能多端在线）
        self.user_connections: Dict[int, Set[WebSocket]] = {}

    async def connect(self, websocket: WebSocket, user_id: int = None):
        """接受连接并加入管理集合"""
        await websocket.accept()
        self.active_connections.add(websocket)
        if user_id is not None:
            self.user_connections.setdefault(user_id, set()).add(websocket)

    def disconnect(self, websocket: WebSocket):
        """断开连接"""
        self.active_connections.discard(websocket)
        for uid, conns in list(self.user_connections.items()):
            conns.discard(websocket)
            if not conns:
                del self.user_connections[uid]

    def online_users(self) -> list:
        """当前在线用户 id 列表"""
        return sorted(self.user_connections.keys())

    async def broadcast_online(self):
        """广播在线用户列表"""
        await self.broadcast({"type": "online_users", "data": {"users": self.online_users()}})

    async def broadcast(self, message: dict):
        """向所有连接的客户端广播消息"""
        disconnected = []
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception:
                disconnected.append(connection)
        # 清理断开的连接
        for conn in disconnected:
            self.disconnect(conn)

    async def send_personal_message(self, message: dict, websocket: WebSocket):
        """向单个客户端发送消息"""
        await websocket.send_json(message)


# 全局管理器实例
manager = ConnectionManager()
