# Hướng dẫn triển khai từng bước

## Stage 1 — Local foundation và data generator

Mục tiêu của stage này là khóa data contract trước khi tạo tài nguyên cloud.
Điều này giúp phát hiện lỗi rẻ nhất ở local và tạo dữ liệu lặp lại được khi test.

### 1. Chuẩn bị

Yêu cầu Python 3.11 trở lên. Trong PowerShell:

```powershell
python --version
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
python -m pytest
```

Kết quả mong đợi: `3 passed`.

Nếu PowerShell chặn activate script:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

### 2. Sinh dữ liệu

```powershell
retail-data-generator `
  --output-dir .local-data `
  --start-date 2024-01-01 `
  --days 60 `
  --stores 10 `
  --products 100 `
  --seed 42 `
  --error-rate 0.01
```

Kiểm tra:

```powershell
Get-ChildItem .local-data\sales -Recurse -Filter *.csv | Measure-Object
Get-Content .local-data\sales\ingestion_date=2024-01-01\sales_20240101.csv -First 3
Get-Content .local-data\dimensions\stores.csv -First 3
```

Kết quả mong đợi:

- Có 60 file sales, partition theo `ingestion_date`.
- Có `stores.csv` và `products.csv`.
- Cùng seed và config luôn tạo cùng dữ liệu.
- Khoảng 1% record cố ý lỗi để Stage Silver kiểm tra quarantine.

### 3. Stage gate

Chỉ chuyển sang Terraform/AWS khi:

- Unit test pass.
- Generator tạo đúng số ngày.
- File sales có đủ chín cột trong `src/retail_lakehouse/schema.py`.
- Không commit `.local-data` hoặc virtual environment.

### 4. Commit Stage 1 bằng Git

Thư mục hiện chưa phải Git repository. Thiết lập danh tính Git nếu máy chưa có:

```powershell
git config --global user.name "Your Name"
git config --global user.email "you@example.com"
```

Khởi tạo repository và kiểm tra kỹ các file sẽ được commit:

```powershell
git init
git branch -M main
git status
git check-ignore .venv .local-data
git add .gitignore README.md pyproject.toml configs docs src tests
git diff --cached
git commit -m "feat: bootstrap retail demand lakehouse"
```

`git check-ignore` phải in ra `.venv` và `.local-data`. Không commit AWS
credentials, Databricks token, `.env`, `terraform.tfvars`, Terraform state,
generated data hoặc virtual environment.

### 5. Đưa code lên GitHub

Tạo một repository mới trên GitHub, ví dụ `retail-demand-lakehouse`. Cách đơn
giản nhất là tạo repository **rỗng**, không chọn tạo README, `.gitignore` hoặc
license, vì các file này đã có ở local.

Thay `<YOUR_GITHUB_USERNAME>` bằng username thật:

```powershell
git remote add origin https://github.com/<YOUR_GITHUB_USERNAME>/retail-demand-lakehouse.git
git remote -v
git push -u origin main
```

GitHub không chấp nhận password tài khoản cho Git qua HTTPS. Khi được hỏi, đăng
nhập qua credential manager hoặc dùng Personal Access Token.

Nếu bạn đã lỡ tạo GitHub repository kèm README, lấy commit trên remote về trước:

```powershell
git remote add origin https://github.com/<YOUR_GITHUB_USERNAME>/retail-demand-lakehouse.git
git pull --rebase origin main
git push -u origin main
```

Nếu Git báo hai lịch sử không liên quan, không dùng `push --force`. Kiểm tra nội
dung remote rồi mới chạy:

```powershell
git pull origin main --allow-unrelated-histories
git status
```

Giải quyết conflict nếu có, sau đó:

```powershell
git add .
git commit -m "chore: merge initial GitHub repository"
git push -u origin main
```

### 6. Git workflow cho các stage tiếp theo

Mỗi stage dùng một branch và một commit có phạm vi rõ ràng:

```powershell
git switch -c feat/aws-infrastructure
# Sau khi implement và test Stage 2:
git status
git diff
git add infrastructure docs README.md
git diff --cached
git commit -m "feat: provision AWS ingestion infrastructure"
git push -u origin feat/aws-infrastructure
```

Sau khi review/merge Pull Request trên GitHub:

```powershell
git switch main
git pull --ff-only origin main
git branch -d feat/aws-infrastructure
```

Tên branch dự kiến:

- `feat/aws-infrastructure`
- `feat/databricks-medallion`
- `feat/demand-forecasting`
- `feat/monitoring-dashboard`

Trước mỗi lần push, luôn chạy test và xem staged diff:

```powershell
python -m pytest
git diff --cached
git status
git push
```

## Các stage tiếp theo

1. Terraform: S3, IAM, Lambda, CloudWatch, Budget và EventBridge.
2. Databricks: Auto Loader, Bronze, Silver/quarantine và Gold.
3. Feature engineering, Random Forest, LSTM và MLflow.
4. Batch prediction, SQL dashboard, monitoring và cost review.
