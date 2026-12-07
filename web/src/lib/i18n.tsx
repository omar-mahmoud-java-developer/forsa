import { createContext, useContext, useEffect, useState, type ReactNode } from "react";

const en = {
  appTagline: "Your job radar",
  nav_jobs: "Jobs", nav_tracker: "Tracker", nav_cvs: "CV versions", nav_sources: "Sources & runs", nav_settings: "Profile & settings",
  dryRun: "Dry run: nothing is ever sent", live: "Live mode",
  runNow: "Find jobs now", running: "Searching…", lastRun: "Last run",
  search: "Search title, company, text", source: "Source", allSources: "All sources", minScore: "Min score",
  location: "Location", remoteOnly: "Remote only", posted: "Posted", anyTime: "Any time", days: "days",
  tier: "Fit", tierAll: "All", tier_best: "Best", tier_stretch: "Stretch", tier_skip: "Low",
  jobsFound: "jobs", noJobsTitle: "No jobs yet", noJobsBody: "Run a search to fill your radar. Free sources need no account.",
  noMatchTitle: "Nothing matches these filters", noMatchBody: "Lower the minimum score or clear the search.",
  clearFilters: "Clear filters", selectJob: "Pick a job to see why it fits, what is missing, and tailor your CV.",
  scoreBreakdown: "Why this score", f_title: "Title", f_skills: "Skills", f_seniority: "Seniority", f_location: "Location & mode",
  f_recency: "Recency", f_language: "Language",
  have: "You have", missing: "Missing", warnings: "Warnings", alsoOn: "Also on",
  tailor: "Tailor my CV", tailoring: "Tailoring…", tailorHint: "Reorders your own CV for this job. Nothing is invented: every line is checked against your CV.",
  saveTracker: "Save to tracker", saved: "On your tracker", verify: "Still open?", openPosting: "Open posting", hide: "Hide",
  matchPreview: "Match with your CV", required: "Required", preferred: "Nice to have", gapsNote: "Gaps are never added to your CV.",
  st_direct: "proven", st_listed: "listed only", st_gap: "gap",
  factPass: "Factuality check passed", factFail: "Stopped: a line could not be traced to your CV", atsOk: "ATS read-back OK", atsWarn: "ATS read-back warning",
  downloads: "Downloads", cvPdf: "CV (PDF)", cvDocx: "CV (Word)", report: "Match report", diff: "What changed", cover: "Cover letter draft", outreach: "Message draft",
  draftsNote: "Drafts only: Forsa never sends anything. Copy them yourself.",
  description: "Job description", versionsForJob: "CV versions for this job",
  tracker: "Application tracker", trackerHint: "Drag cards, or use the menu on a card. Moving a card never contacts anyone.",
  s_saved: "Saved", s_applied: "Applied", s_viewed: "Viewed", s_interview: "Interview", s_offer: "Offer", s_rejected: "Rejected", s_ghosted: "No reply",
  moveTo: "Move to", notes: "Notes", emptyColumn: "Nothing here", addManual: "Add a job by link", addUrl: "Job link (https://…)", add: "Add",
  replyRate: "Reply rate", interviewRate: "Interview rate", sent: "Sent",
  cvs: "CV versions", cvsHint: "Which CV went where. Mark a version as sent when you use it.", noCvsTitle: "No tailored CVs yet", noCvsBody: "Open a job and press “Tailor my CV”.",
  markSent: "Sent", job: "Job", version: "Version", date: "Date", match: "Match", ats: "ATS", files: "Files",
  sources: "Sources", sourcesHint: "Free sources need no account. Keys go in the .env file, never in this page.",
  free: "Free", needsKey: "Needs key", paid: "Credit-based", enabled: "On", disabled: "Off", keySet: "key set", keyMissing: "key missing",
  lastResult: "Last result", never: "never run", ok: "OK", failed: "Failed", fix: "Fix", quota: "Quota", runs: "Recent runs", newJobs: "new",
  settings: "Profile & settings", yourCv: "Your CV", uploadCv: "Upload CV (PDF, DOCX, TXT)", reparse: "Upload a new version", cvParsed: "Parsed from your CV",
  searchSettings: "What to look for", titles: "Job titles", locations: "Places", workModes: "Work modes", weights: "Score weights",
  profileFile: "profile.md (your facts and saved answers)", save: "Save", savedOk: "Saved", safety: "Safety switches",
  safetyHint: "Read-only here. They can only be changed by editing config.json yourself.",
  ob_welcome: "Set up your job radar", ob_sub: "Four short steps. Nothing is sent anywhere; everything stays on this computer.",
  ob_step1: "Your CV", ob_step2: "What you want", ob_step3: "Sources", ob_step4: "Finish",
  ob_cvBody: "Upload your CV and Forsa proposes job titles, skills, seniority and places from it. You confirm everything.",
  ob_skipCv: "Skip: use example data", ob_found: "Found in your CV", ob_years: "years", ob_skills: "skills",
  next: "Next", back: "Back", finish: "Finish and find jobs", commaHint: "Separate with commas",
  ob_ai: "AI writing help (optional)", ai_none: "None (free, rules only)", ai_cli: "Claude Code (your subscription)", ai_api: "Anthropic API key",
  errorTitle: "Something went wrong", retry: "Try again", loading: "Loading…",
  theme: "Theme", language: "العربية", remote: "Remote", hybrid: "Hybrid", onsite: "On-site", easyApply: "Easy Apply",
};
type Dict = typeof en;
const ar: Dict = {
  appTagline: "رادار وظائفك",
  nav_jobs: "الوظائف", nav_tracker: "المتابعة", nav_cvs: "نسخ السيرة", nav_sources: "المصادر والتشغيل", nav_settings: "الملف والإعدادات",
  dryRun: "تجربة: لا يُرسَل أي شيء", live: "وضع حقيقي",
  runNow: "ابحث عن وظائف الآن", running: "جارٍ البحث…", lastRun: "آخر تشغيل",
  search: "ابحث في المسمى أو الشركة أو النص", source: "المصدر", allSources: "كل المصادر", minScore: "أقل درجة",
  location: "المكان", remoteOnly: "عن بُعد فقط", posted: "النشر", anyTime: "أي وقت", days: "يوم",
  tier: "الملاءمة", tierAll: "الكل", tier_best: "الأفضل", tier_stretch: "ممكنة", tier_skip: "ضعيفة",
  jobsFound: "وظيفة", noJobsTitle: "لا توجد وظائف بعد", noJobsBody: "شغّل البحث لتملأ الرادار. المصادر المجانية لا تحتاج حساباً.",
  noMatchTitle: "لا شيء يطابق هذه الفلاتر", noMatchBody: "قلّل أقل درجة أو امسح البحث.",
  clearFilters: "مسح الفلاتر", selectJob: "اختر وظيفة لترى لماذا تناسبك وما الذي ينقصك، ثم فصّل سيرتك.",
  scoreBreakdown: "سبب الدرجة", f_title: "المسمى", f_skills: "المهارات", f_seniority: "الخبرة", f_location: "المكان ونوع العمل",
  f_recency: "حداثة الإعلان", f_language: "اللغة",
  have: "لديك", missing: "ينقصك", warnings: "تنبيهات", alsoOn: "موجودة أيضاً على",
  tailor: "فصّل سيرتي لهذه الوظيفة", tailoring: "جارٍ التفصيل…", tailorHint: "يعيد ترتيب سيرتك أنت لهذه الوظيفة. لا يُخترع شيء: كل سطر يُطابَق مع سيرتك.",
  saveTracker: "احفظ في المتابعة", saved: "في قائمة المتابعة", verify: "هل ما زالت متاحة؟", openPosting: "افتح الإعلان", hide: "إخفاء",
  matchPreview: "التطابق مع سيرتك", required: "مطلوب", preferred: "ميزة إضافية", gapsNote: "النواقص لا تُضاف إلى سيرتك أبداً.",
  st_direct: "مُثبت", st_listed: "مذكور فقط", st_gap: "ناقص",
  factPass: "نجح فحص الصدق", factFail: "توقف: سطر لا يمكن إرجاعه إلى سيرتك", atsOk: "قراءة ATS سليمة", atsWarn: "تنبيه في قراءة ATS",
  downloads: "التنزيلات", cvPdf: "السيرة (PDF)", cvDocx: "السيرة (Word)", report: "تقرير التطابق", diff: "ما الذي تغيّر", cover: "مسودة خطاب التقديم", outreach: "مسودة رسالة",
  draftsNote: "مسودات فقط: فرصة لا ترسل أي شيء. انسخها بنفسك.",
  description: "وصف الوظيفة", versionsForJob: "نسخ السيرة لهذه الوظيفة",
  tracker: "متابعة الطلبات", trackerHint: "اسحب البطاقات أو استخدم القائمة في البطاقة. نقل البطاقة لا يتواصل مع أحد.",
  s_saved: "محفوظة", s_applied: "قدّمت", s_viewed: "شوهدت", s_interview: "مقابلة", s_offer: "عرض", s_rejected: "مرفوضة", s_ghosted: "بلا رد",
  moveTo: "انقل إلى", notes: "ملاحظات", emptyColumn: "لا شيء هنا", addManual: "أضف وظيفة برابط", addUrl: "رابط الوظيفة (https://…)", add: "أضف",
  replyRate: "نسبة الردود", interviewRate: "نسبة المقابلات", sent: "مُرسلة",
  cvs: "نسخ السيرة", cvsHint: "أي سيرة ذهبت إلى أين. علّم النسخة كمُرسلة عند استخدامها.", noCvsTitle: "لا توجد سِيَر مفصّلة بعد", noCvsBody: "افتح وظيفة واضغط «فصّل سيرتي».",
  markSent: "أُرسلت", job: "الوظيفة", version: "النسخة", date: "التاريخ", match: "التطابق", ats: "ATS", files: "الملفات",
  sources: "المصادر", sourcesHint: "المصادر المجانية لا تحتاج حساباً. المفاتيح تُكتب في ملف ‎.env‎ وليس في هذه الصفحة.",
  free: "مجاني", needsKey: "يحتاج مفتاحاً", paid: "برصيد", enabled: "مفعّل", disabled: "متوقف", keySet: "المفتاح موجود", keyMissing: "المفتاح ناقص",
  lastResult: "آخر نتيجة", never: "لم يعمل بعد", ok: "سليم", failed: "فشل", fix: "الحل", quota: "الحصة", runs: "آخر مرات التشغيل", newJobs: "جديدة",
  settings: "الملف والإعدادات", yourCv: "سيرتك الذاتية", uploadCv: "ارفع السيرة (PDF أو DOCX أو TXT)", reparse: "ارفع نسخة جديدة", cvParsed: "مستخرج من سيرتك",
  searchSettings: "ما الذي تبحث عنه", titles: "المسميات الوظيفية", locations: "الأماكن", workModes: "أنواع العمل", weights: "أوزان الدرجة",
  profileFile: "‏profile.md (بياناتك وإجاباتك المحفوظة)", save: "حفظ", savedOk: "تم الحفظ", safety: "مفاتيح الأمان",
  safetyHint: "للقراءة فقط هنا. لا تتغير إلا إذا عدّلت config.json بنفسك.",
  ob_welcome: "جهّز رادار الوظائف", ob_sub: "أربع خطوات قصيرة. لا يُرسل شيء؛ كل شيء يبقى على جهازك.",
  ob_step1: "سيرتك", ob_step2: "ما تريده", ob_step3: "المصادر", ob_step4: "إنهاء",
  ob_cvBody: "ارفع سيرتك وستقترح فرصة المسميات والمهارات والخبرة والأماكن منها. أنت تؤكد كل شيء.",
  ob_skipCv: "تخطَّ: استخدم بيانات مثال", ob_found: "وجدنا في سيرتك", ob_years: "سنوات", ob_skills: "مهارة",
  next: "التالي", back: "رجوع", finish: "إنهاء والبحث عن وظائف", commaHint: "افصل بفواصل",
  ob_ai: "مساعدة الكتابة بالذكاء الاصطناعي (اختياري)", ai_none: "بدون (مجاني، قواعد فقط)", ai_cli: "Claude Code (اشتراكك)", ai_api: "مفتاح Anthropic API",
  errorTitle: "حدث خطأ", retry: "حاول مجدداً", loading: "جارٍ التحميل…",
  theme: "المظهر", language: "English", remote: "عن بُعد", hybrid: "هجين", onsite: "من المكتب", easyApply: "تقديم سريع",
};
export type Key = keyof Dict;
type Ctx = { t: (k: Key) => string; lang: "en" | "ar"; setLang: (l: "en" | "ar") => void };
const I18n = createContext<Ctx>({ t: (k) => en[k], lang: "en", setLang: () => {} });

export function I18nProvider({ children }: { children: ReactNode }) {
  const [lang, setLang] = useState<"en" | "ar">(() => (localStorage.getItem("forsa.lang") as "en" | "ar") || (navigator.language.startsWith("ar") ? "ar" : "en"));
  useEffect(() => {
    localStorage.setItem("forsa.lang", lang);
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === "ar" ? "rtl" : "ltr";
  }, [lang]);
  const dict = lang === "ar" ? ar : en;
  return <I18n.Provider value={{ t: (k) => dict[k] ?? en[k], lang, setLang }}>{children}</I18n.Provider>;
}
export const useT = () => useContext(I18n);
