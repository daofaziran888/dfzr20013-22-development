"""善后收尾领域服务：收尾记录之外，承接成片补交工单的开单、关联、核对与签收。"""
from __future__ import annotations

from typing import Any

from app.services import supplement
from app.services.base import BaseModuleService


class PostWeddingService(BaseModuleService):
    MODULE = "post_wedding"
    ENTITY = "收尾记录"
    OPERATION_TERM = "完成结算"
    ACTION_HOLD = None
    LIST_FIELDS = ["归还事项", "结算金额", "完成日期", "确认人员", "登记编号", "负责人", "生效版本", "备注说明"]
    REQUIRED_FIELDS = ["归还事项", "结算金额", "完成日期"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"完成结算": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    def list_orders(
        self, *, filters: dict[str, str] | None = None, status: str | None = None
    ) -> list[dict[str, Any]]:
        return supplement.list_orders(filters=filters, status=status)

    def delivery_requirements(
        self,
        *,
        filters: dict[str, str] | None = None,
        status: str | None = None,
        sort: str | None = None,
    ) -> list[dict[str, Any]]:
        return supplement.list_requirements(filters=filters, status=status, sort=sort)

    def open_order(
        self, *, requirement_id: Any, group_name: str, remark: str = ""
    ) -> tuple[dict[str, Any] | None, str, bool]:
        return supplement.open_order(
            requirement_id=requirement_id, group_name=group_name, remark=remark
        )

    def link_footage(
        self, *, order_id: Any, footage_id: Any
    ) -> tuple[dict[str, Any] | None, str, bool]:
        return supplement.link_footage(order_id=order_id, footage_id=footage_id)

    def sign_off(
        self, *, order_id: Any, footage_id: Any = None, signer: str = "新人"
    ) -> tuple[dict[str, Any] | None, str, bool]:
        return supplement.sign_off(order_id=order_id, footage_id=footage_id, signer=signer)

    def review_order(self, order_id: Any) -> tuple[dict[str, Any] | None, str, bool]:
        return supplement.review_order(order_id)
