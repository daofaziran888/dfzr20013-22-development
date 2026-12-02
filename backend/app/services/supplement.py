"""成片补交工单：善后收尾按必交镜头开单、关联实际素材并只签收一次。

所有动作返回 (entry, message, ok)：
- ok=True 表示动作真正推进了状态（或重复提交本身就是幂等成功）；
- ok=False 表示规则不满足，但 entry 仍返回当前工单，方便继续核对未解决的工单。
"""
from __future__ import annotations

from typing import Any

from app.services import delivery_flow as flow
from app.store import store

ORDER_SCOPE = [flow.REQUIREMENTS, flow.FOOTAGE, flow.ORDERS]


class _Rejected(Exception):
    def __init__(self, message: str, entry: dict[str, Any] | None = None, ok: bool = False):
        super().__init__(message)
        self.message = message
        self.entry = entry
        self.ok = ok


def _require_requirement(requirement_id: int) -> dict[str, Any]:
    requirement = flow.find_requirement(requirement_id)
    if requirement is None:
        raise _Rejected(f"必交镜头 {requirement_id} 不在成片交付清单中")
    return requirement


def _next_order_number(order_rows: list[dict[str, Any]]) -> str:
    serial = max(
        (
            int(row.get("id", 0))
            for row in order_rows
            if str(row.get("id", "")).isdigit()
        ),
        default=0,
    )
    return f"BO-{serial + 1:04d}"


def _open_order_locked(
    requirement_id: Any, group_name: str, remark: str = ""
) -> tuple[dict[str, Any] | None, str, bool]:
    rid = flow.as_int(requirement_id)
    if rid is None:
        return None, "补交工单必须关联成片交付清单中的必交镜头", False
    group_name = flow.text(group_name)
    if not flow.group_is_authorized(group_name):
        return None, f"摄影组「{group_name or '未指定'}」未获授权，不能认领补交", False
    try:
        requirement = _require_requirement(rid)
    except _Rejected as error:
        return None, error.message, False

    if flow.is_signed(requirement):
        return None, "该片段已被新人签收，不能再开补交工单", False
    existing = flow.open_order_for(rid)
    if existing is not None:
        return (
            flow.entitle_order(existing, include_uploads=False),
            f"该缺片已有未完结工单 {existing['工单编号']}，请继续核对",
            False,
        )
    completed = flow.completed_order_for(rid)
    if completed is not None:
        return (
            flow.entitle_order(completed, include_uploads=False),
            f"该缺片已由工单 {completed['工单编号']} 有效完结，重复开单会被忽略",
            False,
        )

    orders = flow.order_rows()
    entry = {
        "id": max((int(row.get("id", 0)) for row in orders), default=0) + 1,
        "工单编号": _next_order_number(orders),
        "婚礼编号": requirement.get("婚礼编号", ""),
        "婚礼环节": requirement.get("婚礼环节", ""),
        "必交镜头": requirement.get("必交镜头", ""),
        "交片时段": requirement.get("交片时段", ""),
        "欠交日期": requirement.get("欠交日期", ""),
        "要求编号": rid,
        "认领摄影组": group_name,
        "关联素材编号": None,
        "状态": flow.ORDER_PENDING_FOOTAGE,
        "签收素材编号": None,
        "签收状态": flow.UNSIGNED,
        "签收结果": "",
        "备注": flow.text(remark),
        "创建时间": flow.now_text(),
        "更新时间": flow.now_text(),
    }
    orders.append(entry)
    return flow.entitle_order(entry, include_uploads=False), f"补交工单 {entry['工单编号']} 已开立，可继续催交", True


