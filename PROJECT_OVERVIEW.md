# PROJECT_OVERVIEW — TeacherPythonpro

> **עדכון אחרון:** branch `chore/stabilize-and-tests`, אחרי שלב 1 (תשתית בדיקות) ושלב 2 (תיקונים בטוחים). השינויים עוד לא נשמרו ב-commit.
> המסמך מבוסס על קריאת הקוד ועל הרצת סוויטת הבדיקות: **410 עוברות, 9 xfail, 0 נכשלות, כיסוי 92%**. השרת עצמו לא הורם, ולא בוצעה אף קריאה אמיתית ל-OpenAI.

---

## 1. תקציר

**TeacherPythonpro** (בממשק מופיע השם "TeacherPython") היא אפליקציית ווב בעברית (RTL) ללימוד מדעי המחשב. יש בה שני חלקים שעדיין כמעט נפרדים:

1. **קורס פייתון**: 19 מודולים ברמות מתחילים, בינוני ומתקדם. בכל מודול יש תיאוריה, דוגמאות קוד, 10 תרגילים עם פתרון, 2 שאלונים של 10 שאלות, עורך קוד שמריץ פייתון על השרת, וצ'אט "שאל את ה-AI" שמבוסס על תוכן המודול.
2. **מעבדת אוטומטים מבוססת AI**: המשתמש מתאר שפה פורמלית בשפה טבעית, ו-OpenAI בונה ממנה:
   - **DFA** (`/automaton`)
   - **NPDA** עם עץ חישוב (`/pda`)
   - **מכונת טיורינג** עם סרט וראש (`/tm`)

   הסימולציה של כל המודלים רצה בקוד דטרמיניסטי שלנו.

**קהל יעד (הוחלט):** תלמידי מגמת מדעי המחשב 5 יח"ל בתיכון, **וגם** סטודנטים לתואר ראשון במדעי המחשב. התוכן והממשק צריכים לשרת את שתי הרמות. כרגע תכני הפייתון כתובים לרמת תיכון, והפרומפטים של ה-DFA מכוונים במפורש לתיכון.

**מטרה:** למידה אינטראקטיבית שמשלבת תוכן, הרצת קוד, ויזואליזציה של מודלים חישוביים ועזרה מבוססת LLM.

---

## 2. טכנולוגיות

