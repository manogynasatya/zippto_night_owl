-- Tables: raw = orders.csv (raw); clean = orders_clean.parquet (output of export_dashboard_data.py: delivered orders only,
-- deduplicated, test orders removed, cities fixed, IST timestamps, refunds netted onto the original order in `refund`);
-- assign = experiment_assignment.csv; stores = stores.csv. Launch = 2026-09-28 00:00 IST.
-- Q1: delivered orders after cleaning (all 16 weeks)
SELECT count(*) AS delivered_orders FROM clean;
-- Q2: net GMV (GMV minus refunds) by city since launch, ranked
SELECT rank() OVER (ORDER BY sum(gmv)-sum(refund) DESC) AS rnk, city, round(sum(gmv)-sum(refund),2) AS net_gmv
FROM clean WHERE ts >= TIMESTAMP '2026-09-28' GROUP BY city ORDER BY rnk;
-- Q3: share of orders since launch that are night orders (%)
SELECT round(100*avg(night::INT),2) AS night_share_pct FROM clean WHERE ts >= TIMESTAMP '2026-09-28';
-- Q4: average order value (GMV), night vs day, since launch
SELECT CASE WHEN night THEN 'night' ELSE 'day' END AS band, round(avg(gmv),2) AS aov
FROM clean WHERE ts >= TIMESTAMP '2026-09-28' GROUP BY 1 ORDER BY 1 DESC;
-- Q5: on-time % (delivered within promised minutes), night vs day, since launch
SELECT CASE WHEN night THEN 'night' ELSE 'day' END AS band, round(100*avg(on_time::INT),2) AS on_time_pct
FROM clean WHERE ts >= TIMESTAMP '2026-09-28' GROUP BY 1 ORDER BY 1 DESC;
-- Q6: contribution margin per order, night vs day, since launch.
-- net_rev = 0.22*(gmv-discount)+delivery_fee; minus rider cost by hour, Rs 7 packaging, night store cost.
-- Night store cost = Rs 2300 x night-enabled stores x nights since launch, spread over night orders (every store-night had orders).
SELECT CASE WHEN night THEN 'night' ELSE 'day' END AS band, count(*) AS orders,
  round(avg(net_rev),2) AS net_rev, round(avg(rider),2) AS rider, round(avg(pack),2) AS packaging,
  round(avg(store_cost),2) AS store_cost, round(avg(cm),2) AS margin_per_order,
  round(avg(cm_ref),2) AS margin_if_refunds_reverse_revenue
FROM clean WHERE ts >= TIMESTAMP '2026-09-28' GROUP BY 1 ORDER BY 1 DESC;
-- Q6 check: store cost recomputed from the cost sheet (should equal the night store_cost above)
SELECT round(2300.0*(SELECT count(*) FROM stores WHERE night_enabled)*56 / (SELECT count(*) FROM clean WHERE night AND ts >= TIMESTAMP '2026-09-28'),2) AS store_cost_per_night_order;
-- Q7: city with the most negative margin per night order
SELECT city, count(*) AS night_orders, round(avg(cm),2) AS margin_per_night_order
FROM clean WHERE night AND ts >= TIMESTAMP '2026-09-28' GROUP BY city ORDER BY 3 ASC;
-- Q8: night repeat rate: customers with 2+ night orders / customers with 1+ night orders, since launch
WITH c AS (SELECT customer_id, count(*) n FROM clean WHERE night AND ts >= TIMESTAMP '2026-09-28' GROUP BY 1)
SELECT count(*) AS night_customers, round(100*avg((n>=2)::INT),2) AS night_repeat_pct FROM c;
-- Q9: refund rate (refunded GMV / GMV), night vs day, since launch
SELECT CASE WHEN night THEN 'night' ELSE 'day' END AS band, round(100*sum(refund)/sum(gmv),3) AS refund_rate_pct
FROM clean WHERE ts >= TIMESTAMP '2026-09-28' GROUP BY 1 ORDER BY 1 DESC;
-- Q10: duplicate order rows removed (raw rows minus distinct order_id; 17 of them are test orders)
SELECT count(*) - count(DISTINCT order_id) AS duplicate_rows_removed FROM raw;
-- Q11: raw rows with UTC timestamps (trailing Z; all from legacy_pos)
SELECT count(*) AS utc_rows FROM raw WHERE created_at LIKE '%Z';
-- Q12: night orders per assigned user since launch, by group, and % lift
WITH n AS (SELECT experiment_group g, count(*) cnt FROM assign GROUP BY 1),
o AS (SELECT a.experiment_group g, count(*) orders FROM clean c JOIN assign a USING(customer_id)
      WHERE c.night AND c.ts >= TIMESTAMP '2026-09-28' GROUP BY 1),
r AS (SELECT n.g, n.cnt AS assigned_users, o.orders AS night_orders, o.orders*1.0/n.cnt AS per_user FROM n JOIN o USING(g))
SELECT g, assigned_users, night_orders, round(per_user,4) AS night_orders_per_user,
  round(100*(per_user/(SELECT per_user FROM r WHERE g='control')-1),2) AS lift_vs_control_pct FROM r ORDER BY g;
