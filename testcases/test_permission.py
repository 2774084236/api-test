# -*- coding: utf-8 -*-
"""权限模块用例：越权访问是接口测试里最容易被漏掉的一类"""
import pytest

from api.requisition_api import RequisitionApi
from api.user_api import UserApi
from common.assert_util import assert_business_error, assert_http_status, assert_success
from common.config import BASE_URL
from common.flow_util import submit_and_get_id
from common.http_client import HttpClient


def test_student_cannot_approve(student_client, admin_token, inventory_id):
    """学生不能审批领用单（@PreAuthorize hasAnyRole('ADMIN','TEACHER')）"""
    req = RequisitionApi(student_client)

    rid = submit_and_get_id(req, inventory_id, 1)

    resp = req.approve(rid, approved=True)
    assert_business_error(resp, 403, "权限不足")

    # 清理：让管理员驳回这条测试单据，避免残留 PENDING 数据
    admin = HttpClient(BASE_URL)
    admin.token = admin_token
    RequisitionApi(admin).approve(rid, approved=False, remark="自动化用例清理")
    admin.close()


def test_student_cannot_list_users(student_client):
    """学生不能查看用户列表（仅管理员）"""
    resp = UserApi(student_client).page()
    assert_business_error(resp, 403, "权限不足")


def test_admin_can_list_users(admin_client):
    """管理员可以查看用户列表"""
    body = assert_success(UserApi(admin_client).page())
    assert body["data"]["records"], "用户列表不应为空"


def test_admin_can_read_own_info(admin_client):
    """任何登录用户都能读自己的信息，且不能带出密码"""
    body = assert_success(UserApi(admin_client).current())
    assert body["data"]["username"] == "admin"
    assert body["data"].get("password") is None, "响应中不应包含密码字段"


def test_fake_token_rejected(anonymous_client):
    """伪造 token 访问受保护接口，应被拒绝"""
    anonymous_client.token = "fake-token-123456"
    resp = RequisitionApi(anonymous_client).page()
    # 真实系统当前行为：403 + 空响应体
    assert_http_status(resp, 403)
    assert resp.text.strip() == "", f"伪造 token 不应返回业务数据：{resp.text}"


def test_no_token_rejected(anonymous_client):
    """不携带 token 访问受保护接口，应被拒绝"""
    resp = UserApi(anonymous_client).page()
    assert_http_status(resp, 403)
