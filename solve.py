from openai import OpenAI
import sys
import re
import json
from difflib import SequenceMatcher
from pathlib import Path

TASKS_JSON_PATH = Path("data/json/matematyka-2025-maj-matura-rozszerzona_tasks.json")
MIN_MATCH_SCORE = 0.30

# Wczytaj klucz API
try:
    with open('api_key.txt', 'r') as file:
        OPENAI_KEY = file.read().strip()
except FileNotFoundError:
    print(" Błąd: Brak pliku 'api_key.txt'")
    print("Utwórz plik api_key.txt z Twoim kluczem OpenAI API")
    sys.exit(1)

if not OPENAI_KEY:
    print(" Błąd: Plik 'api_key.txt' jest pusty")
    sys.exit(1)

# Inicjalizuj klienta OpenAI
client = OpenAI(api_key=OPENAI_KEY)


def normalize_text(text):
    replacements = {
        "𝒂": "a",
        "𝑎": "a",
        "𝒃": "b",
        "𝑏": "b",
        "𝟎": "0",
        "𝟏": "1",
        "𝟐": "2",
        "𝟑": "3",
        "𝟒": "4",
        "𝟓": "5",
        "𝟔": "6",
        "𝟕": "7",
        "𝟖": "8",
        "𝟗": "9",
        "³": "3",
        "²": "2",
        "−": "-",
        "≠": "!=",
        "≥": ">=",
        "≤": "<=",
    }

    for old, new in replacements.items():
        text = text.replace(old, new)

    text = text.lower()
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"[^a-ząćęłńóśźż0-9!=<>+\-*/^(). ]", "", text)
    return text.strip()


def load_task_records():
    if not TASKS_JSON_PATH.exists():
        return []

    try:
        with TASKS_JSON_PATH.open("r", encoding="utf-8") as file:
            return json.load(file)
    except json.JSONDecodeError as error:
        print(f" Ostrzeżenie: nie można wczytać JSON-a z zadaniami: {error}")
        return []


TASK_RECORDS = load_task_records()


def task_search_text(record):
    return "\n".join(
        str(record.get(field, ""))
        for field in ("context", "exercise", "compact_context", "final_answer")
    )


def text_ngrams(text, size=3):
    compact = re.sub(r"\s+", "", text)
    if len(compact) < size:
        return {compact} if compact else set()
    return {compact[index:index + size] for index in range(len(compact) - size + 1)}


def similarity_score(query, candidate):
    if not query or not candidate:
        return 0.0

    sequence_score = SequenceMatcher(None, query, candidate).ratio()

    query_tokens = set(query.split())
    candidate_tokens = set(candidate.split())
    token_score = 0.0
    if query_tokens and candidate_tokens:
        token_score = len(query_tokens & candidate_tokens) / len(query_tokens | candidate_tokens)

    query_ngrams = text_ngrams(query)
    candidate_ngrams = text_ngrams(candidate)
    ngram_score = 0.0
    if query_ngrams and candidate_ngrams:
        ngram_score = len(query_ngrams & candidate_ngrams) / len(query_ngrams | candidate_ngrams)

    return max(sequence_score, token_score, ngram_score)


def find_matching_task(user_message):
    if not TASK_RECORDS:
        return None, 0.0

    normalized_query = normalize_text(user_message)
    best_record = None
    best_score = 0.0

    for record in TASK_RECORDS:
        candidates = [
            record.get("exercise", ""),
            f"{record.get('context', '')}\n{record.get('exercise', '')}",
            task_search_text(record),
        ]
        score = max(similarity_score(normalized_query, normalize_text(candidate)) for candidate in candidates)

        if score > best_score:
            best_score = score
            best_record = record

    if best_score < MIN_MATCH_SCORE:
        return None, best_score

    return best_record, best_score


def format_task_context(record):
    solution_steps = "\n".join(f"{index}. {step}" for index, step in enumerate(record.get("solution_steps", []), start=1))
    requirements = ", ".join(record.get("requirements", [])) or "brak"
    sources = record.get("sources", {})

    return f"""Znaleziono podobne zadanie w lokalnym JSON-ie CKE.
Numer zadania: {record.get("task_number")}
Treść z arkusza:
{record.get("context", "")}
{record.get("exercise", "")}

Przykładowe rozwiązanie z odpowiedzi CKE:
{solution_steps}

Odpowiedź końcowa z JSON-a: {record.get("final_answer", "")}
Wymagania CKE: {requirements}
Źródło: {sources.get("answers_pdf", record.get("source", ""))}, strona {sources.get("answers_page", record.get("source_page", ""))}

Instrukcja: Jeżeli zadanie użytkownika jest tym samym zadaniem, oprzyj odpowiedź na rozwiązaniu z JSON-a. Nie zmieniaj założeń, nie poprawiaj nierówności według własnego domysłu i nie wymyślaj innej faktoryzacji. Jeśli wpis użytkownika różni się od treści CKE, najpierw krótko wskaż różnicę, a potem rozwiąż wariant z JSON-a albo poproś o doprecyzowanie."""

