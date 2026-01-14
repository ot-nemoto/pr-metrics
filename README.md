PR Metrics
===========

Python CLI to extract review/comment metrics for PRs created by a specific GitHub user.

Usage
-----

Install dependencies:

```bash
pip install -r requirements.txt
```

Run (example for a single repo):

```bash
export GITHUB_TOKEN=ghp_xxx
python src/pr_metrics.py --owner myorg --repo myrepo --author someuser --output out.csv
```

Run across all repos (may be rate-limited):

```bash
python src/pr_metrics.py --author someuser --output out.json
```

Outputs a JSON file with per-PR metrics and aggregate metrics (JSON only).

出力結果の詳細
---------------

このツールはJSONで出力します。標準出力へは `aggregates`（集計）のみを出力し、PRレコード（`rows`）を含めたい場合は `--print-rows` を指定してください。ファイルへ出力する場合は `--output out.json` を指定します。

各フィールドの説明（各PRレコード）:


集計フィールド（`aggregates`）:


指摘率の例（算出方法）:


注記:


除外オプション: `--exclude-author-comments`

ツールはデフォルトで PR 作成者自身のコメントやレビューもカウントします。著者自身のコメントを除外して "第三者からの指摘" だけを集計したい場合は `--exclude-author-comments` を指定してください。内部では各コメント／レビューの `user.login` を PR の `user.login`（作成者）と比較して除外します。

標準出力についての注意

現在の挙動（v1）:


例（aggregate のみを jq で取得）:

```bash
python3 src/pr_metrics.py --author SOMEUSER --owner ORG --repo REPO | jq '.'
```

例（rows を表示したい場合）:

```bash
python3 src/pr_metrics.py --author SOMEUSER --owner ORG --repo REPO --print-rows
```

ラベルでのフィルタリング

PRをラベルで絞り込みたい場合は `--label` オプションを使えます。複数回指定可能で、その場合は AND 条件で絞り込みます（例：`--label bug --label urgent` は両方のラベルが付与されているPRを対象にします）。

使用例:

```bash
# 単一ラベルで絞る
python3 src/pr_metrics.py --author SOMEUSER --owner ORG --repo REPO --label bug

# 複数ラベルを AND 条件で絞る
python3 src/pr_metrics.py --author SOMEUSER --owner ORG --repo REPO --label bug --label urgent
```

注意:

レビュワー別集計

`--aggregate-by-reviewer` を指定すると、集計オブジェクトに `by_reviewer` フィールドが追加され、レビュワー単位で次の指標が得られます:


使用例:

```bash
python3 src/pr_metrics.py --author SOMEUSER --owner ORG --repo REPO --aggregate-by-reviewer --print-rows
```
開発者向け: ruff（linter/formatter）導入
---------------------------------

このリポジトリでは `ruff` を linter と formatter に使うことを推奨します。以下の手順でセットアップしてください。

1. 開発依存をインストール（venv 推奨）:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

2. VS Code で保存時に自動整形するには、ワークスペースの設定 `.vscode/settings.json` が用意されています。`editor.formatOnSave` を有効にすると、保存時に `ruff` がフォーマットを実行します。

3. `pre-commit` を使ってコミット時に自動チェック/整形したい場合:

```bash
pre-commit install
# 変更をローカルで一括修正する
pre-commit run --all-files
```

4. `ruff` を手動で実行する:

```bash
# 静的チェック
ruff check .
# 自動修正（format）
ruff format .
```

設定は `pyproject.toml` の `[tool.ruff]` セクションで管理しています。プロジェクトに合わせてルールを調整してください。



