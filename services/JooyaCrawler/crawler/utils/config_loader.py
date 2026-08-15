import os
from typing import Any, Dict, Optional

import yaml

from pydantic_settings import BaseSettings, SettingsConfigDict

from crawler.utils.env_loader import load_environment
from loguru import logger


DEFAULT_USER_AGENT = "JooyaBot/1.0"


class Config(BaseSettings):
    rate_limit_url: str
    postgres_url: str
    mongo_url: str
    mongo_db: Optional[str] = None
    crawl_delay_default: float = 2.5
    crawler_workers: int = 5
    request_timeout: int = 10
    crawler_user_agent: str = DEFAULT_USER_AGENT
    max_depth: Optional[int] = None
    max_pages: Optional[int] = None
    queue_pool_min_size: int = 1
    queue_pool_max_size: int = 10
    use_ml_block_ranker: bool = False
    ml_threshold: float = 0.55
    ml_model_path: Optional[str] = None
    inference_backend: str = "auto"
    device_preference: str = "auto"
    enable_cuda: bool = True
    ensemble_heuristic_weight: float = 0.45
    ensemble_ml_weight: float = 0.55
    inference_mode: str = "cpu"
    inference_max_concurrency: int = 1
    cuda_visible_devices: Optional[str] = None
    language_purity_min_confidence: float = 0.35
    language_policy_mode: str = "downgrade"
    near_dup_threshold: float = 0.92
    lag_soft_limit: int = 200
    lag_hard_limit: int = 1000
    lag_failsafe_limit: int = 3000
    backpressure_soft_sleep_seconds: float = 0.5
    backpressure_hard_sleep_seconds: float = 2.0
    backpressure_failsafe_sleep_seconds: float = 5.0
    domain_rate_limit_default_delay_seconds: float = 1.0
    domain_rate_limit_max_concurrency: int = 3
    queue_production_completion_ratio: float = 0.5

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    log_level: str = "INFO"


