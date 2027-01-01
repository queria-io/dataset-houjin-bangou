-- 法人ごとの最新情報。登記記録が閉鎖された法人も含み、is_closed で見分ける:
--   is_latest        最新履歴（全件データでは常に真だが将来の差分取込に備えて明示）
--   not is_excluded  検索対象除外でない
SELECT * EXCLUDE (is_latest, is_excluded)
FROM {{ ref('stg_houjin_bangou') }}
WHERE process <> '99'
  AND is_latest
  AND NOT is_excluded
