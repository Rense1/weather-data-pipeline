# Weather Data Pipeline

OpenWeather API から複数都市の天気データを取得し、Google BigQuery に保存する ETL パイプラインです。  
Cloud Run + Cloud Scheduler を使って毎時自動実行されるサーバーレス構成です。

---

## Architecture

```
Cloud Scheduler → Cloud Run (Flask API)
├─ weather_client.py → OpenWeather API
└─ bq_client.py      → BigQuery
```

---

## Directory

```
src/
├── weather_client.py   # OpenWeather API client
├── bq_client.py        # BigQuery writer
└── main.py             # Flask entrypoint
Dockerfile
requirements.txt
.env.example
```

---

## BigQuery Schema

| column     | type      | description |
|------------|-----------|-------------|
| timestamp  | TIMESTAMP | fetch time  |
| city       | STRING    | city name   |
| temp       | FLOAT     | temperature |
| humidity   | INTEGER   | humidity    |
| weather    | STRING    | description |

---

## Environment Variables

`.env.example` を参考に設定してください（ローカル開発用）。

| key | description |
|-----|-------------|
| OPENWEATHER_API_KEY | API key (Secret Manager 推奨) |
| GCP_PROJECT_ID | GCP project |
| BQ_DATASET_ID | BigQuery dataset |
| BQ_TABLE_ID | BigQuery table |
| TARGET_CITIES | comma-separated cities |

---

## Deployment (GCP)

このプロジェクトは Cloud Run + Cloud Scheduler で動作します。

- Docker image を Artifact Registry に push  
- Cloud Run にデプロイ  
- Cloud Scheduler で `/run` を毎時実行  
- Secret Manager で API キー管理  

詳細な手順は `docs/deploy.md` に分離することを推奨します。

---

## Endpoints

| method | path | description |
|--------|------|-------------|
| GET | `/run` | fetch & load weather data |
| GET | `/health` | health check |

---

## Notes

- Cloud Run は認証必須設定  
- API キーは Secret Manager で管理  
- BigQuery テーブルは自動作成されます  

