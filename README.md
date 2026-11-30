# TeacherPythonpro

אפליקציית ווב בעברית ללימוד מדעי המחשב, לתלמידי מגמת מדמ"ח 5 יח"ל ולסטודנטים לתואר ראשון.

- **קורס פייתון:** 19 מודולים, ובכל אחד תיאוריה, דוגמאות, תרגילים, שאלונים, עורך קוד וצ'אט AI.
- **מעבדת אוטומטים:** יצירה וסימולציה של DFA (`/automaton`), NPDA עם עץ חישוב (`/pda`) ומכונת טיורינג (`/tm`) מתיאור בשפה טבעית.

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

```bash
pip install -r requirements-dev.txt
pytest                                                        # כל הבדיקות
pytest --cov=services --cov=routers --cov=main --cov-report=term   # עם כיסוי
```

הבדיקות לא פונות ל-OpenAI: `tests/conftest.py` מחליף את ה-`client` של כל service ב-fake. בדיקה שמגיעה לקריאה שלא הוגדרה לה מראש נכשלת.
בדיקות שמסומנות `xfail(strict=True)` מתעדות באגים ידועים, וחלקן מתעדות את מצב האבטחה של `/run`. כשבאג כזה מתוקן הבדיקה נכשלת כ-XPASS, וזה הסימן להסיר את הסימון.

> ⚠️ `POST /run` מריץ קוד משתמש בתוך תהליך השרת ללא בידוד. אסור לפתוח את האתר לציבור לפני שזה מטופל.
