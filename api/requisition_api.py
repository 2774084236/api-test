# -*- coding: utf-8 -*-
"""领用接口：/api/requisition

真实业务流程：
  提交领用（PENDING） -> 管理员/教师审批（APPROVED，此时才扣库存） -> 归还（RETURNED，库存加回）
"""
from api.base_api import BaseApi


class RequisitionApi(BaseApi):
    PATH = "/api/requisition"

    def submit(self, inventory_id=None, quantity=None, purpose: str = "接口自动化测试"):
        payload = {"purpose": purpose}
        if inventory_id is not None:
            payload["inventoryId"] = inventory_id
        if quantity is not None:
            payload["quantity"] = quantity
        return self.client.post(self.PATH, json=payload)

    def page(self, status: str = None, page_num: int = 1, page_size: int = 10):
        params = {"pageNum": page_num, "pageSize": page_size}
        if status:
            params["status"] = status
        return self.client.get(self.PATH, params=params)

    def approve(self, requisition_id: int, approved: bool = True, remark: str = "自动化审批"):
        return self.client.put(
            f"{self.PATH}/{requisition_id}/approve",
            json={"approved": approved, "remark": remark},
        )

    def return_chemical(self, requisition_id: int, quantity):
        return self.client.put(
            f"{self.PATH}/{requisition_id}/return",
            params={"returnQuantity": quantity},
        )
