"""业务路由汇总：成片补交的固定路径先注册，通用资源路由最后兜底。"""
from __future__ import annotations

from app.routers import delivery, resource

ROUTERS = [delivery, resource]
