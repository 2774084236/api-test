-- 压测数据：造 10 万条领用单，用于暴露「列表查询」的慢 SQL
SET @row = 0;

INSERT INTO requisition
    (requisition_no, user_id, chemical_id, inventory_id, quantity, unit, purpose, status, create_time, update_time)
SELECT
    CONCAT('RQLOAD', LPAD(@row := @row + 1, 8, '0')),
    1, 2, 15, 1, 'g', '压测数据', 'PENDING',
    DATE_SUB(NOW(), INTERVAL FLOOR(RAND() * 365) DAY),
    DATE_SUB(NOW(), INTERVAL FLOOR(RAND() * 365) DAY)
FROM information_schema.columns a
CROSS JOIN information_schema.columns b
LIMIT 100000;

SELECT COUNT(*) AS total FROM requisition;