def _load_yaml_config() -> Dict[str, Any]:
    config_path = os.path.join(os.path.dirname(__file__), "../config/config.yaml")
    if not os.path.exists(config_path):
        return {}

    with open(config_path, "r") as f:
        return yaml.safe_load(f) or {}


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def load_config() -> Config:
    load_environment()
    file_data = _load_yaml_config()
    crawler_settings: Dict[str, Any] = file_data.get("crawler") or {}

    # خواندن از environment
    redis_url = os.getenv("REDIS_URL", "redis://localhost:6379")
    postgres_url = os.getenv("POSTGRES_URL", "postgresql://localhost:5432/db")
    mongo_url = os.getenv("MONGO_URI") or os.getenv("MONGO_URL") or "mongodb://localhost:27017"
    mongo_db = os.getenv("MONGO_DB") or crawler_settings.get("mongo_db")

    # User-agent precedence: env -> config file -> default
    user_agent = os.getenv("CRAWLER_USER_AGENT")
    if not user_agent:
        user_agent = crawler_settings.get("user_agent")
    if not user_agent:
        user_agent = DEFAULT_USER_AGENT

    max_depth_env = os.getenv("MAX_DEPTH")
    max_pages_env = os.getenv("MAX_PAGES")

    max_depth = crawler_settings.get("max_depth")
    max_pages = crawler_settings.get("max_pages")
    queue_pool_min_size = crawler_settings.get("queue_pool_min_size", 1)
    queue_pool_max_size = crawler_settings.get("queue_pool_max_size", 10)

    if max_depth_env is not None:
        try:
            max_depth = int(max_depth_env)
        except ValueError:
            logger.warning(
                f"Ignoring invalid MAX_DEPTH value '{max_depth_env}'; proceeding without limit."
            )
            max_depth = None

    if max_pages_env is not None:
        try:
            max_pages = int(max_pages_env)
        except ValueError:
            logger.warning(
                f"Ignoring invalid MAX_PAGES value '{max_pages_env}'; proceeding without limit."
            )
            max_pages = None

    queue_pool_min_env = os.getenv("QUEUE_POOL_MIN_SIZE")
    if queue_pool_min_env is not None:
        try:
            queue_pool_min_size = int(queue_pool_min_env)
        except ValueError:
            logger.warning(
                f"Ignoring invalid QUEUE_POOL_MIN_SIZE value '{queue_pool_min_env}'; using config/default value."
            )

    queue_pool_max_env = os.getenv("QUEUE_POOL_MAX_SIZE")
    if queue_pool_max_env is not None:
        try:
            queue_pool_max_size = int(queue_pool_max_env)
        except ValueError:
            logger.warning(
                f"Ignoring invalid QUEUE_POOL_MAX_SIZE value '{queue_pool_max_env}'; using config/default value."
            )

    if not isinstance(queue_pool_min_size, int) or queue_pool_min_size < 1:
        logger.warning(
            f"Invalid queue_pool_min_size='{queue_pool_min_size}', forcing value to 1."
        )
        queue_pool_min_size = 1

    if not isinstance(queue_pool_max_size, int) or queue_pool_max_size < 1:
        logger.warning(
            f"Invalid queue_pool_max_size='{queue_pool_max_size}', forcing value to 10."
        )
        queue_pool_max_size = 10

    if queue_pool_max_size < queue_pool_min_size:
        logger.warning(
            "queue_pool_max_size is smaller than queue_pool_min_size; aligning max size with min size."
        )
        queue_pool_max_size = queue_pool_min_size

    crawl_delay_default = crawler_settings.get("crawl_delay_default") or 2.5

    use_ml_block_ranker = crawler_settings.get("use_ml_block_ranker", False)
    if os.getenv("USE_ML_BLOCK_RANKER") is not None:
        use_ml_block_ranker = os.getenv("USE_ML_BLOCK_RANKER", "false").lower() in {
            "1",
            "true",
            "yes",
            "on",
        }

    ml_threshold = crawler_settings.get("ml_threshold", 0.55)
    ml_threshold_env = os.getenv("ML_THRESHOLD")
    if ml_threshold_env is not None:
        try:
            ml_threshold = float(ml_threshold_env)
        except ValueError:
            logger.warning(
                f"Ignoring invalid ML_THRESHOLD value '{ml_threshold_env}'; using config/default threshold."
            )

    ml_model_path = os.getenv("ML_MODEL_PATH") or crawler_settings.get("ml_model_path")
    inference_backend = (
        os.getenv("INFERENCE_BACKEND")
        or crawler_settings.get("inference_backend")
        or os.getenv("ML_MODEL_TYPE")
        or "auto"
    ).strip().lower()
    device_preference = (
        os.getenv("DEVICE_PREFERENCE")
        or crawler_settings.get("device_preference")
        or os.getenv("ML_DEVICE_PREFERENCE")
        or "auto"
    ).strip().lower()
    enable_cuda = _env_bool(
        "ENABLE_CUDA",
        bool(crawler_settings.get("enable_cuda", _env_bool("ML_ENABLE_CUDA", True))),
    )

    ensemble_heuristic_weight = crawler_settings.get("ensemble_heuristic_weight", 0.45)
    ensemble_ml_weight = crawler_settings.get("ensemble_ml_weight", 0.55)

    ensemble_heuristic_weight_env = os.getenv("ENSEMBLE_HEURISTIC_WEIGHT")
    ensemble_ml_weight_env = os.getenv("ENSEMBLE_ML_WEIGHT")

    if ensemble_heuristic_weight_env is not None:
        try:
            ensemble_heuristic_weight = float(ensemble_heuristic_weight_env)
        except ValueError:
            logger.warning(
                f"Ignoring invalid ENSEMBLE_HEURISTIC_WEIGHT value '{ensemble_heuristic_weight_env}'; using config/default value."
            )

    if ensemble_ml_weight_env is not None:
        try:
            ensemble_ml_weight = float(ensemble_ml_weight_env)
        except ValueError:
            logger.warning(
                f"Ignoring invalid ENSEMBLE_ML_WEIGHT value '{ensemble_ml_weight_env}'; using config/default value."
            )

    if ensemble_heuristic_weight < 0:
        logger.warning("ensemble_heuristic_weight is negative; clamping to 0.0")
        ensemble_heuristic_weight = 0.0

    if ensemble_ml_weight < 0:
        logger.warning("ensemble_ml_weight is negative; clamping to 0.0")
        ensemble_ml_weight = 0.0

    if ensemble_heuristic_weight == 0 and ensemble_ml_weight == 0:
        logger.warning("Both ensemble weights are zero; resetting to defaults (0.45/0.55).")
        ensemble_heuristic_weight = 0.45
        ensemble_ml_weight = 0.55

    inference_mode = (
        os.getenv("INFERENCE_MODE")
        or crawler_settings.get("inference_mode")
        or "cpu"
    ).strip().lower()
    if inference_mode not in {"cpu", "gpu"}:
        logger.warning(
            f"Invalid INFERENCE_MODE='{inference_mode}', falling back to 'cpu'."
        )
        inference_mode = "cpu"

    inference_max_concurrency = crawler_settings.get("inference_max_concurrency", 1)
    inference_max_concurrency_env = os.getenv("INFERENCE_MAX_CONCURRENCY")
    if inference_max_concurrency_env is not None:
        try:
            inference_max_concurrency = int(inference_max_concurrency_env)
        except ValueError:
            logger.warning(
                f"Ignoring invalid INFERENCE_MAX_CONCURRENCY value '{inference_max_concurrency_env}'; using config/default value."
            )

    if not isinstance(inference_max_concurrency, int) or inference_max_concurrency < 1:
        logger.warning(
            f"Invalid inference_max_concurrency='{inference_max_concurrency}', forcing value to 1."
        )
        inference_max_concurrency = 1

    cuda_visible_devices = (
        os.getenv("CUDA_VISIBLE_DEVICES")
        or crawler_settings.get("cuda_visible_devices")
    )

    language_purity_min_confidence = crawler_settings.get("language_purity_min_confidence", 0.35)
    language_purity_min_confidence_env = os.getenv("LANGUAGE_PURITY_MIN_CONFIDENCE")
    if language_purity_min_confidence_env is not None:
        try:
            language_purity_min_confidence = float(language_purity_min_confidence_env)
        except ValueError:
            logger.warning(
                f"Ignoring invalid LANGUAGE_PURITY_MIN_CONFIDENCE value '{language_purity_min_confidence_env}'; using config/default threshold."
            )

    language_policy_mode = (
        os.getenv("LANGUAGE_POLICY_MODE")
        or crawler_settings.get("language_policy_mode")
        or "downgrade"
    ).strip().lower()

    near_dup_threshold = crawler_settings.get("near_dup_threshold", 0.92)

    lag_soft_limit = int(crawler_settings.get("lag_soft_limit", 200))
    lag_hard_limit = int(crawler_settings.get("lag_hard_limit", 1000))
    lag_failsafe_limit = int(crawler_settings.get("lag_failsafe_limit", 3000))
    backpressure_soft_sleep_seconds = float(crawler_settings.get("backpressure_soft_sleep_seconds", 0.5))
    backpressure_hard_sleep_seconds = float(crawler_settings.get("backpressure_hard_sleep_seconds", 2.0))
    backpressure_failsafe_sleep_seconds = float(crawler_settings.get("backpressure_failsafe_sleep_seconds", 5.0))

    lag_soft_limit = int(os.getenv("LAG_SOFT_LIMIT", lag_soft_limit))
    lag_hard_limit = int(os.getenv("LAG_HARD_LIMIT", lag_hard_limit))
    lag_failsafe_limit = int(os.getenv("LAG_FAILSAFE_LIMIT", lag_failsafe_limit))
    backpressure_soft_sleep_seconds = float(os.getenv("BACKPRESSURE_SOFT_SLEEP_SECONDS", backpressure_soft_sleep_seconds))
    backpressure_hard_sleep_seconds = float(os.getenv("BACKPRESSURE_HARD_SLEEP_SECONDS", backpressure_hard_sleep_seconds))
    backpressure_failsafe_sleep_seconds = float(os.getenv("BACKPRESSURE_FAILSAFE_SLEEP_SECONDS", backpressure_failsafe_sleep_seconds))

    domain_rate_limit_default_delay_seconds = float(os.getenv(
        "DOMAIN_RATE_LIMIT_DEFAULT_DELAY_SECONDS",
        crawler_settings.get("domain_rate_limit_default_delay_seconds", 1.0),
    ))
    domain_rate_limit_max_concurrency = int(os.getenv(
        "DOMAIN_RATE_LIMIT_MAX_CONCURRENCY",
        crawler_settings.get("domain_rate_limit_max_concurrency", 3),
    ))
    queue_production_completion_ratio = float(os.getenv(
        "QUEUE_PRODUCTION_COMPLETION_RATIO",
        crawler_settings.get("queue_production_completion_ratio", 0.5),
    ))

    lag_soft_limit = max(1, lag_soft_limit)
    lag_hard_limit = max(lag_soft_limit + 1, lag_hard_limit)
    lag_failsafe_limit = max(lag_hard_limit + 1, lag_failsafe_limit)
    backpressure_soft_sleep_seconds = max(0.0, backpressure_soft_sleep_seconds)
    backpressure_hard_sleep_seconds = max(backpressure_soft_sleep_seconds, backpressure_hard_sleep_seconds)
    backpressure_failsafe_sleep_seconds = max(backpressure_hard_sleep_seconds, backpressure_failsafe_sleep_seconds)
    domain_rate_limit_default_delay_seconds = max(0.1, domain_rate_limit_default_delay_seconds)
    domain_rate_limit_max_concurrency = max(1, domain_rate_limit_max_concurrency)
    queue_production_completion_ratio = max(0.0, min(1.0, queue_production_completion_ratio))
    near_dup_threshold_env = os.getenv("NEAR_DUP_THRESHOLD")
    if near_dup_threshold_env is not None:
        try:
            near_dup_threshold = float(near_dup_threshold_env)
        except ValueError:
            logger.warning(
                f"Ignoring invalid NEAR_DUP_THRESHOLD value '{near_dup_threshold_env}'; using config/default threshold."
            )

    return Config(
        redis_url=redis_url,
        postgres_url=postgres_url,
        mongo_url=mongo_url,
        mongo_db=mongo_db,
        crawler_user_agent=user_agent,
        max_depth=max_depth,
        max_pages=max_pages,
        queue_pool_min_size=queue_pool_min_size,
        queue_pool_max_size=queue_pool_max_size,
        crawl_delay_default=crawl_delay_default,
        use_ml_block_ranker=use_ml_block_ranker,
        ml_threshold=ml_threshold,
        ml_model_path=ml_model_path,
        inference_backend=inference_backend,
        device_preference=device_preference,
        enable_cuda=enable_cuda,
        ensemble_heuristic_weight=ensemble_heuristic_weight,
        ensemble_ml_weight=ensemble_ml_weight,
        inference_mode=inference_mode,
        inference_max_concurrency=inference_max_concurrency,
        cuda_visible_devices=cuda_visible_devices,
        language_purity_min_confidence=max(0.0, min(1.0, language_purity_min_confidence)),
        language_policy_mode=language_policy_mode,
        near_dup_threshold=max(0.0, min(1.0, near_dup_threshold)),
        lag_soft_limit=lag_soft_limit,
        lag_hard_limit=lag_hard_limit,
        lag_failsafe_limit=lag_failsafe_limit,
        backpressure_soft_sleep_seconds=backpressure_soft_sleep_seconds,
        backpressure_hard_sleep_seconds=backpressure_hard_sleep_seconds,
        backpressure_failsafe_sleep_seconds=backpressure_failsafe_sleep_seconds,
        domain_rate_limit_default_delay_seconds=domain_rate_limit_default_delay_seconds,
        domain_rate_limit_max_concurrency=domain_rate_limit_max_concurrency,
        queue_production_completion_ratio=queue_production_completion_ratio,
        **{k: v for k, v in file_data.items() if k != "crawler"},
    )


def get_crawler_user_agent() -> str:
    """Return the configured crawler user-agent string."""
    config = load_config()
    return config.crawler_user_agent
