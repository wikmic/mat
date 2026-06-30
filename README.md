# Solver Zadań Maturalnych — Wersja 1

Aplikacja konsolowa do rozwiązywania zadań z matury z matematyki CKE za pomocą OpenAI API.

## Wymagania

- Python 3.9+
- Klucz API od OpenAI (https://platform.openai.com/api-keys)

## Instalacja

1. **Zainstaluj zależności:**
   ```bash
   pip install openai
   ```

2. **Utwórz plik `api_key.txt`:**
   ```bash
   echo "sk-your-api-key-here" > api_key.txt
   ```
   Zastąp `sk-your-api-key-here` swoim rzeczywistym kluczem OpenAI API.

   **Uwaga:** Nie commituj tego pliku do Gita! Plik jest już dodany do `.gitignore`.

## Uruchomienie

```bash
python solve.py
```

## Użytkowanie

1. Wpisz treść zadania (lub skan treści zadania)
2. Naciśnij Enter
3. Model OpenAI rozwiąże zadanie krok po kroku
4. Możesz zadać pytanie uzupełniające (np. "wyjaśnij krok 2")
5. Aby wyjść, wpisz `exit`

### Przykłady

**Zadanie zamknięte:**
```
? Ile wynosi log₂(8)?
A) 2
B) 3
C) 4
D) 8
```

**Zadanie otwarte:**
```
? Rozwiąż równanie x² - 5x + 6 = 0
```

**Pytanie uzupełniające:**
```
? Wyjaśnij dlaczego użyłeś właśnie tego spostrzeżenia
```

## Struktura projektu

```
mat/
├── README.md           # Ten plik
├── PROJECT_PLAN.md     # Pełny plan projektu
├── PROJECT_PLAN_V1.md  # Plan wersji 1
├── solve.py            # Skrypt główny
├── api_key.txt         # Klucz API (nie commitować!)
└── .gitignore          # Ignorowanie poufnych plików
```

## Model

Wersja 1 używa modelu `gpt-3.5-turbo`.

- Dla lepszych wyników: zmień model na `gpt-4o` w kodzie `solve.py` (linia z `model="gpt-3.5-turbo"`)
- Koszt: gpt-4o jest droższy, ale zdecydowanie lepszy dla matematyki

## Ograniczenia

- Brak OCR — musisz ręcznie wpisać treść zadania
- Brak bazy zadań CKE — model opiera się na ogólnej wiedzy
- Zależy od jakości promptu i modelu OpenAI

## Następne kroki

Po przetestowaniu V1:
1. Dodanie wsparcia dla zdjęć/skanów (OCR)
2. Wdrożenie bazy zadań CKE + RAG (Retrieval-Augmented Generation)
3. Frontend webowy (React + FastAPI)
4. Dostrajanie modelu open-source (Llama, Mistral)
