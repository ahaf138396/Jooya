# راهنمای جامع OpenSearch — موتور جستجوی فارسی

---

## معماری فیلدها

قبل از هر چیز، درک کنید چرا هر فیلد چند sub-field دارد:

| فیلد | هدف |
|---|---|
| `title` | جستجوی stemmed + synonym (رتبه‌بندی اصلی) |
| `title.exact` | جستجوی بدون stem (برای phrase و exact boost) |
| `title.autocomplete` | edge ngram برای autocomplete |
| `title.shingle` | bigram/trigram برای Did You Mean |
| `title.keyword` | مقدار کامل برای sort و aggregation |
| `title_suggest` | Completion Suggester برای dropdown سریع |
| `all_text` | کپی از title+content برای جستجوی ساده |

---

## ۱. BM25

**چیست؟** الگوریتم پیش‌فرض ranking. دو پارامتر تنظیم‌پذیر:

- **k1 = 1.5** → تکرار کلمه تأثیر بیشتری دارد (برای متون خبری مناسب)
- **b = 0.6** → نرمال‌سازی طول. پیش‌فرض 0.75 است؛ با 0.6 صفحات بلند کمتر پنالتی می‌گیرند

**تست توضیح score:**
```json
GET /my_index/_explain/DOC_ID
{
  "query": { "match": { "title": "هوش مصنوعی" } }
}
```

**تغییر BM25 بدون reindex:**
BM25 روی similarity تعریف می‌شود؛ تغییر آن نیاز به close/open ایندکس دارد:
```
POST /my_index/_close
PUT  /my_index/_settings { "similarity.custom_bm25.k1": 1.8 }
POST /my_index/_open
```

---

## ۲. Boolean Query

**چیست؟** ترکیب شرط‌ها با منطق AND/OR/NOT:

| clause | معنا | روی score؟ |
|---|---|---|
| `must` | باید باشد (AND) | ✅ |
| `should` | بهتر است باشد (OR) | ✅ |
| `filter` | باید باشد (AND) | ❌ — cache می‌شود |
| `must_not` | نباید باشد (NOT) | ❌ |

```json
{
  "query": {
    "bool": {
      "must": [
        { "match": { "title": "اقتصاد" } }
      ],
      "should": [
        { "match": { "content": "بورس" } },
        { "match": { "keywords.text": "سهام" } }
      ],
      "must_not": [
        { "term": { "is_duplicate": true } }
      ],
      "filter": [
        { "term": { "language": "fa" } },
        { "range": { "fetched_at": { "gte": "now-7d" } } }
      ],
      "minimum_should_match": 1
    }
  }
}
```

**قانون طلایی:** هر شرطی که به امتیاز ربط ندارد را در `filter` بگذار.

---

## ۳. Phrase Query

**چیست؟** جستجو برای کلماتی که دقیقاً کنار هم ظاهر می‌شوند. `slop` فاصله مجاز بین کلمات است.

```json
{
  "query": {
    "match_phrase": {
      "title.exact": {
        "query": "سیاست خارجی ایران",
        "slop": 1
      }
    }
  }
}
```

با `slop: 1` عبارت `سیاست جمهوری اسلامی ایران` هم match می‌شود.

**⚠️ نکته مهم:** همیشه از `title.exact` نه `title` برای phrase query استفاده کن — stemmer ترتیب token‌ها را به هم می‌ریزد.

**Prefix Phrase:**
```json
{
  "query": {
    "match_phrase_prefix": {
      "title.exact": "هوش مص"
    }
  }
}
```

---

## ۴. Prefix Query

**چیست؟** جستجو بر اساس ابتدای مقدار فیلد. فقط روی `keyword` استفاده کن.

```json
{
  "query": {
    "prefix": {
      "domain": {
        "value": "tehrantimes",
        "case_insensitive": true
      }
    }
  }
}
```

برای prefix روی متن از `match_phrase_prefix` استفاده کن (بالا).

---

## ۵. Wildcard Query

**چیست؟** جستجو با pattern. `*` = هر تعداد کاراکتر، `?` = یک کاراکتر.

```json
{
  "query": {
    "wildcard": {
      "domain": {
        "value": "*.ir",
        "case_insensitive": true
      }
    }
  }
}
```

