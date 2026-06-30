# Solver Zadań Maturalnych AI — CKE Matematyka
## Plan Projektu

---

## 1. Cel projektu

Zbudowanie lokalnie hostowanej aplikacji AI, która rozwiązuje zadania z matury z matematyki (CKE) krok po kroku, uczonej na oficjalnych arkuszach i przykładowych rozwiązaniach.

### Główny scenariusz użycia

Użytkownik ma dwa sposoby wprowadzenia zadania:
1. **Wpisuje treść zadania** — ręcznie wkleja lub pisze polecenie w polu tekstowym
2. **Wysyła skan / zdjęcie** — wgrywa zdjęcie z telefonu, screenshot lub skan arkusza

Aplikacja zwraca **rozwiązanie krok po kroku** w stylu zgodnym ze schematem punktowania CKE.

```
  Użytkownik
     │
     ├── wpisuje treść zadania ──┐
     │                           ▼
     │                    ┌────────,──────┐     ┌─────────────────┐
     │                    │  Backend API │────▶│  Silnik LLM     │
     │                    │  (FastAPI)   │◀────│  (dostrojony)   │
     │                    └──────────────┘     └─────────────────┘
     │                           │  ▲
     └── wysyła skan/zdjęcie ─── │  │
           │                     │  │
           ▼                     │  │
     ┌───────────┐               │  │
     │  OCR      │───────────────┘  │
     │  (obraz→  │                  │
     │   tekst)  │           ┌──────▼──────┐
     └───────────┘           │  Baza wekt. │
                             │  (ChromaDB) │
                             └─────────────┘
```

---

## 2. Przegląd architektury

**Komponenty:**
- **Frontend** — Interfejs React (Vite) w formie okienka czatu, z polem tekstowym + przyciskiem wgrywania zdjęcia/skanu
- **Renderowanie matematyki** — Wyświetlanie odpowiedzi z poprawnym formatowaniem wzorów, np. kreski ułamkowe, pierwiastki, potęgi i indeksy (KaTeX lub MathJax)
- **Backend** — FastAPI (Python) REST API — orkiestracja OCR, wnioskowania i wyszukiwania
- **Moduł OCR** — Rozpoznaje tekst i wzory matematyczne ze zdjęć/skanów (Tesseract / EasyOCR / Mathpix)
- **Silnik LLM** — Lokalny model językowy (np. Llama 3 / Mistral) dostrojony na danych CKE
- **Baza wektorowa** — ChromaDB do wyszukiwania RAG (Retrieval-Augmented Generation) po arkuszach

---

## 3. Stos technologiczny

| Warstwa       | Technologia                       | Dlaczego                                  |
|---------------|-----------------------------------|-------------------------------------------|
| Język         | Python 3.11+                      | Ekosystem ML/AI, FastAPI                  |
| Runtime LLM   | Ollama lub llama.cpp (GGUF)      | Łatwy lokalny hosting, GPU opcjonalne*    |
| Model bazowy  | Llama 3.1 8B / Mistral 7B        | Silne rozumowanie mat., działa na zwykłym PC |
| Dostrajanie   | Unsloth / LoRA (QLoRA)           | Efektywne pamięciowo dostrajanie          |
| Baza RAG      | ChromaDB                          | Lekka, lokalna, natywna w Pythonie        |gdbffde
### 4.2 Etapy przetwarzania danych

