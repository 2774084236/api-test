# -*- coding: utf-8 -*-
"""认证接口：/api/auth/**"""
from api.base_api import BaseApi


class AuthApi(BaseApi):
    LOGIN = "/api/auth/login"
    REGISTER = "/api/auth/register"
    LOGOUT = "/api/auth/logout"

    def login(self, username: str, password: str):
        return self.client.post(self.LOGIN, json={"username": username, "password": password})

    def register(self, username: str, password: str, real_name: str = None, role: str = "STUDENT"):
        payload = {"username": username, "password": password, "role": role}
        if real_name:
            payload["realName"] = real_name
        return self.client.post(self.REGISTER, json=payload)

    def logout(self):
        return self.client.post(self.LOGOUT)