**⚠️ هشدار performance:**
- هرگز `*` را در ابتدای pattern نگذار → cluster-wide full scan
- فقط روی `keyword` fields استفاده کن
- در cluster settings تنظیم کن: `"allow_leading_wildcard": false`

---

## ۶. Range Query

```json
{
  "query": {
    "bool": {
      "filter": [
        {
          "range": {
            "fetched_at": {
              "gte": "now-24h",
              "lte": "now",
              "time_zone": "+03:30"
            }
          }
        },
        {
          "range": {
            "content_score": {
              "gte": 60
            }
          }
        }
      ]
    }
  }
}
```

**Relative date formats:**
```
now-1h   → یک ساعت پیش
now-7d   → هفت روز پیش
now-1M   → یک ماه پیش
now/d    → ابتدای امروز
```

---

## ۷. Fuzzy Query

**چیست؟** تحمل اشتباه تایپی. `fuzziness: AUTO`:
- طول ۱-۲ → exact match
- طول ۳-۵ → ۱ تفاوت مجاز
- طول ۶+ → ۲ تفاوت مجاز

```json
{
  "query": {
    "fuzzy": {
      "title": {
        "value": "اقتصاد",
        "fuzziness": "AUTO",
        "prefix_length": 2,
        "max_expansions": 50
      }
    }
  }
}
```

`prefix_length: 2` → ۲ حرف اول باید دقیق باشند. هم performance بهتر است هم نتایج منطقی‌تر.

**Fuzzy در multi_match:**
```json
{
  "query": {
    "multi_match": {
      "query": "اقتصاد",
      "fields": ["title^3", "content"],
      "fuzziness": "AUTO",
      "prefix_length": 2
    }
  }
}
```

---

## ۸. Highlighting

```json
{
  "query": { "match": { "content": "هوش مصنوعی" } },
  "highlight": {
    "type": "unified",
    "fields": {
      "title": {
        "number_of_fragments": 0,
        "pre_tags": ["<mark>"],
        "post_tags": ["</mark>"]
      },
      "content": {
        "number_of_fragments": 3,
        "fragment_size": 150,
        "no_match_size": 100,
        "pre_tags": ["<mark>"],
        "post_tags": ["</mark>"]
      }
    }
  }
}
```

| تنظیم | توضیح |
|---|---|
| `type: unified` | بهترین کیفیت (BM25-aware) |
| `number_of_fragments: 0` | کل فیلد را برگردان (برای title) |
| `fragment_size` | اندازه هر قطعه highlight |
| `no_match_size` | اگر match نبود، N کاراکتر اول برگردان |

---

## ۹. Aggregation (Facets)

```json
{
  "query": { "match": { "all_text": "اقتصاد" } },
  "aggs": {
    "by_domain": {
      "terms": {
        "field": "domain",
        "size": 10,
        "order": { "_count": "desc" }
      }
    },
    "by_category": {
      "terms": {
        "field": "source_category",
        "size": 20
      }
    },
    "by_date": {
      "date_histogram": {
        "field": "fetched_at",
        "calendar_interval": "day",
        "time_zone": "+03:30",
        "format": "yyyy-MM-dd"
      }
    },
    "score_distribution": {
      "range": {
        "field": "content_score",
        "ranges": [
          { "key": "پایین",  "from": 0,  "to": 40 },
          { "key": "متوسط", "from": 40, "to": 70 },
          { "key": "بالا",  "from": 70, "to": 100 }
        ]
      }
    },
    "avg_score": {
      "avg": { "field": "content_score" }
    }
  },
  "size": 10
}
```

**نکته:** aggregation‌ها روی `filter` context اعمال می‌شوند — یعنی اگر query داری، agg فقط روی نتایج query محاسبه می‌شود.

**Global aggregation (بدون تأثیر query):**
```json
"aggs": {
  "all_domains": {
    "global": {},
    "aggs": {
      "top_domains": { "terms": { "field": "domain", "size": 10 } }
    }
  }
}
```

---

## ۱۰. Sorting

**ترتیب ترکیبی:**
```json
{
  "sort": [
    { "_score": { "order": "desc" } },
    { "content_score": { "order": "desc", "missing": "_last" } },
    { "fetched_at": { "order": "desc" } }
  ]
}
```

