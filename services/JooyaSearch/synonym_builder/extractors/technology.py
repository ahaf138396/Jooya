"""
extractors/technology.py — اصطلاحات فناوري (اولويت ⭐⭐⭐⭐⭐)
==============================================================
واژگان فناوري از دو منبع بارگذاري مي‌شوند:
  1. فايل‌هاي JSON در data/technology/
  2. فهرست تعبيه‌شده در اين فايل (built-in)

هر دوي اينها با هم ادغام مي‌شوند.
فايل JSON بيروني، فهرست built-in را override نمي‌کند؛ به آن اضافه مي‌شود.
"""
from __future__ import annotations

from pathlib import Path
from typing import List

from config import TECHNOLOGY_DIR
from extractors import BaseExtractor
from loaders import discover_files, safe_load_json
from models import SynonymGroup
from normalize import normalize_word
from utils.logger import get_logger

logger = get_logger(__name__)


# ── Built-in technology synonym groups ───────────────────────────────────────
# هر tuple يک گروه مترادف است

_BUILTIN_GROUPS: list[tuple[str, ...]] = [
    # ── سخت‌افزار ──────────────────────────────────────────────────────────────
    ("رایانه", "کامپیوتر", "ماشین حساب الکترونیکی"),
    ("رایانهٔ رومیزی", "رایانه‌ی رومیزی", "دسکتاپ", "کامپیوتر رومیزی"),
    ("رایانهٔ کیفی", "لپ‌تاپ", "نوت‌بوک", "کامپیوتر قابل‌حمل"),
    ("گوشی هوشمند", "تلفن هوشمند", "اسمارت‌فون", "موبایل"),
    ("تبلت", "رایانهٔ لوحی", "آی‌پد"),
    ("پردازنده", "سی‌پی‌یو", "پردازنده‌ی مرکزی", "CPU"),
    ("حافظهٔ اصلی", "RAM", "رم", "حافظهٔ دسترسی تصادفی"),
    ("دیسک سخت", "هارد دیسک", "هارد", "درایو سخت"),
    ("حافظهٔ فلش", "فلش", "USB", "فلش‌درایو", "درایو USB"),
    ("صفحه‌نمایش", "مانیتور", "نمایشگر", "صفحه"),
    ("صفحه‌کلید", "کیبورد"),
    ("ماوس", "موشک‌وارهٔ رایانه‌ای"),
    ("چاپگر", "پرینتر"),
    ("اسکنر", "پویشگر"),
    ("روتر", "مسیریاب", "مسیرياب شبکه"),
    ("سوئیچ", "کلیدگر شبکه"),
    ("سرور", "کارگزار", "میزبان"),
    # ── نرم‌افزار ──────────────────────────────────────────────────────────────
    ("نرم‌افزار", "برنامه", "اپلیکیشن", "اپ", "نرم افزار"),
    ("سیستم‌عامل", "OS", "سیستم بهره‌برداری"),
    ("مرورگر", "مرورگر وب", "browser", "وب‌گرد"),
    ("موتور جستجو", "جستجوگر"),
    ("پایگاه داده", "بانک اطلاعاتی", "دیتابیس"),
    ("واسط کاربری", "رابط کاربری", "UI", "رابط"),
    ("واسط کاربری گرافیکی", "GUI", "محیط گرافیکی"),
    ("درایور", "راه‌انداز", "راه‌انداز دستگاه"),
    ("فایروال", "دیوار آتش", "ديواره‌ی آتش"),
    ("آنتی‌ویروس", "ضدویروس", "ضد بدافزار"),
    ("کدنویسی", "برنامه‌نویسی", "کدگذاری"),
    ("کامپایلر", "مترجم برنامه", "گردآورنده"),
    ("مفسر", "interpreter"),
    ("کتابخانه", "library", "ماژول"),
    ("API", "واسط برنامه‌نویسی کاربردی", "رابط برنامه‌نویسی"),
    ("چارچوب", "فریم‌ورک", "قالب توسعه"),
    ("محیط توسعه‌ی یکپارچه", "IDE"),
    # ── شبکه / اینترنت ────────────────────────────────────────────────────────
    ("اینترنت", "شبکه‌ی جهانی اینترنت", "شبکه‌ی جهان‌گستر"),
    ("وب", "وب جهانی", "شبکه‌ی جهانی وب", "WWW"),
    ("شبکه", "network", "شبکه‌ی رایانه‌ای"),
    ("وب‌سایت", "تارنما", "پایگاه اینترنتی", "سایت"),
    ("صفحه‌ی وب", "وب‌پیج", "webpage"),
    ("پیوند", "لینک", "link", "پیوند وب"),
    ("پهنای باند", "bandwidth", "ظرفیت انتقال"),
    ("پروتکل", "قرارداد ارتباطی"),
    ("آدرس IP", "نشانی اینترنتی", "IP address"),
    ("DNS", "سیستم نام دامنه", "سامانه‌ی نام‌گذاری حوزه"),
    ("VPN", "شبکه‌ی خصوصی مجازی"),
    ("پهنای باند", "bandwidth"),
    ("ابر رایانش", "رایانش ابری", "cloud computing", "فناوری ابری"),
    ("دادهٔ بزرگ", "کلان‌داده", "big data"),
    # ── هوش مصنوعی ────────────────────────────────────────────────────────────
    ("هوش مصنوعی", "هوش ماشینی", "AI", "هوش مصنوعی"),
    ("یادگیری ماشین", "machine learning", "ML"),
    ("یادگیری عمیق", "deep learning", "شبکه‌ی عصبی عمیق"),
    ("شبکه‌ی عصبی", "neural network", "شبکه عصبی مصنوعی"),
    ("پردازش زبان طبیعی", "NLP", "فهم زبان طبیعی"),
    ("مدل زبانی بزرگ", "LLM", "مدل زبانی"),
    ("ربات‌گفتگو", "چت‌بات", "chatbot", "دستیار گفتگو"),
    # ── امنیت ─────────────────────────────────────────────────────────────────
    ("امنیت سایبری", "امنیت اطلاعات", "cybersecurity", "امنیت دیجیتال"),
    ("رمزگذاری", "رمزنگاری", "encryption"),
    ("رمزگشایی", "decryption"),
    ("احراز هویت", "تأیید هویت", "authentication"),
    ("گواهینامه‌ی دیجیتال", "گواهی دیجیتال", "certificate"),
    ("بدافزار", "نرم‌افزار مخرب", "malware"),
    ("ویروس رایانه‌ای", "ویروس", "virus"),
    # ── توسعه ─────────────────────────────────────────────────────────────────
    ("توسعه‌ی نرم‌افزار", "مهندسی نرم‌افزار", "software engineering"),
    ("متدولوژی چابک", "توسعه‌ی چابک", "Agile"),
    ("کنترل نسخه", "version control", "مدیریت نسخه"),
    ("مخزن کد", "repository", "ریپازیتوری"),
    ("استقرار", "deployment", "راه‌اندازی"),
    ("کانتینر", "container", "محفظه‌ی نرم‌افزاری"),
    ("اتوماسیون", "خودکارسازی", "automation"),
    # ── دستگاه‌های هوشمند ────────────────────────────────────────────────────
    ("اینترنت اشیا", "IoT", "اینترنت چیزها"),
    ("خانه‌ی هوشمند", "خانه‌ی اتوماتیک", "smart home"),
    ("ساعت هوشمند", "smartwatch", "ساعت‌مچی هوشمند"),
    # ── رسانه / محتوا ─────────────────────────────────────────────────────────
    ("رسانه‌ی اجتماعی", "شبکه‌ی اجتماعی", "social media"),
    ("پادکست", "podcast", "رادیو اینترنتی"),
    ("ویدئو", "فیلم دیجیتال", "video"),
    ("پخش زنده", "livestream", "پخش آنلاین زنده"),
    ("دانلود", "بارگیری"),
    ("آپلود", "بارگذاری"),
]


