-- Same bounded parameters as bq_issuance_work.sql. Exact address strings, not vendor equivalence.
WITH tx AS (
 SELECT DATE(block_timestamp) day,is_coinbase,inputs,outputs
 FROM `bigquery-public-data.crypto_bitcoin.transactions`
 WHERE block_timestamp_month BETWEEN DATE_TRUNC(@start_day,MONTH) AND DATE_TRUNC(DATE_SUB(@end_day,INTERVAL 1 DAY),MONTH)
 AND DATE(block_timestamp)>=@start_day AND DATE(block_timestamp)<@end_day
 AND (ARRAY_LENGTH(@heights)=0 OR block_number IN UNNEST(@heights))
), items AS (
 SELECT day,'input' AS role,i.addresses AS addresses FROM tx,UNNEST(inputs) i WHERE NOT is_coinbase
 UNION ALL
 SELECT day,IF(is_coinbase,'coinbase','output'),o.addresses FROM tx,UNNEST(outputs) o
), flags AS (
 SELECT day,address,LOGICAL_OR(role='input') AS inp,LOGICAL_OR(role='output') AS outp,LOGICAL_OR(role='coinbase') AS cb
 FROM items,UNNEST(addresses) address WHERE address IS NOT NULL AND address!='' GROUP BY 1,2
), missing AS (
 SELECT day,COUNTIF(NOT EXISTS(SELECT 1 FROM UNNEST(addresses) a WHERE a IS NOT NULL AND a!='')) AS unmapped
 FROM items GROUP BY day
)
SELECT m.day,COUNTIF(inp) AS input_addresses,COUNTIF(outp) AS output_addresses,
 COUNTIF(inp AND outp) AS shared,COUNTIF(cb) AS coinbase_addresses,
 COUNTIF(inp OR outp) AS active_excluding_coinbase,COUNT(address) AS active_including_coinbase,
 m.unmapped,FALSE AS complete_day,FALSE AS train_eligible
FROM missing m LEFT JOIN flags f USING(day) GROUP BY m.day,m.unmapped ORDER BY m.day;
