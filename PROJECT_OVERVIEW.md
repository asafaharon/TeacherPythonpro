# PROJECT_OVERVIEW — TeacherPythonpro

> **עדכון אחרון:** branch `chore/stabilize-and-tests`. נכלל כל העבודה עד חלק ד (פיילוט ה-DFA). לא בוצע push ולא בוצע merge ל-main.
>
> **מצב הבדיקות:**
> - **676 בדיקות יחידה ו-API ו-68 בדיקות E2E בדפדפן (Chromium headless) עוברות.** אין xfail ואין כישלונות. כיסוי השרת: **95%**.
> - **נגישות:** סריקות axe של 14 מצבי דף מחזירות **0 הפרות** בכללים האוטומטיים.
> - **OpenAI:** לא בוצעה אף קריאה אמיתית. כל הבדיקות רצות מול fake.

---

## 1. תקציר

**TeacherPythonpro** ("TeacherPython") היא אפליקציית ווב בעברית (RTL) ללימוד מדעי המחשב. **קהל היעד:** תלמידי מגמת מדמ"ח 5 יח"ל וסטודנטים לתואר ראשון.

- **קורס פייתון:** 19 מודולים. בכל מודול תיאוריה, דוגמאות, 10 תרגילים, 2 שאלונים, עורך קוד שמריץ פייתון **בדפדפן** (Pyodide), וצ'אט AI.
- **מסלול אוטומטים (פיילוט):** מודול DFA לרמת תיכון, עם הרחבה לתואר ראשון, ועורך DFA שבודק את התשובה מול פתרון ייחוס.
- **מעבדת אוטומטים מבוססת AI:** DFA (`/automaton`), NPDA עם עץ חישוב והדגמת אי-דטרמיניזם (`/pda`), ומכונת טיורינג (`/tm`) עם 4 מכונות מוכנות שנבדקו.
- **התקדמות הלומד:** נשמרת בדפדפן בלבד (`localStorage`): מודולים שנפתחו, ציוני שאלונים והטאב האחרון. אין משתמשים ואין שרת.

---

## 2. טכנולוגיות

