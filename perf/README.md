# JMeter 性能测试

> 目标：用 200 并发压「领用列表」接口，暴露慢 SQL，加索引后再压一次，拿前后对比数据。

## 一、环境

| 项 | 值 |
|---|---|
| JMeter | 5.6.3（`D:\tools\jmeter`，Java 25 可跑） |
| 被测服务 | `http://127.0.0.1:8081`（Docker 里的 Spring Boot） |
| 数据库 | MySQL 8.0（容器 `chemical-mysql`） |
| 数据量 | requisition 表 **10 万行** |

## 二、造数据

```bash
# 10 万条领用单，让「按创建时间排序」这条查询有压力
Get-Content perf/load_data.sql -Raw | docker exec -i chemical-mysql mysql -uroot -proot123 chemical

# 验证
docker exec chemical-mysql mysql -uroot -proot123 -N -e "select count(*) from chemical.requisition"
```

## 三、压测脚本

`requisition.jmx` 的结构：

```
Test Plan
├── User Defined Variables  HOST / PORT / ADMIN_USER / ADMIN_PWD / THREADS
├── setUp Thread Group（1 线程）
│   └── POST /api/auth/login  →  JSON Extractor 提取 token
│                             →  JSR223 把 token 放进全局 props
├── Thread Group  200 线程 / ramp-up 10s / 循环 20 次 = 4000 请求
│   ├── Header: Authorization: Bearer ${__P(token)}
│   └── GET /api/requisition?pageNum=1&pageSize=10
└── Aggregate Report
```

**两个必须注意的坑**（我第一次跑就踩了）：

1. **变量跨线程组不共享**。JMeter 的 `${token}` 是线程局部变量，setUp 里提取的 token
   在压测线程组里读不到，结果是 4000 条全部 403。要用 `props.put()` + `${__P(token)}`。
2. **`TestPlan.user_defined_variables` 只能有一个**。写两个（哪怕后一个是空的），
   空的那个会把前面覆盖掉，变量全变成字面量 `${HOST}`，报 `Illegal character found in host: '{'`。

## 四、跑法

```bash
# 命令行模式（GUI 模式会占用资源，压不准）
jmeter -n -t perf/requisition.jmx -l perf/before.jtl -e -o perf/report_before
```

- `-n` 非 GUI
- `-l` 结果文件（jtl，CSV）
- `-e -o` 生成 HTML 报告

## 五、结果对比

| 指标 | 优化前 | 优化后 | 提升 |
|---|---:|---:|---:|
| 平均响应 | 2400 ms | **496 ms** | **4.8x** |
| P50 | 2471 ms | 512 ms | 4.8x |
| P90 | 3416 ms | 790 ms | 4.3x |
| **P95** | **3692 ms** | **867 ms** | **4.3x** |
| P99 | 4163 ms | 1024 ms | 4.1x |
| 最大 | 4820 ms | 1229 ms | 3.9x |
| **TPS** | **70** | **200** | **2.8x** |
| 错误率 | 0% | 0% | — |

## 六、慢在哪：EXPLAIN

**优化前**（10 万行，无索引）：

```
type:  ALL            <- 全表扫描
key:   NULL           <- 没走索引
rows:  99375          <- 扫了 9.9 万行
Extra: Using filesort <- 额外排序
```

**优化后**（加联合索引）：

```sql
ALTER TABLE requisition ADD INDEX idx_create_time_id (create_time, id);
```

```
type:  index                     <- 走索引
key:   idx_create_time_id
rows:  10                        <- 只扫 10 行
Extra: Backward index scan       <- 索引天然有序，不需要 filesort
```

## 七、还剩什么问题

加索引只解决了「排序」这一半。`RequisitionServiceImpl.pageList()` 里还有 **N+1 查询**：

```java
result.getRecords().forEach(r -> {
    r.setUser(sysUserMapper.selectById(r.getUserId()));        // 每行 1 次
    r.setChemicalInfo(chemicalInfoMapper.selectById(r.getChemicalId())); // 每行 1 次
});
```

一页 10 条记录 = **1 次主查询 + 20 次主键查询 = 21 条 SQL**。这是优化后仍有 496ms 的主要原因。

**下一步**：改成批量查询（`selectBatchIds`）或一次 join，能把 21 条压到 2-3 条，
预计 P95 还能再降一半以上。

## 八、清理

```sql
-- 删除压测数据
DELETE FROM requisition WHERE purpose = '压测数据';
-- 不想留索引也可以删（建议留着）
-- ALTER TABLE requisition DROP INDEX idx_create_time_id;
```
