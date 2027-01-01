WITH averages AS (
    SELECT *,
           CASE WHEN day>=10 THEN avg(close) OVER w10 END AS fast,
           CASE WHEN day>=25 THEN avg(close) OVER w25 END AS slow
    FROM bars
    WINDOW w10 AS (PARTITION BY symbol ORDER BY day ROWS 9 PRECEDING),
           w25 AS (PARTITION BY symbol ORDER BY day ROWS 24 PRECEDING)
)
SELECT *, close*volume/100000000.0 AS amount,
       fast<slow AND lag(fast) OVER w>=lag(slow) OVER w AS crossed,
       slow<lag(slow) OVER w AND lag(slow) OVER w<lag(slow,2) OVER w
           AND lag(slow,2) OVER w<lag(slow,3) OVER w AS falling,
       close<fast AND lag(close) OVER w<lag(fast) OVER w AS below
FROM averages
WINDOW w AS (PARTITION BY symbol ORDER BY day)
ORDER BY symbol, day;
