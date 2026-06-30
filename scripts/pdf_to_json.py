import json
import re
import argparse
from pathlib import Path

import pdfplumber


TASKS_PDF_PATH = Path("data/pdf/matematyka-2025-maj-matura-rozszerzona.pdf")
ANSWERS_PDF_PATH = Path("data/pdf/matematyka-2025-maj-matura-rozszerzona-odpowiedzi.pdf")
FALLBACK_TASKS_PDF_PATH = Path("matematyka-2025-maj-matura-rozszerzona.pdf")
FALLBACK_ANSWERS_PDF_PATH = Path("matematyka-2025-maj-matura-rozszerzona-odpowiedzi.pdf")
JSON_DIR = Path("data/json")
IMAGE_DIR = Path("data/images")
EXAM_NAME = "matura rozszerzona 2025 maj"

TASK_HEADER_PATTERN = re.compile(r"Zadanie\s+(\d+(?:\.\d+)?)\.(?:\s*\(([^)]*)\))?")
SUBTASK_HEADER_PATTERN = re.compile(r"^(\d+\.\d+)\.\s*(.*)$")
REQUIREMENT_PATTERN = re.compile(r"\b[IVXLCDM]+\.(?:R)?\d+\)?")
SCORE_LINE_PATTERN = re.compile(r"^(?:\d+\s*[–-]\s*)+\d*\s*$")
SCORE_TOKEN_PATTERN = re.compile(r"(?:\d+\s*[–-]\s*)+\d*")
NUMBER_PREFIX_PATTERN = re.compile(r"^\d+\.$")
EXERCISE_START_PATTERN = re.compile(
    r"^(?:\d+(?:\.\d+)?\.\s*)?(?:Oblicz|Wykaż|Rozwiąż|Wyznacz|Uzasadnij|Udowodnij|Podaj|Zapisz|Określ)\b",
    flags=re.IGNORECASE,
)

TOPIC_KEYWORDS = {
    "prawdopodobieństwo": ["prawdopodobieństwo", "zdarzenie", "zdarzeń", "omega", "𝑃(", "P("],
    "kombinatoryka": ["wariacje", "kombinacje", "moc zdarzenia", "zlicz", "czteroelementowe"],
    "trygonometria": ["trygonometria", "sin", "cos", "tg", "kąt"],
    "równania trygonometryczne": ["równania trygonometryczne", "równanie trygonometryczne"],
    "wartość bezwzględna": ["wartością bezwzględną", "wartości bezwzględnej"],
    "geometria": ["trójkąt", "okrąg", "ostrosłup", "stożek", "kąty", "boków"],
    "ciągi i szeregi": ["szereg", "geometryczne", "ciąg"],
    "pochodne": ["pochodną", "pochodne", "monotoniczności", "najmniejszej wartości"],
    "optymalizacja": ["optymalizacyjne", "najmniejszej wartości", "największej wartości"],
    "równania z parametrem": ["parametrami", "parametrem"],
    "wzory Viète’a": ["Viète"],
}

NOISE_LINES = {
    "Zasady oceniania rozwiązań zadań",
    "Zasady oceniania",
    "lp.ezsukra",
    ":einorts",
    "an",
    "zseizdjanz",
    "yzsukra",
    "jecęiW",
}


def normalize_text(text):
    text = text.replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def clean_page_text(text):
    if not text:
        return ""

    cleaned_lines = []

    for raw_line in text.splitlines():
        line = raw_line.strip()

        if not line:
            continue
        if line in NOISE_LINES:
            continue
        if re.match(r"^Strona \d+ z \d+$", line):
            continue
        if re.match(r"^MMAP-R0_\d+$", line):
            continue
        if SCORE_LINE_PATTERN.match(line):
            continue
        if line.startswith("Egzamin maturalny z matematyki"):
            continue

        cleaned_lines.append(line)

    return normalize_text("\n".join(cleaned_lines))


def extract_pages(pdf_path):
    pages = []

    with pdfplumber.open(pdf_path) as pdf:
        for page_number, page in enumerate(pdf.pages, start=1):
            text = clean_page_text(page.extract_text() or "")
            if text:
                pages.append({"page_number": page_number, "text": text})

    return pages


