import json
import logging

from crawler.parsing.html_extractor import PageProcessor


HTML_SAMPLE = (
    "<html><body><div>تبلیغات ویژه سایت "
    + " ".join(["خبر کوتاه"] * 120)
    + "</div><article><h1>گزارش اصلی</h1><p>این متن محتوای اصلی صفحه است و باید انتخاب شود.</p></article></body></html>"
)


def test_extract_content_falls_back_to_heuristic_when_model_missing(monkeypatch):
    monkeypatch.setenv("USE_ML_BLOCK_RANKER", "true")
    monkeypatch.setenv("ML_MODEL_PATH", "/tmp/does-not-exist-block-model.json")

    p = PageProcessor(HTML_SAMPLE, "https://example.com")
    text = p.extract_content()

    assert "تبلیغات ویژه سایت" in text


def test_extract_content_uses_ml_rerank_when_model_available(monkeypatch, tmp_path):
    model_path = tmp_path / "block_ranker.json"
    model_path.write_text(
        json.dumps(
            {
                "model_type": "logistic_regression",
                "intercept": -4.0,
                "weights": {
                    "tag_prior": 6.0,
                    "text_length": 0.001,
                    "link_ratio": -3.0,
                },
            }
        ),
        encoding="utf-8",
    )

    monkeypatch.setenv("USE_ML_BLOCK_RANKER", "true")
    monkeypatch.setenv("ML_MODEL_PATH", str(model_path))
    monkeypatch.setenv("ML_THRESHOLD", "0.8")

    p = PageProcessor(HTML_SAMPLE, "https://example.com")
    text = p.extract_content()

    assert "گزارش اصلی" in text
    assert "تبلیغات ویژه سایت" not in text


def test_block_ranker_falls_back_to_cpu_when_cuda_unavailable(monkeypatch, tmp_path, caplog):
    model_path = tmp_path / "block_ranker.json"
    model_path.write_text(
        json.dumps(
            {
                "model_type": "logistic_regression",
                "intercept": -1.0,
                "weights": {"tag_prior": 1.0},
            }
        ),
        encoding="utf-8",
    )

    monkeypatch.setenv("USE_ML_BLOCK_RANKER", "true")
    monkeypatch.setenv("ML_MODEL_PATH", str(model_path))
    monkeypatch.setenv("INFERENCE_BACKEND", "logistic_json")
    monkeypatch.setenv("DEVICE_PREFERENCE", "cuda")
    monkeypatch.setenv("ENABLE_CUDA", "true")

    import crawler.parsing.block_ranker as br

    monkeypatch.setattr(br.BlockRanker, "_is_cuda_runtime_available", lambda self: False)

    with caplog.at_level(logging.WARNING, logger="crawler.parsing.block_ranker"):
        p = PageProcessor(HTML_SAMPLE, "https://example.com")

    assert p._block_ranker.is_available is True
    assert p._block_ranker._backend.device == "cpu"
    assert "CUDA runtime is unavailable" in caplog.text


def test_block_ranker_initializes_requested_backend(monkeypatch, tmp_path):
    model_path = tmp_path / "block_ranker.json"
    model_path.write_text(
        json.dumps(
            {
                "model_type": "logistic_regression",
                "intercept": -1.0,
                "weights": {"tag_prior": 1.0},
            }
        ),
        encoding="utf-8",
    )

    monkeypatch.setenv("USE_ML_BLOCK_RANKER", "true")
    monkeypatch.setenv("ML_MODEL_PATH", str(model_path))
    monkeypatch.setenv("INFERENCE_BACKEND", "logistic_json")
    monkeypatch.setenv("DEVICE_PREFERENCE", "cpu")
    monkeypatch.setenv("ENABLE_CUDA", "false")

    p = PageProcessor(HTML_SAMPLE, "https://example.com")

    assert p._block_ranker.is_available is True
    assert p._block_ranker._backend.backend_name == "logistic_json"
    assert p._block_ranker._backend.device == "cpu"


def test_sentence_ranker_removes_promotional_sentences_inside_main_block(monkeypatch, tmp_path):
    sentence_model = tmp_path / "sentence_ranker.json"
    sentence_model.write_text(
        json.dumps(
            {
                "model_type": "logistic_regression",
                "intercept": -2.0,
                "weights": {
                    "noisy_word_ratio": 10.0,
                    "link_ratio": 8.0,
                    "repetition_ratio": 4.0,
                    "sentence_length": -0.01,
                },
            }
        ),
        encoding="utf-8",
    )

    html = """
    <html><body>
      <article>
        <p>این گزارش تحلیلی درباره وضعیت بازار انرژی منتشر شده و شامل جزئیات مهمی برای مخاطب است.</p>
        <p>تبلیغات ویژه: برای خرید اشتراک طلایی همین حالا روی لینک https://ads.example.com کلیک کنید.</p>
        <p>در ادامه متن، نویسنده به روند قیمت‌ها و داده‌های رسمی منتشرشده در هفته گذشته اشاره می‌کند.</p>
      </article>
    </body></html>
    """

    monkeypatch.setenv("USE_ML_SENTENCE_RANKER", "true")
    monkeypatch.setenv("SENTENCE_ML_MODEL_PATH", str(sentence_model))
    monkeypatch.setenv("SENTENCE_ML_THRESHOLD", "0.6")

    p = PageProcessor(html, "https://example.com")
    text = p.extract_content()

    assert "وضعیت بازار انرژی" in text
    assert "روند قیمت‌ها" in text
    assert "تبلیغات ویژه" not in text
    assert "کلیک کنید" not in text


def test_sentence_ranker_fallback_keeps_text_when_model_missing(monkeypatch):
    html = """
    <html><body><article>
      <p>متن اصلی این مقاله برای مخاطب ارزش خبری دارد و باید حفظ شود.</p>
      <p>تبلیغات ویژه: برای خرید اشتراک ویژه همین حالا کلیک کنید.</p>
    </article></body></html>
    """

    monkeypatch.setenv("USE_ML_SENTENCE_RANKER", "true")
    monkeypatch.setenv("SENTENCE_ML_MODEL_PATH", "/tmp/missing-sentence-model.json")

    p = PageProcessor(html, "https://example.com")
    text = p.extract_content()

    assert "تبلیغات ویژه" in text
