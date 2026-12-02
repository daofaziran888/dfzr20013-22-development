"""成片补交流程的共享规则：交付清单、实际素材、补交工单和授权摄影组。

规则来源：
- 必交镜头按「婚礼编号 + 婚礼环节 + 必交镜头」验收，同名文件跨环节不能互补；
- 只有获授权的摄影组能认领补交；
- 已被新人签收的片段与镜头锁定，不能被代班覆盖；
- 同一缺片只产生一个有效完结，重复上传只保留一份签收结果。
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from app.store import store

REQUIREMENTS = "delivery_requirements"
FOOTAGE = "footage"
ORDERS = "supplement_orders"
GROUPS = "photo_groups"

SIGNED = "已签收"
UNSIGNED = "未签收"
ORDER_DONE = "已完结"
ORDER_PENDING_FOOTAGE = "待补交"
ORDER_PENDING_SIGNOFF = "待签收"


def now_text() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def text(value: Any) -> str:
    return str(value or "").strip()


def as_int(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return None


def requirements() -> list[dict[str, Any]]:
    return store.collection(REQUIREMENTS)


def footage_rows() -> list[dict[str, Any]]:
    return store.collection(FOOTAGE)


def order_rows() -> list[dict[str, Any]]:
    return store.collection(ORDERS)


def group_rows() -> list[dict[str, Any]]:
    return store.collection(GROUPS)


def is_signed(requirement: dict[str, Any]) -> bool:
    return requirement.get("签收状态") == SIGNED


def find_requirement(requirement_id: int) -> dict[str, Any] | None:
    return next((row for row in requirements() if row.get("id") == requirement_id), None)


def find_footage(footage_id: int) -> dict[str, Any] | None:
    return next((row for row in footage_rows() if row.get("id") == footage_id), None)


def find_order(order_id: int) -> dict[str, Any] | None:
    return next((row for row in order_rows() if row.get("id") == order_id), None)


def find_group(name: str) -> dict[str, Any] | None:
    return next((row for row in group_rows() if text(row.get("摄影组")) == text(name)), None)


def group_is_authorized(name: str) -> bool:
    group = find_group(name)
    return bool(group and group.get("授权状态") == "已授权")


def same_requirement_scope(
    requirement: dict[str, Any], footage: dict[str, Any]
) -> bool:
    """同婚礼、同环节、同必交镜头才算同一条交付要求；文件名不参与匹配。"""
    wedding = text(requirement.get("婚礼编号"))
    wedding_of_footage = text(footage.get("婚礼编号"))
    if wedding and wedding_of_footage and wedding_of_footage != wedding:
        return False
    return (
        text(footage.get("婚礼环节")) == text(requirement.get("婚礼环节"))
        and text(footage.get("对应镜头")) == text(requirement.get("必交镜头"))
    )


def matching_footage(requirement: dict[str, Any]) -> list[dict[str, Any]]:
    return [row for row in footage_rows() if same_requirement_scope(requirement, row)]


def qualified_footage(requirement: dict[str, Any]) -> list[dict[str, Any]]:
    """素材资格核验合格、属于同一必交镜头的片段。"""
    return [row for row in matching_footage(requirement) if row.get("素材合格") is True]


def eligible_footage(requirement: dict[str, Any]) -> list[dict[str, Any]]:
    """可以挂到工单上等待签收的素材：资格合格且未被签收。"""
    return [row for row in qualified_footage(requirement) if row.get("签收状态") != SIGNED]


def rejected_footage(requirement: dict[str, Any]) -> list[dict[str, Any]]:
    return [row for row in matching_footage(requirement) if row.get("素材合格") is not True]


def open_order_for(requirement_id: int) -> dict[str, Any] | None:
    return next(
        (
            row
            for row in order_rows()
            if row.get("要求编号") == requirement_id and row.get("状态") != ORDER_DONE
        ),
        None,
    )


def completed_order_for(requirement_id: int) -> dict[str, Any] | None:
    return next(
        (
            row
            for row in order_rows()
            if row.get("要求编号") == requirement_id and row.get("状态") == ORDER_DONE
        ),
        None,
    )


def footage_caption(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "素材编号": row.get("id"),
        "文件名": row.get("文件名", ""),
        "婚礼编号": row.get("婚礼编号", ""),
        "婚礼环节": row.get("婚礼环节", ""),
        "对应镜头": row.get("对应镜头", ""),
        "摄影师": row.get("摄影师", ""),
        "摄影组": row.get("摄影组", ""),
        "上传时间": row.get("上传时间", ""),
        "素材合格": bool(row.get("素材合格")),
        "核验状态": row.get("核验状态", ""),
        "用途": row.get("用途", ""),
        "关联工单": row.get("关联工单") or "",
        "签收状态": row.get("签收状态", UNSIGNED),
    }


def footage_purpose(row: dict[str, Any]) -> str:
    """一份未签收上传还能补到哪些必交镜头。"""
    destinations = [
        requirement
        for requirement in requirements()
        if same_requirement_scope(requirement, row)
        and not is_signed(requirement)
    ]
    if not destinations:
        return "无对应必交镜头，仅作备查素材"
    labels = [
        f"{item.get('婚礼编号')}／{item.get('婚礼环节')}／{item.get('必交镜头')}"
        for item in destinations
    ]
    return "可补交：" + "；".join(labels)


def describe_requirement(requirement: dict[str, Any]) -> dict[str, Any]:
    """把交付清单行展开成检索结果：缺片、可认领、素材候选和当前工单。"""
    qualified = qualified_footage(requirement)
    rejected = rejected_footage(requirement)
    open_order = open_order_for(int(requirement["id"]))
    completed = completed_order_for(int(requirement["id"]))
    signed = is_signed(requirement)
    # 缺片 = 成片还没按必交镜头签收；有了合格素材也只是“待认领/待签收”，不算交付完成。
    missing = not signed and completed is None
    claimable = not signed and completed is None and open_order is None

    if signed:
        supplement_state = SIGNED
    elif completed:
        supplement_state = ORDER_DONE
    elif open_order:
        supplement_state = open_order.get("状态", ORDER_PENDING_FOOTAGE)
    elif missing:
        supplement_state = "缺片中" if not qualified else "待认领"

    return {
        **requirement,
        "缺片": missing,
        "可认领": claimable,
        "可补交": bool(missing and claimable),
        "补交状态": supplement_state,
        "可用素材": [footage_caption(row) for row in eligible_footage(requirement)],
        "不合格素材": [footage_caption(row) for row in rejected],
        "工单编号": (completed or open_order or {}).get("工单编号", ""),
        "工单状态": (completed or open_order or {}).get("状态", ""),
    }


def entitle_order(
    order: dict[str, Any], *, include_uploads: bool = True
) -> dict[str, Any]:
    requirement = find_requirement(int(order.get("要求编号", 0)))
    linked_id = order.get("关联素材编号")
    linked = find_footage(int(linked_id)) if linked_id not in (None, "") else None
    result = dict(order)
    result["要求"] = describe_requirement(requirement) if requirement else None
    result["关联素材"] = footage_caption(linked) if linked else None
    if include_uploads:
        result["候选素材"] = (
            [footage_caption(row) for row in eligible_footage(requirement)]
            if requirement
            else []
        )
        result["其他上传"] = [
            {**footage_caption(row), "可用于": footage_purpose(row)}
            for row in footage_rows()
            if row.get("签收状态") != SIGNED
            and (not linked or row.get("id") != linked.get("id"))
            and text(row.get("婚礼编号")) == text((requirement or {}).get("婚礼编号"))
        ]
    return result


def relink_prev(previous_id: Any) -> None:
    previous = find_footage(int(previous_id)) if previous_id not in (None, "") else None
    if previous is not None:
        previous["关联工单"] = ""
        previous["核验状态"] = "已核验" if previous.get("素材合格") else "不合格"


def record_requirement(requirement: dict[str, Any], footage: dict[str, Any], signer: str) -> None:
    requirement["签收状态"] = SIGNED
    requirement["签收人"] = signer
    requirement["签收素材编号"] = footage.get("id")
    requirement["签收时间"] = now_text()
    requirement["签收摄影组"] = footage.get("摄影组", "")
    requirement["签收摄影师"] = footage.get("摄影师", "")


def record_footage(footage: dict[str, Any], order: dict[str, Any]) -> None:
    footage["签收状态"] = SIGNED
    footage["核验状态"] = "已签收"
    footage["关联工单"] = order.get("工单编号", "")