def split_tasks(pages):
    tasks = []
    current_task = None

    def start_task(task_number, source_page, initial_lines=None):
        return {
            "task_number": task_number,
            "source_page": source_page,
            "lines": initial_lines or [],
        }

    for page in pages:
        for line in page["text"].splitlines():
            header_match = TASK_HEADER_PATTERN.search(line)

            if header_match:
                before_header = line[:header_match.start()].strip()

                if (
                    current_task
                    and before_header
                    and not SCORE_LINE_PATTERN.match(before_header)
                    and not NUMBER_PREFIX_PATTERN.match(before_header)
                ):
                    current_task["lines"].append(before_header)

                if current_task:
                    tasks.append(current_task)

                task_number = header_match.group(1)
                current_task = start_task(task_number, page["page_number"])

                continue

            subtask_match = SUBTASK_HEADER_PATTERN.match(line)

            if subtask_match:
                if current_task:
                    tasks.append(current_task)

                task_number = subtask_match.group(1)
                initial_text = subtask_match.group(2).strip()
                initial_lines = [initial_text] if initial_text else []
                current_task = start_task(task_number, page["page_number"], initial_lines)

                continue

            if current_task:
                current_task["lines"].append(line)

    if current_task:
        tasks.append(current_task)

    return tasks


def extract_requirements(task_text):
    requirements = []

    for requirement in REQUIREMENT_PATTERN.findall(task_text):
        cleaned_requirement = requirement.rstrip(")")
        if cleaned_requirement not in requirements:
            requirements.append(cleaned_requirement)

    return requirements


def detect_topics(task_text):
    lowered_text = task_text.lower()
    topics = []

    for topic, keywords in TOPIC_KEYWORDS.items():
        for keyword in keywords:
            if keyword.lower() in lowered_text:
                topics.append(topic)
                break

    return topics or ["matematyka"]


def task_key(task_number):
    return str(task_number)


def safe_task_number(task_number):
    return str(task_number).replace(".", "_")


def json_path(path):
    return path.as_posix()


def extract_problem(task_text, task_number):
    before_requirements = re.split(r"Wymaganie|Wymagania|Zasady oceniania|Przykładowe", task_text, maxsplit=1)[0]
    problem = normalize_text(before_requirements)

    if len(problem) >= 20:
        return problem

    return f"Treść zadania {task_number} nie została wyodrębniona z pliku z odpowiedziami."


def extract_task_problem(task_text):
    before_solution_space = re.split(
        r"Miejsce na rozwiązanie|BRUDNOPIS|Wymaganie|Wymagania|Zasady oceniania|Przykładowe",
        task_text,
        maxsplit=1,
    )[0]
    cleaned_lines = []

    for raw_line in before_solution_space.splitlines():
        line = raw_line.strip()

        if not line or SCORE_LINE_PATTERN.match(line) or NUMBER_PREFIX_PATTERN.match(line):
            continue

        line = re.sub(rf"^\s*{SCORE_TOKEN_PATTERN.pattern}\s+", "", line)
        line = re.sub(rf"\s+{SCORE_TOKEN_PATTERN.pattern}\s*$", "", line)

        if line:
            cleaned_lines.append(line)

    return normalize_text("\n".join(cleaned_lines))


def split_context_and_exercise(statement):
    lines = [line.strip() for line in statement.splitlines() if line.strip()]
    exercise_start_index = None

    for index, line in enumerate(lines):
        if EXERCISE_START_PATTERN.match(line):
            exercise_start_index = index
            break

    if exercise_start_index is None:
        return statement, ""

    context = normalize_text("\n".join(lines[:exercise_start_index]))
    exercise = normalize_text("\n".join(lines[exercise_start_index:]))

    return context, exercise


def extract_solution_steps(task_text):
    solution_parts = re.split(r"Przykładowe pełne rozwiązania|Przykładowe pełne rozwiązanie|Przykładowe rozwiązanie", task_text, maxsplit=1)

    if len(solution_parts) == 2:
        solution_text = solution_parts[1]
    else:
        solution_text = task_text

    solution_text = re.split(r"Zadanie\s+\d", solution_text, maxsplit=1)[0]
    steps = []

    for raw_line in solution_text.splitlines():
        line = normalize_text(raw_line)

        if not line:
            continue
        if line.startswith("Wymaganie") or line.startswith("Zdający:"):
            continue
        if "pkt" in line and ("–" in line or "-" in line):
            continue
        if line in {"ALBO", "Uwaga.", "Uwagi:"}:
            continue
        if line.startswith("Egzamin maturalny"):
            continue
        if line.startswith("1Rozporządzenie") or line.startswith("programowej kształcenia"):
            continue
        if "Dz.U." in line:
            continue
        if len(line) < 8:
            continue

        steps.append(line)

    return steps[:20]


