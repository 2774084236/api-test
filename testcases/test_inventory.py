# -*- coding: utf-8 -*-
"""库存模块用例"""
import pytest

from api.inventory_api import InventoryApi
from common.assert_util import assert_success


@pytest.mark.smoke
def test_inventory_page(admin_client):
    """库存分页查询：结构完整、分页字段可用"""
    body = assert_success(InventoryApi(admin_client).page(page_num=1, page_size=5))
    data = body["data"]

    assert isinstance(data["records"], list), f"records 应为列表：{data}"
    assert len(data["records"]) > 0, "库存列表不应为空"
    assert data["size"] == 5, f"pageSize 未生效，size={data['size']}"
    assert data["total"] >= len(data["records"]), "total 应不小于当前页条数"


def test_inventory_detail(admin_client):
    """库存详情：返回的 id 必须与请求一致"""
    api = InventoryApi(admin_client)
    first = assert_success(api.page(page_num=1, page_size=1))["data"]["records"][0]
    inventory_id = first["id"]

    body = assert_success(api.detail(inventory_id))
    assert body["data"]["id"] == inventory_id
    assert body["data"]["quantity"] is not None, "库存数量不能为空"


@pytest.mark.xfail(
    reason="已知问题：查询不存在的库存返回 HTTP 200 + data:null，规范应返回 404",
    strict=False,
)
def test_inventory_detail_not_exist(admin_client):
    """物料不存在应返回 404，而当前实现返回 200"""
    from common.assert_util import assert_http_status

    resp = InventoryApi(admin_client).detail(999999)
    assert_http_status(resp, 404)


@pytest.mark.xfail(
    reason="已知问题：未携带 token 返回 403 且响应体为空，规范应返回 401 + 错误码",
    strict=False,
)
def test_inventory_without_token(anonymous_client):
    """未认证访问应返回 401"""
    from common.assert_util import assert_http_status

    resp = InventoryApi(anonymous_client).page()
    assert_http_status(resp, 401)
