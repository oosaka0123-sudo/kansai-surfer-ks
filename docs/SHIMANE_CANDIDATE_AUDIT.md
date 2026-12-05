# 島根エリア（開発プレビュー）
四万十 PR #183 の commit b707f5338fe1d0c39ac4b6e50a1242daffd0a963 をUIの参照元にした。mainには四万十ページ自体が未統合。既存関西9地点、四万十、ランキング、本番ホームは変更しない。

## 地点
- 古浦（松江市鹿島町古浦）：35.52042623, 132.9748609、https://www.kankou-shimane.com/destination/20451。参考地図位置。モデル入力の候補も同座標だが別フィールドに隔離、未承認。潮位候補：境（SK）。
- 久村（出雲市多伎町久村）：35.2965451, 132.6373588、https://map.yahoo.co.jp/v3/place/tJVKZ2U2wIg。参考地図位置。モデル入力の候補も同座標だが別フィールドに隔離、未承認。潮位候補：浜田（HA）。
- 波根（大田市波根町）：35.2406834, 132.524818、https://www.ginzan-wm.jp/purpose_post/%E6%B3%A2%E6%A0%B9%E6%B5%B7%E5%B2%B8/。参考地図位置。モデル入力の候補も同座標だが別フィールドに隔離、未承認。潮位候補：浜田（HA）。
- 千畳（浜田市下府町）：34.9351964, 132.1061741、https://mapfan.com/spots/SCC3A%2CJ%2C9U。参考地図位置。モデル入力の候補も同座標だが別フィールドに隔離、未承認。潮位候補：浜田（HA）。
- 大塚（益田市）：34.69667, 131.81908、https://surf-ok.jp/surf-spot-shimane-otsuka/。参考地図位置。モデル入力の候補も同座標だが別フィールドに隔離、未承認。潮位候補：浜田（HA）。
古浦は松江市の観光公式マップ、久村は出雲市のYahoo!マップの海水浴場ピン。Surf-OKの古浦（益田市）と久村（浜田市）の座標は対象と不一致のため使用しない。波根は観光協会の参考ピン。千畳は国府海水浴場のMapFanピン。大塚はSurf-OKの益田市の候補で、益田市公式が大塚海岸を案内（https://www.city.masuda.lg.jp/soshikikarasagasu/sangyokeizaibu/kankokoryuka/7/1616.html）。中須と同一とは断定しない。
潮位観測所コードは気象庁 https://www.data.jma.go.jp/kaiyou/db/tide/suisan/station.php 。境は水道内、浜田は港内で、海岸との代表性未検証。推算値と明記、実測扱いしない。ライブカメラは未確認。判定は保留。地図の衛星表示・ズーム18、Windyズーム14は実ブラウザで要確認。Googleマップ参考ピンを安全な入水経路と扱わない。3AI独立レビューは未完了。公開前に海岸位置・海岸法線、Marine/Weather格子、潮位、ライブカメラ、スマホUI、利用条件を確認する。

## 2026-11-29 追加検証
Actions run 46236778783：海洋入力18候補を照合、全候補で225/240時刻（9日間＋9時間）の波高。古浦の近距離格子は今回の範囲では得られず、他地点も既存候補の変更根拠なし。浜田・境の2026/2027年推算潮位4ファイルを公式TXTから厳密解析、甲浦既存365日とのパーサ一致確認済み。gzip+base64包材とSHA-256を保存。ブラウザで復号・検証して使用。久村はキララコテージ提供元ページへの参考リンクを追加（映像再生と視野は未確認）。

## 2026-11-29 通信断と欠測の安全化
PR #194 run 46237062876 は外部の風APIタイムアウトで失敗、実Chrome 390px全5ページ・1280px古浦、潮位4ファイル検証は成功。外部取得ジョブと固定データブラウザ検証を分離し、外部失敗を隠さない。島根JSに1回再試行と片側欠測表示、日中13時間に満たない日集計の保留を追加。全地点PC/スマホおよび障害シナリオを回帰テスト。トップ・既存エリア・共通設定に一切変更なし。

