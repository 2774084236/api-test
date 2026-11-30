# -*- coding: utf-8 -*-
"""
pytest 夹具
被测对象：化学品生命周期智能管理系统（Spring Boot，/api 前缀，JWT）
核心：登录只做一次，全量用例复用 token
"""
import pytest

from api.auth_api import AuthApi
from common.config import (
    ADMIN_PWD,
    ADMIN_USER,
    BASE_URL,
    STUDENT_PWD,
    STUDENT_USER,
)
from common.http_client import HttpClient


@pytest.fixture(scope="session")
def client():
    """整个测试会话共用一个 HttpClient，复用 TCP 连接"""
    c = HttpClient(BASE_URL)
    yield c
    c.close()


@pytest.fixture(scope="session")
def admin_token(client):
    """管理员登录，会话内只执行一次"""
    resp = AuthApi(client).login(ADMIN_USER, ADMIN_PWD)
    body = resp.json()
    assert resp.status_code == 200 and body.get("code") == 200, f"管理员登录失败：{resp.text}"
    return body["data"]["token"]


@pytest.fixture(scope="session")
def student_token(client):
    """
    普通学生账号：先尝试注册，已存在则忽略，然后用它登录。
    用于越权测试——学生不能审批、不能看用户列表。
    """
    api = AuthApi(client)
    api.register(STUDENT_USER, STUDENT_PWD, real_name="自动化测试账号")
    resp = api.login(STUDENT_USER, STUDENT_PWD)
    body = resp.json()
    assert resp.status_code == 200 and body.get("code") == 200, f"学生登录失败：{resp.text}"
    return body["data"]["token"]


@pytest.fixture()
def admin_client(client, admin_token):
    """管理员身份客户端"""
    client.token = admin_token
    yield client
    client.token = None


@pytest.fixture()
def student_client(client, student_token):
    """学生身份客户端"""
    client.token = student_token
    yield client
    client.token = None


@pytest.fixture()
def anonymous_client():
    """未登录客户端"""
    c = HttpClient(BASE_URL)
    yield c
    c.close()


@pytest.fixture(scope="session")
def inventory_id(client, admin_token):
    """取一条真实存在的库存记录 id 作为被测对象"""
    from api.inventory_api import InventoryApi

    client.token = admin_token
    body = InventoryApi(client).page(page_num=1, page_size=1).json()
    client.token = None
    records = body["data"]["records"]
    assert records, "库存表为空，无法执行领用用例"
    return records[0]["id"]
