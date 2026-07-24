# Retail Demand Forecasting Lakehouse

Dự án học tập Data Engineering end-to-end trên AWS và Databricks:

```text
Data Generator -> S3 -> Lambda validation -> Auto Loader
              -> Bronze -> Silver -> Gold -> MLflow -> 7-day forecast
```

## Trạng thái triển khai

- [x] Stage 1: Repository, data contract, data generator, unit tests
- [x] Stage 2: Terraform và AWS ingestion
- [ ] Stage 3: Databricks Bronze/Silver/Gold
- [ ] Stage 4: Feature engineering và MLflow
- [ ] Stage 5: Workflow, dashboard, monitoring và cost controls

Làm theo [hướng dẫn triển khai](docs/implementation-guide-vi.md).

Hướng dẫn cũng bao gồm Git workflow để commit từng stage và đưa code lên
GitHub mà không commit credentials, dữ liệu sinh ra hoặc Terraform state.
