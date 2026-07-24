# Retail Demand Forecasting Lakehouse (Learning Project)

## 1. Mục tiêu

Đây là dự án phục vụ **học AWS + Databricks** thay vì showcase.

Mục tiêu:

- Hiểu kiến trúc Data Lake/Lakehouse.
- Thành thạo Spark và Delta Lake.
- Hiểu cách xây dựng pipeline Data Engineering.
- Làm quen với MLOps cơ bản bằng MLflow.
- Xây dựng một mô hình Deep Learning cho dự báo nhu cầu.

---

# 2. Tech Stack

## AWS

- Amazon S3
- IAM
- Lambda
- EventBridge
- CloudWatch

## Databricks

- Apache Spark
- Delta Lake
- Auto Loader
- Workflows
- MLflow
- Databricks SQL

## AI

- Scikit-learn
- TensorFlow/Keras
- LSTM (hoặc GRU)

---

# 3. Domain

Retail (Bán lẻ)

Bài toán:

> Thu thập dữ liệu bán hàng từ nhiều cửa hàng, xây dựng Data Lakehouse và dự báo nhu cầu sản phẩm trong 7 ngày tiếp theo.

---

# 4. Kiến trúc

```
Data Generator
      │
      ▼
Amazon S3
      │
      ▼
Databricks Auto Loader
      │
      ▼
Bronze
      │
      ▼
Silver
      │
      ▼
Gold
      │
      ├──────────────┐
      ▼              ▼
Databricks SQL    MLflow
Dashboard         LSTM
                     │
                     ▼
           Demand Prediction
```

---

# 5. Phạm vi Data Engineering

## Bronze

- Ingest CSV/JSON
- Metadata
- Incremental ingestion

## Silver

- Clean dữ liệu
- Cast datatype
- Deduplicate
- Validation
- Data Quality

## Gold

- Daily Sales
- Product Performance
- Inventory Health
- Demand Feature Table
- Demand Prediction

---

# 6. AI Scope

## Baseline

- Random Forest Regressor

## Deep Learning

- LSTM hoặc GRU

### Input

- sales_quantity
- inventory_quantity
- unit_price
- discount
- promotion_flag
- day_of_week
- holiday_flag

### Output

- demand_next_7_days

### Metrics

- MAE
- RMSE
- WAPE

---

# 7. Workflow

1. Data Generator
2. Upload lên S3
3. Auto Loader
4. Bronze
5. Silver
6. Gold
7. Feature Engineering
8. Train Model
9. MLflow Tracking
10. Batch Prediction
11. Dashboard

---

# 8. AWS Scope

## S3

- Landing
- Archive
- Rejected
- Checkpoint

## IAM

- Databricks Role
- Lambda Role

## Lambda

- Validate file
- Reject file lỗi

## EventBridge

- Schedule pipeline

## CloudWatch

- Log
- Monitoring

---

# 9. Databricks Scope

- Spark DataFrame
- Spark SQL
- Delta Lake
- Auto Loader
- Workflows
- MLflow
- Databricks SQL

---

# 10. Data Quality

- Null Check
- Duplicate Check
- Negative Quantity
- Invalid Price
- Missing Foreign Key
- Schema Validation

---

# 11. Dashboard

- Daily Revenue
- Top Products
- Sales Trend
- Inventory Status
- Demand Forecast
- Data Quality Status

---

# 12. Repository

```
retail-demand-lakehouse/
│
├── docs/
├── infrastructure/
├── data-generator/
├── notebooks/
│   ├── 01_ingestion/
│   ├── 02_bronze/
│   ├── 03_silver/
│   ├── 04_gold/
│   ├── 05_ml/
│   └── 06_dashboard/
├── src/
├── configs/
├── workflows/
└── README.md
```

---

# 13. Mục tiêu học

- AWS Storage & IAM
- Event-driven Pipeline
- Spark Processing
- Delta Lake
- Medallion Architecture
- Incremental ETL
- Data Quality
- Workflow Orchestration
- Feature Engineering
- MLflow
- LSTM Forecasting
- Batch Prediction
- Dashboard

---

# 14. Ngoài phạm vi (Out of Scope)

- Kafka
- Kubernetes
- SageMaker
- Real-time Serving
- Streaming phức tạp
- Transformer
- CI/CD nhiều môi trường
- Microservices

---

# 15. Tỷ lệ học tập

- **70% Data Engineering**
- **20% AI / Deep Learning**
- **10% AWS Infrastructure**

Đây là một dự án học tập tập trung vào việc hiểu sâu AWS và Databricks, đồng thời trải nghiệm đầy đủ vòng đời dữ liệu từ ingest → transform → analytics → machine learning → batch inference.
