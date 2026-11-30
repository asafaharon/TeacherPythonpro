# TeacherPythonpro

אפליקציית ווב בעברית ללימוד מדעי המחשב, לתלמידי מגמת מדמ"ח 5 יח"ל ולסטודנטים לתואר ראשון.

- **קורס פייתון:** 19 מודולים, ובכל אחד תיאוריה, דוגמאות, תרגילים, שאלונים, עורך קוד וצ'אט AI. הקוד של התלמיד רץ **בדפדפן** (Pyodide), לא על השרת.
- **מעבדת אוטומטים:** יצירה וסימולציה של DFA (`/automaton`), NPDA עם עץ חישוב (`/pda`) ומכונת טיורינג (`/tm`) מתיאור בשפה טבעית, וגם מכונות טיורינג מוכנות.

תיעוד מלא של המבנה, המצב הנוכחי והפערים נמצא ב-[`PROJECT_OVERVIEW.md`](PROJECT_OVERVIEW.md).

## התקנה והרצה

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows  (Linux/macOS: source .venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env          # ואז למלא OPENAI_API_KEY
python main.py                  # http://127.0.0.1:8000
```

## בדיקות

הדרך הפשוטה ב-Windows היא סקריפט אחד שמריץ הכול:

```powershell
.\run_tests.ps1 -Install    # פעם ראשונה: מתקין את requirements-dev.txt ואת Chromium ל-Playwright
.\run_tests.ps1             # בדיקות יחידה ו-API עם כיסוי, ואחריהן בדיקות E2E בדפדפן
.\run_tests.ps1 -SkipE2E    # רק בדיקות יחידה ו-API עם כיסוי
```

אותו דבר ידנית:

```bash
pytest                                                              # יחידה ו-API (בלי E2E)
pytest --cov=services --cov=routers --cov=main --cov-report=term   # עם כיסוי
pytest -m e2e tests/e2e                                             # E2E בדפדפן (Playwright)
```

- **בלי קריאות ל-OpenAI:** בבדיקות היחידה `tests/conftest.py` מחליף את ה-`client` של כל service ב-fake. ב-E2E השרת עולה עם `E2E_FAKE_OPENAI=1`, ובמצב הזה `services/openai_client.py` מחזיר fake דטרמיניסטי (`services/e2e_fake_openai.py`). בלי המשתנה הזה ההתנהגות בפרודקשן לא משתנה.
- **E2E:** כל קובץ בדיקות מעלה שרת uvicorn משלו על פורט פנוי. בדיקות פייתון-בדפדפן צריכות גישה ל-CDN של Pyodide; כשאין רשת הן מסומנות skip עם סיבה.
- **דוחות:** כיסוי ב-`reports/coverage/index.html`, ודוח נגישות (axe) ב-`reports/a11y-report.md`. שניהם נוצרים בכל הרצה ולא נשמרים ב-git.
- **Node:** חלק מבדיקות ה-JS (סניטציה, הודעות שגיאה, שמירת התקדמות, תחביר) רצות דרך `node`. אם Node לא מותקן הן מסומנות skip.
