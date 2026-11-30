# -*- coding: utf-8 -*-
"""业务流程辅助：提交后准确拿到刚创建的那条记录"""
from common.assert_util import assert_success


def all_requisition_ids(req_api) -> set:
    """取当前所有领用单 id（分页 100 条足够本项目使用）"""
    body = assert_success(req_api.page(page_num=1, page_size=100))
    return {r["id"] for r in body["data"]["records"]}


def submit_and_get_id(req_api, inventory_id, quantity=1, purpose="接口自动化测试") -> int:
    """
    提交领用申请并返回新单据的 id。
    不依赖列表排序——用「提交前后的 id 差集」定位，排序不稳定也不会取错。
    """
    before = all_requisition_ids(req_api)
    assert_success(req_api.submit(inventory_id, quantity, purpose))
    after = all_requisition_ids(req_api)

    new_ids = after - before
    assert new_ids, "提交接口返回成功，但列表中没有新增记录"
    return max(new_ids)
