# PROJECT_OVERVIEW — TeacherPythonpro

> **עדכון אחרון:** branch `chore/stabilize-and-tests`, אחרי שלבים 1–2 ושלב 3 סעיפים 1–7. כל השינויים שמורים ב-commits; לא בוצע push ו-main לא שונה.
> **מצב הבדיקות:** 531 עוברות, 4 xfail (רק האבטחה של `/run`, ממתינה לסעיף 8), 0 נכשלות, כיסוי 95%. השרת עצמו לא הורם, ולא בוצעה אף קריאה אמיתית ל-OpenAI.

---

## 1. תקציר

**TeacherPythonpro** (בממשק: "TeacherPython") היא אפליקציית ווב בעברית (RTL) ללימוד מדעי המחשב. יש בה שני חלקים:

1. **קורס פייתון**: 19 מודולים (מתחילים, בינוני, מתקדם). בכל מודול: תיאוריה, דוגמאות, 10 תרגילים עם פתרון, 2 שאלונים של 10 שאלות, עורך קוד, וצ'אט "שאל את ה-AI".
2. **מעבדת אוטומטים**: המשתמש מתאר שפה בשפה טבעית ו-OpenAI בונה ממנה מודל:
   - **DFA** (`/automaton`)
   - **NPDA** עם עץ חישוב והדגמת אי-דטרמיניזם (`/pda`)
   - **מכונת טיורינג** (`/tm`), עם ספריית מכונות מוכנות שנבדקו (בלי LLM)

   הסימולציה של כל המודלים רצה בקוד דטרמיניסטי שלנו.

**קהל יעד (הוחלט):** תלמידי מגמת מדמ"ח 5 יח"ל, וסטודנטים לתואר ראשון. התוכן והממשק צריכים לשרת את שתי הרמות. כרגע תכני הפייתון כתובים לרמת תיכון.

---

## 2. טכנולוגיות

