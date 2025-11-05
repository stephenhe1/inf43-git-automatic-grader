import os
import pandas as pd
import re
from pathlib import Path

def find_latest_gradebook(pattern="IN4MATX_43"):
    """
    Searches the current directory for CSV files containing the given pattern
    in their filenames and returns the latest (most recently modified) one.
    """
    csv_files = [f for f in os.listdir('.') if f.endswith('.csv') and pattern in f]
    if not csv_files:
        raise FileNotFoundError(f"No CSV files found containing '{pattern}' in the name.")

    # Sort by modification time, newest first
    csv_files.sort(key=lambda f: os.path.getmtime(f), reverse=True)
    latest_file = csv_files[0]
    print(f"Detected latest gradebook CSV: {latest_file}")
    return Path(latest_file)


# Path to the RAW, unprocessed CSV file from gradebook.
RAW_GRADEBOOK_PATH = find_latest_gradebook()
# Path for the intermediate, processed CSV file that the autograder will use.
PROCESSED_GRADEBOOK_PATH = Path('grades_homework_2_git.csv')
# Path to the folder containing student submission files (txt, html, etc.)
SUBMISSIONS_FOLDER_PATH = Path('submissions/')
# Name for the new CSV file that will be generated with the final grades
OUTPUT_CSV_PATH = Path('graded_homework_2.csv')

STUDENT_NAME_COLUMN = 'Student'
STUDENT_ID_COLUMN = 'ID'
GRADE_COLUMN_NAME = 'Homework 2: Git (1707208)'

# --- Points Distribution ---
# Define the points for each part of the assignment
POINTS_DISTRIBUTION = {
    'part1': 20,
    'part2': 40,
    'part3': 40,
}

# --- Grading Keywords and Criteria ---
# Define the specific text to look for in each part of the submission
GRADING_CRITERIA = {
    'part1': {
        'keywords': ["start a working area (see also: git help tutorial)"],
        'points_per_keyword': 20
    },
    'part2': {
        'keywords': ['--- a/file1.txt', '+++ b/file1.txt', 'commit', 'diff --git'],
        'points_per_keyword': 8,
        'author_check': True,
        'author_points': 8
    },
    'part3': {
        'keyword': 'commit',
        'required_count': 5,
        'points_per_missing': 8
    }
}

def choose_columns(input_path, output_path):
    """
    Reads a raw CSV gradebook, selects a specific subset of columns,
    and saves it to a new file for the autograder to use.
    """
    df = pd.read_csv(input_path)

    selected_columns = ['Student', 'ID', 'SIS User ID', 'SIS Login ID', GRADE_COLUMN_NAME]

    missing_cols = [col for col in selected_columns if col not in df.columns]
    if missing_cols:
        raise KeyError(f"The following required columns are missing from the raw gradebook: {missing_cols}")

    df_selected = df[selected_columns]
    df_selected = df_selected.iloc[2:].reset_index(drop=True)
    df_selected.to_csv(output_path, index=False)

def preprocess_student_data(df):
    """
    Cleans student names and creates a unique identifier for matching.
    """
    processed_df = df.copy()

    # Clean the 'Student' column by removing commas, spaces, dashes and making it lowercase
    processed_df['clean_student_name'] = processed_df[STUDENT_NAME_COLUMN].str.replace('.', '').str.replace(',',
                                                                                                            '').str.replace(
        ' ', '').str.replace('-', '').str.lower()

    # Create a unique ID by combining the cleaned name and the student ID
    # Convert ID to string to handle cases where it might be a float or integer
    processed_df['unique_id'] = processed_df['clean_student_name'] + '_' + \
                                df[STUDENT_ID_COLUMN].astype(str).str.split('.').str[0]

    return processed_df

