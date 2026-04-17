import os
import logging

from google.cloud import bigquery

logger = logging.getLogger(__name__)

SCHEMA = [
    bigquery.SchemaField("timestamp", "TIMESTAMP", mode="REQUIRED"),
    bigquery.SchemaField("city", "STRING", mode="REQUIRED"),
    bigquery.SchemaField("temp", "FLOAT", mode="REQUIRED"),
    bigquery.SchemaField("humidity", "INTEGER", mode="REQUIRED"),
    bigquery.SchemaField("weather", "STRING", mode="REQUIRED"),
]


class BigQueryClient:
    def __init__(self):
        self.project_id = os.environ["GCP_PROJECT_ID"]
        self.dataset_id = os.environ["BQ_DATASET_ID"]
        self.table_id = os.environ["BQ_TABLE_ID"]
        self.client = bigquery.Client(project=self.project_id)
        self._table_ref = f"{self.project_id}.{self.dataset_id}.{self.table_id}"

    def ensure_table(self) -> None:
        """Create dataset and table if they do not exist."""
        dataset_ref = bigquery.Dataset(f"{self.project_id}.{self.dataset_id}")
        dataset_ref.location = "US"
        self.client.create_dataset(dataset_ref, exists_ok=True)

        table = bigquery.Table(self._table_ref, schema=SCHEMA)
        self.client.create_table(table, exists_ok=True)
        logger.info("Table %s is ready", self._table_ref)

    def insert_rows(self, records: list[dict]) -> None:
        """Stream-insert rows into BigQuery."""
        if not records:
            logger.warning("No records to insert")
            return

        errors = self.client.insert_rows_json(self._table_ref, records)
        if errors:
            raise RuntimeError(f"BigQuery insert errors: {errors}")

        logger.info("Inserted %d rows into %s", len(records), self._table_ref)
