# INF43 Git Automatic Grader

This repository contains an **automatic grading script** for *INF43 – Introduction to Software Engineering*, specifically for **Homework 2: Git**.
 The script is designed to streamline grading by analyzing student submissions, assigning points automatically based on their Git logs, and exporting results to a CSV file that can be imported into Canvas (instead of typing grades manually).

------

## 📁 Repository Overview

- `submissions/`
   Folder containing **student submissions** for Homework 2.
  - These are downloaded from the Canvas **HW2 assignment** (e.g., “Homework 2: Git”) and unzipped here.
- `2025-10-28T0847_Grades-IN4MATX_43_LEC_A__INTR.csv`
   Canvas **gradebook export** used by the script to get student IDs, names, and other info.
- Grading script (e.g., `main.py`)
   The Python script that:
  - Reads the Canvas gradebook CSV.
  - Processes files in `submissions/`.
  - Applies the grading rules.
  - Exports a CSV with HW2 grades.

The script **exports a CSV** that includes a column corresponding to **Homework 2: Git**. Once the grader is polished, you will typically only need to keep that column and import it back into Canvas.

------

## ⚙️ Workflow

### 1. Download and prepare submissions

1. In Canvas, go to **Homework 2: Git**.
2. Download all student submissions as a ZIP.
3. Unzip the contents into the `submissions/` folder so that each student’s submission is available there (as text, HTML, etc.).

### 2. Prepare the gradebook CSV

1. Export the gradebook from Canvas.
2. Place the file (e.g.
    `2025-10-28T0847_Grades-IN4MATX_43_LEC_A__INTR.csv`) in the repo root.
3. The script uses this file to:
   - Match student IDs.
   - Match names.
   - Attach HW2 grades to the correct students.

### 3. Run the grading script

From the repository root:

```
python main.py
```

What the script does:

- Iterates through each student’s submission in `submissions/`.
- Applies Part 1, Part 2, and Part 3 checks (described below).
- Computes a total score out of 100.
- Writes the results to a new CSV file (e.g. `hw2_git_grades.csv`).

### 4. Import grades into Canvas

1. Open the exported grades CSV.
2. Keep the column corresponding to **“Homework 2: Git (1707208)”** (this is the HW2 grade).
3. Import this CSV into Canvas gradebook.
4. Canvas will match the grades to the correct students using the IDs in the CSV.

------

## 🧮 Grading Criteria & Point Distribution

The current point distribution is:

- **Part 1:** 20 points
- **Part 2:** 40 points
- **Part 3:** 40 points

You can **change the point distribution and grading rules in the script** if needed.

------

## 🛠 Customizing the Grading

Inside the script, you can:

- Adjust **point values** for each part (Part 1 / 2 / 3).
- Change or extend the **keywords** used to detect Git actions.
- Refine how commits are counted or how edge cases are handled.

This makes it easy to adapt the grader for future offerings of the course or slightly different versions of the Git assignment.