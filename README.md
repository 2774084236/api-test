# 接口自动化测试框架

针对 **化学品生命周期智能管理系统**（Spring Boot 3.2.5 + MySQL + Redis + JWT）搭建的接口自动化测试框架，
覆盖登录、库存、领用、权限四个模块，支持数据驱动、业务闭环校验与持续集成。

技术栈：Python 3.10+ / pytest / requests / Allure / YAML / GitHub Actions

## 测试结果

| 环境 | 结果 |
|---|---|
| 真实系统（Spring Boot + MySQL，8081） | **18 passed, 3 xfailed** |
| Mock 服务（接口契约一致，8000） | **18 passed, 3 xfailed** |

3 个 xfailed 是**已发现但尚未修复的缺陷**，用例跑通但被标记，不算失败。

---

## 一、跑起来

### 方式 A：打真实系统（推荐）

```bash
# 1. 起依赖（MySQL + Redis）
cd E:\chemical
docker compose up -d mysql redis

# 2. 起后端（用 override 把 8080 映射到 8081，避免和本机其他程序抢端口）
docker compose -f docker-compose.yml \
               -f 路径\api-test\docker-compose.test.yml up -d --build backend

# 3. 跑用例
cd 路径\api-test
python -m pytest
```

默认地址就是 `http://127.0.0.1:8081`，无需改配置。

### 方式 B：打 Mock（无 Docker 环境 / CI 用）

```bash
python mock_server.py          # 另开一个终端，监听 8000

set BASE_URL=http://127.0.0.1:8000
python -m pytest
```

Mock 服务的接口契约与真实系统**完全一致**（同样的路径、同样的 `code/message/data`、同样的 403/400 语义），
所以同一套用例两边都能跑，CI 里不需要 MySQL。

### 生成报告

```bash
python -m pytest --alluredir=report/allure-results --clean-alluredir
allure serve report/allure-results
```

---

## 二、目录结构

```
api-test/
├── api/                    # 接口层：一个模块一个类，只管拼路径和传参
│   ├── auth_api.py         #   /api/auth/**
│   ├── inventory_api.py    #   /api/inventory
│   ├── requisition_api.py  #   /api/requisition
│   └── user_api.py         #   /api/users
├── testcases/              # 用例层：只写业务流程和断言，不出现 URL
│   ├── test_auth.py        #   登录 6 条
│   ├── test_inventory.py   #   库存 4 条
│   ├── test_requisition.py #   领用 5 条（含业务闭环）
│   └── test_permission.py  #   权限 6 条
├── data/                   # 数据驱动：加场景只改 yaml
│   ├── auth_data.yaml
│   └── requisition_data.yaml
├── common/
│   ├── config.py           #   BASE_URL、账号、响应约定
│   ├── http_client.py      #   统一请求：注入 token、打日志、挂报告
│   ├── assert_util.py      #   统一断言：失败带响应全文
│   ├── flow_util.py        #   业务流程辅助（提交后精确取到新单据）
│   └── logger.py
├── conftest.py             # 夹具：管理员/学生/未登录三种身份
├── mock_server.py          # 契约一致的 Mock 服务（CI 用）
├── docker-compose.test.yml # 给真实后端加 8081 端口映射
└── .github/workflows/api-test.yml
```

---

## 三、四个核心设计

### 1. 登录态只拿一次

`conftest.py` 里 `admin_token` / `student_token` 都是 `scope="session"`，整个会话只登录一次。
100 条用例不会登录 100 次，也不会触发风控。

### 2. 三种身份切换

```python
admin_client     # 管理员，能审批、能看用户列表
student_client   # 学生，能提交领用，不能审批
anonymous_client # 未登录，用于鉴权用例
```

越权测试就是靠这三个夹具做横向对比。

### 3. 数据驱动 + 已知缺陷标记

`data/*.yaml` 里加一组数据就是一条新用例，不用改代码。
已知缺陷用 `pytest.param(..., marks=pytest.mark.xfail)` 标记，**跑得通但不计失败**，
既记录了问题，又不影响流水线。

### 4. 业务闭环 + 数据自愈

`test_requisition_full_cycle` 走完整链路：

```
查库存 -> 提交领用 -> 审批通过（扣库存）-> 归还（恢复库存）
```

最后一步"归还"让库存回到初始值，**这套用例可以无限次重复执行**。
另外 `flow_util.submit_and_get_id` 用"提交前后 id 差集"定位新单据，不依赖列表排序，避免取错记录。

---

## 四、已发现的缺陷

| # | 缺陷 | 影响 | 状态 |
|---|---|---|---|
| 1 | 领用单号用 `RQ+yyyyMMddHHmmss`（秒级），同秒并发提交会主键冲突 | 并发提交直接报错 | ✅ 已修复（毫秒+随机数） |
| 2 | 领用列表只按 `create_time` 排序，该字段只精确到秒，同秒记录顺序不稳定 | 分页可能重复/漏数据 | ✅ 已修复（补 `id` 作二级排序） |
| 3 | SQL 异常原文直接返回给前端 | 泄露表结构 | ✅ 已修复（统一包装为友好提示） |
| 4 | 领用数量未校验必须大于 0，传 `-5` 也能提交成功 | 产生负数领用单 | ⚠️ 待修复（用例已 xfail 标记） |
| 5 | 查询不存在的库存返回 `200 + data:null`，而非 404 | 前端需额外判空 | ⚠️ 待修复 |
| 6 | 未认证请求返回 `403 + 空响应体`，而非 `401 + 错误码` | 前端无法区分未登录与无权限 | ⚠️ 待修复 |

前 3 个是自动化用例跑出来之后当场修掉的。

---

## 五、性能测试（JMeter）

用 200 并发压「领用列表」接口，分两步优化，每步都用数据验证：

| 指标 | 基线 | 加联合索引 | 索引 + 消除 N+1 |
|---|---:|---:|---:|
| **P95** | 3692 ms | 867 ms | **216 ms** |
| 平均响应 | 2400 ms | 496 ms | 111 ms |
| **TPS** | 70 | 200 | **333** |
| 错误率 | 0% | 0% | 0% |

**总提升：P95 降低 17 倍，TPS 提升 4.7 倍。**

- **第一步**：`EXPLAIN` 显示 `type=ALL / rows=99375 / Using filesort`，
  加 `(create_time, id)` 联合索引后变成 `type=index / rows=10 / Backward index scan`；
- **第二步**：列表接口存在 N+1 查询（一页 10 条产生 22 条 SQL），
  改成批量 `IN` 查询后降到 4 条。

压测脚本、造数据 SQL、详细对比见 [`perf/README.md`](perf/README.md)。

---

## 六、常见问题

**Q：为什么 CI 里不直接连真实后端？**
A：CI 没有 MySQL/Redis，也起不了整套 Spring Boot。所以用 `mock_server.py` 模拟同样的契约，
保证"框架本身是可验证的"。真实系统的验证在本地做。

**Q：token 过期了怎么办？**
A：现在 token 存在 session 级夹具里。真实系统 JWT 有效期 24 小时、且 Redis 里有副本，
如果用例量大到会过期，在 `HttpClient.request()` 里判断 403 就重新登录刷新即可。

**Q：用例会污染生产数据吗？**
A：会写数据（领用单），但库存会还原。跑完可以用这条 SQL 清理测试单据：
```sql
DELETE FROM requisition WHERE purpose = '接口自动化测试';
```
