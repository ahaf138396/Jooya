import { createContext, ReactNode, useContext, useEffect, useMemo, useState } from "react";

type Locale = "fa" | "en";

type Dictionary = Record<string, string>;

const dictionaries: Record<Locale, Dictionary> = {
  fa: {
    appTitle: "جُویا رادار",
    appSubtitle: "داشبورد عملیاتی",
    headerTitle: "داشبورد مدیریت جویارادار",
    admin: "مدیریت",
    online: "آنلاین",
    loginTitle: "ورود به پنل",
    loginHint: "برای دسترسی به ماژول‌های مدیریتی وارد شوید",
    username: "نام کاربری",
    password: "رمز عبور",
    currentPassword: "رمز فعلی",
    newPassword: "رمز جدید",
    passwordChangeTitle: "تغییر رمز اولیه",
    passwordChangeHint: "برای ادامه، رمز اولیه را به رمزی با حداقل ۸ نویسه شامل حروف بزرگ و کوچک، عدد و نماد تغییر دهید.",
    changePassword: "تغییر رمز",
    passwordChangeSuccess: "رمز تغییر کرد؛ با رمز جدید دوباره وارد شوید.",
    passwordChangeFailed: "تغییر رمز انجام نشد",
    login: "ورود",
    logout: "خروج",
    loginFailed: "ورود ناموفق بود",
    restoringSession: "در حال بازیابی نشست...",
    language: "زبان",
    selectPage: "برای مشاهده محتوا یک صفحه انتخاب کنید.",
    analysis: "تحلیل وب‌سایت",
    overview: "نمای کلی",
    sources: "منابع",
    sourceDetail: "جزئیات منبع",
    stats: "آمار",
    discovery: "اکتشاف",
    frontier: "فرانتیر",
    scheduler: "زمان‌بند",
    urlInspector: "بازرس URL",
    health: "سلامت",
  },
  en: {
    appTitle: "Jooya Radar",
    appSubtitle: "Production dashboard",
    headerTitle: "Jooya Radar Admin Dashboard",
    admin: "Admin",
    online: "Online",
    loginTitle: "Sign in",
    loginHint: "Sign in to access protected modules",
    username: "Username",
    password: "Password",
    currentPassword: "Current password",
    newPassword: "New password",
    passwordChangeTitle: "Change your initial password",
    passwordChangeHint: "Use at least 8 characters with uppercase and lowercase letters, a number, and a symbol.",
    changePassword: "Change password",
    passwordChangeSuccess: "Password changed. Sign in again with your new password.",
    passwordChangeFailed: "Password change failed",
    login: "Login",
    logout: "Logout",
    loginFailed: "Login failed",
    restoringSession: "Restoring session...",
    language: "Language",
    selectPage: "Select a page to view its content.",
    analysis: "Website Analysis",
    overview: "Overview",
    sources: "Sources",
    sourceDetail: "Source Detail",
    stats: "Stats",
    discovery: "Discovery",
    frontier: "Frontier",
    scheduler: "Scheduler",
    urlInspector: "URL Inspector",
    health: "Health",
  },
};

const I18nContext = createContext<{
  locale: Locale;
  setLocale: (locale: Locale) => void;
  t: (key: keyof typeof dictionaries.en) => string;
}>({
  locale: "fa",
  setLocale: () => undefined,
  t: (key) => dictionaries.fa[key],
});

export function I18nProvider({ children }: { children: ReactNode }) {
  const [locale, setLocale] = useState<Locale>((localStorage.getItem("jooya_locale") as Locale) || "fa");

  useEffect(() => {
    localStorage.setItem("jooya_locale", locale);
    document.documentElement.lang = locale;
    document.documentElement.dir = locale === "fa" ? "rtl" : "ltr";
  }, [locale]);

  const value = useMemo(
    () => ({
      locale,
      setLocale,
      t: (key: keyof typeof dictionaries.en) => dictionaries[locale][key] || key,
    }),
    [locale]
  );

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useI18n() {
  return useContext(I18nContext);
}
