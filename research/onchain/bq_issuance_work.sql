-- GoogleSQL; retrospective candidate only. Parameters start_day, end_day (exclusive).
-- Optional sample heights: empty array means all heights.
WITH blocks AS (
 SELECT number, hash, DATE(timestamp) AS day, transaction_count,
 SAFE_CAST(CONCAT('0x',bits) AS INT64) AS compact
 FROM `bigquery-public-data.crypto_bitcoin.blocks`
 WHERE timestamp_month BETWEEN DATE_TRUNC(@start_day,MONTH) AND DATE_TRUNC(DATE_SUB(@end_day,INTERVAL 1 DAY),MONTH)
 AND DATE(timestamp)>=@start_day AND DATE(timestamp)<@end_day
 AND (ARRAY_LENGTH(@heights)=0 OR number IN UNNEST(@heights))
), tx AS (
 SELECT block_number,block_hash,hash,is_coinbase,output_value,fee
 FROM `bigquery-public-data.crypto_bitcoin.transactions`
 WHERE block_timestamp_month BETWEEN DATE_TRUNC(@start_day,MONTH) AND DATE_TRUNC(DATE_SUB(@end_day,INTERVAL 1 DAY),MONTH)
 AND DATE(block_timestamp)>=@start_day AND DATE(block_timestamp)<@end_day
 AND (ARRAY_LENGTH(@heights)=0 OR block_number IN UNNEST(@heights))
), amounts AS (
 SELECT block_number,block_hash,COUNT(*) AS n,COUNT(DISTINCT hash) AS unique_n,
 COUNTIF(is_coinbase) AS cb,
 COUNTIF(is_coinbase IS NULL OR (is_coinbase AND output_value IS NULL) OR (NOT is_coinbase AND (fee IS NULL OR fee<0))) AS bad,
 SUM(IF(is_coinbase,output_value,-fee)) AS issued_sat
 FROM tx GROUP BY 1,2
), work AS (
 SELECT *, IF(compact>0 AND (compact & 8388608)=0 AND (compact & 8388607)>0,
 SAFE_DIVIDE(POW(2.0,256),1.0+(compact & 8388607)*POW(256.0,(compact >> 24)-3)),NULL) AS expected_work
 FROM blocks
)
SELECT day,COUNT(*) AS blocks,COUNT(DISTINCT number) AS unique_heights,
 COUNTIF(a.n IS NULL OR a.n!=transaction_count OR a.n!=a.unique_n OR a.cb!=1 OR a.bad!=0 OR a.issued_sat IS NULL OR a.issued_sat > (5000000000 >> DIV(number,210000)) OR expected_work IS NULL) AS bad_blocks,
 SUM(a.issued_sat)/100000000 AS issued_btc_candidate,
 SUM(expected_work)/86400/1e12 AS hashrate_ths_contribution,
 FALSE AS complete_day,FALSE AS train_eligible
FROM work LEFT JOIN amounts a ON number=a.block_number AND hash=a.block_hash
GROUP BY day ORDER BY day;
