# -*- coding: utf-8 -*-
"""
本地 Mock 服务（纯标准库，零依赖）

作用：GitHub Actions 里没有 MySQL/Redis，用它在 CI 中拉起一个「接口约定与真实系统一致」的服务，
      保证同一套用例既能打真实系统，也能在 CI 里跑。

接口约定完全对齐 E:\chemical 的 Spring Boot 后端：
  - 成功：HTTP 200 + {"code":200,"message":"操作成功","data":...}
  - 业务异常：HTTP 400 + {"code":400,"message":"..."}
  - 无权限：HTTP 403 + {"code":403,"message":"权限不足"}
  - 未认证：HTTP 403 + 空响应体（Spring Security 默认行为）
"""
import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

# ---------------------------------------------------------------- 数据
USERS = {
    "admin": {"id": 1, "password": "admin123", "realName": "系统管理员", "role": "ADMIN"},
    "teacher": {"id": 2, "password": "teacher123", "realName": "张老师", "role": "TEACHER"},
}
NEXT_USER_ID = 100

INVENTORY = {
    1: {"id": 1, "chemicalId": 1, "batchNumber": "HCl-2024-001", "quantity": 2500.0, "unit": "mL"},
    2: {"id": 2, "chemicalId": 2, "batchNumber": "H2SO4-2024-001", "quantity": 1000.0, "unit": "mL"},
    3: {"id": 3, "chemicalId": 3, "batchNumber": "H2O-2024-001", "quantity": 5000.0, "unit": "mL"},
    4: {"id": 4, "chemicalId": 4, "batchNumber": "CH3OH-2024-001", "quantity": 500.0, "unit": "mL"},
    5: {"id": 5, "chemicalId": 5, "batchNumber": "C2H5OH-2024-001", "quantity": 2000.0, "unit": "mL"},
}

REQUISITIONS = []
NEXT_REQUISITION_ID = 1


def _now():
    from datetime import datetime
    return datetime.now().strftime("%Y-%m-%dT%H:%M:%S")


def _page(records, page_num, page_size):
    total = len(records)
    start = (page_num - 1) * page_size
    return {
        "records": records[start:start + page_size],
        "total": total,
        "size": page_size,
        "current": page_num,
        "pages": (total + page_size - 1) // page_size,
    }