1. **Pobieranie** — Pobranie par PDF-ów CKE: arkusz z zadaniami oraz odpowiadający mu klucz odpowiedzi. Pliki różnią się sufiksem `-odpowiedzi`, np. `matematyka-2025-maj-matura-rozszerzona.pdf` i `matematyka-2025-maj-matura-rozszerzona-odpowiedzi.pdf`.
2. **Ekstrakcja** — Parsowanie arkusza z zadaniami do treści poleceń oraz parsowanie klucza odpowiedzi do wymagań, punktacji, przykładowych rozwiązań i odpowiedzi końcowych. Jeśli PDF jest skanem, używany jest OCR.
3. **Scalanie** — Łączenie treści zadania z rozwiązaniem po numerze zadania (`task_number`) i zapis źródeł stron dla obu PDF-ów.
4. **Kompresja informacji** — Utworzenie krótkiego pola tekstowego do RAG/treningu, które zawiera dane zadania, polecenie, odpowiedź, wymagania CKE i najważniejsze kroki rozwiązania.
5. **Strukturyzacja** — Konwersja do formatu JSON:
   ```json
   {
     "rok": 2024,
     "poziom": "rozszerzony",
     "numer_zadania": 5,
     "context": "Dana jest funkcja f(x)=...",
     "exercise": "Wyznacz wszystkie wartości parametru m...",
     "pdf_zadania": "matematyka-2024-maj-matura-rozszerzona.pdf",
     "pdf_odpowiedzi": "matematyka-2024-maj-matura-rozszerzona-odpowiedzi.pdf",
     "source_images": [
       {
         "path": "data/images/matematyka-2024-maj-matura-rozszerzona/task_5_answer_page_013.png",
         "source": "answers_pdf",
         "role": "solution_reference",
         "type": "answer_page"
       }
     ],
     "generated_images": [],
     "kroki_rozwiazania": [
       "Krok 1: Zapisujemy równanie kwadratowe...",
       "Krok 2: Obliczamy wyróżnik...",
       "Krok 3: ..."
     ],
     "odpowiedz_koncowa": "m ∈ (-∞, -2) ∪ (3, +∞)",
     "punkty": 4,
      "tematy": ["równania kwadratowe", "parametr"],
      "compact_context": "Zadanie 5... Dane... Polecenie... Odpowiedź końcowa... Rozwiązanie..."
   }
   ```
  6. **Kategoryzacja** — Tagowanie wg tematu (algebra, geometria, rachunek prawdopodobieństwa, analiza itp.)
  7. **Embeddowanie** — Generowanie wektorowych embeddingów na podstawie pola `compact_context` i zapis do ChromaDB do wyszukiwania RAG

---

## 5. Strategia AI — podejście dwuwarstwowe

### Warstwa 1: RAG (Retrieval-Augmented Generation)
- Gdy użytkownik przesyła zadanie, wyszukujemy w ChromaDB podobne zadania z przeszłości
- Wstrzykujemy top-k podobnych zadań + rozwiązań do promptu LLM jako przykłady (few-shot)
- **Korzyść:** Natychmiastowa poprawa jakości bez potrzeby dostrajania

### Warstwa 2: Dostrajanie (LoRA/QLoRA)
- Dostrajamy model bazowy na ustrukturyzowanym zbiorze danych CKE
- Format treningowy: `[ZADANIE] → [ROZWIĄZANIE KROK PO KROKU]`
- Używamy Unsloth do 4x szybszego treningu LoRA na konsumenckich GPU (8 GB+ VRAM)
- **Korzyść:** Model przyswaja polską notację matematyczną, styl punktowania CKE i wzorce rozumowania

---

## 6. Fazy i kamienie milowe

### Faza 1 — Fundament (Tygodnie 1–2)
- [ ] Założenie repozytorium projektu i środowiska deweloperskiego
- [ ] Instalacja Ollama + pobranie modelu bazowego
- [ ] Budowa minimalnego backendu FastAPI z endpointem `/solve` (przyjmuje tekst zadania)
- [ ] Stworzenie frontendu React w formie okienka czatu: pole tekstowe do wpisywania polecenia + przycisk "Wgraj skan"
- [ ] Dodanie renderowania wzorów matematycznych w odpowiedziach, żeby ułamki, pierwiastki, potęgi i indeksy wyświetlały się jak w zapisie matematycznym
- [ ] Podłączenie OCR — wyciąganie tekstu ze zdjęcia/skanu i przekazywanie do LLM
- [ ] Docker Compose do uruchomienia jednym poleceniem

### Faza 2 — Zbieranie danych i RAG (Tygodnie 3–4)
- [ ] Pobranie par PDF-ów CKE: arkusz zadań + plik `-odpowiedzi` (matura podstawowa + rozszerzona, 2015–2025)
- [ ] Budowa pipeline'u parsowania dwóch PDF-ów / OCR oraz scalania po numerze zadania
- [ ] Stworzenie strukturalnego zbioru danych JSON z polem `compact_context` (cel: 500+ zadań)
- [ ] Konfiguracja ChromaDB + pipeline embeddingów
- [ ] Implementacja wyszukiwania RAG w backendzie
- [ ] Opracowanie promptu systemowego z polskimi konwencjami matematycznymi

### Faza 3 — Dostrajanie modelu (Tygodnie 5–6)
- [ ] Przygotowanie zbioru treningowego w formacie instruction-tuning
- [ ] Dostrajanie z Unsloth/QLoRA (Llama 3.1 8B lub Mistral 7B)
- [ ] Ewaluacja: uruchomienie modelu na odłożonych zadaniach CKE, porównanie z oficjalnymi rozwiązaniami
- [ ] Iteracja nad jakością danych treningowych i hiperparametrami
- [ ] Eksport skwantyzowanego modelu GGUF dla Ollama

