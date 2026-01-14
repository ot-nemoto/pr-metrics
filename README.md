# PR Metrics

このツールは、指定した GitHub ユーザーが作成したプルリクエスト（PR）に対するレビュー／コメントの指摘状況（「指摘率」やコメント数）を集計する CLI です。

## 概要

- PR ごとのレビュー提出回数、差分コメント（review comments）、Issue コメント（issue comments）、修正要求（Change Requests）を取得します。
- 全体集計（合計、平均、修正要求率）を JSON で出力します。
- ラベル絞り込み、作成者コメントの除外、レビュワー単位の集計などのオプションがあります。

## 前提

- Python 3.8 以上
- GitHub Personal Access Token を `GITHUB_TOKEN` 環境変数に設定しておく（例: `export GITHUB_TOKEN=ghp_xxx`）

## インストール

1. レポジトリをクローンして移動:

```bash
git clone <REPO_URL>
cd pr-metrics
```

2. 仮想環境を作成して依存をインストール:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 使い方（基本例）

単一リポジトリの集計（PR レコードを表示）:

```bash
export GITHUB_TOKEN=ghp_xxx
python3 src/pr_metrics.py --owner myorg --repo myrepo --author someuser --print-rows
```

全リポジトリ（owner を省略）や組織単位での実行も可能です。

## 主なコマンドラインオプション

| オプション                  |                                               説明 | 例                           |
| --------------------------- | -------------------------------------------------: | ---------------------------- |
| `--author` (必須)           |                       集計対象の GitHub ユーザー名 | `--author someuser`          |
| `--owner`                   | リポジトリ所有者（組織／ユーザー）でスコープを限定 | `--owner myorg`              |
| `--repo`                    |           `--owner` と併用して特定リポジトリを指定 | `--repo myrepo`              |
| `--label`                   |           ラベルで絞り込み（複数指定可、AND 条件） | `--label bug --label urgent` |
| `--exclude-author-comments` |        PR 作成者のコメントやレビューを集計から除外 | `--exclude-author-comments`  |
| `--aggregate-by-reviewer`   |                         レビュワー単位の集計を追加 | `--aggregate-by-reviewer`    |
| `--print-rows`              |           各 PR のレコード（`rows`）を出力に含める | `--print-rows`               |
| `--output`                  |               出力ファイルパス（省略時は標準出力） | `--output out.json`          |

## 出力形式（概要）

### サンプル出力（抜粋）

```json
{
  "aggregates": {
    "total_prs": 3,
    "total_review_comments": 19,
    "total_issue_comments": 10,
    "total_reviews": 17,
    "total_change_requests": 1,
    "avg_review_comments_per_pr": 6.33,
    "avg_reviews_per_pr": 5.67,
    "change_request_rate": 0.3333333333
  },
  "rows": [
    {
      "number": 12,
      "title": "Fix bug in X",
      "url": "https://github.com/org/repo/pull/12",
      "created_at": "2025-12-01T12:00:00Z",
      "closed_at": "2025-12-02T10:00:00Z",
      "merged": true,
      "review_comments": 5,
      "issue_comments": 2,
      "reviews": 3,
      "change_requests": 1
    }
  ],
  "by_reviewer": {
    "alice": {
      "reviews": 5,
      "change_requests": 1,
      "review_comments": 7,
      "issue_comments": 2,
      "prs_reviewed": 2
    }
  }
}
```

### フィールド詳細

| フィールド                              | 説明                                                         |
| --------------------------------------- | ------------------------------------------------------------ |
| `aggregates.total_prs`                  | 対象となった PR の総数                                       |
| `aggregates.total_review_comments`      | 全 PR の差分コメント（inline review comments）合計           |
| `aggregates.total_issue_comments`       | 全 PR の Issue コメント合計                                  |
| `aggregates.total_reviews`              | `reviews` エンドポイントで取得したレビューオブジェクトの合計 |
| `aggregates.total_change_requests`      | `CHANGES_REQUESTED` の合計                                   |
| `aggregates.avg_review_comments_per_pr` | 1 PR あたりの差分コメント平均                                |
| `aggregates.avg_reviews_per_pr`         | 1 PR あたりのレビュー提出平均                                |
| `aggregates.change_request_rate`        | 修正要求率（`total_change_requests / total_prs`）            |
| `rows[].number`                         | PR 番号                                                      |
| `rows[].title`                          | PR タイトル                                                  |
| `rows[].url`                            | PR の HTML URL                                               |
| `rows[].created_at`                     | PR 作成日時（ISO8601）                                       |
| `rows[].closed_at`                      | PR クローズ日時（存在する場合）                              |
| `rows[].merged`                         | PR がマージされたかどうか（true/false）                      |
| `rows[].review_comments`                | 当該 PR の差分コメント数                                     |
| `rows[].issue_comments`                 | 当該 PR の Issue コメント数                                  |
| `rows[].reviews`                        | 当該 PR のレビューオブジェクト数                             |
| `rows[].change_requests`                | 当該 PR の `CHANGES_REQUESTED` 件数                          |
| `by_reviewer`                           | レビュワーごとの集計マップ（キー: レビュワーの login）       |
| `by_reviewer[].reviews`                 | そのレビュワーが行ったレビュー提出回数                       |
| `by_reviewer[].change_requests`         | そのレビュワーが行った `CHANGES_REQUESTED` 件数              |
| `by_reviewer[].review_comments`         | そのレビュワーの差分コメント数                               |
| `by_reviewer[].issue_comments`          | そのレビュワーの Issue コメント数                            |
| `by_reviewer[].prs_reviewed`            | そのレビュワーが関与したユニーク PR 数                       |
