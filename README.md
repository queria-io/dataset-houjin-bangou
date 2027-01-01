# 法人番号

[国税庁法人番号公表サイト](https://www.houjin-bangou.nta.go.jp/)が公表している全国の法人番号を、SQL で検索・集計できるテーブルにしたデータセットです。現存する約 500 万法人と閉鎖した約 80 万法人の商号・所在地・法人種別・法人番号指定年月日と、商号・所在地の変更履歴を収録しています。法人番号で gbizinfo・edinet・p_portal などと、`local_government_code` で市区町村の統計と結合できます。

## 出典と利用条件

- 国税庁法人番号公表サイトの全件データ（全国版）を加工して作成しています。日次の差分と変更履歴は、国税庁法人番号システムの Web-API 機能で取得しています
- このデータセットは、国税庁法人番号システムの Web-API 機能を利用して取得した情報をもとに作成していますが、内容は国税庁によって保証されたものではありません
- [公共データ利用規約（第1.0版）](https://www.houjin-bangou.nta.go.jp/riyokiyaku/)に従います（CC BY 4.0 互換）。出典の明記が必要です
- 国税庁が公表したデータを Queria が加工したもので、最新性・正確性・完全性等が保証されたものではありません

## テーブル

`legal_entities.legal_entity_numbers` は 1 行が 1 法人です。検索対象除外でない法人の最新の状態で、登記記録が閉鎖された法人も含みます。現存する法人だけを数えるときは `NOT is_closed` で絞ってください。

- legal_entity_number: 法人番号（13桁）
- seq: 一連番号（ファイル内の連番）
- process / correct: 処理区分 / 訂正区分
- update_date / change_date / assignment_date: 更新 / 変更 / 法人番号指定年月日（DATE）
- name / name_en: 商号又は名称（漢字 / 英語）
- kind: 法人種別（301=株式会社、302=有限会社、305=合同会社 ほか）
- prefecture / city_and_county / street_number: 都道府県名 / 市区町村名 / 丁目番地等
- prefecture_code / city_code: 都道府県コード（2桁）/ 市区町村コード（5桁、チェックディジットなし）
- local_government_code: 全国地方公共団体コード（6桁、チェックディジット付き）。lg_code・zipcode の各データセットと結合できます
- postal_code: 郵便番号（7桁）
- address_outside / address_outside_en: 国外所在地（漢字 / 英語）
- prefecture_en / city_street_en: 国内所在地の英語表記
- name_kana: フリガナ
- change_cause: 変更事由の詳細
- is_closed: 登記記録が閉鎖された法人なら true
- close_date / close_cause / successor_legal_entity_number: 登記記録の閉鎖等年月日 / 閉鎖等の事由 / 承継先法人番号。現存する法人では NULL

`legal_entities.legal_entity_number_changes` は 1 行が 1 回の変更（新規・商号変更・所在地変更・登記記録の閉鎖など）の後の状態です。閉鎖した法人も含みます。

- legal_entity_number: 法人番号（13桁）
- history_seq / is_latest: 法人番号ごとに変更年月日の古い順に振った番号 / その法人の最後の行か
- process / correct: 処理区分 / 訂正区分
- change_date / next_change_date / update_date: 変更年月日 / 同じ法人の次の行の変更年月日 / 更新年月日
- name / previous_name: 商号又は名称 / 変更前の商号又は名称（商号が変わった行だけ）
- kind・prefecture・city_and_county・street_number・prefecture_code・city_code・local_government_code・postal_code・address_outside: `legal_entity_numbers` と同じ
- close_date / close_cause / successor_legal_entity_number: `legal_entity_numbers` と同じ
- change_cause / assignment_date / name_en / name_kana: 変更事由の詳細 / 法人番号指定年月日 / 英語表記 / フリガナ

## 使い方

日野市に本店がある現存の法人を、法人種別ごとに数える:

```sql
SELECT kind, count(*) AS corporations
FROM houjin_bangou.legal_entities.legal_entity_numbers
WHERE local_government_code = '132128' AND NOT is_closed
GROUP BY ALL
ORDER BY corporations DESC;
```

旧商号から今の法人番号と商号を引く:

```sql
SELECT h.legal_entity_number, h.name AS old_name, m.name AS current_name, m.close_date
FROM houjin_bangou.legal_entities.legal_entity_number_changes h
LEFT JOIN houjin_bangou.legal_entities.legal_entity_numbers m USING (legal_entity_number)
WHERE h.name = '株式会社〇〇';
```

## 注意

- 所在地は登記上の本店または主たる事務所の所在地です。支店や事業所は含みません
- 法人種別（`kind`）は 301=株式会社、302=有限会社、305=合同会社、101=国の機関、201=地方公共団体などのコードです
- 国外に所在地がある法人は `address_outside` に所在地が入ります
- 変更履歴は、2015 年 12 月以降の変更を Web-API の期間指定で、それより前から続く法人の商号変更を法人番号指定の変更履歴で取り込んでいます。過去分は日次の更新で少しずつ追加しているので、取り込みが終わるまでは一部の法人しか過去の行を持ちません
- 閉鎖した法人には `close_date` が入ります（変更履歴では最後の行）。商号・所在地は閉鎖された時点のものです。合併で解散した法人は `successor_legal_entity_number` で承継先を引けます

## 変更を追跡するときの注意

- 同じ法人を追跡するキーは `legal_entity_number` です。`seq` はファイル内の一連番号で、`history_seq` は過去の変更を追加すると変わることがあります。台帳の変更を確認するときは、比較するデータのバージョンを固定してください。
- `correct = '1'` には過去の情報の訂正やフリガナの登録なども含まれます。実際に変わった項目は変更前後の値で確認してください。履歴は記録の追加や訂正で変わるため、すべての更新をそのまま記録する用途には適しません。
- 登記記録の閉鎖（処理区分21）と復活（22）、吸収合併（71）とその無効（72）を区別してください。番号が見つからないだけでは閉鎖と判断できません。削除（99）や検索対象除外によっても台帳から外れます。

### 2027-01-02 の修正

日次の差分に、最新履歴が空の削除行がある場合に台帳の更新から漏れ、変更履歴に以前の情報が残る問題を修正しました。国税庁による法人番号の指定の撤回や公表同意の撤回が対象です。修正前のバージョン 1.3.3 では、台帳にない857法人の履歴が861行あり、そのうち857行が削除行でした。この857法人は同じバージョンの台帳には残っていませんでした。

## ライセンス

このリポジトリのコードのライセンスは [MIT](LICENSE.md) です。データには適用されません。データの利用条件は、出典の説明を確認してください。
