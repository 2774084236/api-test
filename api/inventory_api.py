# -*- coding: utf-8 -*-
"""库存接口：/api/inventory"""
from api.base_api import BaseApi


class InventoryApi(BaseApi):
    PATH = "/api/inventory"

    def page(self, page_num: int = 1, page_size: int = 10, keyword: str = None):
        params = {"pageNum": page_num, "pageSize": page_size}
        if keyword:
            params["keyword"] = keyword
        return self.client.get(self.PATH, params=params)

    def detail(self, inventory_id: int):
        return self.client.get(f"{self.PATH}/{inventory_id}")

    def update(self, inventory_id: int, payload: dict):
        return self.client.put(f"{self.PATH}/{inventory_id}", json=payload)