**Script Sort:**
```json
{
  "sort": [
    {
      "_script": {
        "type": "number",
        "script": {
          "source": "_score * 0.7 + doc['content_score'].value * 0.003",
          "lang": "painless"
        },
        "order": "desc"
      }
    }
  ]
}
```

**⚠️** وقتی sort غیر از `_score` داری، pagination با `search_after` به جای `from/size` استفاده کن:
```json
{
  "sort": [{ "fetched_at": "desc" }, { "_id": "asc" }],
  "search_after": ["2024-01-15T10:00:00Z", "abc123"]
}
```

---

## ۱۱. Boosting

**Field Boost در multi_match:**
```json
{
  "query": {
    "multi_match": {
      "query": "انتخابات",
      "fields": ["title^5", "title.exact^4", "keywords.text^3", "content^1"],
      "tie_breaker": 0.3
    }
  }
}
```

**Negative Boost (کاهش امتیاز بدون حذف):**
```json
{
  "query": {
    "boosting": {
      "positive": { "match": { "all_text": "اقتصاد" } },
      "negative": { "term": { "source_category": "تبلیغات" } },
      "negative_boost": 0.2
    }
  }
}
```

**Boost یک query خاص:**
```json
{
  "query": {
    "bool": {
      "should": [
        { "match": { "title": { "query": "اقتصادی", "boost": 1.0 } } },
        { "match": { "title.exact": { "query": "اقتصادی", "boost": 2.5 } } }
      ]
    }
  }
}
```

---

## ۱۲. Filtering

**قانون اساسی:**
```
شرط‌های binary (بله/خیر) → filter context
شرط‌های تأثیرگذار بر امتیاز → query context
```

```json
{
  "query": {
    "bool": {
      "must": [
        { "match": { "all_text": "هوش مصنوعی" } }
      ],
      "filter": [
        { "term":  { "language": "fa" } },
        { "term":  { "is_duplicate": false } },
        { "term":  { "skip_indexing": false } },
        { "terms": { "source_category": ["خبر", "مقاله"] } },
        { "range": { "content_score": { "gte": 40 } } },
        { "range": { "word_count": { "gte": 100 } } }
      ]
    }
  }
}
```

**Post Filter (filter بعد از aggregation):**
برای وقتی که می‌خواهی facet‌ها قبل از filter نمایش داده شوند:
```json
{
  "query": { "match": { "all_text": "سیاست" } },
  "post_filter": {
    "term": { "source_category": "خبر" }
  },
  "aggs": {
    "all_categories": {
      "terms": { "field": "source_category" }
    }
  }
}
```

---

## ۱۳. Synonym Search

**فایل `analysis/persian_synonyms.txt`:**
```
موبایل, گوشی, تلفن همراه
لپتاپ, رایانه قابل حمل, نوت بوک
خودرو, ماشین, اتومبیل
هوش مصنوعی, AI, ای آی
اینترنت, شبکه جهانی
```

**نحوه کار:**
- `موبایل` در index → سند با `گوشی` هم پیدا می‌شود
- با `updateable: true` فقط search-time synonyms اعمال می‌شود (بدون reindex)

**آپدیت synonyms بدون reindex:**
```
POST /my_index/_reload_search_analyzers
```

**⚠️ نکته:** با `updateable: true`، synonym‌ها فقط در جستجو اعمال می‌شوند نه index. یعنی اگر سند `گوشی` دارد و synonym جدید اضافه کنی، برای اثر کامل نیاز به reindex است.

**تست synonym:**
```json
POST /my_index/_analyze
{
  "analyzer": "persian_custom_analyzer",
  "text": "موبایل جدید"
}
```

---

## ۱۴. Autocomplete

### روش A — Edge N-Gram (توصیه‌شده)

تایپ `هوش مص` → نتایج `هوش مصنوعی`، `هوش مصنوی` و ...

```json
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title.autocomplete": {
              "query": "هوش مص",
              "operator": "and"
            }
          }
        }
      ],
      "filter": [
        { "term": { "language": "fa" } }
      ]
    }
  },
  "_source": ["title", "url", "domain"],
  "size": 10
}
```

### روش B — Completion Suggester (سریع‌تر)

```json
{
  "suggest": {
    "title_autocomplete": {
      "prefix": "هوش مص",
      "completion": {
        "field": "title_suggest",
        "size": 10,
        "skip_duplicates": true,
        "fuzzy": {
          "fuzziness": 1,
          "prefix_length": 2
        }
      }
    }
  }
}
```