def strip_all_suffixes(filename: str) -> str:
    """
    Remove all extensions: 'foo.txt.rtf' -> 'foo', 'bar.tar.gz' -> 'bar'
    """
    name = str(filename).strip()
    p = Path(name)
    # strip every suffix in order (preserves basename if subdirs present)
    while True:
        suffix = Path(name).suffix
        if not suffix:
            break
        name = name[: -len(suffix)]
    return Path(name).name  # final basename without any suffixes

def parse_canvas_style_filename(filename: str):
    import re
    try:
        stem = strip_all_suffixes(filename)   # <-- use this
    except Exception:
        return None, None, None

    tokens = [t.strip() for t in stem.split('_') if t.strip()]
    if len(tokens) < 4:
        return None, None, None

    netid = tokens[-1].strip().lower()
    netid = re.sub(r'-\d+$', '', netid).strip()  # remove Canvas “-1”, “-2”, etc.

    last_num_idx = -1
    for i, tok in enumerate(tokens):
        if tok.isdigit():
            last_num_idx = i
    if last_num_idx == -1:
        return None, None, None

    name_tokens = tokens[last_num_idx + 1:-1]
    if not name_tokens:
        return None, None, None

    first = name_tokens[0].strip()
    last  = " ".join(name_tokens[1:]).strip() if len(name_tokens) > 1 else ""
    return first or None, last or None, netid or None

def parse_any_submission_filename(filename: str):
    f, l, n = parse_canvas_style_filename(filename)
    if n:
        return f, l, n
    f, l, n = parse_filename_info(filename)
    if all([f, l, n]):
        return f, l, n
    return None, None, None

def match_files_to_students(df, submissions_folder):
    """
    Matches students using SIS Login ID (NetID) and classifies submissions:
      - matched .txt
      - submitted but wrong extension (e.g., .rtf/.html)
      - .txt but NetID not in gradebook
      - bad filenames (cannot parse a NetID)
      - no submission
    """
    print("--- File Matching Report ---")

    try:
        existing_files = os.listdir(submissions_folder)
    except FileNotFoundError:
        print(f"Error: The directory '{submissions_folder}' was not found.")
        df['submission_file'] = None
        return df

    # Normalize gradebook NetIDs (strip domain if present)
    def _gb_netid(x: str) -> str:
        x = (str(x) if pd.notna(x) else '').strip().lower()
        return x.split('@')[0] if x else ''

    df['__gb_netid'] = df['SIS Login ID'].apply(_gb_netid)
    gradebook_netids = set(df['__gb_netid']) - {''}

    # Buckets
    netid_to_txt = {}                 # valid .txt mapped by netid (used for grading)
    wrong_ext_by_netid = {}           # files that parse to netid but wrong extension
    txt_unmatched = []                # .txt files whose netid not in gradebook
    bad_filenames = []                # files we can't parse a netid from (any extension)

    # Scan folder
    for filename in existing_files:
        path = Path(filename)
        suffix = path.suffix.lower()
        # Try to parse a netid from ANY filename (regardless of extension)
        first, last, netid = parse_any_submission_filename(filename)

        if netid:  # we found a netid in the name
            if suffix == '.txt':
                if netid in gradebook_netids:
                    # Good, map for grading
                    netid_to_txt[netid] = filename
                else:
                    # It's a .txt but the netid isn't in the gradebook
                    txt_unmatched.append(filename)
            else:
                # Parsed netid but wrong extension
                wrong_ext_by_netid.setdefault(netid, []).append(filename)
        else:
            # Could not parse any netid from this filename (might be generic like hw2.txt)
            bad_filenames.append(filename)

    # Attach matched .txt (by netid) to students
    df['submission_file'] = df['__gb_netid'].map(netid_to_txt).astype(object)

    # Mark students who submitted in wrong format (non-.txt but parseable)
    df['submitted_wrong_format'] = df['__gb_netid'].apply(
        lambda nid: nid in wrong_ext_by_netid
    )

    # Compute counts
    students_with_txt = int(df['submission_file'].notna().sum())
    students_with_wrong_format = len([f for f in existing_files if not f.lower().endswith('.txt')])
    students_without_any = int((df['submission_file'].isna() & ~df['submitted_wrong_format']).sum())

    print(f"Students with files (.txt matched): {students_with_txt}")
    print(f"Students with submissions in wrong format (non-.txt): {students_with_wrong_format}")
    print(f"Students without any parsable submission: {students_without_any}")

    # Detailed lists
    if wrong_ext_by_netid:
        print("\nSubmissions present but wrong format (non-.txt):")
        for nid, files in wrong_ext_by_netid.items():
            for f in files:
                print(f" - {f}  (netid: {nid})")

    if txt_unmatched:
        print("\nTXT files whose NetID is not in the gradebook (likely wrong NetID or cross-section):")
        for f in txt_unmatched:
            print(f" - {f}")

    # Bad filenames (no netid parsed at all)
    bad_files_txt = [f for f in bad_filenames if f.lower().endswith('.txt')]
    bad_files_other = [f for f in bad_filenames if not f.lower().endswith('.txt')]

    if bad_files_txt:
        print("\nTXT files with unexpected filename format (cannot parse NetID):")
        for f in bad_files_txt:
            print(f" - {f}")

    if bad_files_other:
        print("\nNon-TXT files with unexpected filename format (cannot parse NetID):")
        for f in bad_files_other:
            print(f" - {f}")

    print("---------------------------\n")
    return df