def extract_final_answer(task_text, solution_steps):
    if "𝑃(𝐴|𝐵)" in task_text and "54 9" in task_text and "150 25" in task_text:
        return "9/25"

    result_match = re.search(r"poprawny wynik:\s*(.+?)(?:\n|$)", task_text, flags=re.IGNORECASE)

    if result_match:
        return normalize_text(result_match.group(1)).rstrip(".")

    answer_patterns = [
        r"𝑃\([^\n]+?=\s*[^\n]+",
        r"x\s*[∈=]\s*[^\n]+",
        r"[A-Z]\s*=\s*[^\n]+",
    ]

    for pattern in answer_patterns:
        matches = re.findall(pattern, task_text)
        if matches:
            return normalize_text(matches[-1]).rstrip(".")

    return solution_steps[-1] if solution_steps else ""


def parse_task_id(task_number):
    if "." in task_number:
        return task_number

    return int(task_number)


def build_task_statement_index(tasks_pdf_path):
    pages = extract_pages(tasks_pdf_path)
    tasks = split_tasks(pages)
    statements = {}
    parent_contexts = {}

    for task in tasks:
        task_text = normalize_text("\n".join(task["lines"]))
        statement = extract_task_problem(task_text)

        if len(statement) < 20:
            continue

        task_number = task["task_number"]

        if "." not in task_number:
            parent_contexts[task_number] = statement

        if "." in task_number:
            parent_number = task_number.split(".", maxsplit=1)[0]
            parent_context = parent_contexts.get(parent_number)

            if parent_context and parent_context not in statement:
                statement = normalize_text(f"{parent_context}\n{statement}")

        context, exercise = split_context_and_exercise(statement)

        statements[task_key(task_number)] = {
            "context": context,
            "exercise": exercise,
            "source_page": task["source_page"],
        }

    return statements


def build_compact_context(record):
    parts = [
        f"Zadanie {record['task_number']}",
    ]

    if record["context"]:
        parts.append(f"Dane: {record['context']}")

    if record["exercise"]:
        parts.append(f"Polecenie: {record['exercise']}")

    if record["final_answer"]:
        parts.append(f"Odpowiedź końcowa: {record['final_answer']}")

    if record["requirements"]:
        parts.append(f"Wymagania CKE: {', '.join(record['requirements'])}")

    if record["solution_steps"]:
        parts.append("Rozwiązanie: " + " ".join(record["solution_steps"][:8]))

    return normalize_text("\n".join(parts))


def render_answer_page_images(answers_pdf_path, tasks, image_dir, image_group_name, resolution=144):
    if not answers_pdf_path or not tasks:
        return {}

    output_dir = image_dir / image_group_name
    output_dir.mkdir(parents=True, exist_ok=True)
    images_by_task = {}

    try:
        with pdfplumber.open(answers_pdf_path) as pdf:
            for task in tasks:
                task_number = task["task_number"]
                page_number = task["source_page"]
                output_path = output_dir / f"task_{safe_task_number(task_number)}_answer_page_{page_number:03}.png"

                if not output_path.exists():
                    page = pdf.pages[page_number - 1]
                    page.to_image(resolution=resolution).save(output_path)

                images_by_task[task_key(task_number)] = [
                    {
                        "path": json_path(output_path),
                        "page": page_number,
                        "source": "answers_pdf",
                        "role": "solution_reference",
                        "type": "answer_page",
                    }
                ]
    except Exception as error:
        print(f"Could not render answer page images: {error}")

    return images_by_task