### Faza 4 — Dopracowanie i funkcje (Tygodnie 7–8)
- [ ] Zaawansowany OCR: rozpoznawanie wzorów matematycznych (Mathpix / LaTeX OCR)
- [ ] Podgląd rozpoznanego tekstu ze skanu przed wysłaniem (użytkownik może poprawić)
- [ ] Dopracowanie renderowania rozwiązań krok po kroku z KaTeX lub MathJax, w tym kreski ułamkowe, pierwiastki, potęgi, indeksy i układy równań
- [ ] Klasyfikacja tematyczna i szacowanie poziomu trudności
- [ ] Punktowanie rozwiązań (ile punktów CKE zdobyłaby odpowiedź)
- [ ] Historia rozwiązanych zadań

### Faza 5 — Wdrożenie (Tygodnie 9–10)
- [ ] Optymalizacja obrazów Docker pod produkcję
- [ ] Dodanie uwierzytelniania (jeśli aplikacja publiczna)
- [ ] Wdrożenie na hosting w chmurze (Railway / Fly.io / VPS z GPU)
- [ ] Ustawienie pipeline'u CI/CD
- [ ] Monitoring i logowanie

---

## 7. Struktura projektu

```
mat/
├── docker-compose.yml
├── backend/
│   ├── app/
│   │   ├── main.py              # Aplikacja FastAPI
│   │   ├── routers/
│   │   │   └── solve.py         # Endpoint /solve
│   │   ├── services/
│   │   │   ├── llm.py           # Wnioskowanie LLM (klient Ollama)
│   │   │   ├── rag.py           # Wyszukiwanie ChromaDB
│   │   │   └── ocr.py           # Obraz → tekst
│   │   ├── models/
│   │   │   └── schemas.py       # Modele Pydantic
│   │   └── config.py
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── App.tsx
│   │   ├── components/
│   │   │   ├── ProblemInput.tsx  # Pole tekstowe do wpisania zadania
│   │   │   ├── ImageUpload.tsx   # Wgrywanie skanu/zdjęcia
│   │   │   ├── SolutionView.tsx  # Widok rozwiązania krok po kroku
│   │   │   └── MathRenderer.tsx  # Renderowanie wzorów matematycznych
│   │   └── api/
│   │       └── client.ts
│   ├── package.json
│   └── Dockerfile
├── data/
│   ├── raw/                     # Pobrane PDF-y
│   ├── processed/               # Strukturalny JSON
│   └── embeddings/              # Baza ChromaDB
├── training/
│   ├── prepare_dataset.py       # JSON → format treningowy
│   ├── train_lora.py            # Skrypt dostrajania
│   └── evaluate.py              # Benchmark na zbiorze testowym
└── scripts/
    ├── download_exams.py        # Pobieracz PDF-ów CKE
    └── parse_pdf.py             # PDF → strukturalny JSON
```

---

## 8. Kluczowe ryzyka i środki zaradcze

| Ryzyko | Środek zaradczy |
|--------|----------------|
| Błędy OCR w równaniach matematycznych | Użycie specjalistycznego OCR matematycznego (np. Mathpix API) lub ręczna korekta |
| Mały zbiór danych (~500 zadań) | RAG kompensuje; augmentacja przez parafrazowanie wariantów |
| Jakość języka polskiego | Wielojęzyczny model bazowy; dodanie danych z polskich podręczników |
| Ograniczenia sprzętowe do dostrajania | ghQLoRA redukuje VRAM do ~8 GB; w razie potrzeby GPU w chmurze (Google Colab, vast.ai) |
| Halucynacje modelu — błędna matematyka | Walidacja wyników z znanymi odpowiedziami; ocena pewności modelu |

---

## 9. Mierniki sukcesu

- **Dokładność:** ≥70% poprawnych odpowiedzi końcowych na odłożonych zadaniach CKE
- **Jakość kroków:** Rozwiązania zgodne ze schematem punktowania CKE (punkty cząstkowe)
- **Czas odpowiedzi:** < 30s na zadanie na zwykłym komputerze (wnioskowanie na CPU)
- **Pokrycie tematyczne:** Obsługa wszystkich głównych tematów CKE (algebra, geometria, rachunek prawdopodobieństwa, analiza)

---

## 10. Jak zacząć — następne kroki

1. **Zainstaluj wymagania:** Python 3.11+, Node.js 18+, Docker, Ollama
2. **Pobierz model bazowy:** `ollama pull llama3.1:8b`
3. **Utwórz strukturę projektu** — stwórz katalogi według schematu powyżej
4. **Zbuduj MVP Fazy 1** — backend + frontend + podstawowa integracja z LLM

---

*Gotowy do startu? Powiedz, którą fazę zaczynamy implementować.*
