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

## Stage 2 — AWS ingestion infrastructure

### 1. Kết quả kiến trúc của Stage 2

Terraform tạo các thành phần:

- Một S3 bucket private, mã hóa SSE-S3 và bật versioning.
- Prefix logic `landing/`, `archive/`, `rejected/`, `checkpoints/`.
- Lambda nhận sự kiện `ObjectCreated` chỉ từ `landing/`.
- Lambda kiểm tra filename, kích thước và header/schema cơ bản.
- File hợp lệ được gắn tag `validation-status=accepted`.
- File lỗi được chuyển sang `rejected/` và lưu nguyên nhân trong metadata.
- CloudWatch log lưu 14 ngày và alarm lỗi Lambda gửi qua SNS.
- AWS Budget cảnh báo tại 50%, 80% và 100% của 50 USD.
- Lifecycle xóa rejected sau 30 ngày; archive chuyển Standard-IA sau 30 ngày
  và xóa sau 90 ngày.
- EventBridge daily rule được tạo ở trạng thái `DISABLED`. Stage 5 mới gắn
  Databricks job target để không phát sinh compute ngoài ý muốn.
- IAM role Databricks là tùy chọn; Stage 2 để trống cho đến khi có principal
  ARN và external ID thật.

### 2. Cài dependency mới và chạy test

Stage 2 thêm `boto3` để unit test Lambda:

```powershell
cd D:\Workspace\AWS\Retail
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python -m pytest
```

Kết quả mong đợi: `6 passed`.

### 3. Đăng nhập AWS CLI bằng temporary credentials

#### Chọn đúng phương thức xác thực

Với tài khoản AWS cá nhân/standalone, dùng `aws login` cho project này:

- Không chạy `aws configure` để nhập Access Key.
- Không tạo Access Key cho root user.
- `aws login` mở trình duyệt và dùng phiên AWS Console để cấp credential tạm
  thời; CLI tự refresh trong thời gian session còn hiệu lực.
- IAM Identity Center/`aws configure sso` phù hợp khi bạn đã chủ động thiết lập
  Identity Center hoặc quản lý nhiều account. Không cần dựng thêm chỉ để hoàn
  thành lab cá nhân này.

Nếu terminal đang dừng ở:

```text
AWS Access Key ID [None]:
```

nhấn `Ctrl+C` để thoát. Không nhập email, password, account ID hoặc một chuỗi tự
nghĩ ra vào trường này.

#### Kiểm tra phiên bản

```powershell
aws --version
```

`aws login` yêu cầu AWS CLI từ `2.32.0`. Nếu phiên bản thấp hơn, cập nhật AWS
CLI v2 trước. Phiên bản hiện tại trên máy khi viết hướng dẫn là `2.36.2`.

#### Đăng nhập bằng profile riêng

Đặt region và output format cho profile **trước khi login**:

```powershell
aws configure set region ap-southeast-1 --profile retail-dev
aws configure set output json --profile retail-dev
```

Hai lệnh `configure set` này chỉ lưu region và output format; chúng không tạo
Access Key.

Đầu tiên, đăng nhập AWS Management Console trong trình duyệt. Sau đó chạy:

```powershell
aws login --profile retail-dev
```

CLI sẽ mở browser hoặc cung cấp link xác thực. Chọn đúng AWS Console session,
đồng ý cấp quyền local development và quay lại PowerShell khi CLI báo đăng nhập
thành công.

Nếu CLI vẫn hỏi `AWS Region [us-east-1]:`, chỉ nhập
`ap-southeast-1` rồi nhấn Enter; không dán một lệnh PowerShell vào prompt đó.

Sau khi `aws login` kết thúc và dấu nhắc `PS ...>` xuất hiện trở lại, chọn
profile cho cửa sổ PowerShell hiện tại:

```powershell
$env:AWS_PROFILE = "retail-dev"
$env:AWS_REGION = "ap-southeast-1"
```