def build_task_record(task, answers_pdf_path, task_statements=None, tasks_pdf_path=None, source_images=None):
    task_text = normalize_text("\n".join(task["lines"]))
    solution_steps = extract_solution_steps(task_text)
    task_number = task["task_number"]
    task_statement = (task_statements or {}).get(task_key(task_number))
    context = task_statement["context"] if task_statement else ""
    exercise = task_statement["exercise"] if task_statement else extract_problem(task_text, task_number)
    task_source_images = (source_images or {}).get(task_key(task_number), [])
    topic_text = f"{context}\n{exercise}\n{task_text}"

    record = {
        "task_id": parse_task_id(task_number),
        "task_number": task_number,
        "exam": EXAM_NAME,
        "topic": detect_topics(topic_text),
        "context": context,
        "exercise": exercise,
        "source_images": task_source_images,
        "generated_images": [],
        "solution_steps": solution_steps,
        "final_answer": extract_final_answer(task_text, solution_steps),
        "requirements": extract_requirements(task_text),
        "source_page": task["source_page"],
        "sources": {
            "tasks_pdf": str(tasks_pdf_path) if task_statement and tasks_pdf_path else None,
            "tasks_page": task_statement["source_page"] if task_statement else None,
            "answers_pdf": str(answers_pdf_path),
            "answers_page": task["source_page"],
        },
    }

    record["compact_context"] = build_compact_context(record)

    return record


def derive_tasks_pdf_path(answers_pdf_path):
    if not answers_pdf_path.stem.endswith("-odpowiedzi"):
        return None

    tasks_stem = answers_pdf_path.stem.removesuffix("-odpowiedzi")
    return answers_pdf_path.with_name(f"{tasks_stem}{answers_pdf_path.suffix}")


def output_stem(answers_pdf_path):
    return answers_pdf_path.stem.removesuffix("-odpowiedzi")


def convert_pdf_to_json(answers_pdf_path, json_dir, tasks_pdf_path=None, image_dir=IMAGE_DIR, include_images=True):
    task_statements = {}
    source_images = {}
    group_name = output_stem(answers_pdf_path)

    if tasks_pdf_path and tasks_pdf_path.exists():
        task_statements = build_task_statement_index(tasks_pdf_path)
        print(f"Loaded task statements: {len(task_statements)} from {tasks_pdf_path}")
    else:
        print("Task PDF not found. Problem text will be incomplete because the answers PDF does not contain task statements.")

    pages = extract_pages(answers_pdf_path)
    tasks = split_tasks(pages)

    if include_images:
        source_images = render_answer_page_images(answers_pdf_path, tasks, image_dir, group_name)

    records = [
        build_task_record(task, answers_pdf_path, task_statements, tasks_pdf_path, source_images)
        for task in tasks
    ]

    json_dir.mkdir(parents=True, exist_ok=True)
    output_path = json_dir / f"{group_name}_tasks.json"

    with open(output_path, "w", encoding="utf-8") as json_file:
        json.dump(records, json_file, indent=4, ensure_ascii=False)

    print(f"Saved JSON: {output_path}")
    print(f"Tasks exported: {len(records)}")


def existing_path(*paths):
    for path in paths:
        if path and path.exists():
            return path

    return None


def parse_args():
    parser = argparse.ArgumentParser(
        description="Merge a CKE task PDF and matching -odpowiedzi PDF into one JSON file."
    )
    parser.add_argument("--tasks-pdf", type=Path, default=None, help="PDF with task statements.")
    parser.add_argument("--answers-pdf", type=Path, default=None, help="PDF with answers and scoring rules.")
    parser.add_argument("--json-dir", type=Path, default=JSON_DIR, help="Output directory for JSON.")
    parser.add_argument("--image-dir", type=Path, default=IMAGE_DIR, help="Output directory for rendered answer page images.")
    parser.add_argument("--no-images", action="store_true", help="Do not render answer page images.")

    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    selected_answers_pdf_path = args.answers_pdf or existing_path(ANSWERS_PDF_PATH, FALLBACK_ANSWERS_PDF_PATH)
    selected_tasks_pdf_path = args.tasks_pdf

    if not selected_answers_pdf_path:
        print(f"Answers PDF file not found: {ANSWERS_PDF_PATH}")
        print(f"Fallback answers PDF file not found: {FALLBACK_ANSWERS_PDF_PATH}")
        print("Put the answers PDF in data/pdf/ or pass it with --answers-pdf.")
    else:
        if selected_tasks_pdf_path is None:
            derived_tasks_pdf_path = derive_tasks_pdf_path(selected_answers_pdf_path)
            selected_tasks_pdf_path = existing_path(
                derived_tasks_pdf_path,
                TASKS_PDF_PATH,
                FALLBACK_TASKS_PDF_PATH,
            )

        convert_pdf_to_json(
            selected_answers_pdf_path,
            args.json_dir,
            selected_tasks_pdf_path,
            args.image_dir,
            include_images=not args.no_images,
        )