def _link_footage_locked(
    order_id: Any, footage_id: Any
) -> tuple[dict[str, Any] | None, str, bool]:
    oid = flow.as_int(order_id)
    fid = flow.as_int(footage_id)
    if oid is None or fid is None:
        return None, "关联操作需要有效的工单编号和素材编号", False
    order = flow.find_order(oid)
    if order is None:
        return None, f"补交工单 {oid} 不存在", False
    if order.get("状态") == flow.ORDER_DONE:
        return flow.entitle_order(order), "该补交工单已经有效完结，不再接受新的关联", False
    if order.get("关联素材编号") == fid:
        return flow.entitle_order(order), f"素材 {fid} 已在工单 {order['工单编号']} 上，可继续签收", True

    try:
        requirement = _require_requirement(int(order.get("要求编号", 0)))
    except _Rejected as error:
        return flow.entitle_order(order), error.message, False
    if flow.is_signed(requirement):
        return flow.entitle_order(order), "该片段已被新人签收，不能被其他素材覆盖", False

    footage = flow.find_footage(fid)
    if footage is None:
        return flow.entitle_order(order), f"素材 {fid} 不存在，工单仍未解决", False
    if footage.get("素材合格") is not True:
        return (
            flow.entitle_order(order),
            f"素材 {fid} 核验不合格或片段资格无效，工单仍未解决，请换用合格片段",
            False,
        )
    if not flow.same_requirement_scope(requirement, footage):
        return (
            flow.entitle_order(order),
            (
                f"素材 {fid} 属于「{footage.get('婚礼环节')}／{footage.get('对应镜头')}」，"
                f"与工单要求的「{requirement.get('婚礼环节')}／{requirement.get('必交镜头')}」不同，"
                "同名文件不能互补，工单仍未解决"
            ),
            False,
        )
    if not flow.group_is_authorized(str(footage.get("摄影组", ""))):
        return (
            flow.entitle_order(order),
            f"素材 {fid} 的摄影组「{footage.get('摄影组')}」未获授权，不能认领补交，工单仍未解决",
            False,
        )
    if footage.get("签收状态") == flow.SIGNED:
        return flow.entitle_order(order), f"素材 {fid} 已被新人签收，不能覆盖或再次补交", False
    occupied = next(
        (
            row
            for row in flow.order_rows()
            if row.get("关联素材编号") == fid
            and row.get("id") != order["id"]
            and row.get("状态") != flow.ORDER_DONE
        ),
        None,
    )
    if occupied is not None:
        return flow.entitle_order(order), f"素材 {fid} 已被工单 {occupied['工单编号']} 占用，工单仍未解决", False

    if order.get("关联素材编号") not in (None, ""):
        flow.relink_prev(order["关联素材编号"])
    order["关联素材编号"] = fid
    order["状态"] = flow.ORDER_PENDING_SIGNOFF
    order["签收状态"] = flow.UNSIGNED
    order["更新时间"] = flow.now_text()
    footage["关联工单"] = order["工单编号"]
    footage["核验状态"] = "待签收"
    return (
        flow.entitle_order(order),
        f"工单 {order['工单编号']} 已关联素材 {fid}（{footage.get('摄影组')}／{footage.get('摄影师')}），等待新人签收",
        True,
    )


