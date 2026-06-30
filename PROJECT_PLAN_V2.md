# Solver Zadan Maturalnych - Wersja 2 (2 PDF + JSON + MySQL + RAG)

## Cel

Rozbudowanie wersji konsolowej o baze zadan maturalnych. System ma pobierac dane z dwoch PDF-ow dla kazdego arkusza: pliku z zadaniami oraz pliku z odpowiedziami. Nastepnie laczy je po numerze zadania, zapisuje jeden skompresowany JSON, importuje dane do MySQL i wykorzystuje je jako kontekst RAG przy rozwiazywaniu zadan.

---

## Architektura

```text
PDF z zadaniami CKE + PDF z odpowiedziami CKE
        |
        v
Ekstrakcja tresci zadan, wymagan i rozwiazan
        |
        v
Scalenie po numerze zadania
        |
        v
Jeden JSON w ujednoliconym, skompresowanym formacie
        |
        v
MySQL
        |
        v
Embeddingi + wyszukiwanie podobnych zadan
        |
        v
solve.py + OpenAI API
        |
        v
Odpowiedz krok po kroku z kontekstem z bazy
```

---

## Wybrany stack technologiczny

### Jezyk

- Python

### PDF

- `pdfplumber` - ekstrakcja tekstu i tabel z PDF
- opcjonalnie `PyMuPDF` - alternatywna ekstrakcja tekstu
- opcjonalnie OCR, jesli PDF jest skanem

### Dane

- CSV - format roboczy do kontroli danych
- JSON - format docelowy do importu
- MySQL - baza glowna z zadaniami, odpowiedziami i metadanymi

### AI / RAG

- OpenAI API
- OpenAI embeddings
- podobienstwo cosinusowe liczone w Pythonie
- w przyszlosci mozliwosc dodania ChromaDB, Qdrant albo pgvector

---

## Struktura plikow

```text
mat/
|-- data/
|   |-- pdf/
|   |   |-- matematyka-2025-maj-matura-rozszerzona.pdf
|   |   `-- matematyka-2025-maj-matura-rozszerzona-odpowiedzi.pdf
|   |-- csv/
|   |-- json/
|   `-- processed/
|-- scripts/
|   |-- test_pdf_extract.py
|   |-- pdf_to_json.py
|   |-- normalize_json.py
|   |-- import_to_mysql.py
|   `-- build_embeddings.py
|-- api_key.txt
|-- solve.py
|-- PROJECT_PLAN.md
|-- PROJECT_PLAN_V1.md
`-- PROJECT_PLAN_V2.md
```

---

## Etap 1: Przygotowanie folderow

- [ ] Utworzyc folder `data/`
- [ ] Utworzyc folder `data/pdf/`
- [ ] Utworzyc folder `data/csv/`
- [ ] Utworzyc folder `data/json/`
- [ ] Utworzyc folder `data/processed/`
- [ ] Utworzyc folder `scripts/`
- [ ] Przeniesc PDF z zadaniami do `data/pdf/`
- [ ] Przeniesc PDF z odpowiedziami do `data/pdf/`
- [ ] Zachowac wspolna nazwe bazowa plikow; odpowiedzi maja miec tylko sufiks `-odpowiedzi`, np. `matematyka-2025-maj-matura-rozszerzona.pdf` i `matematyka-2025-maj-matura-rozszerzona-odpowiedzi.pdf`

---

## Etap 2: Instalacja bibliotek

Zainstalowac podstawowe biblioteki:

```bash
pip install pdfplumber pandas mysql-connector-python openai numpy
```

Opcjonalnie, jesli PDF okaze sie skanem:

```bash
pip install pytesseract pillow
```

---

## Etap 3: Sprawdzenie PDF

Najpierw trzeba sprawdzic, czy PDF zawiera tekst, tabele czy tylko skan.

- [ ] Napisac skrypt `scripts/test_pdf_extract.py`
- [ ] Odczytac pierwsze 2-3 strony PDF
- [ ] Sprawdzic wynik `page.extract_text()`
- [ ] Sprawdzic wynik `page.extract_table()`

