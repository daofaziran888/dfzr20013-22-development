"""摄影录像领域服务：拍摄计划与成片补交检索。"""
from __future__ import annotations

from typing import Any

from app.services import supplement
from app.services.base import BaseModuleService


class PhotoVideoService(BaseModuleService):
    MODULE = "photo_video"
    ENTITY = "拍摄计划"
    OPERATION_TERM = "确认拍摄"
    ACTION_HOLD = None
    LIST_FIELDS = ["摄影师", "拍摄清单", "取景地点", "成品交付", "登记编号", "负责人", "生效版本", "备注说明"]
    REQUIRED_FIELDS = ["摄影师", "拍摄清单", "取景地点"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"确认拍摄": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    def delivery_requirements(
        self,
        *,
        filters: dict[str, str] | None = None,
        status: str | None = None,
        sort: str | None = None,
        missing_only: bool = False,
    ) -> list[dict[str, Any]]:
        return supplement.list_requirements(
            filters=filters, status=status, sort=sort, missing_only=missing_only
        )

    def footage_list(self, *, filters: dict[str, str] | None = None) -> list[dict[str, Any]]:
        return supplement.list_footage(filters=filters)

    def list_groups(self) -> list[dict[str, Any]]:
        return supplement.list_groups()

    def claim_footage(
        self,
        *,
        requirement_id: Any,
        footage_id: Any,
        group_name: str,
        order_id: Any = None,
    ) -> tuple[dict[str, Any] | None, str, bool]:
        return supplement.claim_footage(
            requirement_id=requirement_id,
            footage_id=footage_id,
            group_name=group_name,
            order_id=order_id,
        )