def _sign_off_locked(
    order_id: Any, footage_id: Any = None, signer: str = "新人"
) -> tuple[dict[str, Any] | None, str, bool]:
    oid = flow.as_int(order_id)
    if oid is None:
        return None, "签收需要有效的补交工单编号", False
    signer = flow.text(signer) or "新人"
    order = flow.find_order(oid)
    if order is None:
        return None, f"补交工单 {oid} 不存在", False
    try:
        requirement = _require_requirement(int(order.get("要求编号", 0)))
    except _Rejected as error:
        return None, error.message, False

    if order.get("状态") == flow.ORDER_DONE:
        return (
            flow.entitle_order(order),
            (
                f"该缺片已由素材 {order.get('签收素材编号')} 有效完结，签收结果"
                f"「{order.get('签收结果')}」，不会重复生成签收单"
            ),
            True,
        )
    if flow.is_signed(requirement):
        return flow.entitle_order(order), "该片段已被新人签收，代班素材不得再次覆盖", False

    requested = flow.as_int(footage_id) if footage_id not in (None, "") else None
    linked = flow.as_int(order.get("关联素材编号"))
    if requested is not None and requested != linked:
        footage = flow.find_footage(requested)
        if footage is None:
            return flow.entitle_order(order), f"素材 {requested} 不存在，工单仍未解决，请继续核对", False
        if not flow.same_requirement_scope(requirement, footage):
            return (
                flow.entitle_order(order),
                (
                    f"素材 {requested} 属于「{footage.get('婚礼环节')}／{footage.get('对应镜头')}」，"
                    f"不是本工单的「{requirement.get('婚礼环节')}／{requirement.get('必交镜头')}」，"
                    "工单仍未解决"
                ),
                False,
            )
        return (
            flow.entitle_order(order),
            f"素材 {requested} 尚未关联工单 {order['工单编号']}，请先关联再签收，工单仍未解决",
            False,
        )
    if linked is None:
        return flow.entitle_order(order), "工单还没有关联实际片段，请先关联再签收，工单仍未解决", False

    footage = flow.find_footage(int(linked))
    if footage is None:
        return flow.entitle_order(order), f"关联素材 {linked} 已不存在，工单仍未解决", False
    if footage.get("素材合格") is not True:
        return flow.entitle_order(order), f"关联素材 {linked} 资格无效，工单仍未解决，请更换合格片段", False
    if not flow.group_is_authorized(str(footage.get("摄影组", ""))):
        return flow.entitle_order(order), f"关联素材 {linked} 的摄影组未获授权，工单仍未解决", False
    if not flow.same_requirement_scope(requirement, footage):
        return flow.entitle_order(order), f"关联素材 {linked} 与必交镜头不符，工单仍未解决", False
    if footage.get("签收状态") == flow.SIGNED:
        return flow.entitle_order(order), f"素材 {linked} 已被新人签收，不能重复签收", False

    order["状态"] = flow.ORDER_DONE
    order["签收素材编号"] = linked
    order["签收状态"] = flow.SIGNED
    order["签收结果"] = (
        f"{signer}已签收素材 {linked}（{footage.get('文件名')}，"
        f"{footage.get('摄影组')}／{footage.get('摄影师')}）"
    )
    order["更新时间"] = flow.now_text()
    flow.record_footage(footage, order)
    flow.record_requirement(requirement, footage, signer)

    # 同一环节的其他未签收上传不随这次签收一起交付，仍留在素材库备查；
    # 这保证同一缺片只有一条可签收结果。
    for row in flow.footage_rows():
        if row.get("id") == linked:
            continue
        if row.get("关联工单") == order["工单编号"]:
            row["关联工单"] = ""
            row["核验状态"] = "已核验" if row.get("素材合格") else "不合格"

    return flow.entitle_order(order), order["签收结果"], True


def _guard(action):
    def run(*, commit: bool = True, **kwargs):
        if commit:
            with store.transaction(modules=[], collections=ORDER_SCOPE):
                return action(**kwargs)
        return action(**kwargs)

    return run


open_order = _guard(_open_order_locked)
link_footage = _guard(_link_footage_locked)
sign_off = _guard(_sign_off_locked)


def accept_footage(*, order_id: Any, footage_id: Any, **_ignored) -> tuple[dict[str, Any] | None, str, bool]:
    """素材到达后登记到工单；重复提交按幂等处理并保留未解决工单。"""
    return link_footage(order_id=order_id, footage_id=footage_id)


