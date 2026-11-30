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

## 五、结果对比（三轮）

| 指标 | 基线（无索引） | 加联合索引 | 索引 + 消除 N+1 |
|---|---:|---:|---:|
| 平均响应 | 2400 ms | 496 ms | **111 ms** |
| P50 | 2471 ms | 512 ms | 102 ms |
| P90 | 3416 ms | 790 ms | 184 ms |
| **P95** | **3692 ms** | **867 ms** | **216 ms** |
| P99 | 4163 ms | 1024 ms | 289 ms |
| 最大 | 4820 ms | 1229 ms | 397 ms |
| **TPS** | **70** | **200** | **333** |
| 错误率 | 0% | 0% | 0% |

**总提升：P95 从 3692ms 降到 216ms（17.1 倍），TPS 从 70 提升到 333（4.7 倍）。**

单次列表请求的 SQL 条数：**22 条 → 4 条**。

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

## 七、第二步优化：消除 N+1 查询

加索引只解决了「排序」这一半。`RequisitionServiceImpl.pageList()` 里还有 **N+1 查询**：

```java
// 优化前：每条记录查两次库
result.getRecords().forEach(r -> {
    r.setUser(sysUserMapper.selectById(r.getUserId()));
    r.setChemicalInfo(chemicalInfoMapper.selectById(r.getChemicalId()));
});
```

一页 10 条记录 = **1 次 COUNT + 1 次分页查询 + 20 次主键查询 = 22 条 SQL**。

**优化后**：先收集 id，批量查一次，再用 Map 回填：

```java
Set<Long> userIds = records.stream().map(Requisition::getUserId)
        .filter(Objects::nonNull).collect(Collectors.toSet());
Map<Long, SysUser> userMap = sysUserMapper
        .selectList(new LambdaQueryWrapper<SysUser>().in(SysUser::getId, userIds))
        .stream().collect(Collectors.toMap(SysUser::getId, u -> u));
// chemicalInfo 同理
records.forEach(r -> {
    r.setUser(userMap.get(r.getUserId()));
    r.setChemicalInfo(chemicalMap.get(r.getChemicalId()));
});
```

SQL 从 **22 条降到 4 条**（COUNT + 分页 + 用户 IN + 化学品 IN），
P95 从 867ms 再降到 **216ms**。

> 验证方法：只发一次请求，然后数后端日志里的 `Preparing:` 条数：
> ```bash
> docker logs --since 5s chemical-backend | Select-String "Preparing:" | Measure-Object
> ```


## 八、清理

```sql
-- 删除压测数据
DELETE FROM requisition WHERE purpose = '压测数据';
-- 不想留索引也可以删（建议留着）
-- ALTER TABLE requisition DROP INDEX idx_create_time_id;
```