| שכבה | טכנולוגיה | גרסה |
|---|---|---|
| שפה | Python | 3.13.0 (`.venv`) |
| Web | FastAPI / Starlette / pydantic | 0.116.2 / 0.48.0 / 2.11.9 |
| שרת | uvicorn[standard] | 0.35.0 |
| תבניות | Jinja2 | 3.1.6 |
| LLM | `openai` SDK, `AsyncOpenAI` בכל הקריאות | 1.109.1. מודלים: `gpt-4.1` (DFA, PDA), `gpt-4o-mini` (צ'אט, TM), `o3-mini` (בדיקת רגולריות) |
| env / forms | python-dotenv / python-multipart | 1.1.1 / 0.0.20 |
| בדיקות | pytest / pytest-cov / httpx (`requirements-dev.txt`); Node (אם מותקן) לבדיקות JS | 8.3.5 / 6.1.1 / 0.28.1 |
| צד לקוח | Vanilla JS, Tailwind (CDN, בלי גרסה), Cytoscape.js (unpkg, **בלי גרסה**), Ace 1.32.9 | אין build |

הגרסאות ב-`requirements.txt` נעוצות, ובדיקה מוודאת שהן זהות למה שמותקן ב-`.venv`. התלויות `motor`, `python-jose`, `passlib`, `graphviz`, `requests` ו-`aiofiles` הוסרו.

---

## 3. איך מריצים

```bash
python -m venv .venv && .venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env            # למלא OPENAI_API_KEY (ו-TM_MODEL אופציונלי)
python main.py                    # http://127.0.0.1:8000
pip install -r requirements-dev.txt
pytest                            # כל הבדיקות
pytest --cov=services --cov=routers --cov=main --cov-report=term
```

---

## 4. עץ הפרויקט

```
TeacherPythonpro/
├── main.py                 # FastAPI, mount ל-static ו-routers
├── requirements.txt / requirements-dev.txt / pytest.ini
├── README.md, .env.example, PROJECT_OVERVIEW.md
├── routers/                # base, ai, run, automaton, pda, tm
├── services/               # OpenAI, נרמול, סימולטורים, rate_limit, ספריית TM
├── templates/              # Jinja2; ה-JS של דפי האוטומטים כתוב inline
├── static/
│   ├── content/            # index.json + module-N/module.json (19)
│   ├── css/style.css
│   └── js/                 # modules.js, module.js, ai-format.js
└── tests/                  # 14 קבצי בדיקה + conftest.py
```

---

## 5. פירוט קובץ-קובץ

### 5.1 `routers/`

| קובץ | נתיבים | הערות |
|---|---|---|
| `base_router.py` | `GET /`, `/modules`, `/module/{id}`, `/dashboard` | נתוני ה-dashboard כתובים קבוע בקוד |
| `ai_router.py` | `POST /ask_ai` | JSON פגום, גוף שאינו אובייקט, או `module_id` לא מספרי מחזירים **400** |
| `run_router.py` | `POST /run` | `exec()` בתוך השרת, **בלי בידוד** (סעיף 8, ממתין לאישור) |
| `automaton_router.py` | `GET /automaton`, `POST /generate_automaton` | rate limit (bucket `automaton`) |
| `pda_router.py` | `GET /pda`, `POST /pda/generate`, `/pda/simulate`, `/pda/simulate/first-choice`, `/pda/simulate/tree`, `/pda/generate_and_simulate/tree` | rate limit (bucket `pda`) על שני נתיבי היצירה |
| `tm_router.py` | `GET /tm`, `GET /tm/languages`, `GET /tm/languages/{id}`, `POST /tm/generate`, `/tm/init`, `/tm/step`, `/tm/run` | rate limit (bucket `tm`) על `generate`; `/tm/init` עדיין לא מוודא שה-spec תקין |

### 5.2 `services/`

- **`rate_limit.py`** (חדש): חלון זמן נע, 10 בקשות ל-5 דקות לכל IP, ב-bucket נפרד לכל יכולת (`ask_ai`, `automaton`, `pda`, `tm`). הנתונים נשמרים בזיכרון התהליך.
- **`ai_service.py`**: `gpt-4o-mini` עם `max_tokens=400`. משתמש ב-limiter המשותף.
- **`language_spec_service.py`**: `check_language_regularity` (o3-mini) ו-`build_language_spec` (gpt-4.1). שתיהן async.
- **`automaton_service.py`**:
  - `validate_and_fix_dfa`: משלים את ה-DFA לטוטאלי. מצבי sink, וכל מצב בשם `TRAP`, **לעולם לא מקבלים**. סדר ה-sinks יציב.
  - `generate_automaton_html`: כשהציון נמוך מ-95 מתבצע **ניסיון Repair אחד**, ונשמרת התוצאה עם הציון הגבוה מבין השתיים. אם ה-Repair נכשל, נשמר המקורי.
  - הקוד המת הוסר.
- **`dfa_validator.py`**: `run_dfa`, `validate_dfa_against_spec` (100 פחות 15 לכל טעות).
- **`pda_service.py`**: נרמול ו-`generate_pda`. **מוסכמת ה-push אחידה עכשיו בפרומפט, בהערות ובקוד:** האיבר הראשון ברשימה הוא ראש המחסנית החדש (`AZ` פירושו A למעלה).
- **`pda_simulator.py`**:
  - `run_pda`: BFS.
  - **`run_pda_first_choice`** (חדש): מסלול דטרמיניסטי יחיד שבוחר תמיד את המעבר הראשון. מחזיר `stop_reason`: `accepted`, `no_transition`, `loop` או `max_steps`.
- **`npda_tree_engine.py`**: עץ חישוב. קונפיגורציות כפולות נשארות כעלים לא מורחבים (מתועד בבדיקה).
- **`tm_service.py`**: יצירת TM, עם ניסיון תיקון אחד שמקבל את הפלט המקורי של המודל.
- **`tm_simulator.py`**: סימולטור TM דטרמיניסטי.
- **`tm_language_library.py`**: 4 מכונות שנכתבו ידנית: `a*`, מספר זוגי של a, `aⁿbⁿ`, `aⁿbⁿcⁿ`. ב-`aⁿbⁿ` וב-`aⁿbⁿcⁿ` **נוסף שלב בדיקת פורמט** (`a⁺b⁺` / `a⁺b⁺c⁺`) ואחריו חזרה לתחילת הסרט, כי קודם הן קיבלו `abab` ו-`abcabc`. כל המכונות נבדקות מול פרדיקט Python על כל המילים עד אורך 8.

### 5.3 `templates/` ו-`static/js/`

- **`module.html` + `module.js`**: תשובות ה-AI מוצגות דרך **`ai-format.js`**, שמבצע escape לכל ה-HTML ומאפשר רק בלוקי קוד (` ``` `) ושבירות שורה.
- **`pda.html`**:
  - הדגמת "למה חייבים אי-דטרמיניזם": משווה מסלול first-choice לעץ החישוב, מסמנת אותו בכתום בעץ, ומסבירה איפה ולמה נעצר.
  - בכל התצוגות המחסנית מוצגת **מראש לתחתית**.
  - תוקן באג Cytoscape שבו כל צומת בעץ צויר כ"מת" (`node[?attr]`).
- **`tm.html`**: בחירת מכונה מוכנה עם כפתור "טען דוגמה", ומילות דוגמה (מתקבלות ונדחות) שאפשר ללחוץ עליהן.
- **`automaton.html`**: מציג את הודעת ה-429.
- ה-JS בכל התבניות וב-`static/js` עובר `node --check` בבדיקות.

---

## 6. ארכיטקטורה

```
Browser (HTML + Vanilla JS)
   │  GET page            │  fetch JSON
   ▼                      ▼
FastAPI ── routers/* ── rate_limit ── services/* ── AsyncOpenAI
                                          └── סימולטורים (Python טהור)
   └── /static  (content JSON, JS, CSS)
```

- אין מסד נתונים ואין משתמשים. ה-state נשמר בזיכרון התהליך או בדפדפן.
- **קריאות ל-OpenAI:** כולן `await` על `AsyncOpenAI`, ולכן כבר לא חוסמות את ה-event loop. בדיקה מוודאת ששתי בקשות במקביל חופפות בזמן.
- **DFA:** 3 קריאות LLM, ועוד אחת (Repair) כשהציון נמוך מ-95.
- **PDA:** קריאת LLM אחת.
- **TM:** קריאת LLM אחת, ועוד אחת לתיקון אם צריך; או מכונה מוכנה, בלי LLM בכלל.

---

## 7. התוכן הלימודי

### 7.1 פייתון
19 מודולים בסכמה אחידה, שנאכפת ב-`test_content_schema.py`:
- `id` זהה למספר התיקייה, ו-`title` זהה ל-`index.json`.
- `theoryHTML`.
- `examples[]`: מחרוזות HTML.
- `exercises[10]`: כל תרגיל `{question, solution}`.
- `quizzes[2]`, עם 10 שאלות בכל שאלון.
- `answer` בטווח של `options`, ואין אפשרויות כפולות.
- בכל בלוק קוד ההזחה היא כפולה של 4.

### 7.2 אוטומטים
**עדיין אין תוכן לימודי.** הצעה לפורמט, ליחידות ולמודול פיילוט נמצאת בסעיף 10. היא ממתינה לאישור, ולא נכתב תוכן.

---

## 8. מצב נוכחי

### ✅ תוקן בשלב 3 (סעיפים 1–7)

| # | תיקון | commit |
|---|---|---|
| 1 | `/ask_ai` מחזיר 400 על גוף פגום | `029583d` |
| 2 | מכונות `aⁿbⁿ` ו-`aⁿbⁿcⁿ` בודקות סדר, עם בדיקה ממצה עד אורך 8 | `9b8487a` |
| 3 | escape לתשובות ה-AI (`ai-format.js`) | `f22ee1d` |
| 4 | Repair ב-DFA: ניסיון אחד מתחת ל-95; `TRAP` לעולם לא מקבל; קוד מת נמחק | `2fbba7f` |
| 5 | הדגמת אי-דטרמיניזם אמיתית, מוסכמת push אחידה, תצוגת מחסנית מראש לתחתית, תיקון צביעת העץ | `9670f73` |
| 6 | `AsyncOpenAI` בכל הקריאות; rate limit לשלושת המחוללים | `182d081` |
| 7 | `GET /tm/languages` וכפתור "טען דוגמה" | `450dc8b` |

### ⏳ ממתין לאישור
- **סעיף 8, Pyodide ל-`/run`:** תוכנית בסעיף 10. 4 בדיקות ה-xfail של האבטחה יהפכו לבדיקות רגילות.
- **תוכן לימודי לאוטומטים:** הצעה בסעיף 10.

### ⚠️ פתוח (לא טופל)
- ב-`pda.html` ההסבר (`explanation`) של ה-LLM נכנס ל-`innerHTML` כשלא נבנה PDA. זה פתח XSS דומה לזה שתוקן בצ'אט.
- `/tm/init` לא מוודא שה-spec תקין.
- הטאב "תיאוריה" ריק עד שלוחצים עליו.
- ה-playground נשאר על המסך אחרי מעבר טאב.
- כותרות `"###"` בדוגמאות מוצגות כטקסט גולמי.
- `warnings` ו-`note` של ה-DFA לא מוצגים.
- אין קישור חזרה לדף הבית מדפי האוטומטים.
- ה-dashboard מזויף.
- Cytoscape ו-Tailwind נטענים בלי גרסה נעוצה.
- כפילויות ב-CSS.

---

## 9. בדיקות ואיכות

| קובץ | מה נבדק |
|---|---|
| `conftest.py` | מפתח דמה; fake **async** לכל `client` (עם `delay` אופציונלי); איפוס rate limit ו-cache |
| `test_tm_simulator.py` | ולידציה, step, run, עצירות |
| `test_tm_language_library.py` | כל הדוגמאות; מקרי סדר (`abab`, `abcabc`, `ba`, `aabbb`…); **בדיקה ממצה מול פרדיקט עד אורך 8** |
| `test_pda_simulator.py` | BFS, עץ, ε, סדר push, מגבלות, כפילויות; `run_pda_first_choice` (נתקע ב-`ww^R`, לולאה, max_steps, התאמה לעץ) |
| `test_pda_service.py` | נרמול; הפרומפט והסימולטור מסכימים על סדר ה-push |
| `test_dfa.py` | ניקוד, `validate_and_fix_dfa` (TRAP, sinks), Repair (פעם אחת, בחירת התוצאה הטובה, כישלון), קוד מת הוסר |
| `test_module_service.py`, `test_content_schema.py` | תקצירים וסכמת התוכן |
| `test_routers.py` | כל הדפים וה-API, שגיאות 400/404/422, `/tm/languages`, זרימת "טען דוגמה" מקצה לקצה |
| `test_rate_limit_async.py` | limiter (buckets, חלון), 429 בכל מחולל, הפרדה בין buckets, **חפיפה של בקשות במקביל**, שכל `create()` נעשה עם await |
| `test_ai_format_js.py` | הסניטייזר דרך Node: escape, בלוקי קוד, גדר (` ``` `) לא סגורה, תגיות מותרות בלבד |
| `test_templates_js.py` | `node --check` לכל JS inline ול-`static/js` |
| `test_project_hygiene.py` | גרסאות נעוצות, אין `print`, נתיב תבניות מוחלט |
| `test_run_security.py` | `/run`: 4 xfail (קריאת קבצים, `os`, מפתח API, לולאה אינסופית) |

**כיסוי:** 95% בסך הכול. 100% ב-`automaton_service`, `pda_simulator`, `npda_tree_engine`, `dfa_validator`, `rate_limit`, `ai_service`, `language_spec_service` ו-`tm_language_library`. `tm_router` 81%, `pda_router` 85% (ענפי except), `main` 70% (בלוק `__main__`).

**לא מכוסה:** התנהגות הממשק בדפדפן (רק תחביר JS נבדק), ונכונות התשובות בשאלונים.

---

## 10. תוכניות שממתינות לאישור

### 10.1 סעיף 8: Pyodide במקום `exec` בשרת

1. **`static/js/py-worker.js`** (חדש): Web Worker שטוען Pyodide בגרסה נעוצה מ-jsDelivr. הרצה ב-Worker משאירה את הדף רספונסיבי, ומאפשרת לעצור לולאה אינסופית עם `worker.terminate()` ואתחול מחדש.
2. **`input()`:**
   - **מומלץ:** שדה "קלט לתוכנית" ליד העורך, שבו כל שורה היא תשובה ל-`input()` אחד, דרך `pyodide.setStdin`. הטקסט של ה-prompt והקלט עצמו מודפסים בפלט, כמו בטרמינל. כשהקלט נגמר, `input()` זורק `EOFError` עם הודעה ברורה בעברית.
   - חלופה ל-input אינטראקטיבי "אמיתי": `SharedArrayBuffer` ו-`Atomics`. היא דורשת את הכותרות COOP/COEP, שעלולות לשבור את הטעינה מ-CDN (Ace, Tailwind). לא מומלץ בשלב הזה.
3. **ממשק:** כפתורים "הרץ", "עצור" ו"נקה". מוצג "טוען פייתון…" בהרצה הראשונה (הורדה של כ-10MB, נשמרת ב-cache של הדפדפן). timeout של 10 שניות שאחריו ה-Worker נעצר. הפלט (stdout/stderr) מוצג כשהוא מגיע.
4. **שרת:** את `exec` מסירים לגמרי. `POST /run` מחזיר **410 Gone** עם הודעה שההרצה מתבצעת בדפדפן, בלי לגעת בקוד שנשלח.
5. **בדיקות:**
   - 4 ה-xfail הופכים לבדיקות רגילות: קובץ סודי לא נקרא, `os` לא רץ, המפתח לא נחשף, ולולאה אינסופית חוזרת מיד עם 410.
   - בדיקה שב-`run_router` אין `exec` או `eval`.
   - בדיקת תחביר ל-worker.
   - **הרצה של Pyodide עצמו לא תיבדק אוטומטית.** זה דורש דפדפן; אציע בדיקה ידנית (או דרך Chrome) של `print`, `input`, שגיאה, לולאה אינסופית ועצירה.
6. **השלכות:** פייתון רץ כ-WASM (CPython 3.12), בלי רשת ובלי גישה לקבצים אמיתיים. ההרצה הראשונה איטית יותר. הקורס לא משתמש בספריות חיצוניות, ולכן אין בעיה תוכנית.

### 10.2 ספריות מוכנות ל-DFA ול-PDA (הצעה בלבד)

כל מכונה תיבנה ידנית ותיבדק בבדיקה ממצה מול פרדיקט, כמו ב-TM.

- **DFA, תיכון:** מסתיים ב-1; מכיל את `01`; מספר זוגי של 0; מתחיל ומסתיים באותו סימן; בלי שני 1 רצופים; אורך מתחלק ב-3.
- **DFA, תואר:** מספר בינארי שמתחלק ב-3; מכפלה של שני DFA ("זוגי 0 **וגם** אי-זוגי 1"); זוג אוטומטים שקולים שאחד מהם מינימלי (להדגמת מזעור).
- **PDA, תיכון:** `aⁿbⁿ`; סוגריים מאוזנים; `wcwᴿ` (דטרמיניסטי).
- **PDA, תואר:** `wwᴿ` (חייב אי-דטרמיניזם, ומתאים במיוחד להדגמה החדשה); `#a = #b`; `aⁱbʲcᵏ` עם `i=j` או `j=k` (שפה חסרת-הקשר עם עמימות מובנית).

### 10.3 תוכן לימודי לאוטומטים (הצעה בלבד, לא נכתב תוכן)

**יחידות לפי רמה.** רמת התיכון מבוססת על מה שידוע לי על פרק "מודלים חישוביים" ב-5 יח"ל, וכדאי לאמת מול תוכנית הלימודים העדכנית.

| # | יחידה | תיכון 5 יח"ל | תואר ראשון |
|---|---|---|---|
| A1 | אלפבית, מילים ושפות | ✔ | ✔ (חזרה) |
| A2 | DFA: הגדרה, בנייה, סימולציה | ✔ | ✔ + הגדרה פורמלית (5-יה, δ*) |
| A3 | NFA, מעברי ε ושקילות ל-DFA | ✔ (בנייה) | ✔ + בניית תת-הקבוצות |
| A4 | פעולות סגירות (איחוד, חיתוך, משלים, שרשור) | ✔ (בניות) | ✔ + הוכחות |
| A5 | ביטויים רגולריים ו-Kleene | — | ✔ |
| A6 | למת הניפוח לשפות רגולריות; Myhill–Nerode ומזעור | — | ✔ |
| A7 | אוטומט מחסנית | ✔ | ✔ + שקילות ל-CFG |
| A8 | דקדוקים חסרי-הקשר, CNF, CYK, למת הניפוח ל-CFL | — | ✔ |
| A9 | מכונת טיורינג | ✔ (בנייה וסימולציה) | ✔ + וריאנטים ושקילות |
| A10 | כריעות ורדוקציות (בעיית העצירה) | — | ✔ |

**פורמט:** מסלול נפרד, `static/content/automata/index.json` ו-`automata/module-N/module.json`. ההפרדה נחוצה כי הניווט ב-`module.js` מבוסס על id±1. הסכמה זהה לזו של פייתון, עם שלוש תוספות:
- `"level"`: `"high_school"` או `"university"`, ברמת המודול, ואופציונלית ברמת תרגיל או שאלה. בממשק יהיה מסנן רמה.
- `"automaton_check"` (אופציונלי) בתרגיל "בנה אוטומט":
  ```json
  "automaton_check": {
    "type": "DFA",
    "alphabet": ["0", "1"],
    "reference": { "...": "spec שנבדק, אותו פורמט של הסימולטור" },
    "exhaustive_up_to": 8,
    "must_accept": ["1", "01"],
    "must_reject": ["", "0"]
  }
  ```
  התשובה של התלמיד נבדקת בסימולטורים הקיימים מול ה-`reference` על כל המילים עד האורך שנקבע. התשובה היא דוגמה נגדית מינימלית, למשל "המילה 10 צריכה להידחות".
- בדיקות הסכמה יורחבו: `reference` תקין, ו-`must_accept`/`must_reject` מתאימים ל-`reference`.

**מודול פיילוט להצגה למורה: A2, DFA (רמת תיכון, עם 2 תרגילי העמקה לתואר):**
- תיאוריה: מה זה DFA, טבלת מעברים וגרף, סימולציה על מילה.
- 6 דוגמאות (מתוך ספריית ה-DFA המוצעת), כל אחת עם קישור לפתיחה ב-`/automaton`.
- 10 תרגילים: 8 "בנה DFA" עם `automaton_check`, ו-2 לרמת תואר (הוכחת נכונות; בניית מכפלה).
- 2 שאלונים של 10 שאלות.
- **נדרש לפיילוט:** עורך DFA פשוט בדף המודול (טבלת מעברים), ו-endpoint לבדיקה. כ-1–2 ימי עבודה, אחרי אישור הפורמט.

---

## 11. שאלות פתוחות

1. **`/dashboard`:** placeholder להצגה, או שמחברים אותו לנתונים אמיתיים?
2. **פייתון לרמת תואר:** מודולים נפרדים, או שכבת "העמקה" בכל מודול?
3. **השאלות שנוספו לשאלוני מודול 19, והכותרות שנבחרו לאינדקס:** כדאי שמורה יעבור עליהן.
4. **תוכנית הלימודים של 5 יח"ל:** כדאי לאמת שרשימת יחידות התיכון בטבלה מתאימה לתוכנית העדכנית.
