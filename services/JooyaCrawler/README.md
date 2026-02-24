
---

# 📌 JooyaCrawler — High-Performance Asynchronous Web Crawler

**Jooya Search Engine – MVP Core Crawler Module**
Built with **Python 3.12**, **AsyncIO**, **PostgreSQL**, **MongoDB**, **Tortoise ORM**, **HTTPX**, and fully containerized with **Docker Compose**

---

## 📖 Overview

JooyaCrawler هسته اصلی سیستم خزش در MVP موتور جست‌وجوی جویا است.
این سرویس به صورت **کاملاً Async و Event-Driven** طراحی شده و شامل اجزاء زیر است:

* **Queue Management (PostgreSQL)**
* **Raw HTML Storage (MongoDB)**
* **Parallel Workers**
* **Periodic Scheduler**
* **HTML Parsing Engine (BeautifulSoup + Custom Logic)**
* **ORM Schema Auto-Initialization**
* **Dockerized Architecture**
* **High-scalability, fault-tolerant pipeline**

این ماژول پایه اصلی خزش، ایندکس اولیه و هدف نهایی:
🔥 ایجاد کامل‌ترین موتور جست‌وجوی فارسی بدون وابستگی به سرویس خارجی.

---

# 🚀 Features

### ✅ **Asynchronous Architecture**

ساخته شده با `asyncio`، سازگار با هزاران اتصال همزمان.

### ✅ **PostgreSQL-Based Queue System**

مدیریت صف URLs با:

* جلوگیری از دوباره‌کاری
* Atomic operations
* حالت‌های pending / processing / done

### ✅ **MongoDB Storage**

ذخیره‌ی کامل HTML، headers، status code و متادیتا.

### ✅ **HTML Parsing Engine**

* استخراج عنوان
* استخراج لینک‌های داخلی
* نرمال‌سازی لینک‌ها
* جلوگیری از کراول external domains
* حذف لینک‌های تکراری

### ✅ **Parallel Workers**

سه Worker پیش‌فرض (قابل افزایش):

* Download
* Save
* Extract Links
* Enqueue new tasks

### ✅ **Scheduler**

افزودن دوره‌ای لینک‌ها، heartbeat، آمار و seed-refresh.

### ✅ **Auto Schema Initialization**

در صورت عدم وجود جدول‌ها → خودکار ساخته می‌شوند.

### ✅ **Dockerized Setup**

اجرای کامل با یک دستور:

```
docker compose up -d
```

---

# 📂 Project Structure

```
JooyaCrawler/
├── crawler/
│   ├── main.py
│   ├── worker.py
│   ├── parsing/
│   │   └── html_extractor.py
│   ├── storage/
│   │   ├── models/
│   │   │   ├── page_model.py
│   │   │   ├── queue_model.py
│   │   ├── mongo/
│   │   │   ├── mongo_manager.py
│   │   │   └── mongo_storage_manager.py
│   │   └── postgres/
│   │       ├── postgres_init.py
│   │       ├── postgres_manager.py
│   │       └── postgres_queue_manager.py
│   └── monitoring/
│       └── storage_monitor.py
│
├── Dockerfile
├── requirements.txt
└── README.md
```

---

# 🛠 Installation (Development)

### 1. Clone

```
git clone https://github.com/.../JooyaCrawler.git
cd JooyaCrawler
```

### 2. Install Dependencies

```
pip install -r requirements.txt
```

### 3. Configure Environment

متغیرهای محیطی مهم در فایل `.env` ریشه پروژه تعریف شده‌اند. مقادیر پیش‌فرض شامل:

```
POSTGRES_USER=jooya
POSTGRES_PASSWORD=postgres
POSTGRES_DB=jooyacrawlerdb
DATABASE_URL=postgresql://jooya:postgres@postgres:5432/jooyacrawlerdb
MONGO_URI=mongodb://localhost:27017/jooyacrawlerdb
REDIS_URL=redis://localhost:6379/0
WORKERS=12
MAX_DOWNLOAD_BYTES=2097152
# یا
MAX_DOWNLOAD_MB=2
```

در صورت نیاز به تغییر، فایل `.env` را ویرایش کنید یا متغیرها را قبل از اجرا ست نمایید.
اگر هر دو متغیر `MAX_DOWNLOAD_BYTES` و `MAX_DOWNLOAD_MB` تعریف شوند، `MAX_DOWNLOAD_BYTES`
اولویت دارد. مقدار باید مثبت باشد؛ در صورت مقدار نامعتبر، مقدار امن پیش‌فرض (۲ مگابایت)
اعمال می‌شود و warning log ثبت خواهد شد.

