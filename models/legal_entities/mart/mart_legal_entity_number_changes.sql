{# 法人番号ごとの変更履歴。1 行が 1 回の変更（新規・商号変更・所在地変更・閉鎖など）の後の状態。
   元は全件データ・日次の差分・Web-API の期間指定（2015-12-01 以降）と法人番号指定の変更履歴。 #}

with deduped as (
    -- 変更履歴を遡って取得しても、台帳から削除された法人の旧商号や所在地を戻さない。
    select h.*
    from {{ ref('stg_houjin_bangou_records') }} h
    semi join {{ ref('mart_legal_entity_numbers') }} using (legal_entity_number)
    where h.process <> '99'
),

ordered as (
    select
        *,
        row_number() over w as history_seq,
        count(*) over (partition by legal_entity_number) as history_count,
        lag(name) over w as previous_name,
        lead(change_date) over w as next_change_date,
        city_code as lg_code5
    from deduped
    window w as (
        partition by legal_entity_number
        order by change_date, latest, update_date, _source_date, seq::bigint
    )
),

-- 最新の行が検索対象除外の法人は、過去の行も含めて載せない
excluded as (
    select legal_entity_number
    from ordered
    where history_seq = history_count and hihyoji = '1'
)

select
    legal_entity_number,
    history_seq,
    (history_seq = history_count)                   as is_latest,
    process,
    correct,
    cast(change_date as date)                       as change_date,
    cast(next_change_date as date)                  as next_change_date,
    cast(update_date as date)                       as update_date,
    name,
    -- 商号が変わった行でだけ入れる
    case when previous_name <> name then previous_name end as previous_name,
    kind,
    prefecture,
    city_and_county,
    street_number,
    prefecture_code,
    city_code,
    case
        when lg_code5 is not null and length(lg_code5) = 5
        then {{ lg_code_with_check_digit('lg_code5') }}
    end                                             as local_government_code,
    postal_code,
    address_outside,
    cast(close_date as date)                        as close_date,
    close_cause,
    successor_legal_entity_number,
    change_cause,
    cast(assignment_date as date)                   as assignment_date,
    name_en,
    name_kana
from ordered
where legal_entity_number not in (select legal_entity_number from excluded)
order by legal_entity_number, history_seq