Jesli `extract_text()` dziala, mozna wyciagac tekst.

Jesli `extract_table()` dziala, mozna wyciagac tabele.

Jesli oba zwracaja puste dane, trzeba uzyc OCR.

Przykladowy test:

```python
import pdfplumber

PDF_PATH = "data/pdf/matematyka-2025-maj-matura-rozszerzona.pdf"

with pdfplumber.open(PDF_PATH) as pdf:
    for index, page in enumerate(pdf.pages[:3], start=1):
        print(f"--- STRONA {index} ---")
        print(page.extract_text())
        print("TABELA:", page.extract_table())
```

---

## Etap 4: Dwa PDF -> jeden JSON

Napisac skrypt:

```text
scripts/pdf_to_json.py
```

Zadania skryptu:

- [ ] Otworzyc PDF z zadaniami i PDF z odpowiedziami z folderu `data/pdf/`
- [ ] Jezeli podany jest tylko plik `-odpowiedzi`, automatycznie znalezc plik z zadaniami przez usuniecie sufiksu `-odpowiedzi`
- [ ] Przejsc po stronach obu PDF-ow i wyciagnac tekst przez `page.extract_text()`
- [ ] Podzielic oba zrodla na zadania po naglowkach `Zadanie N. (0-x)`
- [ ] Z PDF-a z zadaniami pobrac dane/opis zadania do `context` oraz wlasciwe pytanie do `exercise`
- [ ] Z PDF-a z odpowiedziami pobrac wymagania, kroki rozwiazania i odpowiedz koncowa
- [ ] Z PDF-a z odpowiedziami wyrenderowac strone odpowiedzi jako PNG i zapisac referencje w `source_images`
- [ ] Zostawic `generated_images` jako pusta liste na przyszle rysunki tworzone przez solver
- [ ] Polaczyc rekordy po `task_number`
- [ ] Zbudowac pole `compact_context`, czyli skrot do RAG: dane zadania + polecenie + odpowiedz + wymagania + najwazniejsze kroki rozwiazania
- [ ] Zapisywac jeden zbiorczy JSON do folderu `data/json/`
- [ ] Uzyc `ensure_ascii=False`, zeby JSON zachowal polskie znaki

Przykladowy wynik:

```text
data/json/matematyka-2025-maj-matura-rozszerzona_tasks.json
```

JSON powinien byc jeden dla pary PDF-ow. Rekord powinien zawierac zrodla obu plikow oraz numery stron, zeby latwo bylo sprawdzic, skad pochodzi tresc zadania i skad pochodzi odpowiedz.

Przykladowy schemat funkcji w jednym pliku:

```python
import json
import re
from pathlib import Path

import pdfplumber


TASK_HEADER_PATTERN = re.compile(r"^Zadanie\s+(\d+(?:\.\d+)?)\.\s*\(([^)]*)\)")


def extract_pages(pdf_path):
        pages = []

        with pdfplumber.open(pdf_path) as pdf:
                for page_number, page in enumerate(pdf.pages, start=1):
                        text = page.extract_text() or ""
                        if text.strip():
                                pages.append({"page_number": page_number, "text": text})

        return pages


def split_tasks(pages):
        tasks = []
        current_task = None

        for page in pages:
                for line in page["text"].splitlines():
                        match = TASK_HEADER_PATTERN.match(line.strip())
                        if match:
                                if current_task:
                                        tasks.append(current_task)
                                current_task = {"task_number": match.group(1), "source_page": page["page_number"], "lines": []}
                                continue

                        if current_task:
                                current_task["lines"].append(line.strip())

        if current_task:
                tasks.append(current_task)

        return tasks


def task_pdf_for_answers(answers_pdf_path):
        answers_pdf_path = Path(answers_pdf_path)
        return answers_pdf_path.with_name(answers_pdf_path.stem.removesuffix("-odpowiedzi") + answers_pdf_path.suffix)


def save_json(records, json_file_path):
        with open(json_file_path, "w", encoding="utf-8") as json_file:
                json.dump(records, json_file, indent=4, ensure_ascii=False)
```