| שכבה | טכנולוגיה | גרסה (נעוצה ב-`requirements.txt`) |
|---|---|---|
| שפה | Python | 3.13.0 (`.venv`) |
| Web | FastAPI / Starlette / pydantic | 0.116.2 / 0.48.0 / 2.11.9 |
| שרת ASGI | uvicorn[standard] | 0.35.0 |
| תבניות | Jinja2 | 3.1.6 |
| LLM | `openai` SDK (Chat Completions) | 1.109.1. מודלים: `gpt-4.1` (DFA, PDA), `gpt-4o-mini` (צ'אט, TM), `o3-mini` (בדיקת רגולריות) |
| env / forms | python-dotenv / python-multipart | 1.1.1 / 0.0.20 |
| בדיקות (`requirements-dev.txt`) | pytest / pytest-cov / httpx | 8.3.5 / 6.1.1 / 0.28.1 |
| צד לקוח | Vanilla JS, Tailwind (CDN, בלי גרסה), Cytoscape.js (unpkg, **בלי גרסה**), Ace 1.32.9 | אין build |
| CSS | `static/css/style.css` (ערכת `tp-*` כהה); בדפי האוטומטים Tailwind | |

**תלויות שהוסרו בשלב 2:** `motor`, `python-jose`, `passlib` (ההתחברות ו-MongoDB הוסרו בכוונה), וגם `graphviz`, `requests`, `aiofiles`. grep אימת שאף אחת מהן לא בשימוש. השורות המוערות ב-`.env` לא נגעו.

---

## 3. איך מריצים

```bash
python -m venv .venv && .venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env            # למלא OPENAI_API_KEY (ו-TM_MODEL אופציונלי)
python main.py                    # 127.0.0.1:8000, reload, פותח דפדפן
# בדיקות
pip install -r requirements-dev.txt
pytest
pytest --cov=services --cov=routers --cov=main --cov-report=term
```

ראו גם `README.md`. אחרי שלב 2 כל ה-routers טוענים את התבניות בנתיב מוחלט, כך שההרצה כבר לא תלויה בתיקייה הנוכחית.

---

## 4. עץ הפרויקט

```
TeacherPythonpro/
├── main.py                 # נקודת הכניסה: FastAPI, mount ל-static ו-routers
├── requirements.txt        # תלויות ריצה (נעוצות)
├── requirements-dev.txt    # pytest, pytest-cov, httpx
├── pytest.ini              # testpaths=tests, pythonpath=., סימון security
├── README.md, .env.example
├── PROJECT_OVERVIEW.md     # המסמך הזה
├── routers/                # שכבת HTTP: דפים ו-API לכל תחום
├── services/               # קריאות ל-OpenAI, נרמול, ולידציה וסימולטורים
├── templates/              # דפי Jinja2; ה-JS של דפי האוטומטים כתוב inline
├── static/
│   ├── content/            # index.json + module-N/module.json (19 מודולים)
│   ├── css/style.css
│   └── js/                 # modules.js (רשימה), module.js (דף מודול)
└── tests/                  # 11 קבצים; ראו סעיף 9
```

`static/data/` (שריד ישן) ו-`__pycache__/auth.cpython-313.pyc` נמחקו בשלב 2.

---

## 5. פירוט קובץ-קובץ

### 5.1 שורש

- **`main.py`**: `load_dotenv()` רץ לפני ה-imports, וזה קריטי כי כל service יוצר `OpenAI(...)` כבר ב-import. אחריו: `FastAPI()`, mount ל-`/static` ו-include ל-6 routers. משתנה ה-`templates` שלא היה בשימוש הוסר. `python main.py` מאזין על 127.0.0.1:8000 עם reload ופותח דפדפן. אם מוגדר `PORT`, השרת מאזין על `0.0.0.0` בלי reload.

### 5.2 `routers/`

| קובץ | נתיבים | הערות |
|---|---|---|
| `base_router.py` | `GET /`, `/modules`, `/module/{id}`, `/dashboard` | נתוני ה-dashboard **כתובים קבוע בקוד** |
| `ai_router.py` | `POST /ask_ai` | גוף JSON פגום מחזיר **500**, לא 400 (xfail) |
| `run_router.py` | `POST /run` | `exec()` בתוך תהליך השרת, **בלי בידוד** (סעיף 8) |
| `automaton_router.py` | `GET /automaton`, `POST /generate_automaton` (form) | מחזיר JSON למרות `response_class=HTMLResponse` |
| `pda_router.py` | `GET /pda`, `POST /pda/generate` (form), `/pda/simulate`, `/pda/simulate/tree`, `/pda/generate_and_simulate/tree` | הנתיב האחרון לא בשימוש בממשק |
| `tm_router.py` | `GET /tm`, `POST /tm/generate`, `/tm/init`, `/tm/step`, `/tm/run` | `/tm/run` לא בשימוש בממשק. `/tm/init` לא מוודא שה-spec תקין |

אחרי שלב 2 כל הדפים משתמשים ב-`TemplateResponse(request, name, ctx)` ובנתיב תבניות מוחלט.

### 5.3 `services/`

- **`ai_service.py`**: `rate_limited(ip)` (10 בקשות ל-5 דקות, נשמר בזיכרון; גם שאלה ריקה נספרת) ו-`process_ai_question`. **הוחזר ל-`gpt-4o-mini` עם `max_tokens=400`**, כי ה-o3-mini היה ניסוי. יש לזה בדיקה.
- **`module_service.py`**: `strip_html` ו-`build_module_summary` (עם cache בזיכרון). נבדק על כל 19 המודולים.
- **`language_spec_service.py`**:
  - `check_language_regularity` משתמש ב-`o3-mini` עם `reasoning_effort="low"` ו-role `developer`, בלי `temperature` או `max_tokens`. זו קריאה תקינה למודלי o, ויש לה בדיקה. ה-`return` הכפול הוסר.
  - `build_language_spec` משתמש ב-`gpt-4.1`.
- **`dfa_validator.py`**: `run_dfa` (סימבול מחוץ לאלפבית נחשב דחייה, מעבר חסר זורק שגיאה) ו-`validate_dfa_against_spec` (100 פחות 15 לכל טעות, לא יורד מתחת ל-0). ה-import שלא היה בשימוש הוסר, ו-`print` הוחלף ב-`logging`.
- **`automaton_service.py`**: צינור ה-DFA: רגולריות → SPEC → `build_dfa_from_spec` → `validate_and_fix_dfa` → ציון.
  - **באג (xfail):** ענף ה-Repair (`score >= 85`) מופיע אחרי `score >= 70: return`, ולכן `repair_dfa` הוא קוד מת. ציון 85 מוצג כ-`approximate` בלי ניסיון תיקון.
  - **באג (xfail):** מצב `TRAP` שה-LLM סימן כמקבל נשאר מקבל.
  - קוד מת: `fallback_even_length_dfa`, `is_non_regular_text`, `check_regular_with_gpt`. ההחלטה עליו נדחתה לשלב 3.
  - כל ה-`print` הוחלפו ב-`logging`.
- **`pda_service.py`**: `_normalize_symbol`, `_normalize_push_list`, `_normalize_pda` ו-`generate_pda` (`gpt-4.1`).
  - `_index` שומר את המיקום **המקורי**, ולכן מעבר פגום שדולג משאיר "חור" במספור.
  - **סדר ה-push (מתועד בבדיקה):** האיבר הראשון ברשימה מגיע לראש המחסנית. זה הפוך למה שכתוב בפרומפט ובהערות ("bottom to top").
- **`pda_simulator.py`**: `run_pda`. מבצע BFS עם `visited`, מקבל לפי מצב סופי, ועוצר לפי `max_steps` ו-`max_configs`. כיסוי 100%.
- **`npda_tree_engine.py`**: `run_npda_with_tree`.
  - **מתועד:** קונפיגורציות כפולות נכנסות לעץ, כי בדיקת ה-`visited` מתבצעת אחרי ההוספה. הכפולה נשארת עלה לא מורחב שאינו "מת".
  - דורש PDA מנורמל (`KeyError` על `pop` חסר).
- **`tm_service.py`**: `generate_tm_from_nl` (ברירת מחדל `gpt-4o-mini`, או `TM_MODEL`) עם עד ניסיון תיקון אחד. **תוקן:** ניסיון התיקון שולח עכשיו למודל את הפלט המקורי שלו במקום `"INVALID"`.
- **`tm_simulator.py`**: `validate_tm_spec`, `init_config`, `step_tm` (stateless), `run_tm`. כיסוי 99%.
- **`tm_language_library.py`**: 4 מכונות טיורינג מוכנות שנכתבו ידנית. **עדיין לא מחוברות לממשק.**
  - **באג שהתגלה בבדיקות (xfail):** המכונות `anbn` ו-`anbncn` לא בודקות את סדר האותיות. `anbn` מקבלת `abab`, ו-`anbncn` מקבלת `abcabc`, שמופיעה ברשימת הדחייה שלה עצמה.

### 5.4 `templates/` ו-`static/`

- **`modules.html` + `modules.js`**: רשימת המודולים, חיפוש וסינון לפי רמה.
- **`module.html` + `module.js`**: 5 טאבים, Ace + `/run`, שאלון עם ציון, וצ'אט AI.
- **`dashboard.html`**: אין אליו קישור, והנתונים מזויפים.
- **`automaton.html`, `pda.html`, `tm.html`**: Tailwind ו-Cytoscape, בלי קישור חזרה לדף הבית.
- **`static/content/`**: אחרי שלב 2 כל 19 המודולים באותה סכמה, ובאינדקס אותן כותרות כמו במודולים. סכמה בסעיף 7.
- **`style.css`**: יש כפילויות (`.tp-nav`, `.tp-list`, `.tp-card-link`), ויש מחלקות שמשמשות בקוד אבל לא מוגדרות (`tp-input`, `tp-modules-grid`, `tp-example`, `tp-exercise`, `tp-textarea`).

---

## 6. ארכיטקטורה

```
Browser (HTML + Vanilla JS; Tailwind/Cytoscape/Ace מ-CDN)
   │  GET page            │  fetch JSON
   ▼                      ▼
FastAPI (main.py) ── routers/* ── services/* ── OpenAI (sync client)
   │                                   └── סימולטורים מקומיים (Python טהור)
   └── /static  (content JSON, JS, CSS)
```

- **אין מסד נתונים ואין משתמשים.** ה-state נשמר בזיכרון התהליך (rate limit, cache) או בדפדפן. התקדמות הלומד לא נשמרת.
- **הקורס:** `module.js` קורא את ה-JSON ישירות מ-`/static`. השרת מעורב רק ב-`/run` וב-`/ask_ai`.
- **DFA:** 3 קריאות LLM (רגולריות, SPEC, DFA). ה-repair לא מגיע לביצוע. הסימולציה רצה בצד הלקוח.
- **PDA:** קריאת LLM אחת. הסימולציה ועץ החישוב רצים בשרת.
- **TM:** קריאת LLM אחת, ועוד אחת לתיקון אם צריך. הסימולציה מתבצעת צעד-צעד מול השרת, והלקוח מחזיק את ה-config.
- **חסימת event loop:** handlers מוגדרים `async`, אבל הקריאות ל-OpenAI סינכרוניות (שלב 3).

---

## 7. התוכן הלימודי

### 7.1 פייתון: 19 מודולים

- **מתחילים (1–6):** הדפסה, משתנים, קלט/פלט, אופרטורים, תנאים, לולאות.
- **בינוני (7–12):** מחרוזות, רשימות, טאפלים וסטים, מילונים, פונקציות, חריגות.
- **מתקדם (13–19):** OOP (2 מודולים), רקורסיה, סיבוכיות זמן, סיבוכיות מקום, חיפוש, Two Pointers ו-Sliding Window.

**סכמת `module.json` (נאכפת ב-`tests/test_content_schema.py`):**
- `id`: זהה למספר התיקייה.
- `title`: זהה ל-`index.json`.
- `theoryHTML`
- `examples[]`: מחרוזות HTML. הדוגמאות עצמן בבלוקים של `<pre><code>`, וביניהן מחרוזות כותרת `"### ..."` שמוצגות כטקסט גולמי (פער ידוע).
- `exercises[10]`: כל תרגיל `{question, solution}`.
- `quizzes[2]`: כל שאלון `{title, questions[10]}`, וכל שאלה `{question, options, answer}`. `answer` בטווח של `options`, ואין אפשרויות כפולות.
- בכל בלוק קוד ההזחה היא כפולה של 4.

**מה תוקן בשלב 2:**
- **מודול 19:**
  - `id` 15 → 19.
  - 10 הדוגמאות הומרו מ-`{title, code}` ל-HTML בפורמט של שאר המודולים, עם הפלט האמיתי (חושב בהרצה).
  - תוקן הרווח המוביל ב-`k = 3`.
  - פתרון תרגיל 4 תוקן ל-`(1, 4)`.
  - תרגיל 5 נוסח מחדש כספירת זוגות שסכומם ≤ יעד, עם פתרון נכון שאומת בהרצה.
  - כל שאלון הושלם מ-3 ל-10 שאלות.
- **כותרות:** הכותרות ב-`index.json` יושרו לפי `module.json` (מודולים 2, 9, 13, 14, 15). מודול 16 שונה בשני הקבצים ל-"סיבוכיות זמן ריצה (Time Complexity)", כי "חישוביות" הוא מונח שגוי כאן.

### 7.2 אוטומטים

**עדיין אין תוכן לימודי**, יש רק המחוללים והסימולטורים. תוכנית לפורמט תוכן נמצאת בסעיף 10, והיא ממתינה לאישור.

---

## 8. מצב נוכחי

### ✅ עובד, ומכוסה בבדיקות
- כל הדפים מחזירים 200, בלי אזהרות deprecation.
- `/ask_ai`, כולל rate limit ושגיאות.
- `/generate_automaton` עם כל רמות הציון.
- `/pda/*` ו-`/tm/*`.
- כל הסימולטורים.
- תוכן הקורס: כל 19 המודולים עומדים בסכמה.

### ⚠️ באגים ידועים, מתועדים כ-`xfail(strict=True)`

| בדיקה | הבעיה |
|---|---|
| `test_dfa::test_pipeline_score_85_attempts_repair` | ענף ה-Repair לא נגיש |
| `test_dfa::test_fix_sink_is_never_accepting` | TRAP יכול להישאר מקבל |
| `test_tm_language_library` × 2 | `anbn` ו-`anbncn` לא בודקות סדר (`abab`, `abcabc`) |
| `test_routers::test_ask_ai_malformed_json_is_client_error` | JSON פגום מחזיר 500 |
| `test_run_security` × 4 | `/run`: קריאת קבצים, `import os`, גישה ל-`OPENAI_API_KEY`, אין timeout ללולאה אינסופית |

### 🔒 אבטחה
האתר לא פתוח לציבור, ולכן `/run` לא דחוף. **חובה לבודד אותו לפני פתיחה** (שלב 3). בעיות נוספות: אין rate limit לנתיבי האוטומטים, ותשובות ה-AI נכנסות ל-`innerHTML` בלי סינון.

### פערים בממשק (לא טופלו)
- הטאב "תיאוריה" ריק עד שלוחצים עליו.
- ה-playground נשאר על המסך אחרי מעבר טאב.
- כותרות `"###"` בדוגמאות מוצגות כטקסט גולמי.
- `warnings` ו-`note` של ה-DFA לא מוצגים.
- אין קישור חזרה לדף הבית מדפי האוטומטים.
- ה-dashboard מזויף.
- Cytoscape נטען בלי גרסה.
- הדמו "למה אי-דטרמיניזם?" מטעה, כי שתי הסימולציות שהוא משווה מריצות BFS מלא.

---

## 9. בדיקות ואיכות

| קובץ | מה נבדק |
|---|---|
| `conftest.py` | מפתח דמה, fake לכל `client` של OpenAI (קריאה שלא הוגדרה מראש נכשלת), איפוס state בזיכרון, fixtures |
| `test_tm_simulator.py` | `validate_tm_spec` (תקין, 15 סוגי פגמים, אי-דטרמיניזם), step, run, accept, reject, stuck, max_steps, מפתחות סרט מ-JSON |
| `test_tm_language_library.py` | 4 המכונות מול כל הדוגמאות; `list_languages` מול `get_language` |
| `test_pda_simulator.py` | `run_pda` ו-`run_npda_with_tree`: קבלה, דחייה, ε, סדר push, מגבלות, כפילויות בעץ |
| `test_pda_service.py` | נרמול ε, כפילויות, `_index`, יצירה עם mock |
| `test_dfa.py` | `run_dfa`, ניקוד, `validate_and_fix_dfa`, צינור ה-DFA, הוכחת באג ה-Repair, פרמטרי o3-mini |
| `test_module_service.py` | תקציר לכל 19 המודולים, cache |
| `test_content_schema.py` | סכמת `index.json` וכל `module.json`, התאמת כותרות, הזחת קוד |
| `test_routers.py` | כל הדפים, כל ה-API עם mock, שגיאות 400 ו-422, חתימת TemplateResponse |
| `test_run_security.py` | `/run`: מצב נוכחי (xfail); לולאה אינסופית בתהליך-בן עם timeout של 8 שניות |
| `test_project_hygiene.py` | גרסאות נעוצות ותואמות ל-`.venv`, תלויות שהוסרו, אין `print`, נתיב תבניות מוחלט |

**כיסוי לפי קובץ:**

| קובץ | כיסוי |
|---|---|
| `npda_tree_engine`, `pda_simulator`, `dfa_validator`, `tm_language_library`, `ai_service`, `language_spec_service` | 100% |
| כל ה-routers חוץ מ-pda ו-tm | 100% |
| `tm_simulator` | 99% |
| `pda_service` | 97% |
| `module_service` | 91% |
| `tm_service` | 90% |
| `pda_router` | 87% |
| `automaton_service` | 78% (קוד מת) |
| `tm_router` | 77% (ענפי except) |
| `main` | 70% (בלוק `__main__`) |
| **סה"כ** | **92%** |

**לא מכוסה:** JS בצד הלקוח (אין בדיקות דפדפן), ונכונות התשובות בשאלונים מעבר לבדיקת הטווח.

---

## 10. פערים ורעיונות, ושלב 3 (ממתין לאישור)

**שלב 3, לביצוע רק אחרי אישור:**
1. בידוד `/run`: Pyodide בדפדפן מול sandbox בשרת.
2. ענף ה-Repair ב-DFA: תיקון הספים או הסרה.
3. קריאות OpenAI אסינכרוניות ו-rate limit לנתיבי האוטומטים.
4. חיבור `tm_language_library` לממשק כ"דוגמאות מוכנות" (אחרי תיקון `anbn` ו-`anbncn`), וספריות דומות ל-DFA ול-PDA.
5. סינון תשובות ה-AI לפני `innerHTML`.
6. תיקון הדמו "למה אי-דטרמיניזם".
7. תוכן לימודי לאוטומטים בשתי רמות (תיכון ותואר ראשון), בפורמט שתואם ל-`module.json`.

**פערים נוספים (בלי סדר עדיפות מחייב):**
- רמה כפולה (תיכון ותואר) גם בתכני הפייתון.
- שמירת התקדמות.
- בדיקה אוטומטית של תרגילי פייתון.
- אחידות עיצוב בין הקורס לדפי האוטומטים.
- ניקוי CSS.
- `"###"` בדוגמאות.
- dashboard אמיתי, או הסרתו.
- איחוד סדר ה-push בין הפרומפט, ההערות והקוד.
- החזרת 400 ל-JSON פגום ב-`/ask_ai`.

---

## 11. שאלות פתוחות

1. **`/dashboard`:** placeholder להצגה, או שמתחברים לנתונים אמיתיים?
2. **תרגילי פייתון לרמת תואר:** האם להוסיף מודולים נפרדים, או שכבת "העמקה" בתוך כל מודול קיים?
3. **קוד מת ב-`automaton_service`** (`fallback_even_length_dfa`, `check_regular_with_gpt`, `is_non_regular_text`): למחוק יחד עם ההחלטה על ה-Repair?
4. **הכותרות שנבחרו לאינדקס** (לפי `module.json`, ו"סיבוכיות זמן ריצה" במודול 16): האם הן מקובלות?
5. **השאלות שנוספו לשאלוני מודול 19:** כדאי שמורה יעבור עליהן.