def _load_external(data_dir: Path) -> List[SynonymGroup]:
    """Load groups from JSON files in *data_dir*."""
    groups: List[SynonymGroup] = []
    for path in discover_files(data_dir, (".json",)):
        data = safe_load_json(path)
        if not data:
            continue
        items = data if isinstance(data, list) else data.get("groups", [])
        for item in items:
            if isinstance(item, dict):
                raw = item.get("words", [])
                p   = int(item.get("priority", 5))
            elif isinstance(item, list):
                raw = item
                p   = 5
            else:
                continue
            words = [normalize_word(w) for w in raw if w]
            words = [w for w in words if w]
            if len(words) >= 2:
                groups.append(SynonymGroup(words=set(words), priority=p))
        logger.debug(f"[Technology] {path.name} → {len(groups)} گروه")
    return groups


class TechnologyExtractor(BaseExtractor):
    """Extracts technology synonym groups from built-in list + JSON files."""

    source_name = "technology"
    priority    = 5

    def __init__(self, data_dir: Path = TECHNOLOGY_DIR) -> None:
        self.data_dir = data_dir

    def extract(self) -> List[SynonymGroup]:
        all_groups: List[SynonymGroup] = []

        # ── Built-in ──────────────────────────────────────────────────────────
        for raw_tuple in _BUILTIN_GROUPS:
            words = [normalize_word(w) for w in raw_tuple if w]
            words = list(dict.fromkeys(w for w in words if w))
            if len(words) >= 2:
                all_groups.append(self._make_group(words))

        logger.debug(f"[Technology] built-in: {len(all_groups)} گروه")

        # ── External JSON files ───────────────────────────────────────────────
        if self.data_dir.exists():
            ext = _load_external(self.data_dir)
            for g in ext:
                g.sources  = {"technology"}
                g.priority = self.priority
            all_groups.extend(ext)

        logger.info(f"[Technology] مجموع: {len(all_groups)} گروه")
        return all_groups
