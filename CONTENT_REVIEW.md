# Content waiting for the teacher's review (Python modules)

Every pedagogical text that was added or changed in the content review of the Python track.
**חדש** = new text, **שונה** = an existing text that was changed. Module 19 (approved) was not touched.

How it was checked: every code block, every exercise solution and every quiz snippet was run
with Python; each quiz snippet prints exactly the answer marked as correct.
`tests/test_content_schema.py` now also checks that all of this code compiles.

## שונה – fixes

### Quiz questions whose code was written on one line (46 questions)
The code was squeezed onto one line with `;`, which is not valid Python when a compound
statement (`if`/`for`/`while`/`def`/`class`/`try`) follows `;` – and in some questions it
meant something else (`def f(): print("x"); f()` puts the call *inside* the function, so
nothing is printed, while the marked answer was "x"). The code moved to a new field `code`,
shown as a multi-line block under the question; the question text became
"מה הפלט של הקוד הבא?" / "מה יודפס בקוד הבא?". Options and answers are unchanged except where
noted below.

| Module | Quiz (0 = first) | Questions (1-based) |
|---|---|---|
| 5 | 0 | 2, 4, 6, 8, 10 |
| 5 | 1 | 1, 2, 3, 4, 7, 8 |
| 6 | 0 | 2 |
| 6 | 1 | 2, 5, 6, 7 |
| 8 | 1 | 4 |
| 9 | 0 | 6 |
| 10 | 1 | 8, 9 |
| 11 | 0 | 3, 7, 9 |
| 11 | 1 | 2, 3, 6, 8, 9, 10 |
| 12 | 0 | 7 |
| 12 | 1 | 2, 3, 5, 7, 9 |
| 13 | 0 | 10 |
| 13 | 1 | 2, 4, 8, 9 |
| 14 | 0 | 4, 6 |
| 14 | 1 | 3, 7 |
| 15 | 0 | 3 |
| 16 | 0 | 6 |

Content changes beyond the layout:
- **Module 13, quiz 0, question 10**: the correct option was `<class 'Dog'>`; Python prints
  `<class '__main__.Dog'>`. The option text was corrected.
- **Module 12, quiz 1, question 3**: the text now says that nofile.txt does not exist.
- **Module 15, quiz 0, question 3**: was "מה הפלט של הפונקציה: def countdown(3)?" (not Python);
  now "מה יודפס בקריאה countdown(3)?" with the function from the lesson.
- **Module 16, quiz 0, question 6**: asked "מה הפלט" while the answer is a complexity class;
  now "מה סיבוכיות הזמן של הקוד הבא, כאשר n הוא אורך הרשימה?".

### Examples and solutions
- **Module 7, example 6**: `text[0:5]` of "תכנות בפייתון" is "תכנות"; the comment said "תכנו".
- **Module 6, example 2**: the output comment now includes the printed word: "נשאר: 5 … נשאר: 1".
- **Module 9** (sets): "(הסדר עשוי להשתנות)" added to the printed set – the order of a set is not fixed.
- **Module 13, solution 2**: used `Person` without defining it; the class definition was added.
- **Module 16, solutions 7 and 10**: called `binary_search`, which the module never defines; the
  function was added to both solutions.

## חדש – additions (theory section + 2 examples + 2 exercises each)

- **Module 4 – the `math` and `random` modules**: `import`, `math.sqrt/floor/ceil/pi`,
  `random.randint` (inclusive), `random.choice`. Exercises 11 (two dice) and 12 (diagonal of a square).
- **Module 6 – `range` with a step and nested loops**: three-argument `range`, counting down,
  a multiplication table with `end=" "`. Exercises 11 (20 to 0 in steps of 5) and 12 (multiplication table 1–10).
- **Module 11 – `return` vs `print`, local and global variables**: `None` from a function without
  return, a local variable outside its function, `global`. Exercises 11 (rectangle areas, why return)
  and 12 (max of three without `max`).
- **Module 18 – selection sort and bubble sort**: `sorted` vs `.sort()`, both algorithms, O(n²) vs
  O(n log n), sorting and then binary search. Exercises 11 (descending selection sort) and 12 (counting swaps).

The quizzes were not extended (each stays at 10 questions); the four modules above now have
12 exercises instead of 10.
