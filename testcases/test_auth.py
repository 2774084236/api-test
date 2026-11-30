# -*- coding: utf-8 -*-
"""登录 / 认证模块用例"""
import os

import pytest
import yaml

from api.auth_api import AuthApi
from common.assert_util import assert_business_error, assert_success

DATA_FILE = os.path.join(os.path.dirname(__file__), "..", "data", "auth_data.yaml")
with open(DATA_FILE, encoding="utf-8") as f:
    CASES = yaml.safe_load(f)


@pytest.mark.smoke
@pytest.mark.parametrize("case", CASES, ids=[c["case"] for c in CASES])
def test_login(client, case):
    """登录：正常 / 密码错 / 用户不存在 / 参数为空"""
    resp = AuthApi(client).login(case["username"], case["password"])

    if case["expect_http"] == 200:
        body = assert_success(resp)
        assert body["message"] == case["expect_message"]
        if case.get("expect_token"):
            token = (body.get("data") or {}).get("token")
            assert token, f"登录成功但未返回 token：{resp.text}"
    else:
        body = assert_business_error(resp, case["expect_http"], case["expect_message"])
        assert body.get("data") is None


def test_login_response_fields(client):
    """登录返回体必须包含前端依赖的字段"""
    from common.config import ADMIN_PWD, ADMIN_USER

    body = assert_success(AuthApi(client).login(ADMIN_USER, ADMIN_PWD))
    data = body["data"]
    for field in ("token", "userId", "username", "role"):
        assert field in data, f"登录响应缺少字段 {field}：{body}"
    assert data["role"] == "ADMIN", f"管理员角色应为 ADMIN，实际 {data['role']}"