**هنگام index کردن برای Completion Suggester:**
```json
{
  "title": "هوش مصنوعی در پزشکی",
  "title_suggest": {
    "input": [
      "هوش مصنوعی در پزشکی",
      "هوش مصنوعی",
      "پزشکی"
    ],
    "weight": 10
  }
}
```

| ویژگی | Edge N-Gram | Completion Suggester |
|---|---|---|
| سرعت | متوسط | بسیار سریع |
| Fuzzy | ✅ طبیعی | ✅ با تنظیم |
| وسط متن | ✅ | ❌ |
| Highlight | ✅ | ❌ |
| مناسب برای | صفحه نتایج | Search bar dropdown |

---

## ۱۵. Did You Mean / Spell Correction

### روش A — Term Suggester (کلمه به کلمه)

```json
{
  "suggest": {
    "spell_check": {
      "text": "اقستاد",
      "term": {
        "field": "title",
        "suggest_mode": "missing",
        "max_edits": 2,
        "prefix_length": 1,
        "min_word_length": 4,
        "sort": "frequency",
        "size": 3
      }
    }
  }
}
```

| `suggest_mode` | توضیح |
|---|---|
| `missing` | فقط اگر term در ایندکس نبود |
| `popular` | اگر term پرتکرارتری وجود دارد |
| `always` | همیشه پیشنهاد بده |

### روش B — Phrase Suggester (بهتر برای عبارات)

به `title.shingle` نیاز دارد (در mapping تعریف شده).

```json
{
  "suggest": {
    "phrase_suggestion": {
      "text": "هوش مصنوی ایران",
      "phrase": {
        "field": "title.shingle",
        "gram_size": 3,
        "real_word_error_likelihood": 0.95,
        "confidence": 1.0,
        "max_errors": 1,
        "direct_generator": [
          {
            "field": "title.shingle",
            "suggest_mode": "always",
            "max_edits": 2,
            "prefix_length": 1
          }
        ],
        "highlight": {
          "pre_tag": "<em>",
          "post_tag": "</em>"
        }
      }
    }
  }
}
```

**⚠️ نکته:** Phrase Suggester به corpus آماری نیاز دارد. با ایندکس کوچک کار نمی‌کند.

---

## ۱۶. Multi-field Search

### best_fields (پیش‌فرض) — بهترین score از یک فیلد

```json
{
  "query": {
    "multi_match": {
      "query": "هوش مصنوعی",
      "type": "best_fields",
      "fields": ["title^5", "title.exact^4", "keywords.text^3", "content^1"],
      "tie_breaker": 0.3,
      "fuzziness": "AUTO",
      "prefix_length": 2
    }
  }
}
```

`tie_breaker: 0.3` → امتیاز فیلدهای دیگر با وزن 0.3 اضافه می‌شود.

### cross_fields — کلمات در فیلدهای مختلف پخش هستند

```json
{
  "query": {
    "multi_match": {
      "query": "اقتصاد ایران",
      "type": "cross_fields",
      "fields": ["title", "content", "keywords.text"],
      "operator": "and"
    }
  }
}
```

مثال: `اقتصاد` در title و `ایران` در content → match می‌شود.

### phrase — phrase در چند فیلد

```json
{
  "query": {
    "multi_match": {
      "query": "سیاست خارجی",
      "type": "phrase",
      "fields": ["title.exact^3", "content.exact"],
      "slop": 2
    }
  }
}
```

---

## ۱۷. Custom Analyzers

**پایپ‌لاین کامل `persian_custom_analyzer`:**

```
Input:  "می‌رود به بازار"
↓ char_filter: persian_normalizer_char
  "میرود به بازار"    ← ZWNJ حذف شد
↓ tokenizer: standard
  ["میرود", "به", "بازار"]
↓ filter: lowercase
  ["میرود", "به", "بازار"]
↓ filter: persian_stop
  ["میرود", "بازار"]   ← "به" حذف شد
↓ filter: persian_synonyms
  ["میرود", "بازار"]   ← اگر synonym داشت اضافه می‌شد
↓ filter: persian_stemmer
  ["رفت", "بازار"]    ← stem اعمال شد
```

