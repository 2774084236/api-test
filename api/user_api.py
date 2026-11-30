# -*- coding: utf-8 -*-
"""用户接口：/api/users（列表仅管理员可访问，用于越权测试）"""
from api.base_api import BaseApi


class UserApi(BaseApi):
    PATH = "/api/users"

    def page(self, page_num: int = 1, page_size: int = 10):
        return self.client.get(self.PATH, params={"pageNum": page_num, "pageSize": page_size})

    def current(self):
        return self.client.get(f"{self.PATH}/info")
