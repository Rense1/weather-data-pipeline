# Weather Data Pipeline

OpenWeather API から天気データを取得し、Google BigQuery に自動保存する ETL パイプラインです。
Cloud Run + Cloud Scheduler で定期実行され、GCP 上で完全自動化されています。

## アーキテクチャ

```
Cloud Scheduler
      │  (毎時 HTTP GET)
      ▼
 Cloud Run (Flask)
      │
      ├── weather_client.py ──► OpenWeather API
      │
      └── bq_client.py ──────► BigQuery
```

## ディレクトリ構成

```
weather-data-pipeline/
├── src/
│   ├── __init__.py
│   ├── weather_client.py   # OpenWeather API クライアント
│   ├── bq_client.py        # BigQuery 書き込みクライアント
│   └── main.py             # Flask エントリポイント
├── .env.example            # 環境変数テンプレート
├── .gitignore
├── Dockerfile
└── requirements.txt
```

## BigQuery スキーマ

| フィールド | 型 | 説明 |
|---|---|---|
| `timestamp` | TIMESTAMP | 取得時刻（UTC） |
| `city` | STRING | 都市名 |
| `temp` | FLOAT | 気温（℃） |
| `humidity` | INTEGER | 湿度（%） |
| `weather` | STRING | 天気の説明 |

## HTTP エンドポイント

| エンドポイント | 説明 |
|---|---|
| `GET /run` | ETL 実行（Cloud Scheduler からのトリガー） |
| `GET /health` | ヘルスチェック |

---

## セットアップ手順

### 前提条件

- [gcloud CLI](https://cloud.google.com/sdk/docs/install) インストール済み
- GCP プロジェクト作成済み
- [OpenWeather API キー](https://openweathermap.org/api) 取得済み（無料枠あり）

---

### Step 1 — gcloud 初期設定

```bash
gcloud auth login
gcloud config set project YOUR_PROJECT_ID
```

---

### Step 2 — 必要な API を有効化

```bash
gcloud services enable \
  run.googleapis.com \
  bigquery.googleapis.com \
  cloudscheduler.googleapis.com \
  secretmanager.googleapis.com \
  cloudbuild.googleapis.com \
  artifactregistry.googleapis.com
```

---

### Step 3 — Artifact Registry リポジトリを作成

```bash
gcloud artifacts repositories create weather-pipeline \
  --repository-format=docker \
  --location=asia-northeast1 \
  --description="Weather pipeline container images"
```

---

### Step 4 — サービスアカウントを作成・権限付与

```bash
gcloud iam service-accounts create weather-pipeline-sa \
  --display-name="Weather Pipeline Service Account"

export PROJECT_ID=$(gcloud config get-value project)
export SA_EMAIL="weather-pipeline-sa@${PROJECT_ID}.iam.gserviceaccount.com"

gcloud projects add-iam-policy-binding $PROJECT_ID \
  --member="serviceAccount:${SA_EMAIL}" \
  --role="roles/bigquery.dataEditor"

gcloud projects add-iam-policy-binding $PROJECT_ID \
  --member="serviceAccount:${SA_EMAIL}" \
  --role="roles/bigquery.jobUser"

gcloud projects add-iam-policy-binding $PROJECT_ID \
  --member="serviceAccount:${SA_EMAIL}" \
  --role="roles/secretmanager.secretAccessor"
```

---

### Step 5 — APIキーを Secret Manager に登録

```bash
echo -n "YOUR_OPENWEATHER_API_KEY" | \
  gcloud secrets create openweather-api-key \
    --data-file=- \
    --replication-policy=automatic
```

---

### Step 6 — Docker イメージをビルド & プッシュ

```bash
export REGION=asia-northeast1
export IMAGE="${REGION}-docker.pkg.dev/${PROJECT_ID}/weather-pipeline/app"

gcloud builds submit --tag $IMAGE .
```

---

### Step 7 — Cloud Run にデプロイ

```bash
gcloud run deploy weather-pipeline \
  --image=$IMAGE \
  --region=$REGION \
  --service-account=$SA_EMAIL \
  --set-env-vars="^|^GCP_PROJECT_ID=${PROJECT_ID}|BQ_DATASET_ID=weather_dataset|BQ_TABLE_ID=weather_data|TARGET_CITIES=Tokyo,Osaka,Sapporo" \
  --set-secrets="OPENWEATHER_API_KEY=openweather-api-key:latest" \
  --no-allow-unauthenticated \
  --min-instances=0 \
  --max-instances=2 \
  --timeout=60
```

> `--set-env-vars` の `^|^` プレフィックスは、`TARGET_CITIES` 内のカンマと区切り文字の衝突を防ぐための gcloud の特殊構文です。

---

### Step 8 — Cloud Scheduler を設定

```bash
gcloud iam service-accounts create weather-scheduler-sa \
  --display-name="Weather Scheduler Invoker"

export SCHEDULER_SA="weather-scheduler-sa@${PROJECT_ID}.iam.gserviceaccount.com"

gcloud run services add-iam-policy-binding weather-pipeline \
  --region=$REGION \
  --member="serviceAccount:${SCHEDULER_SA}" \
  --role="roles/run.invoker"

export RUN_URL=$(gcloud run services describe weather-pipeline \
  --region=$REGION --format='value(status.url)')

gcloud scheduler jobs create http weather-pipeline-job \
  --location=$REGION \
  --schedule="0 * * * *" \
  --uri="${RUN_URL}/run" \
  --http-method=GET \
  --oidc-service-account-email=$SCHEDULER_SA \
  --time-zone="Asia/Tokyo"
```

---

### Step 9 — 動作確認

```bash
export RUN_URL=$(gcloud run services describe weather-pipeline \
  --region=$REGION --format='value(status.url)')

# ヘルスチェック
curl -H "Authorization: Bearer $(gcloud auth print-identity-token)" \
  "${RUN_URL}/health"

# ETL 手動実行
curl -H "Authorization: Bearer $(gcloud auth print-identity-token)" \
  "${RUN_URL}/run"

# BigQuery でデータ確認
bq query --use_legacy_sql=false \
  "SELECT * FROM \`${PROJECT_ID}.weather_dataset.weather_data\` ORDER BY timestamp DESC LIMIT 10"
```

---

## 環境変数一覧

`.env.example` をコピーして `.env` を作成してください（ローカル開発用）。

| 変数名 | 説明 |
|---|---|
| `OPENWEATHER_API_KEY` | OpenWeather API キー（Secret Manager で管理） |
| `GCP_PROJECT_ID` | GCP プロジェクト ID |
| `BQ_DATASET_ID` | BigQuery データセット名 |
| `BQ_TABLE_ID` | BigQuery テーブル名 |
| `TARGET_CITIES` | 取得する都市（カンマ区切り） |

---

## コスト見積もり（無料枠内の目安）

| サービス | 無料枠 | 毎時実行時の想定 |
|---|---|---|
| Cloud Run | 200万リクエスト/月 | 720回/月 → 無料 |
| BigQuery | 10GB ストレージ / 1TB クエリ/月 | 無料 |
| Cloud Scheduler | 3ジョブ/月無料 | 無料 |
| Secret Manager | 6シークレット/月無料 | 無料 |

---

## トラブルシュート

| 症状 | 確認コマンド |
|---|---|
| デプロイ失敗 | `gcloud builds list` |
| 500エラー | `gcloud logging read "resource.type=cloud_run_revision" --limit=20` |
| BigQuery 権限エラー | `gcloud projects get-iam-policy $PROJECT_ID` |
| Scheduler が動かない | `gcloud scheduler jobs describe weather-pipeline-job --location=$REGION` |
