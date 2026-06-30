# Solver Zadań Maturalnych — Wersja 1 (Konsola + OpenAI)

## Cel

Bazowa wersja konsolowa: wpisujesz treść zadania , OpenAI rozwiązuje je krok po kroku. W przyszłosci zmiany

Wersja 1 pozostaje prostym MVP, ale przygotowuje dane pod następny krok: baza zadań CKE będzie budowana z dwóch PDF-ów dla każdego arkusza, czyli z pliku z treścią zadań oraz z odpowiadającego mu pliku `-odpowiedzi`.

---

## Architektura

```
Użytkownik (konsola)
       │
       ▼
   solve.py ──────▶ OpenAI API (gpt-3.5-turbo)
       │                    │
       │◀───────────────────┘
       ▼
  Rozwiązanie krok po kroku
```

Jeden plik `solve.py` + plik `api_key.txt` z kluczem API.

---

## Co trzeba zrobić

### 1. Przygotowanie środowiska
- [ ] Zainstalować bibliotekę `openai` (`pip install openai`)
- [ ] Stworzyć plik `api_key.txt` z kluczem OpenAI API (sam klucz, bez spacji/enterów)

### 2. Napisać prompt systemowy
- [ ] Prompt systemowy mówi modelowi, że jest ekspertem od matury z matematyki CKE
- [ ] Instrukcje w prompcie:
  - Rozwiązuj krok po kroku, numerując kroki
  - Używaj polskiej notacji matematycznej
  - Na końcu podaj wyraźną ODPOWIEDŹ KOŃCOWĄ
  - Jeśli zadanie zamknięte (A/B/C/D) — wskaż odpowiedź i uzasadnij
  - Pisz po polsku
  - Nie pomijaj przekształceń algebraicznych

### 3. Napisać `solve.py`
- [ ] Wczytać klucz API z `api_key.txt` (tak jak we wzorcu)
- [ ] Stworzyć klienta OpenAI
- [ ] Dodać prompt systemowy do `chatlog`
- [ ] Pętla `while True`:
  - Pobrać treść zadania od użytkownika (`input()`)
  - Dodać do `chatlog` jako `"role": "user"`
  - Wysłać do OpenAI (`client.chat.completions.create`)
  - Wypisać rozwiązanie w konsoli
- [ ] Historia czatu (`chatlog`) zachowuje kontekst — można zadawać pytania uzupełniające ("a dlaczego w kroku 2...?", "wytłumacz inaczej")

### 4. Przetestować
- [ ] Test na zadaniu zamkniętym (np. "Ile wynosi log₂(8)? A) 2  B) 3  C) 4  D) 8")
- [ ] Test na zadaniu otwartym (np. "Rozwiąż równanie x² - 5x + 6 = 0")
- [ ] Sprawdzić czy odpowiedzi są poprawne i krok po kroku

---

## Struktura plików

```
mat/
├── PROJECT_PLAN.md        # Plan pełnego projektu
├── PROJECT_PLAN_V1.md     # Ten plan (wersja 1)
├── api_key.txt            # Klucz OpenAI API (nie commitować!)
└── solve.py               # Skrypt konsolowy
```

---

## Ograniczenia wersji 1

- Brak OCR — trzeba ręcznie wpisać treść zadania
- Brak RAG — model nie ma dostępu do bazy arkuszy CKE
- Brak dostrajania — używamy gotowego modelu OpenAI

---

## Następne kroki (po wersji 1)

1. Dodanie bazy zadań CKE + RAG
2. Frontend webowy w formie okienka czatu zamiast wyświetlania odpowiedzi w konsoli
3. Renderowanie wzorów matematycznych w okienku czatu, tak aby poprawnie wyświetlały się kreski ułamkowe, pierwiastki, potęgi, indeksy i inne symbole matematyczne
4. Dodanie wczytywania zdjęć/skanów (OCR)
5. Pipeline danych: wgrywanie dwóch PDF-ów o wspólnej nazwie bazowej, np. `matematyka-2025-maj-matura-rozszerzona.pdf` oraz `matematyka-2025-maj-matura-rozszerzona-odpowiedzi.pdf`, a następnie scalanie treści zadania, wymagań, rozwiązania i odpowiedzi końcowej do jednego JSON-a