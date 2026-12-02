"""成片补交接口：摄影录像检索缺片与认领，善后收尾开单、关联、核对和签收。

固定路径注册在通用资源路由之前，避免被 /api/{module}/{entry_id} 抢先匹配。
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query

from app.schemas import ActionResult, PageResult
from app.services import supplement
from app.services import service_for

router = APIRouter(prefix="/api", tags=["成片补交"])

REQUIREMENT_FILTERS = ("婚礼环节", "交片时段", "婚礼编号")
ORDER_FILTERS = ("工单编号", "婚礼环节", "必交镜头", "认领摄影组", "状态")


def _result(
    entry: dict[str, Any] | None,
    message: str,
    ok: bool | None = None,
) -> ActionResult:
    """ok 由动作本身是否推进状态决定；未解决时仍回传工单供继续核对。"""
    if ok is None:
        ok = entry is not None
    return ActionResult(ok=ok, message=message, entry=entry)


def _photo_service():
    return service_for("photo_video")


def _post_service():
    return service_for("post_wedding")


@router.get("/photo_video/delivery-requirements", response_model=PageResult[dict])
def list_delivery_requirements(
    segment: str | None = Query(default=None, alias="婚礼环节"),
    slot: str | None = Query(default=None, alias="交片时段"),
    wedding: str | None = Query(default=None, alias="婚礼编号"),
    status: str | None = Query(default=None, alias="补交状态"),
    missing: bool = Query(default=False, alias="缺片"),
    sort: str = Query(default="asc", alias="排序"),
    page: int = Query(default=1, ge=1),
    size: int = Query(default=50, ge=1, le=500),
) -> PageResult[dict]:
    filters = {
        "婚礼环节": segment or "",
        "交片时段": slot or "",
        "婚礼编号": wedding or "",
    }
    items = supplement.list_requirements(
        filters={key: value for key, value in filters.items() if value},
        status=status,
        sort=sort,
        missing_only=missing,
    )
    total = len(items)
    start = (page - 1) * size
    return PageResult(items=items[start:start + size], total=total, page=page, size=size)


@router.get("/photo_video/footage", response_model=PageResult[dict])
def list_footage(
    segment: str | None = Query(default=None, alias="婚礼环节"),
    shot: str | None = Query(default=None, alias="对应镜头"),
    filename: str | None = Query(default=None, alias="文件名"),
) -> PageResult[dict]:
    filters = {"婚礼环节": segment or "", "对应镜头": shot or "", "文件名": filename or ""}
    items = supplement.list_footage(
        filters={key: value for key, value in filters.items() if value}
    )
    return PageResult(items=items, total=len(items), page=1, size=len(items) or 20)


@router.get("/photo_video/groups", response_model=PageResult[dict])
def list_groups() -> PageResult[dict]:
    items = supplement.list_groups()
    return PageResult(items=items, total=len(items), page=1, size=len(items) or 20)


@router.post("/photo_video/delivery-requirements/{requirement_id}/claim", response_model=ActionResult)
def claim_requirement(
    requirement_id: int,
    footage_id: int | None = Query(default=None, alias="素材编号"),
    group: str | None = Query(default=None, alias="摄影组"),
) -> ActionResult:
    entry, message, ok = supplement.claim_footage(
        requirement_id=requirement_id,
        footage_id=footage_id,
        group_name=group or "",
    )
    return _result(entry, message, ok)


@router.get("/post_wedding/delivery-requirements", response_model=PageResult[dict])
def post_delivery_requirements(
    segment: str | None = Query(default=None, alias="婚礼环节"),
    slot: str | None = Query(default=None, alias="交片时段"),
    status: str | None = Query(default=None, alias="补交状态"),
    sort: str = Query(default="asc", alias="排序"),
) -> PageResult[dict]:
    filters = {"婚礼环节": segment or "", "交片时段": slot or ""}
    items = supplement.list_requirements(
        filters={key: value for key, value in filters.items() if value}, status=status, sort=sort
    )
    return PageResult(items=items, total=len(items), page=1, size=len(items) or 20)


@router.get("/post_wedding/orders", response_model=PageResult[dict])
def list_orders(
    segment: str | None = Query(default=None, alias="婚礼环节"),
    status: str | None = Query(default=None, alias="状态"),
) -> PageResult[dict]:
    filters = {"婚礼环节": segment or ""}
    items = supplement.list_orders(
        filters={key: value for key, value in filters.items() if value}, status=status
    )
    return PageResult(items=items, total=len(items), page=1, size=len(items) or 20)


@router.post("/post_wedding/orders", response_model=ActionResult)
def open_order(
    requirement_id: int | None = Query(default=None, alias="要求编号"),
    group: str | None = Query(default=None, alias="摄影组"),
    remark: str = Query(default=""),
) -> ActionResult:
    entry, message, ok = supplement.open_order(
        requirement_id=requirement_id, group_name=group or "", remark=remark
    )
    return _result(entry, message, ok)


@router.get("/post_wedding/orders/{order_id}", response_model=dict)
def get_order(order_id: int) -> dict[str, Any]:
    entry, _message, _ok = supplement.review_order(order_id)
    if entry is None:
        raise HTTPException(status_code=404, detail=f"补交工单 {order_id} 不存在")
    return entry


@router.post("/post_wedding/orders/{order_id}/link", response_model=ActionResult)
def link_order_footage(
    order_id: int,
    footage_id: int | None = Query(default=None, alias="素材编号"),
) -> ActionResult:
    entry, message, ok = supplement.link_footage(order_id=order_id, footage_id=footage_id)
    return _result(entry, message, ok)


@router.post("/post_wedding/orders/{order_id}/review", response_model=ActionResult)
def review_order(order_id: int) -> ActionResult:
    entry, message, ok = supplement.review_order(order_id)
    return _result(entry, message, ok)


@router.post("/post_wedding/orders/{order_id}/signoff", response_model=ActionResult)
def sign_off_order(
    order_id: int,
    footage_id: int | None = Query(default=None, alias="素材编号"),
    signer: str = Query(default="新人", alias="签收人"),
) -> ActionResult:
    entry, message, ok = supplement.sign_off(
        order_id=order_id, footage_id=footage_id, signer=signer
    )
    return _result(entry, message, ok)
