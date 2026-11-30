# -*- coding: utf-8 -*-
"""
断言封装
真实系统的约定：业务码 code 与 HTTP 状态码一致
  成功  -> HTTP 200 + {"code":200,"message":"操作成功","data":{...}}
  业务错 -> HTTP 400 + {"code":400,"message":"库存不足","data":null}
  无权限 -> HTTP 403 + {"code":403,"message":"权限不足"}
失败时把响应全文带进报错信息，排查不用再翻日志
"""
import allure


def _json(resp):
    try:
        return resp.json()
    except ValueError:
        raise AssertionError(f"响应不是合法 JSON：{resp.status_code} {resp.text}")


def assert_http_status(resp, expected: int):
    assert resp.status_code == expected, (
        f"HTTP 状态码期望 {expected}，实际 {resp.status_code}\n响应体：{resp.text}"
    )


def assert_success(resp) -> dict:
    """断言接口成功：HTTP 200 且 code == 200，返回响应体"""
    body = _json(resp)
    assert resp.status_code == 200, (
        f"HTTP 状态码期望 200，实际 {resp.status_code}\n"
        f"message：{body.get('message')}\n响应体：{resp.text}"
    )
    assert body.get("code") == 200, (
        f"业务码期望 200，实际 {body.get('code')}，message={body.get('message')}"
    )
    return body


def assert_business_error(resp, http_status: int, message_contains: str = None) -> dict:
    """断言业务异常：HTTP 状态码 + code 一致，可选校验提示语"""
    body = _json(resp)
    assert resp.status_code == http_status, (
        f"HTTP 状态码期望 {http_status}，实际 {resp.status_code}\n响应体：{resp.text}"
    )
    assert body.get("code") == http_status, (
        f"业务码期望 {http_status}，实际 {body.get('code')}，message={body.get('message')}"
    )
    if message_contains:
        actual = body.get("message") or ""
        assert message_contains in actual, (
            f"提示语应包含「{message_contains}」，实际「{actual}」"
        )
    return body


def assert_field(body: dict, key: str, expected):
    """断言 data 下的字段"""
    data = body.get("data")
    assert isinstance(data, dict), f"data 不是对象：{body}"
    actual = data.get(key)
    assert actual == expected, f"字段 {key} 期望 {expected}，实际 {actual}"


def assert_data_not_null(body: dict):
    assert body.get("data") is not None, f"data 不应为空：{body}"


def attach_response(resp, name: str = "响应报文"):
    allure.attach(resp.text[:3000], name, allure.attachment_type.TEXT)