def grade_single_submission(file_path, filename=None):
    if not file_path or not os.path.exists(file_path):
        return {'part1': 0, 'part2': 0, 'part3': 0}

    try:
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()
    except Exception as e:
        print(f"Could not read file {file_path}: {e}")
        return {'part1': 0, 'part2': 0, 'part3': 0}

    scores = {'part1': 0, 'part2': 0, 'part3': 0}
    parts = re.split(r'---\s*Part\s*\d+\s*---', content, flags=re.IGNORECASE)

    # --- Grade Part 1 ---
    if len(parts) > 1:
        part1_content = parts[1]
        criteria = GRADING_CRITERIA['part1']
        if all(kw in part1_content for kw in criteria['keywords']):
            scores['part1'] = POINTS_DISTRIBUTION['part1']

    # --- Grade Part 2 ---
    if len(parts) > 2:
        part2_content = parts[2]
        criteria = GRADING_CRITERIA['part2']

        for keyword in criteria['keywords']:
            if keyword.lower() in part2_content.lower():
                scores['part2'] += criteria['points_per_keyword']

        if criteria.get('author_check') and isinstance(filename, str) and filename:
            first, last, netid = parse_any_submission_filename(filename)
            if author_identity_ok(part2_content, first, last, netid):
                scores['part2'] += criteria.get('author_points', 0)

        scores['part2'] = min(scores['part2'], POINTS_DISTRIBUTION['part2'])

    # --- Grade Part 3---
    if len(parts) > 3:
        part3_content = parts[3]
        criteria = GRADING_CRITERIA['part3']
        commit_count = part3_content.lower().count(criteria['keyword'])
        if commit_count >= criteria['required_count']:
            scores['part3'] = POINTS_DISTRIBUTION['part3']
        else:
            missing = criteria['required_count'] - commit_count
            deduction = missing * criteria['points_per_missing']
            scores['part3'] = max(0, POINTS_DISTRIBUTION['part3'] - deduction)

    return scores

def parse_filename_info(filename: str):
    try:
        base = strip_all_suffixes(filename)   # <-- use this
    except Exception:
        return None, None, None

    parts = [p.strip() for p in base.split('_') if p.strip()]
    if len(parts) < 3:
        return None, None, None

    first, last, netid = parts[0], parts[1], parts[2].lower()

    # guard against mis-parsing Canvas-style or numeric netids
    if any(ch.isdigit() for ch in (first + last)) or netid.isdigit():
        return None, None, None

    return first, last, netid

