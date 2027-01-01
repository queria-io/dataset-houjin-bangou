-- 同じ変更（法人番号・処理区分・変更年月日）が何度か載ったときは、最後に取り込んだ行を使う。
-- 訂正の行（correct=1）も、後の変更で最新でなくなった行（latest=0）も、後から取り込んだ方が残る
select
    * exclude (corporate_number, prefecture_name, city_name, city_code, post_code,
               successor_corporate_number, furigana),
    corporate_number as legal_entity_number,
    prefecture_name as prefecture,
    city_name as city_and_county,
    prefecture_code || city_code as city_code,
    post_code as postal_code,
    successor_corporate_number as successor_legal_entity_number,
    furigana as name_kana
from {{ ref('raw_houjin_bangou_records') }}
qualify row_number() over (
    partition by legal_entity_number, process, change_date
    order by _source_date desc, update_date desc, seq::bigint desc
) = 1