def claim_footage(
    *,
    requirement_id: Any,
    footage_id: Any,
    group_name: str,
    order_id: Any = None,
) -> tuple[dict[str, Any] | None, str, bool]:
    """获授权的摄影组认领缺片，并关联自己补交的实际片段。"""
    rid = flow.as_int(requirement_id)
    fid = flow.as_int(footage_id)
    if rid is None:
        return None, "认领补交必须先定位到交付清单中的必交镜头", False
    if not flow.group_is_authorized(flow.text(group_name)):
        return None, f"摄影组「{group_name or '未指定'}」未获授权，不能认领补交", False

    with store.transaction(modules=[], collections=ORDER_SCOPE):
        try:
            requirement = _require_requirement(rid)
        except _Rejected as error:
            return None, error.message, False
        if flow.is_signed(requirement):
            return None, "该片段已被新人签收，不能被代班覆盖", False

        existing = flow.open_order_for(rid)
        if existing is None and flow.completed_order_for(rid) is not None:
            return None, "该缺片已有有效完结的补交工单，不再重复认领", False
        if existing is not None and flow.text(existing.get("认领摄影组")) != flow.text(group_name):
            return None, (
                f"该缺片已由摄影组「{existing.get('认领摄影组')}」认领，其他摄影组不能重复认领"
            ), False
        if fid is None:
            if existing is None:
                return None, "认领补交需要提供要补交的实际片段", False
            return flow.entitle_order(existing), "该缺片已被认领，仍缺合格片段", False

        footage = flow.find_footage(fid)
        if footage is None:
            return None, f"素材 {fid} 不存在，缺片仍可继续认领", False
        if not flow.same_requirement_scope(requirement, footage):
            return None, (
                f"素材 {fid} 属于「{footage.get('婚礼环节')}／{footage.get('对应镜头')}」，"
                f"与缺片「{requirement.get('婚礼环节')}／{requirement.get('必交镜头')}」不同，不能互补"
            ), False
        if footage.get("素材合格") is not True:
            return None, f"素材 {fid} 资格无效，不能认领，缺片仍可继续认领", False
        if footage.get("签收状态") == flow.SIGNED:
            return None, f"素材 {fid} 已被新人签收，不能再被认领", False
        if flow.text(footage.get("摄影组")) != flow.text(group_name):
            return None, f"素材 {fid} 归属「{footage.get('摄影组')}」，不能由「{group_name}」认领", False

        order = existing
        if order is None:
            opened, message, ok = _open_order_locked(rid, group_name, "认领补交")
            if opened is None or not ok:
                return None, message, False
            order = flow.find_order(int(opened["id"]))
        linked, message, ok = _link_footage_locked(order["id"], fid)
        if not ok:
            return linked, message, False
        return linked, f"「{group_name}」已认领缺片；{message}", True


def review_order(order_id: Any) -> tuple[dict[str, Any] | None, str, bool]:
    oid = flow.as_int(order_id)
    if oid is None:
        return None, "核对需要有效的补交工单编号", False
    order = flow.find_order(oid)
    if order is None:
        return None, f"补交工单 {oid} 不存在", False
    if order.get("状态") == flow.ORDER_DONE:
        return flow.entitle_order(order), f"该工单已有效完结（{order.get('签收结果')}）", True
    if order.get("关联素材编号") is None:
        return flow.entitle_order(order), "工单尚未关联实际片段，仍在未解决状态", True
    return flow.entitle_order(order), f"工单 {order.get('工单编号')} 当前状态：{order.get('状态')}，仍在未解决状态", True


def list_orders(
    *, filters: dict[str, str] | None = None, status: str | None = None
) -> list[dict[str, Any]]:
    rows = flow.order_rows()
    filters = filters or {}
    if status:
        rows = [row for row in rows if row.get("状态") == status]
    for field, expected in filters.items():
        rows = [row for row in rows if expected.casefold() in flow.text(row.get(field)).casefold()]
    return [flow.entitle_order(row) for row in rows]


def list_requirements(
    *,
    filters: dict[str, str] | None = None,
    status: str | None = None,
    sort: str | None = None,
    missing_only: bool = False,
) -> list[dict[str, Any]]:
    rows = [flow.describe_requirement(row) for row in flow.requirements()]
    filters = filters or {}
    for field, expected in filters.items():
        rows = [
            row
            for row in rows
            if expected.casefold() in flow.text(row.get(field)).casefold()
        ]
    if missing_only:
        rows = [row for row in rows if row.get("缺片")]
    if status:
        rows = [row for row in rows if row.get("补交状态") == status]
    if sort == "desc":
        rows.sort(key=lambda row: flow.text(row.get("欠交日期")), reverse=True)
    elif sort is not None:
        # 默认按欠交日期升序，欠得最久的排在最前
        rows.sort(key=lambda row: flow.text(row.get("欠交日期")))
    return rows


def list_footage(*, filters: dict[str, str] | None = None) -> list[dict[str, Any]]:
    rows = flow.footage_rows()
    for field, expected in (filters or {}).items():
        rows = [row for row in rows if expected.casefold() in flow.text(row.get(field)).casefold()]
    return [flow.footage_caption(row) for row in rows]


def list_groups() -> list[dict[str, Any]]:
    return [dict(row) for row in flow.group_rows()]
