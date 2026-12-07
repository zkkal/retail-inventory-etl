WITH ranked AS (
 SELECT *, ROW_NUMBER() OVER (PARTITION BY sku, site ORDER BY snapshot_date DESC) AS rn FROM inventory
), demand AS (
 SELECT i.sku,i.site,SUM(o.units) AS units_sold
 FROM ranked i LEFT JOIN orders o ON i.sku=o.sku AND i.site=o.site
 AND o.order_date BETWEEN CAST('2026-11-01' AS DATE) AND i.snapshot_date
 WHERE i.rn=1 GROUP BY i.sku,i.site
)
SELECT i.sku,i.site,i.snapshot_date,i.units AS on_hand,p.reorder_point,
 COALESCE(d.units_sold,0) AS november_units_sold,
 CASE WHEN i.units<p.reorder_point THEN p.reorder_point-i.units ELSE 0 END AS reorder_gap,
 ROUND(i.units*p.unit_cost,2) AS inventory_value
FROM ranked i JOIN products p ON i.sku=p.sku JOIN demand d ON i.sku=d.sku AND i.site=d.site
WHERE i.rn=1 ORDER BY reorder_gap DESC,i.sku,i.site;