##czyść LaTeX z odpowiedzi, aby była czytelna w konsoli
def wyczysc_latex(tekst): 
    tekst = tekst.replace('\\(', '').replace('\\)', '')
    tekst = tekst.replace('\\[', '').replace('\\]', '')
    tekst = tekst.replace('\\cdot', '*')
    tekst = tekst.replace('\\times', '*')
    tekst = tekst.replace('\\leq', '<=')
    tekst = tekst.replace('\\geq', '>=')
    tekst = tekst.replace('\\neq', '!=')

    tekst = re.sub(r'\\frac\{([^{}]+)\}\{([^{}]+)\}', r'(\1)/(\2)', tekst)
    tekst = re.sub(r'\^\{([^{}]+)\}', r'^\1', tekst)
    tekst = re.sub(r'_\{([^{}]+)\}', r'_\1', tekst)

    return tekst

# Historia czatu
chatlog = []

# Prompt systemowy — instrukcja dla modelu
chatlog.append({
    "role": "system",
    "content": """Jesteś ekspertem od matematyki na poziomie matury CKE.
Użytkownik podaje treść zadania maturalnego z matematyki.

Zasady:
- Pisz po polsku
- Rozwiąż zadanie KROK PO KROKU, numerując każdy krok
- Używaj polskiej notacji matematycznej
- Na końcu wyraźnie zaznacz ODPOWIEDŹ KOŃCOWĄ
- Jeśli zadanie zamknięte (A/B/C/D) — wskaż poprawną odpowiedź i uzasadnij
- Nie pomijaj przekształceń algebraicznych
- Odpowiedź jest wyświetlana w zwykłej konsoli, więc zapisuj wzory tekstowo, bez składni LaTeX
- Ułamki zapisuj w jednej linii z nawiasami, np. xw = -b/(2a), a nie jako \frac ani z kreską ułamkową
- Indeksy zapisuj podkreśleniem, np. xw, yw
- Bądź precyzyjny
- Jeżeli dostaniesz lokalny kontekst z JSON-a CKE, traktuj go jako źródło prawdy dla przykładowego rozwiązania"""
})

print("=" * 60)
print("  Solver Zadań Maturalnych z Matematyki")
print("=" * 60)
print("\nWpisz treść zadania (w każdej linii jedno pytanie).")
print("Wpisz 'exit' aby wyjść.\n")

# Pętla interaktywna
while True:
    user_msg = input("? ").strip()
    
    if user_msg.lower() == 'exit':
        print("\nDo widzenia!")
        break
    
    if not user_msg:
        continue
    
    # Dodaj wiadomość użytkownika do historii
    matched_task, match_score = find_matching_task(user_msg)

    if matched_task:
        print(f"Znaleziono podobne zadanie w JSON-ie: Zadanie {matched_task.get('task_number')} (trafność {match_score:.2f})")
        user_content = f"{format_task_context(matched_task)}\n\nTreść wpisana przez użytkownika:\n{user_msg}"
    else:
        user_content = user_msg

    chatlog.append({
        "role": "user",
        "content": user_content
    })
    
    print("\nRozwiązuję...\n")
    
    try:
        # Wyślij do OpenAI
        response = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=chatlog,
            temperature=0.1  # Niższa temperatura dla bardziej deterministycznych wyników
        )
        
        # Wypisz odpowiedź
        assistant_msg = wyczysc_latex(response.choices[0].message.content)
        print(f"{assistant_msg}\n")
        
        # Dodaj odpowiedź do historii (aby model pamiętał kontekst)
        chatlog.append({
            "role": "assistant",
            "content": assistant_msg
        })
        
    except Exception as e:
        print(f" Błąd API: {e}\n")
        # Usuń ostatnią wiadomość użytkownika z historii jeśli było błąd
        chatlog.pop()