| שכבה | טכנולוגיה | גרסה |
|---|---|---|
| שרת | Python 3.13, FastAPI 0.116.2, Starlette 0.48.0, pydantic 2.11.9, uvicorn 0.35.0, Jinja2 3.1.6 | נעוצות ב-`requirements.txt` |
| LLM | `openai` 1.109.1 (`AsyncOpenAI` דרך `services/openai_client.py`) | `gpt-4.1` (DFA, PDA), `gpt-4o-mini` (צ'אט, TM), `o3-mini` (רגולריות) |
| פייתון בדפדפן | Pyodide **0.26.4** (jsDelivr) בתוך Web Worker | נעוצה |
| צד לקוח | Vanilla JS; Tailwind CDN ו-Cytoscape (unpkg) **בלי גרסה נעוצה**; Ace 1.32.9 | |
| בדיקות | pytest 8.3.5, pytest-cov 6.1.1, httpx 0.28.1, playwright 1.49.1, pytest-playwright 0.6.2, axe-playwright-python 0.1.4; Node לבדיקות JS | `requirements-dev.txt` |

---

## 3. איך מריצים

```bash
pip install -r requirements.txt && copy .env.example .env   # למלא OPENAI_API_KEY
python main.py                                              # http://127.0.0.1:8000
```

```powershell
.\run_tests.ps1 -Install   # פעם ראשונה: התקנת dev ו-Chromium
.\run_tests.ps1            # יחידה, API וכיסוי, ואחריהם E2E
.\run_tests.ps1 -SkipE2E
```

- `pytest` בלי פרמטרים מריץ את בדיקות היחידה בלבד.
- `pytest -m e2e tests/e2e` מריץ את בדיקות הדפדפן.
- הדוחות נוצרים בכל הרצה: `reports/coverage/index.html` ו-`reports/a11y-report.md`. התיקייה `reports/` לא נשמרת ב-git.

---

## 4. עץ הפרויקט

```
TeacherPythonpro/
├── main.py                  # FastAPI + 7 routers
├── run_tests.ps1            # הרצת כל הבדיקות
├── requirements*.txt, pytest.ini, README.md, .env.example
├── routers/                 # base, ai, run(410), automaton, pda, tm, automata
├── services/                # LLM, סימולטורים, rate_limit, dfa_check, openai_client, e2e_fake_openai
├── templates/               # module(s).html, automaton/pda/tm.html, _lab_nav.html
├── static/
│   ├── content/             # 19 מודולי פייתון + automata/ (מסלול אוטומטים)
│   ├── css/style.css
│   └── js/                  # module(s).js, ai-format, progress, py-errors/runner/worker, dfa-editor
└── tests/                   # 22 קבצי יחידה ו-API + e2e/ (9 קבצים)
```

---

## 5. רכיבים עיקריים

### 5.1 Routers

| נתיב | תפקיד |
|---|---|
| `GET /`, `/modules`, `/module/{id}` | הקורס |
| `GET /automata/module/{id}`, `POST /automata/check` | מסלול האוטומטים, ובדיקת ה-DFA של התלמיד (הפתרון לא יוצא מהשרת) |
| `POST /ask_ai` | צ'אט: 400 על גוף פגום, rate limit, `gpt-4o-mini` |
| `POST /run` | **410**: הרצת קוד עברה לדפדפן, ואין `exec` בשרת |
| `/automaton`, `/generate_automaton` | DFA מ-LLM; ניסיון Repair אחד מתחת ל-95 |
| `/pda/*` | NPDA: יצירה, סימולציה, `first-choice` ועץ |
| `/tm/*` | TM: יצירה, init, step, run; `GET /tm/languages[/{id}]` |
| `/favicon.ico` | 204 |
| `/dashboard` | **הוסר (404)** עד שיהיו נתונים אמיתיים |

### 5.2 Services (עיקרי)

- **`openai_client.py`:** יוצר את הלקוח לכל ה-services. עם `E2E_FAKE_OPENAI=1` נוצר `e2e_fake_openai.FakeAsyncOpenAI`, ובכל מצב אחר `AsyncOpenAI`.
- **`rate_limit.py`:** 10 בקשות ל-5 דקות, לכל IP ולכל bucket (`ask_ai`, `automaton`, `pda`, `tm`).
- **`dfa_check.py`:**
  - ולידציה של ה-DFA של התלמיד, עם הודעות בעברית.
  - מעבר שלא הוגדר נחשב בור.
  - השוואה לפתרון על כל המילים עד אורך N, ו**החזרת המילה הקצרה ביותר שמראה את הטעות**.
- **`automaton_service.py`:** `TRAP` ומצבי sink לעולם לא מקבלים. ניסיון Repair יחיד, ונשמרת התוצאה הטובה מבין השתיים.
- **`pda_simulator.py`:** `run_pda` (BFS) ו-`run_pda_first_choice` (מסלול דטרמיניסטי יחיד). מוסכמת ה-push אחידה: האיבר הראשון הוא ראש המחסנית.
- **`tm_language_library.py`:** 4 מכונות. `aⁿbⁿ` ו-`aⁿbⁿcⁿ` בודקות סדר אותיות (תוקן).

### 5.3 Frontend (עיקרי)

- **`ai-format.js`:** `formatAIAnswer` ו-`escapeHtml`. כל טקסט שמגיע מהמודל ומוכנס ל-`innerHTML` עובר escape; בדיקה סטטית אוכפת את זה.
- **`py-worker.js` / `py-runner.js` / `py-errors.js`:**
  - Pyodide רץ ב-Worker.
  - timeout של 10 שניות, וכפתור עצירה.
  - `input()` קורא מהשדה "קלט לתוכנית", שורה לכל קריאה.
  - הודעות השגיאה בעברית.
- **`progress.js`:** שמירת התקדמות ב-`localStorage`. לא נשבר כשה-storage חסום או כשהנתונים פגומים.
- **`dfa-editor.js`:** עורך DFA (מצבים, התחלה, מקבלים, טבלת מעברים, בדיקה). ה-DOM נבנה בלי `innerHTML`.
- **`_lab_nav.html`:** ניווט אחיד וקישור לדף הבית בשלושת דפי המעבדה.

---

## 6. ארכיטקטורה

```
Browser ── HTML/JS ──► FastAPI routers ──► rate_limit ──► services ──► make_openai_client()
   │  Pyodide (Worker) runs student code               │                 ├─ AsyncOpenAI (prod)
   │  localStorage progress                            │                 └─ FakeAsyncOpenAI (E2E_FAKE_OPENAI=1)
   └── /static/content (JSON)                          └── simulators (DFA/PDA/TM, dfa_check)
```

אין מסד נתונים ואין משתמשים. כל קריאות ה-LLM אסינכרוניות, ובדיקה מוודאת שבקשות במקביל חופפות.

---

## 7. התוכן הלימודי

### 7.1 פייתון
19 מודולים בסכמה אחידה, שנאכפת ב-`test_content_schema.py`. כותרות `###` בדוגמאות מוצגות עכשיו ככותרות.

### 7.2 אוטומטים: פיילוט (`static/content/automata/`)

**מודול A1: "אוטומט סופי דטרמיניסטי (DFA)"** (`level: high_school`)

- **תיאוריה:** הגדרה אינטואיטיבית, רכיבים (Σ, Q, q0, F, δ), דוגמה, סימולציה, ε, מצב בור, שלושה צעדים לבנייה. בלוק **הרחבה לתואר ראשון**: חמישייה, δ*, L(A), בניית מכפלה ומשלים.
- **6 דוגמאות:** טבלאות מעברים וסימולציה צעד-אחר-צעד.
- **10 תרגילי "בנה DFA":** 8 לתיכון; 2 לתואר ראשון (מספר בינארי שמתחלק ב-3 עם נימוק נכונות, ובניית מכפלה).
  - לכל תרגיל `automaton_check` עם פתרון ייחוס, `exhaustive_up_to: 8`, `must_accept` ו-`must_reject`.
  - הפתרון המוצג כולל רעיון וטבלת מעברים.
- **2 שאלונים של 10 שאלות.**

**פורמט** (תואם `module.json` של פייתון), עם שלוש תוספות:
- `level` ברמת המודול וברמת התרגיל.
- `automaton_check` בתרגיל.
- מסלול נפרד: `index.json` משלו ו-URL `/automata/module/N`.

**הבטחת נכונות:**
- כל פתרון ייחוס נבדק מול הסימולטור של הפרויקט (`dfa_validator.run_dfa`) וגם מול פרדיקט Python עצמאי, על כל המילים עד אורך 8.
- גם מחולל התוכן אימת זאת לפני הכתיבה.

**ממתין לסקירה שלך ושל מורה לפני כתיבת יחידות נוספות.** ספריות DFA/PDA מוכנות לא נבנו, לפי ההנחיה.

---

## 8. מה נעשה בסבב הזה

| # | סעיף | commit |
|---|---|---|
| 1 | escape לכל טקסט מהמודל ב-`innerHTML` (PDA) ובדיקה סטטית שתופסת הפרות | `3624388` |
| 2 | Pyodide ב-Worker; `/run` מחזיר 410; 4 ה-xfail של האבטחה הפכו לבדיקות רגילות | `79e58c3` |
| 3 | תיאוריה נטענת מיד; ה-playground רק בטאב התרגילים; כותרות `###` | `5e5bd41` |
| 4 | ניווט אחיד ודף הבית בדפי המעבדה; הצגת warnings ו-note של ה-DFA | `8e4e903` |
| 5 | CSS: מחלקות חסרות הוגדרו; כפילויות מוזגו בלי שינוי מראה | `2b7f810` |
| 6 | שמירת התקדמות ב-`localStorage` | `7dd5691` |
| 7 | `/dashboard` הוסר (404) | `8439b6b` |
| 8 | תשתית E2E: Playwright ו-fake ל-OpenAI דרך `E2E_FAKE_OPENAI` | `fba2696` |
| 10 | נגישות: סריקות axe ותיקון כל הממצאים | `cc820d1` |
| 9 | תרחישי E2E: בית, מודולים, Pyodide, צ'אט, DFA, PDA, TM | `299bb58` |
| 11 | בדיקת עומס קלה (20 בקשות במקביל, limit לכל IP) | `720f22b` |
| 12 | `run_tests.ps1` ו-README | `43895ff` |
| 13 | פיילוט DFA ועורך DFA | `5aa5d96` |

**הערות:**
- סעיף 10 נשמר ב-commit לפני סעיף 9, כי בדיקות התרחישים מסתמכות על תיקון הכותרות (`h2`).
- אף סעיף לא דולג ואף סעיף לא נתקע.

---

## 9. בדיקות ואיכות

### יחידה ו-API: 676 בדיקות
- **סימולטורים:** TM, PDA, NPDA, first-choice. כולל בדיקה ממצה של 4 מכונות ה-TM עד אורך 8.
- **שירותים:** DFA וה-Repair, PDA, TM, צ'אט, rate limit, async, `dfa_check`.
- **תוכן:** סכמת פייתון, סכמת מסלול האוטומטים, וכל `automaton_check` מול הסימולטור ומול פרדיקט.
- **Routers:** כל הנתיבים, כולל שגיאות 400, 404, 410, 422 ו-429.
- **אבטחה:** אין `exec`, `eval` או `compile` בשרת; `/run` מחזיר 410; בדיקה סטטית ל-escaping של `innerHTML`.
- **JS דרך Node:** `ai-format`, `py-errors`, `progress`, `dfa-editor`, ו-`node --check` לכל JS inline.
- **היגיינה:** גרסאות נעוצות, אין `print`, כל מחלקות ה-CSS מוגדרות, אין סלקטורים כפולים.

### E2E: 68 בדיקות (Chromium headless, שרת אמיתי עם fake)
- **בית:** 19 מודולים, חיפוש לפי כותרת ו-id, סינון רמות, מסלול האוטומטים.
- **מודולים 1, 11, 19:** 5 טאבים, בלי `[object Object]`, פתרונות, שאלון (ציון ופידבק), שמירת התקדמות, ניווט.
- **Pyodide:** `print`, `input()`, קלט חסר, שגיאות בעברית, עצירה, timeout של 10 שניות.
- **צ'אט:** תשובה עם קוד; `script` ו-`onerror` מוצגים כטקסט; הודעת rate limit.
- **DFA:** גרף, סימולציה מהירה וצעד-אחר-צעד, שפה לא רגולרית.
- **PDA:** מחסנית, עץ, הדגמת `wwᴿ` על `abba`, escape של HTML מהמודל.
- **TM:** generate, step, run, stop, וכל 4 המכונות המוכנות.
- **פיילוט:** בניית DFA בעורך, מילה נגדית, תיקון, "נכון", ושמות מצבים שלא מתפרשים כ-HTML.
- **כל הדפים:** אין שגיאות קונסול, `dir=rtl` ו-`lang=he`, וקישור חזרה לדף הבית.
- **עומס:** 20 בקשות במקביל ל-`/ask_ai` ול-`/generate_automaton`. הבקשות חופפות בזמן, דף אחר נטען תוך פחות משנייה בזמן העומס, ובדיוק 10 עוברות לכל IP.

### כיסוי (שרת)
- **סה"כ:** 95%.
- **100%:** `automaton_service`, `pda_simulator`, `npda_tree_engine`, `dfa_validator`, `rate_limit`, `tm_language_library`, `ai_service`, `language_spec_service`, `openai_client`, `automata_router`.
- **הנמוכים ביותר:** `main` 71% (בלוק `__main__`), `tm_router` 81% ו-`pda_router` 85% (ענפי except), `ai_router` 91%, `tm_service` 90%.
- כיסוי JS לא נמדד.

### נגישות (axe)
- **נסרקו 14 מצבים:** בית; מודול פייתון בכל 5 הטאבים; DFA לפני ואחרי יצירה; PDA לפני ואחרי סימולציה; TM לפני ואחרי טעינת דוגמה; פיילוט האוטומטים (תיאוריה ותרגילים עם העורך).
- **תוקנו:**
  - `label`: תוויות ב-TM; `aria-label` לעורך הקוד ולפקדי עורך ה-DFA.
  - `aria-allowed-attr`.
  - `color-contrast`: כותרות סעיפים, תגי רמה, צבעים בדפי המעבדה, ורקע לבן מתחת לגרדיאנט.
  - `heading-order`.
  - `scrollable-region-focusable`.
- **המצב עכשיו:** 0 הפרות. הכללים שתוקנו נבדקים בכל ריצה ונכשלים על רגרסיה.

---

## 10. מה נשאר

### נגישות: מה ש-axe לא בודק (לא תוקן)
- **גרפים:** הגרפים של DFA, PDA ועץ החישוב מצוירים ב-canvas (Cytoscape), ואין להם חלופה טקסטואלית מלאה לקוראי מסך. ב-PDA יש טבלת מעברים; ב-DFA אין.
- **צבע בלבד:** בעץ החישוב צבע הוא הסימון היחיד (ירוק, אדום, כחול, כתום); בדף ה-DFA ההדגשה בצהוב.
- **`alert()`:** משמש בדף ה-PDA להודעות.
- **מקלדת:** לא נבדקה ידנית עבודה מלאה במקלדת בגרפים ובעורך הקוד (Ace).

### טכני
- **ספריות CDN לא נעוצות:** Tailwind ו-Cytoscape נטענים בלי גרסה.
- **צ'אט במסלול האוטומטים:** מוסתר, כי `module_service` מסכם רק מודולי פייתון.
- **`/tm/init`** לא מוודא שה-spec תקין.
- **rate limit** נשמר בזיכרון התהליך: מתאפס באתחול ולא משותף בין workers.
- **איכות הפלט של ה-LLM:** לא נבדקה מול OpenAI אמיתי. כל הבדיקות רצות מול fake.

### תוכן (ממתין להחלטה שלך)
- סקירת הפיילוט על ידי מורה.
- יחידות A2–A10 ורמת תואר לפייתון: לא נכתבו.
- ספריות DFA ו-PDA מוכנות: לא נבנו.

---

## 11. מה לא אומת בדפדפן אמיתי

כל בדיקות הדפדפן רצו ב-**Chromium headless** בלבד, מול fake של OpenAI. לא נבדקו:

- **דפדפנים אחרים:** Firefox, Safari ו-Edge, כולל Pyodide ו-Web Worker בהם.
- **מראה:** לא נסקרו צילומי מסך, כולל שינויי הצבע מתיקוני הניגודיות ופריסת ה-RTL.
- **מובייל ומסכים צרים.**
- **גרפים:** איכות הפריסה של Cytoscape (נבדק רק שיש canvas), גרירה, ייצוא PNG ואנימציית המחסנית.
- **Pyodide ברשת איטית:** טעינה ראשונה (כ-10MB), וחוויית השימוש כשה-CDN לא זמין.
- **OpenAI אמיתי:** תשובות אמיתיות ב-DFA, PDA, TM והצ'אט, ושגיאות API אמיתיות.
- **קוראי מסך וניווט מקלדת ידני.**
- **`localStorage`** במצב גלישה פרטית בדפדפנים שונים (נבדק רק ב-Node עם storage שזורק שגיאות).

---

## 12. שאלות פתוחות

1. **פיילוט ה-DFA:** האם הפורמט, רמת השפה ועורך ה-DFA מתאימים? אפשר להמשיך ליחידה A3 (NFA)?
2. **צ'אט במסלול האוטומטים:** להוסיף תמיכה במסלול ב-`module_service` ובפרומפט?
3. **ספריות CDN:** לנעוץ את Tailwind ואת Cytoscape, או להגיש אותם מקומית?
4. **פייתון לרמת תואר:** מודולים נפרדים, או שכבת "העמקה" בכל מודול?