## 2026-11-29 公開前検証
全5地点390/1280px、日付・キー・時刻セル操作、障害3パターン、潮位4ファイル、実API全5地点、島根のみ差分のCI（46248047737）成功。久村の旧カメラは2024-06-26にサービス終了告知を確認したためリンクを終了告知に差し替え（https://www.kirara-cottage.jp/wordpress/new/information/2024/06/26/1541/）。海水浴カメラは別系統で視野と再生未確認。公開する場合は開発プレビュー（noindex、判定保留、座標未承認）のみ。専用FTPSワークフローで20ファイルを明示し、既存の島根ディレクトリや同名ページがあれば一切書き込まず停止。共通配信ワークフロー・トップ・既存エリア・ランキングには触れない。FTPSアップロードが途中失敗した場合は既存の島根ファイルとの衝突を検査して手動で復旧し、自動削除しない。公開後全ファイルのHTTPS SHA256一致を要求する。実際の砕波サイズ検証・外部埋め込み再生・3AIレビューは未完了。

## FTPS release retry
First release 46248477891 stopped before network connection because an overly restrictive username check rejected the configured username; no server write occurred. Percent-encode the login bytes, mask the encoded login, and use environment password. Scope gate permits additions/modifications only to Shimane-specific files, still rejects deletion/rename and all other paths. The destination preflight remains unchanged; never bypass a collision.


## 2026-12-05 live acceptance and access reference scope

PC03 isolated Chrome, real production pages and actual external calls (no mock): all five pages at 390px and 1280px, ten rows, 72/72 hourly wave and wind, 365-day predicted tide, day selection and keyboard navigation, no page horizontal overflow or observed top-frame uncaught exceptions. All five Google satellite images visually loaded at z18, Hane required a second visit and longer wait (first screenshot blank). Windy iframe geometry and zoom14 confirmed, imagery not independently reviewed. Map pins are references, not verified surf entry or parking. Otsuka remains especially unverified on the ground.

Official regional references added to existing map sections: Koura (Shimane tourism), Kumura (Izumo tourism), Hane (Oda tourism), Senjo/Kokufu (Hamada tourism), Otsuka (Masuda city). Kumura is regional information only. These links do not certify the map pin, access or parking. If maps fail to load, existing external map link remains available. All five live HTML files differed from main only by the exact canonical inline scroll-motion CSS/JS; verified by removing the block and comparing original bytes (LF normalization). Preserve the live scroll block in source and add only the access paragraph. Guarded manual five-file release requires exact live baseline, pre-write backup, and HTTP byte verification. Do not alter existing ranking, grid, scoring, API, noindex, or other regions. Outstanding: actual access permission and representative grid/observation validation, candidate forecasts archived before target morning and independent comparison; no score approval.


## 2026-12-05 embedded hourly source fix

User mobile screenshot showed parent current wave/wind but hourly graph no connection and empty cells while tide displayed. The exact network error on the user's phone was not captured. Existing parent and hourly iframe independently called two external model endpoints with different forecast windows. Share one in-flight/cached 10-day response per same-origin matching parent/spot; hourly uses exact three-day slice including precipitation and temperature, standalone retains direct three-day fetch, manual refresh updates both without iframe reload. A failed shared source remains missing, never invents values or mixes spots. Versioned five parent and five hourly pages. Fixture blocks all duplicate child model calls; both desktop and mobile must still show 72 wave/wind/rain hours, exactly two parent calls, manual refresh and standalone tested, outage scenarios retained. No scoring, ranking, coordinates, map or other-region changes.


## 2026-12-05 resilience review fixes (Issue #199)

Parent results carry per-source HTTP retrieval completion time (not model issuance time). UI shows the older retrieved timestamp when both sources exist. 60s parent polling, complete cache TTL 14min (refresh within about 15min in foreground); failed/partial responses retry at 60s, no immediate retry on 4xx. A valid previous same-spot parent response can survive a temporary failure for at most 60min from retrieval, with explicit previous-data label and original timestamp, then blanks; no persistence across reload. Parent/iframe refresh single-flight and queued child refresh avoid publishing obsolete results; tide-first publication does not blank an existing model graph. Config retrieval can recover without reload. Standalone retains independent fetch and retries unavailable/stale source on 60s ticks; no persistent stale cache. Schema rejects duplicate timestamps, invalid timezone and missing/misaligned requested arrays; full-day incomplete ranges remain blank with coverage tooltip. Still model-only, no score/grid changes. No guarantee of exact scheduling in background or real beach accuracy. 429 immediate retry suppressed; provider Retry-After handling and full midnight/overlap matrix remain future work.