**تست هر analyzer:**
```json
POST /my_index/_analyze
{
  "analyzer": "persian_custom_analyzer",
  "text": "می‌روم به بازار بزرگ"
}
```

**چه analyzer برای چه کاری:**

| Analyzer | کجا استفاده می‌شود |
|---|---|
| `persian_custom_analyzer` | جستجوی اصلی (title, content, all_text) |
| `persian_exact_analyzer` | جستجوی دقیق، phrase، search در autocomplete |
| `autocomplete_analyzer` | index time برای edge ngram |
| `shingle_analyzer` | Did You Mean field |

---

## ۱۸. Stemming

**چیست؟** تبدیل کلمات به ریشه مشترک:
- `رفتن`، `می‌رود`، `رفت`، `رفتم` → ریشه مشترک
- `اقتصادی`، `اقتصاد`، `اقتصادها` → ریشه مشترک

**مشکل رایج — over-stemming:**
```json
POST /my_index/_analyze
{
  "analyzer": "persian_custom_analyzer",
  "text": "ایران و ایرانی"
}
```

اگر نتایج stemming نادرست بودند، با `persian_exact_analyzer` جستجو کن و نتیجه exact را boost بده:

```json
{
  "query": {
    "bool": {
      "should": [
        { "match": { "title": { "query": "اقتصادی", "boost": 1 } } },
        { "match": { "title.exact": { "query": "اقتصادی", "boost": 2.5 } } }
      ]
    }
  }
}
```

---

## ۱۹. Stop Words

**چیست؟** کلماتی که در تمام اسناد تکرار می‌شوند و اطلاعات ranking ندارند:
`و`، `در`، `به`، `که`، `از`، `این`، `با`، `را`، ...

**خطر با عبارات خاص:**
اگر stop word در عبارت باشد، از `persian_exact_analyzer` استفاده کن:

```json
{
  "query": {
    "match_phrase": {
      "content.exact": "از دست دادن"
    }
  }
}
```

**بررسی اینکه کلمه‌ای stop word است:**
```json
POST /my_index/_analyze
{
  "analyzer": "persian_custom_analyzer",
  "text": "از دست دادن سهام"
}
```

اگر `از` و `دست` حذف شدند اما عبارت برای تو مهم است، یک analyzer بدون stop word برای آن فیلد تعریف کن.

---

## ۲۰. Custom Scoring

### روش A — Function Score (توصیه‌شده)

ترکیب BM25 با freshness، content_score، و page_rank:

```json
{
  "query": {
    "function_score": {
      "query": {
        "bool": {
          "must": [{ "match": { "all_text": "هوش مصنوعی" } }],
          "filter": [
            { "term": { "language": "fa" } },
            { "term": { "is_duplicate": false } },
            { "term": { "skip_indexing": false } },
            { "range": { "content_score": { "gte": 30 } } }
          ]
        }
      },
      "functions": [
        {
          "gauss": {
            "fetched_at": {
              "origin": "now",
              "scale": "7d",
              "offset": "1d",
              "decay": 0.5
            }
          },
          "weight": 2.0
        },
        {
          "field_value_factor": {
            "field": "content_score",
            "factor": 0.01,
            "modifier": "log1p",
            "missing": 0
          },
          "weight": 1.5
        },
        {
          "field_value_factor": {
            "field": "page_rank",
            "factor": 1.0,
            "modifier": "log1p",
            "missing": 0
          },
          "weight": 1.0
        }
      ],
      "score_mode": "sum",
      "boost_mode": "multiply"
    }
  }
}
```

**توضیح پارامترها:**

| پارامتر | توضیح |
|---|---|
| `gauss.scale: "7d"` | در ۷ روز، امتیاز به ۰.۵ می‌رسد |
| `gauss.offset: "1d"` | محتوای ۱ روز اخیر پنالتی نمی‌گیرد |
| `modifier: log1p` | از explosion مقادیر بزرگ جلوگیری می‌کند |
| `score_mode: sum` | functions با هم جمع می‌شوند |
| `boost_mode: multiply` | BM25 × function_sum |

### روش B — Script Score (کنترل کامل)