---

# 🔧 Env موردنیاز

| Variable | Required | توضیح |
| --- | --- | --- |
| `POSTGRES_HOST` | بله | آدرس PostgreSQL. |
| `POSTGRES_PORT` | بله | پورت PostgreSQL. |
| `POSTGRES_USER` | بله | نام کاربر PostgreSQL. |
| `POSTGRES_PASSWORD` | بله | رمز PostgreSQL. |
| `POSTGRES_DB` | بله | نام دیتابیس PostgreSQL. |
| `POSTGRES_URL` | بله | DSN اتصال crawler به PostgreSQL. |
| `DATABASE_URL` | بله | DSN عمومی دیتابیس برای اجزای crawler. |
| `RADAR_DATABASE_URL` | خیر | DSN مجزای Radar (در صورت تفکیک DB). |
| `MONGO_URL` | بله | آدرس MongoDB برای ذخیره HTML خام. |
| `WORKERS` | خیر | تعداد workerها. |
| `MAX_DEPTH` | خیر | عمق crawl (در Compose به `DEPTH` map می‌شود). |
| `CRAWLER_LOG_LEVEL` | خیر | سطح log سرویس crawler. |

# 🐳 Run With Docker (Recommended)

```
docker compose up -d
```

### Check logs:

```
docker compose logs -f crawler
```

---

# ⚙️ Architecture Details

## Queue Manager (PostgreSQL)

* ذخیره URL
* جلوگیری از تکرار
* atomic dequeue
* وضعیت‌ها: pending / processing / done

## Worker Engine

* گرفتن URL از Queue
* دانلود Async
* ذخیره در Mongo
* استخراج لینک
* اضافه کردن لینک‌ها به صف
* علامت‌گذاری انجام‌شده

## Scheduler

* Seed URL
* تزریق دوره‌ای
* کنترل سرعت و حجم دیتابیس
* بک‌آف هوشمند

## Mongo Layer

* آرشیو HTML
* امکان ذخیره نسخه‌های مختلف

---

# 🧪 Example Log Output

```
[Worker-1] Crawled: https://example.com/page/23 (6342 bytes)
[Worker-1] Found and queued 182 links from https://example.com/page/23
Scheduler: Added https://example.com/page/24
PostgreSQL: Verified 2 tables
```

---

# 🔒 Storage Monitoring (Coming Soon)

* هشدار درصورت افزایش اندازه دیتابیس
* کاهش سرعت crawl → جلوگیری از پر شدن دیسک
* metrics برای Prometheus

---

# 📈 Future Improvements

* Distributed crawling cluster
* URL canonicalization
* Duplicate content detection
* Robots.txt engine
* Sitemap crawler
* Anti-loop protection
* Rate-limit smoothing
* Crawling policies per domain
* Web-based dashboard

---


## 🧭 MongoDB Index Audit & Cleanup

برای حذف ایندکس‌های تکراری، تثبیت canonical URL index و گرفتن inventory از query pattern واقعی، از اسکریپت زیر استفاده کنید:

```bash
python scripts/mongo_index_audit.py   --mongo-uri mongodb://localhost:27017   --db jooyacrawlerdb   --collection pages   --report mongo_index_audit_report.json
```

- پیش‌فرض اسکریپت **dry-run** است.
- برای اعمال واقعی تغییرات، `--apply` را اضافه کنید.
- اگر واقعاً تاریخچه per-url می‌خواهید، `--url-history` را اضافه کنید تا canonical index برابر `unique(url, fetched_at)` شود.
- گزارش خروجی شامل before/after index size، drop/create plan و inventory از `system.profile` است (در صورت فعال بودن profiler).

## به‌روزرسانی schema snapshot

برای یکسان‌سازی خروجی schema بین توسعه‌دهنده‌ها و CI، از اسکریپت زیر استفاده کنید:

```bash
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/jooyacrawler \
python scripts/export_schema.py
```

این اسکریپت ابتدا schema موردنیاز اپ را bootstrap می‌کند و سپس نسخه‌ی deterministic را در `crawler/structure_only1.sql` می‌نویسد.
در CI هم همین دستور اجرا می‌شود و اگر خروجی جدید با فایل snapshot یکی نباشد، pipeline خطا می‌دهد.

# 🤝 Contributing

Pull Requests are welcome!

---