Kiểm tra nguồn credential và danh tính:

```powershell
aws configure list --profile retail-dev
aws sts get-caller-identity --profile retail-dev
```

Ở `aws configure list`, nguồn credential phải liên quan đến `login`, không phải
access key trong `credentials` hoặc environment variable. `get-caller-identity`
phải trả về đúng `Account` ID của bạn.

#### Cho phép Terraform dùng credential từ `aws login`

Một số công cụ dùng AWS SDK chưa đọc trực tiếp được login cache mới. Tạo thêm
một process profile để Terraform gọi AWS CLI lấy credential tạm thời:

```powershell
aws configure set credential_process `
  "aws configure export-credentials --profile retail-dev --format process" `
  --profile retail-dev-terraform
aws configure set region ap-southeast-1 --profile retail-dev-terraform
aws configure set output json --profile retail-dev-terraform
```

Kiểm tra process profile:

```powershell
aws sts get-caller-identity --profile retail-dev-terraform
```

Sau đó dùng profile này cho Terraform trong terminal hiện tại:

```powershell
$env:AWS_PROFILE = "retail-dev-terraform"
$env:AWS_REGION = "ap-southeast-1"
```

Không chạy `aws login` với `retail-dev-terraform`. Khi session hết hạn, login
lại profile nguồn:

```powershell
aws login --profile retail-dev
```

Bạn cũng có thể kiểm tra Terraform đang thấy đúng identity:

```powershell
terraform -chdir=infrastructure providers
```

Không dùng `aws s3 ls` để kiểm tra đăng nhập ở bước này. Lệnh đó gọi API liệt
kê tất cả bucket và có thể mất thời gian do refresh credential, kết nối mạng
hoặc retry. `aws sts get-caller-identity` là health check nhỏ và phù hợp hơn.

Nếu `get-caller-identity` cũng mất quá lâu, giới hạn thời gian chờ để chẩn đoán:

```powershell
aws sts get-caller-identity `
  --profile retail-dev `
  --cli-connect-timeout 5 `
  --cli-read-timeout 10 `
  --no-cli-pager
```

Sau khi Terraform đã tạo bucket, kiểm tra đúng bucket của dự án thay vì list
toàn account:

```powershell
$retailBucket = terraform -chdir=infrastructure output -raw bucket_name
aws s3api head-bucket `
  --bucket $retailBucket `
  --profile retail-dev `
  --cli-connect-timeout 5 `
  --cli-read-timeout 10 `
  --no-cli-pager
```

`head-bucket` thành công thường không in output và trả exit code `0`.

#### Nếu profile cũ làm credential bị xung đột

Kiểm tra credential đang đến từ đâu:

```powershell
aws configure list --profile retail-dev
Get-ChildItem Env:AWS_ACCESS_KEY_ID,Env:AWS_SECRET_ACCESS_KEY,Env:AWS_SESSION_TOKEN `
  -ErrorAction SilentlyContinue
```

Nếu ba environment variable trên tồn tại từ một phiên cũ, xóa chúng khỏi cửa
sổ PowerShell hiện tại rồi login lại:

```powershell
Remove-Item Env:AWS_ACCESS_KEY_ID -ErrorAction SilentlyContinue
Remove-Item Env:AWS_SECRET_ACCESS_KEY -ErrorAction SilentlyContinue
Remove-Item Env:AWS_SESSION_TOKEN -ErrorAction SilentlyContinue
aws logout --profile retail-dev
aws login --profile retail-dev
```

Không tự xóa file `%USERPROFILE%\.aws\config` hoặc
`%USERPROFILE%\.aws\credentials` khi chưa kiểm tra vì file có thể chứa profile
khác.

#### Khi session hết hạn

Credential có thời hạn tối đa theo session của identity, không quá 12 giờ. Nếu
gặp `ExpiredToken`, chạy:

```powershell
aws login --profile retail-dev
aws sts get-caller-identity --profile retail-dev
```

Khi kết thúc buổi học:

```powershell
aws logout --profile retail-dev
Remove-Item Env:AWS_PROFILE -ErrorAction SilentlyContinue
Remove-Item Env:AWS_REGION -ErrorAction SilentlyContinue
```

AWS lưu login cache trong `%USERPROFILE%\.aws\login\cache`; thư mục này nằm
ngoài repository và không được copy vào project.

Tài liệu AWS tham khảo:

- [Login for AWS local development using console credentials](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-sign-in.html)
- [AWS root user best practices](https://docs.aws.amazon.com/IAM/latest/UserGuide/root-user-best-practices.html)
- [IAM Identity Center authentication](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-sso.html)

### 4. Tạo Terraform variables

```powershell
Copy-Item infrastructure\terraform.tfvars.example infrastructure\terraform.tfvars
notepad infrastructure\terraform.tfvars
```

Điền:

- `owner`: tên hoặc alias của bạn.
- `bucket_suffix`: chuỗi lowercase duy nhất toàn cầu, ví dụ
  `ducmi-20260724`; không copy nguyên ví dụ.
- `notification_email`: email nhận SNS và Budget alerts.
- Giữ `monthly_budget_usd = 50`.
- Giữ hai biến Databricks là chuỗi rỗng trong Stage 2.

Kiểm tra file secrets đã được ignore:

```powershell
git check-ignore infrastructure\terraform.tfvars
```

Lệnh phải in ra đường dẫn file. Nếu không có output, dừng lại và sửa
`.gitignore` trước khi tiếp tục.

### 5. Format, validate và review Terraform plan

```powershell
terraform -version
terraform -chdir=infrastructure init
terraform -chdir=infrastructure fmt -recursive
terraform -chdir=infrastructure validate
terraform -chdir=infrastructure plan -out dev.tfplan
terraform -chdir=infrastructure show dev.tfplan
```

Đọc kỹ plan trước khi apply. Kiểm tra:

- Chỉ có tài nguyên thuộc project `retail-demand-lakehouse`.
- Region là `ap-southeast-1`.
- Bucket không có public access.
- `force_destroy = false`.
- EventBridge rule đang `DISABLED`.
- Không có IAM policy với S3 resource `*`.

`terraform init` tạo `.terraform/` và lock file. Commit
`infrastructure/.terraform.lock.hcl`; không commit `.terraform/`, plan hoặc state.

### 6. Apply infrastructure

```powershell
terraform -chdir=infrastructure apply dev.tfplan
terraform -chdir=infrastructure output
$retailBucket = terraform -chdir=infrastructure output -raw bucket_name
if ([string]::IsNullOrWhiteSpace($retailBucket)) {
  throw "bucket_name is empty. Confirm terraform apply completed successfully."
}
Write-Output $retailBucket
```

Kiểm tra resource:

```powershell
aws s3api get-public-access-block --bucket $retailBucket
aws s3api get-bucket-encryption --bucket $retailBucket
aws s3api get-bucket-versioning --bucket $retailBucket
aws lambda get-function `
  --function-name (terraform -chdir=infrastructure output -raw validator_function_name)
```

AWS gửi hai loại email:

- SNS subscription: phải bấm `Confirm subscription` thì nhận alarm Lambda.
- AWS Budget: xác nhận hoặc theo hướng dẫn trong email của AWS.

### 7. Upload data hợp lệ

S3 prefix được tạo tự động khi object đầu tiên được upload:

```powershell
$retailBucket = terraform -chdir=infrastructure output -raw bucket_name
if ([string]::IsNullOrWhiteSpace($retailBucket)) {
  throw "bucket_name is empty. Run terraform apply and check terraform output."
}
Write-Output "Target bucket: $retailBucket"

aws s3 sync .local-data\dimensions "s3://$retailBucket/landing/dimensions/"
aws s3 sync .local-data\sales "s3://$retailBucket/landing/sales/"
Start-Sleep -Seconds 10
aws s3 ls "s3://$retailBucket/landing/" --recursive
aws s3 ls "s3://$retailBucket/rejected/" --recursive
```

Kiểm tra tag của một file hợp lệ:

```powershell
aws s3api get-object-tagging `
  --bucket $retailBucket `
  --key "landing/sales/ingestion_date=2024-01-01/sales_20240101.csv"
```

Kết quả phải chứa:

```json
{"Key": "validation-status", "Value": "accepted"}
```

### 8. Kiểm thử rejected flow

Tạo một file sai schema ở thư mục tạm, không đặt trong source data:

```powershell
$badFile = Join-Path $env:TEMP "sales_20260101.csv"
Set-Content -LiteralPath $badFile -Value "transaction_id,store_id"
aws s3 cp $badFile "s3://$retailBucket/landing/manual-test/sales_20260101.csv"
Start-Sleep -Seconds 10
aws s3 ls "s3://$retailBucket/rejected/manual-test/"
```

File phải biến mất khỏi `landing/manual-test/` và xuất hiện trong
`rejected/manual-test/`. Xem nguyên nhân:

```powershell
aws s3api head-object `
  --bucket $retailBucket `
  --key "rejected/manual-test/sales_20260101.csv" `
  --query Metadata
```

Metadata phải có `validation-status=rejected` và danh sách cột còn thiếu.

Xem log Lambda:

```powershell
$validatorName = terraform -chdir=infrastructure output -raw validator_function_name
aws logs tail "/aws/lambda/$validatorName" --since 15m
```

### 9. Stage gate

Chỉ chuyển sang Databricks khi:

- `terraform validate` thành công.
- Test Python pass.
- Public access bị block và bucket được mã hóa.
- File hợp lệ còn trong `landing` với tag `accepted`.
- File sai được chuyển sang `rejected` với metadata nguyên nhân.
- Lambda log không có error ngoài test có chủ đích.
- Email SNS đã confirm và AWS Budget tồn tại.
- EventBridge rule vẫn disabled.

### 10. Commit và push Stage 2

Không dùng `git add .` trước khi đã kiểm tra ignore:

```powershell
git status
git check-ignore infrastructure\terraform.tfvars
git check-ignore infrastructure\dev.tfplan
git check-ignore infrastructure\file_validator.zip
git add .gitignore README.md pyproject.toml docs tests infrastructure
git status
git diff --cached
git commit -m "feat: provision AWS ingestion infrastructure"
git push
```

Nếu bạn đang theo branch workflow:

```powershell
git switch -c feat/aws-infrastructure
git add .gitignore README.md pyproject.toml docs tests infrastructure
git diff --cached
git commit -m "feat: provision AWS ingestion infrastructure"
git push -u origin feat/aws-infrastructure
```

### 11. Cleanup để tránh phát sinh chi phí

Không destroy nếu chuẩn bị làm Stage 3 ngay. Nếu muốn tạm dừng dự án, bucket
phải rỗng trước vì `force_destroy=false`:

```powershell
terraform -chdir=infrastructure plan -destroy -out destroy.tfplan
terraform -chdir=infrastructure show destroy.tfplan
```

Chỉ sau khi đã review và chắc chắn muốn xóa:

```powershell
aws s3 rm "s3://$retailBucket" --recursive
terraform -chdir=infrastructure apply destroy.tfplan
```

Lệnh xóa S3 là không khôi phục được trong workflow này; luôn kiểm tra giá trị
`$retailBucket` và nội dung destroy plan trước.

## Các stage tiếp theo

1. Databricks: Unity Catalog, Auto Loader, Bronze, Silver/quarantine và Gold.
2. Feature engineering, Random Forest, LSTM và MLflow.
3. Batch prediction, SQL dashboard, EventBridge target, monitoring và cost review.
