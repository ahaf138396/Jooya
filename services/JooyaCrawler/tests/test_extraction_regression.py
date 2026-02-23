import json

from crawler.parsing.html_extractor import process_page_sync
from crawler.parsing.quality_adapter import build_quality_features


def test_extraction_regression_quality_baseline(monkeypatch, tmp_path):
    block_model = tmp_path / "block_model.json"
    block_model.write_text(
        json.dumps(
            {
                "model_type": "logistic_regression",
                "intercept": -3.0,
                "weights": {
                    "tag_prior": 4.0,
                    "text_length": 0.003,
                    "link_ratio": -3.0,
                },
            }
        ),
        encoding="utf-8",
    )

    sentence_model = tmp_path / "sentence_model.json"
    sentence_model.write_text(
        json.dumps(
            {
                "model_type": "logistic_regression",
                "intercept": -1.5,
                "weights": {
                    "noisy_word_ratio": 8.0,
                    "link_ratio": 6.0,
                    "repetition_ratio": 3.0,
                },
            }
        ),
        encoding="utf-8",
    )

    html = """
    <html><body>
      <header><p>اشتراک ویژه</p></header>
      <article>
        <h1>گزارش بازار ارز</h1>
        <p>بانک مرکزی در تازه‌ترین گزارش خود اعلام کرد روند تورم ماهانه نسبت به فصل قبل کاهش داشته است.</p>
        <p>کارشناسان اقتصادی معتقدند سیاست‌های جدید ارزی می‌تواند ثبات بیشتری در بازار ایجاد کند.</p>
        <p>برای خرید اشتراک ویژه همین حالا روی لینک https://ads.example.com کلیک کنید.</p>
      </article>
      <footer><p>مطالب مرتبط</p></footer>
    </body></html>
    """

    monkeypatch.setenv("USE_ML_BLOCK_RANKER", "true")
    monkeypatch.setenv("ML_MODEL_PATH", str(block_model))
    monkeypatch.setenv("ML_MODEL_TYPE", "logistic_json")
    monkeypatch.setenv("ML_THRESHOLD", "0.55")
    monkeypatch.setenv("USE_ML_SENTENCE_RANKER", "true")
    monkeypatch.setenv("SENTENCE_ML_MODEL_PATH", str(sentence_model))
    monkeypatch.setenv("SENTENCE_ML_THRESHOLD", "0.6")

    result = process_page_sync(html=html, base_url="https://example.com/news/1")
    features = build_quality_features(result, url="https://example.com/news/1")

    assert "گزارش بازار ارز" in result.text
    assert "ثبات بیشتری" in result.text
    assert "خرید اشتراک ویژه" not in result.text

    assert features["text_html_ratio"] >= 0.18
    assert features["sentence_drop_rate"] <= 0.45
    assert features["quality_confidence"] >= 0.45
    assert features["ml_fallback_rate"] == 0.0