class Handler(BaseHTTPRequestHandler):
    # ------------------------------------------------ 基础工具
    def _send(self, status, body):
        if body is None:                       # 未认证：模拟 Spring Security 的空响应
            self.send_response(status)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _ok(self, data=None, message="操作成功"):
        self._send(200, {"code": 200, "message": message, "data": data})

    def _err(self, status, message):
        self._send(status, {"code": status, "message": message, "data": None})

    def _body(self):
        length = int(self.headers.get("Content-Length") or 0)
        if not length:
            return {}
        try:
            return json.loads(self.rfile.read(length).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return {}

    def _query(self):
        return parse_qs(urlparse(self.path).query)

    def _current_user(self):
        header = self.headers.get("Authorization") or ""
        if not header.startswith("Bearer "):
            return None
        token = header[len("Bearer "):]
        if not token.startswith("mock-token-"):
            return None
        return USERS.get(token[len("mock-token-"):])

    def log_message(self, fmt, *args):
        pass

    # ------------------------------------------------ 路由
    def do_GET(self):
        path = urlparse(self.path).path
        q = self._query()

        if path == "/api/inventory":
            return self._inventory_page(q)
        m = re.fullmatch(r"/api/inventory/(\d+)", path)
        if m:
            return self._inventory_detail(int(m.group(1)))

        if path == "/api/requisition":
            return self._requisition_page(q)

        if path == "/api/users":
            return self._user_page(q)
        if path == "/api/users/info":
            return self._current_user_info()

        self._err(404, "接口不存在")

    def do_PUT(self):
        path = urlparse(self.path).path
        q = self._query()
        m = re.fullmatch(r"/api/requisition/(\d+)/approve", path)
        if m:
            return self._approve(int(m.group(1)))
        m = re.fullmatch(r"/api/requisition/(\d+)/return", path)
        if m:
            return self._return_chemical(int(m.group(1)), q)
        self._err(404, "接口不存在")

    def do_POST(self):
        path = urlparse(self.path).path
        if path == "/api/auth/login":
            return self._login()
        if path == "/api/auth/register":
            return self._register()
        if path == "/api/auth/logout":
            return self._ok(message="退出成功")
        if path == "/api/requisition":
            return self._submit_requisition()
        self._err(404, "接口不存在")

    # ------------------------------------------------ 业务
    def _login(self):
        body = self._body()
        username = body.get("username") or ""
        password = body.get("password") or ""
        if not username:
            return self._err(400, "username: 用户名不能为空")
        if not password:
            return self._err(400, "password: 密码不能为空")

        user = USERS.get(username)
        if not user or user["password"] != password:
            return self._err(400, "用户名或密码错误")

        self._ok({
            "token": f"mock-token-{username}",
            "userId": user["id"],
            "username": username,
            "realName": user["realName"],
            "role": user["role"],
        })

    def _register(self):
        global NEXT_USER_ID
        body = self._body()
        username = body.get("username") or ""
        password = body.get("password") or ""
        if not username:
            return self._err(400, "username: 用户名不能为空")
        if not password:
            return self._err(400, "password: 密码不能为空")
        if username in USERS:
            return self._err(400, "用户名已存在")

        NEXT_USER_ID += 1
        USERS[username] = {
            "id": NEXT_USER_ID,
            "password": password,
            "realName": body.get("realName") or username,
            "role": body.get("role") or "STUDENT",
        }
        self._ok(message="注册成功")

    def _inventory_page(self, q):
        if not self._current_user():
            return self._send(403, None)
        page_num = int(q.get("pageNum", ["1"])[0])
        page_size = int(q.get("pageSize", ["10"])[0])
        records = sorted(INVENTORY.values(), key=lambda x: x["id"], reverse=True)
        self._ok(_page(records, page_num, page_size))

    def _inventory_detail(self, inventory_id):
        if not self._current_user():
            return self._send(403, None)
        # 真实系统的行为：查不到也返回 200 + data:null
        self._ok(INVENTORY.get(inventory_id))

    def _submit_requisition(self):
        global NEXT_REQUISITION_ID
        user = self._current_user()
        if not user:
            return self._send(403, None)

        body = self._body()
        inventory_id = body.get("inventoryId")
        quantity = body.get("quantity")

        inv = INVENTORY.get(inventory_id)
        if not inv:
            return self._err(400, "库存记录不存在")
        if quantity is None:
            return self._err(400, "quantity 不能为空")
        if inv["quantity"] < quantity:
            return self._err(400, "库存不足")

        # 与真实系统一致：负数量不校验（这是已记录的缺陷）
        from datetime import datetime
        rid = NEXT_REQUISITION_ID
        NEXT_REQUISITION_ID += 1
        REQUISITIONS.append({
            "id": rid,
            "requisitionNo": "RQ" + datetime.now().strftime("%Y%m%d%H%M%S%f")[:17],
            "userId": user["id"],
            "chemicalId": inv["chemicalId"],
            "inventoryId": inventory_id,
            "quantity": float(quantity),
            "unit": inv["unit"],
            "purpose": body.get("purpose"),
            "status": "PENDING",
            "approverId": None,
            "returnQuantity": None,
            "createTime": _now(),
            "updateTime": _now(),
        })
        self._ok(message="领用申请提交成功")

    def _requisition_page(self, q):
        if not self._current_user():
            return self._send(403, None)
        page_num = int(q.get("pageNum", ["1"])[0])
        page_size = int(q.get("pageSize", ["10"])[0])
        status = q.get("status", [None])[0]

        records = list(REQUISITIONS)
        if status:
            records = [r for r in records if r["status"] == status]
        records.sort(key=lambda r: (r["createTime"], r["id"]), reverse=True)
        self._ok(_page(records, page_num, page_size))

    def _find_requisition(self, rid):
        return next((r for r in REQUISITIONS if r["id"] == rid), None)

    def _approve(self, rid):
        user = self._current_user()
        if not user:
            return self._send(403, None)
        if user["role"] not in ("ADMIN", "TEACHER"):
            return self._err(403, "权限不足")

        req = self._find_requisition(rid)
        if not req:
            return self._err(400, "领用单不存在")

        approved = bool(self._body().get("approved"))
        req["status"] = "APPROVED" if approved else "REJECTED"
        req["approverId"] = user["id"]
        req["updateTime"] = _now()

        if approved:
            inv = INVENTORY.get(req["inventoryId"])
            if inv:
                inv["quantity"] -= req["quantity"]
        self._ok()

    def _return_chemical(self, rid, q):
        if not self._current_user():
            return self._send(403, None)
        req = self._find_requisition(rid)
        if not req:
            return self._err(400, "领用单不存在")

        quantity = float(q.get("returnQuantity", ["0"])[0])
        req["status"] = "RETURNED"
        req["returnQuantity"] = quantity
        req["updateTime"] = _now()

        inv = INVENTORY.get(req["inventoryId"])
        if inv:
            inv["quantity"] += quantity
        self._ok(message="归还成功")

    def _user_page(self, q):
        user = self._current_user()
        if not user:
            return self._send(403, None)
        if user["role"] != "ADMIN":
            return self._err(403, "权限不足")

        records = [
            {"id": u["id"], "username": name, "password": None,
             "realName": u["realName"], "role": u["role"]}
            for name, u in USERS.items()
        ]
        page_num = int(q.get("pageNum", ["1"])[0])
        page_size = int(q.get("pageSize", ["10"])[0])
        self._ok(_page(records, page_num, page_size))

    def _current_user_info(self):
        user = self._current_user()
        if not user:
            return self._send(403, None)
        self._ok({
            "id": user["id"],
            "username": next(k for k, v in USERS.items() if v is user),
            "password": None,
            "realName": user["realName"],
            "role": user["role"],
        })


if __name__ == "__main__":
    HOST, PORT = "127.0.0.1", 8000
    print(f"Mock Server 启动：http://{HOST}:{PORT}")
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