def author_identity_ok(part2_content: str, first: str, last: str, netid: str) -> bool:
    if not all([first, last, netid]):
        return False

    pattern = re.compile(r'^Author:\s*(.+?)\s*<([^>]+)>$', re.MULTILINE)
    clean = lambda s: re.sub(r'[^a-z0-9]', '', s.lower())

    first_c = clean(first)
    last_c  = clean(last)
    expected_email = f"{netid.lower()}@uci.edu"

    for m in pattern.finditer(part2_content):
        name_raw = m.group(1)
        email = m.group(2).strip().lower()
        name_c = clean(name_raw)

        # name contains first and last in order
        has_first = first_c in name_c
        has_last  = last_c in name_c
        in_order  = name_c.find(first_c) <= name_c.rfind(last_c)

        name_ok = has_first and has_last and in_order
        email_ok = (email == expected_email)

        if name_ok and email_ok:
            return True
    return False

def run_autograder():
    print("Starting the autograding process...")

    # 1. Pre-process the raw gradebook to select only the necessary columns
    print(f"\n--- Step 1: Preprocessing Raw Gradebook ---")
    try:
        choose_columns(RAW_GRADEBOOK_PATH, PROCESSED_GRADEBOOK_PATH)
        print(f"Successfully created '{PROCESSED_GRADEBOOK_PATH}' from '{RAW_GRADEBOOK_PATH}'.")
    except FileNotFoundError:
        print(f"Error: The raw gradebook CSV file was not found at '{RAW_GRADEBOOK_PATH}'. Aborting.")
        return
    except KeyError as e:
        print(f"Error processing raw gradebook: {e}. Aborting.")
        return
    except Exception as e:
        print(f"An unexpected error occurred during preprocessing: {e}. Aborting.")
        return

    # 2. Load and preprocess the student data from the newly created file
    print(f"\n--- Step 2: Loading and Cleaning Student Data ---")
    try:
        df_original = pd.read_csv(PROCESSED_GRADEBOOK_PATH)
        print("Student data loaded successfully.")
    except FileNotFoundError:
        print(f"Error: The processed gradebook file '{PROCESSED_GRADEBOOK_PATH}' was not found. Aborting.")
        return

    df = preprocess_student_data(df_original)
    print(df.head())

    # 3. Match files and generate the initial report
    print(f"\n--- Step 3: Matching Submissions to Students ---")
    df = match_files_to_students(df, SUBMISSIONS_FOLDER_PATH)

    # 4. Grade each submission
    print("--- Step 4: Grading Submissions ---")
    all_scores = []
    for index, row in df.iterrows():
        file_name = row['submission_file']
        full_path = SUBMISSIONS_FOLDER_PATH / file_name if pd.notna(file_name) else None
        scores = grade_single_submission(full_path, filename=file_name)
        all_scores.append(scores)

    print("All submissions have been graded.")
    # Convert the list of score dictionaries into a new DataFrame
    scores_df = pd.DataFrame(all_scores, index=df.index)
    scores_df.rename(columns={
        'part1': 'Part 1 Score',
        'part2': 'Part 2 Score',
        'part3': 'Part 3 Score'
    }, inplace=True)

    # 5. Combine original data with new scores
    final_df = pd.concat([df_original, scores_df], axis=1)
    final_df[GRADE_COLUMN_NAME] = scores_df.sum(axis=1)

    # Convert ID columns to integers to remove the '.0' formatting.
    id_cols_to_convert = [STUDENT_ID_COLUMN, 'SIS User ID']
    for col in id_cols_to_convert:
        if col in final_df.columns:
            final_df[col] = pd.to_numeric(final_df[col], errors='coerce')
            final_df[col] = final_df[col].astype('Int64')

    # 6. Save the results to a new CSV file
    try:
        final_df.to_csv(OUTPUT_CSV_PATH, index=False)
        print(f"\n--- Grading Complete! ---")
        print(f"Results saved to '{OUTPUT_CSV_PATH}'")
    except Exception as e:
        print(f"\nError: Could not save the output file. {e}")

if __name__ == "__main__":
    run_autograder()