---

## Etap 5: Kontrola CSV i JSON

Po wygenerowaniu CSV i JSON trzeba recznie sprawdzic dane.

- [ ] Czy polskie znaki sa poprawne?
- [ ] Czy numery zadan sa poprawne?
- [ ] Czy odpowiedzi nie sa przesuniete?
- [ ] Czy `context` zawiera tylko dane/opis zadania, bez wlasciwego pytania?
- [ ] Czy `exercise` zawiera wlasciwe pytanie lub polecenie do rozwiazania?
- [ ] Czy `solution_steps`, `final_answer` i `requirements` pochodza z PDF-a z odpowiedziami?
- [ ] Czy `source_images` wskazuje obraz strony z PDF-a z odpowiedziami, a nie z arkusza zadan?
- [ ] Czy dane z kilku stron jednego zadania sa polaczone?
- [ ] Czy `compact_context` nie jest za dlugi i zawiera najwazniejsze informacje?

JSON jest formatem do dalszego przetwarzania i importu. CSV moze zostac dodany pozniej jako format pomocniczy do kontroli recznej, ale nie jest wymagany w podstawowym pipeline.

---

## Etap 6: Normalizacja JSON

Surowy JSON z CSV moze miec rozne nazwy kolumn. Do RAG potrzebny jest jeden wspolny format.

Napisac skrypt:

```text
scripts/normalize_json.py
```

Docelowy format rekordu:

```json
{
  "id": "matematyka_2025_001",
  "source": "matematyka-2025-maj-matura-rozszerzona-odpowiedzi.pdf",
        "task_source": "matematyka-2025-maj-matura-rozszerzona.pdf",
        "answer_source": "matematyka-2025-maj-matura-rozszerzona-odpowiedzi.pdf",
  "year": 2025,
  "level": "rozszerzony",
  "exam_session": "maj",
  "task_number": "1",
  "type": "otwarte",
  "topic": "",
        "context": "Dane i opis zadania",
  "exercise": "Polecenie lub pytanie do rozwiazania",
        "source_images": [
                {
                        "path": "data/images/matematyka-2025-maj-matura-rozszerzona/task_1_answer_page_002.png",
                        "source": "answers_pdf",
                        "role": "solution_reference",
                        "type": "answer_page"
                }
        ],
        "generated_images": [],
  "answer": "Odpowiedz koncowa",
        "explanation": "Przykladowe rozwiazanie lub uzasadnienie",
        "compact_context": "Dane + polecenie + odpowiedz + wymagania + najwazniejsze kroki"
}
```

PDF z samymi odpowiedziami nie wystarcza do pelnej bazy RAG, bo zwykle nie zawiera tresci polecen. Taki przypadek mozna zapisac tylko diagnostycznie, ale rekord produkcyjny powinien laczyc oba PDF-y.

---

## Etap 7: MySQL

Utworzyc baze danych:

```sql
CREATE DATABASE matura_solver CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

Utworzyc tabele zadan:

```sql
CREATE TABLE matura_tasks (
    id INT AUTO_INCREMENT PRIMARY KEY,
    external_id VARCHAR(100) UNIQUE,
    source_pdf VARCHAR(255),
    year INT,
    level VARCHAR(50),
    exam_session VARCHAR(50),
    task_number VARCHAR(50),
    task_type VARCHAR(50),
    topic VARCHAR(100),
    content TEXT,
    answer TEXT,
    explanation TEXT,
    raw_json JSON,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

Utworzyc tabele embeddingow:

```sql
CREATE TABLE matura_embeddings (
    id INT AUTO_INCREMENT PRIMARY KEY,
    task_id INT NOT NULL,
    embedding JSON NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (task_id) REFERENCES matura_tasks(id)
);
```

---

## Etap 8: Import JSON do MySQL

Napisac skrypt:

```text
scripts/import_to_mysql.py
```

Zadania skryptu:

- [ ] Polaczyc sie z MySQL
- [ ] Wczytac znormalizowany JSON
- [ ] Dodac kazdy rekord do tabeli `matura_tasks`
- [ ] Zapisac oryginalny rekord w kolumnie `raw_json`
- [ ] Unikac duplikatow po `external_id`

---

## Etap 9: Embeddingi

Napisac skrypt:

```text
scripts/build_embeddings.py
```

Zadania skryptu:

- [ ] Pobrac zadania z MySQL
- [ ] Dla kazdego zadania zbudowac tekst do embeddingu
- [ ] Wyslac tekst do OpenAI embeddings
- [ ] Zapisac embedding w tabeli `matura_embeddings`

Tekst do embeddingu moze wygladac tak:

```text
Zadanie: ...
Odpowiedz: ...
Uzasadnienie: ...
Temat: ...
```

---

## Etap 10: Wyszukiwanie podobnych zadan

Dodac w Pythonie funkcje:

```text
find_similar_tasks(user_question)
```

Funkcja powinna:

- [ ] Utworzyc embedding pytania uzytkownika
- [ ] Pobrac embeddingi z MySQL
- [ ] Policzyc podobienstwo cosinusowe w Pythonie
- [ ] Wybrac 3-5 najbardziej podobnych zadan
- [ ] Zwrocic je jako kontekst dla modelu

---

## Etap 11: Integracja z solve.py

Rozbudowac `solve.py`.

Nowy przeplyw:

```text
Uzytkownik wpisuje zadanie
        |
        v
Tworzony jest embedding pytania
        |
        v
System szuka podobnych zadan w MySQL
        |
        v
Najlepsze przyklady trafiaja do promptu
        |
        v
OpenAI rozwiazuje zadanie z dodatkowym kontekstem
```

Do promptu mozna dodac sekcje:

```text
Podobne zadania z bazy CKE:
1. ...
2. ...
3. ...

Na podstawie tych przykladow rozwiaz nowe zadanie uzytkownika.
```

---

## Etap 12: Testy

Przetestowac:

- [ ] Czy `scripts/pdf_to_json.py` poprawnie konwertuje PDF do CSV i JSON
- [ ] Czy JSON ma staly format
- [ ] Czy dane trafiaja do MySQL
- [ ] Czy embeddingi zapisuja sie poprawnie
- [ ] Czy podobne zadania sa faktycznie podobne
- [ ] Czy `solve.py` wykorzystuje kontekst z bazy
- [ ] Czy odpowiedz nadal jest po polsku i krok po kroku

---

## Mozliwe problemy

### PDF nie ma tabel

Uzyc:

```python
page.extract_text()
```

zamiast:

```python
page.extract_table()
```

### PDF jest skanem

Dodac OCR.

### CSV ma przesuniete kolumny

Poprawic recznie CSV albo dopisac czyszczenie danych w Pythonie.

### MySQL wolno liczy podobienstwo

Na poczatku liczyc podobienstwo w Pythonie. Pozniej mozna dodac ChromaDB, Qdrant albo PostgreSQL z pgvector.

---

## Kolejnosc wykonania

1. Utworzyc foldery `data/` i `scripts/`
2. Przeniesc PDF do `data/pdf/`
3. Napisac `test_pdf_extract.py`
4. Sprawdzic, czy PDF daje tekst lub tabele
5. Napisac `pdf_to_json.py`
6. Wygenerowac CSV i JSON jednym skryptem
7. Sprawdzic CSV i JSON recznie
8. Napisac `normalize_json.py`
9. Utworzyc baze i tabele MySQL
10. Napisac `import_to_mysql.py`
11. Napisac `build_embeddings.py`
12. Dodac wyszukiwanie podobnych zadan
13. Podlaczyc RAG do `solve.py`

---

## Status

- [ ] PDF dodany do projektu
- [ ] CSV wygenerowane
- [ ] JSON wygenerowany
- [ ] JSON znormalizowany
- [ ] MySQL skonfigurowany
- [ ] Dane zaimportowane do MySQL
- [ ] Embeddingi utworzone
- [ ] RAG podlaczony do `solve.py`
