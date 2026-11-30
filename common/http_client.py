# -*- coding: utf-8 -*-
"""
统一请求封装
职责：拼 base_url、注入 token、打日志、把请求/响应挂到 allure 报告上
用例里永远不要直接调 requests，全部走这里
"""
import json

import allure
import requests

from common.logger import get_logger

logger = get_logger("api.http")


class HttpClient:
    def __init__(self, base_url: str, timeout: int = 10):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.session = requests.Session()    # 复用连接，跑全量时快很多
        self.token = None                    # 登录后设置，自动带在后续请求上

    # ---------------------------------------------------------------
    def request(self, method: str, path: str, **kwargs) -> requests.Response:
        url = f"{self.base_url}{path}"
        kwargs.setdefault("timeout", self.timeout)

        headers = dict(kwargs.get("headers") or {})
        if self.token and "Authorization" not in headers:
            headers["Authorization"] = f"Bearer {self.token}"
        if headers:
            kwargs["headers"] = headers

        body = kwargs.get("json") or kwargs.get("data") or {}
        params = kwargs.get("params") or {}

        logger.info("--> %s %s params=%s body=%s", method.upper(), url, params, body)

        with allure.step(f"{method.upper()} {path}"):
            resp = self.session.request(method, url, **kwargs)

            # 请求/响应全文挂到报告，用例失败时不用再复现
            allure.attach(
                f"{method.upper()} {url}\nparams: {params}\nbody: {json.dumps(body, ensure_ascii=False)}",
                "请求报文", allure.attachment_type.TEXT,
            )
            allure.attach(resp.text[:3000], "响应报文", allure.attachment_type.TEXT)

        logger.info("<-- %s %s %s", resp.status_code, path, resp.text[:800])
        return resp

    # ---------------------------------------------------------------
    def get(self, path: str, **kwargs) -> requests.Response:
        return self.request("GET", path, **kwargs)

    def post(self, path: str, **kwargs) -> requests.Response:
        return self.request("POST", path, **kwargs)

    def put(self, path: str, **kwargs) -> requests.Response:
        return self.request("PUT", path, **kwargs)

    def delete(self, path: str, **kwargs) -> requests.Response:
        return self.request("DELETE", path, **kwargs)

    def close(self):
        self.session.close()