```json
{
  "query": {
    "script_score": {
      "query": { "match": { "all_text": "اقتصاد" } },
      "script": {
        "source": """
          double bm25 = _score;
          double cs = doc['content_score'].size() > 0
            ? doc['content_score'].value : 0;
          double age_days = (System.currentTimeMillis()
            - doc['fetched_at'].value.toInstant().toEpochMilli()) / 86400000.0;
          double freshness = Math.max(0.0, 1.0 - age_days / 30.0);
          return bm25 * (1.0 + 0.01 * cs + 0.3 * freshness);
        """,
        "lang": "painless"
      }
    }
  }
}
```

---

## Query نهایی — همه قابلیت‌ها با هم

```json
{
  "query": {
    "function_score": {
      "query": {
        "bool": {
          "must": [
            {
              "multi_match": {
                "query": "هوش مصنوعی در پزشکی",
                "type": "best_fields",
                "fields": ["title^5", "title.exact^4", "keywords.text^3", "content^1"],
                "tie_breaker": 0.3,
                "fuzziness": "AUTO",
                "prefix_length": 2
              }
            }
          ],
          "should": [
            {
              "match_phrase": {
                "title.exact": {
                  "query": "هوش مصنوعی در پزشکی",
                  "boost": 3.0,
                  "slop": 1
                }
              }
            }
          ],
          "filter": [
            { "term":  { "language": "fa" } },
            { "term":  { "is_duplicate": false } },
            { "term":  { "skip_indexing": false } },
            { "range": { "content_score": { "gte": 30 } } }
          ]
        }
      },
      "functions": [
        {
          "gauss": {
            "fetched_at": {
              "origin": "now",
              "scale": "7d",
              "offset": "1d",
              "decay": 0.5
            }
          },
          "weight": 2.0
        },
        {
          "field_value_factor": {
            "field": "content_score",
            "factor": 0.01,
            "modifier": "log1p",
            "missing": 0
          },
          "weight": 1.5
        }
      ],
      "score_mode": "sum",
      "boost_mode": "multiply"
    }
  },

  "highlight": {
    "type": "unified",
    "fields": {
      "title": {
        "number_of_fragments": 0,
        "pre_tags": ["<mark>"],
        "post_tags": ["</mark>"]
      },
      "content": {
        "number_of_fragments": 3,
        "fragment_size": 150,
        "no_match_size": 100,
        "pre_tags": ["<mark>"],
        "post_tags": ["</mark>"]
      }
    }
  },

  "aggs": {
    "by_domain":   { "terms": { "field": "domain", "size": 10 } },
    "by_category": { "terms": { "field": "source_category", "size": 20 } },
    "by_date": {
      "date_histogram": {
        "field": "fetched_at",
        "calendar_interval": "day",
        "time_zone": "+03:30"
      }
    },
    "score_ranges": {
      "range": {
        "field": "content_score",
        "ranges": [
          { "key": "پایین",  "from": 0,  "to": 40 },
          { "key": "متوسط", "from": 40, "to": 70 },
          { "key": "بالا",  "from": 70, "to": 100 }
        ]
      }
    }
  },

  "suggest": {
    "phrase_correction": {
      "text": "هوش مصنوی در پزشکی",
      "phrase": {
        "field": "title.shingle",
        "gram_size": 3,
        "direct_generator": [
          { "field": "title.shingle", "suggest_mode": "always", "max_edits": 2 }
        ],
        "highlight": { "pre_tag": "<em>", "post_tag": "</em>" }
      }
    },
    "autocomplete_dropdown": {
      "prefix": "هوش مص",
      "completion": {
        "field": "title_suggest",
        "size": 5,
        "skip_duplicates": true,
        "fuzzy": { "fuzziness": 1 }
      }
    }
  },

  "sort": [
    { "_score": { "order": "desc" } },
    { "fetched_at": { "order": "desc" } }
  ],

  "from": 0,
  "size": 10
}
```

---

## چک‌لیست راه‌اندازی

```
☐ فایل persian_synonyms.txt در همه نودها قرار دارد
☐ ایندکس با mapping.json ساخته شده
☐ analyzer‌ها با _analyze تست شده‌اند
☐ BM25 روی داده واقعی tuned شده
☐ CI/CD برای deploy synonyms وجود دارد
☐ Pagination با search_after پیاده‌سازی شده
☐ filter context از query context جدا شده
☐ Wildcard با leading * ممنوع است
```
