# -*- coding: utf-8 -*-
"""领用模块用例：数据驱动 + 完整业务闭环"""
import os

import pytest
import yaml

from api.inventory_api import InventoryApi
from api.requisition_api import RequisitionApi
from common.assert_util import assert_business_error, assert_success
from common.flow_util import submit_and_get_id

DATA_FILE = os.path.join(os.path.dirname(__file__), "..", "data", "requisition_data.yaml")
with open(DATA_FILE, encoding="utf-8") as f:
    _CASES = yaml.safe_load(f)

# 已知缺陷的用例打上 xfail：跑得通但记录问题，不算失败
CASES = [
    pytest.param(
        c,
        id=c["case"] + "（已知缺陷）",
        marks=pytest.mark.xfail(
            reason="真实系统未校验领用数量必须大于 0，传负数仍能提交成功",
            strict=False,
        ),
    )
    if c.get("known_bug")
    else pytest.param(c, id=c["case"])
    for c in _CASES
]


@pytest.mark.parametrize("case", CASES)
def test_submit_requisition(admin_client, inventory_id, case):
    """领用申请：正常 / 超库存 / 库存不存在 / 负数（已知缺陷）"""
    target = case.get("inventory_id", inventory_id)
    resp = RequisitionApi(admin_client).submit(target, case["quantity"])

    if case["expect_http"] == 200:
        body = assert_success(resp)
        assert body["message"] == case["expect_message"]
    else:
        assert_business_error(resp, case["expect_http"], case["expect_message"])


@pytest.mark.smoke
def test_requisition_full_cycle(admin_client, inventory_id):
    """
    核心业务闭环：查库存 -> 提交领用 -> 审批通过扣库存 -> 归还恢复库存
    这条用例覆盖了「领用」这条主链路，也是数据能自愈的关键（跑完把库存还回去）
    """
    inv = InventoryApi(admin_client)
    req = RequisitionApi(admin_client)
    quantity = 1

    before_qty = float(assert_success(inv.detail(inventory_id))["data"]["quantity"])

    # 1. 提交领用（用 id 差集拿到新单据，不依赖列表排序）
    rid = submit_and_get_id(req, inventory_id, quantity)

    # 2. 校验新单据的初始状态
    latest = next(
        r for r in assert_success(req.page(page_num=1, page_size=100))["data"]["records"]
        if r["id"] == rid
    )
    assert latest["status"] == "PENDING", f"新建领用单状态应为 PENDING，实际 {latest['status']}"
    assert float(latest["quantity"]) == quantity

    # 3. 审批通过，库存应减少
    assert_success(req.approve(rid, approved=True))
    after_approve = float(assert_success(inv.detail(inventory_id))["data"]["quantity"])
    assert after_approve == pytest.approx(before_qty - quantity), (
        f"审批通过后库存应减少 {quantity}，实际 {before_qty} -> {after_approve}"
    )

    # 4. 归还，库存应恢复（这一步让用例可重复执行）
    assert_success(req.return_chemical(rid, quantity))
    after_return = float(assert_success(inv.detail(inventory_id))["data"]["quantity"])
    assert after_return == pytest.approx(before_qty), (
        f"归还后库存应恢复为 {before_qty}，实际 {after_return}"
    )
