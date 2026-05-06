# Radar schema dumps

این پوشه خروجی dump سرویس Radar را به‌صورت service-scoped نگه می‌دارد.

## تولید dump جدید

از ریشه `services/jooya_radar` اجرا کنید:

```bash
RADAR_DATABASE_URL="postgresql+psycopg2://..." ./scripts/dump_radar_schema.sh
```

خروجی نسخه‌دار با فرمت `radar-schema-YYYYMMDD-HHMMSS.sql` تولید می‌شود و کپی آخرین نسخه در `radar-schema-latest.sql` به‌روزرسانی می‌گردد.
