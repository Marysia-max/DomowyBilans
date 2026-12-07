### Strony i wygląd

- **templates/base.html** — wspólny nagłówek, menu i miejsce na każdą stronę.
- **templates/index.html** — pulpit: podsumowanie, prognoza, wykres i terminy.
- **templates/transakcje.html** — dodawanie, wyszukiwanie i eksport transakcji.
- **templates/platnosci.html** — cykliczne rachunki, umowy i wpływy.
- **templates/domownicy.html** — lista osób i porównanie ich finansów.
- **templates/_porownanie_domownikow.html** — filtry, wykresy i wyniki
  porównania; ten plik jest częścią strony Domownicy.
- **templates/statystyki_domownika.html** — finanse jednej osoby.
- **templates/budzet.html** — limity wydatków i cele oszczędnościowe.
- **templates/symulacje.html** — formularz i wyniki symulacji.
- **static/css/style.css** — kolory, układ, tabele i widok na telefonie.
- **.git/**, **.vs/** i **__pycache__/** — pliki narzędziowe, nie strony aplikacji.

## Dane — models.py

Kwoty są przechowywane z dokładnością do grosza.

- **Member** — domownik. Nazwa „Wspólne” oznacza finanse całego gospodarstwa.
- **Transaction** — pojedynczy dochód lub wydatek: data, kwota, kategoria,
  opis i domownik.
- **Planned** — planowany wpływ lub rachunek z terminem w miesiącu.
- **RecurringPayment** — cykliczny rachunek albo wpływ; może mieć koniec,
  promocję i zaplanowaną zmianę kwoty.
- **Budget** — limit wydatków dla kategorii.
- **SavingsGoal** — cel, kwota docelowa i już odłożone pieniądze.
- **money()** — ustawia typ pola kwotowego z dwoma miejscami po przecinku.

## Zakładka po zakładce

Na każdej stronie działa wspólny mechanizm: app.py uruchamia
update_recurring_transactions(), który dopisuje należne płatności cykliczne.
W szablonach filtr |pln wywołuje app.py:pln(), a ten używa services.py:pln().

### 1. Pulpit — / 

**Co widać:** przychody, wydatki, dostępne saldo i oszczędności; prognozę na
koniec miesiąca; wykres przychodów i wydatków; nadchodzące rachunki oraz
ostatnie transakcje.

**Co robi strona:** to ekran podglądu. Dane są liczone z historii i planów;
nie ma tu formularza zapisu.

**Funkcje używane przez stronę:**

- app.py:index() zbiera dane i otwiera templates/index.html.
- services.py:summary() liczy sumy bieżącego miesiąca i saldo.
- services.py:forecast() szacuje saldo na koniec miesiąca.
- services.py:monthly_series() przygotowuje dane do wykresu.
- services.py:upcoming_events() zbiera nadchodzące terminy.
- services.py:recent_transactions() pobiera najnowsze wpisy i ich salda.
- Wewnątrz tych obliczeń używane są m.in. services.py:_sum(), balance(),
  savings_total(), averages(), advance_due(), recurring_amount(),
  transactions_with_running_balance() i row().
- JavaScript w templates/index.html rysuje wykres Chart.js.

### 2. Transakcje — /transakcje

**Co widać:** aktualne saldo, formularz dodania transakcji, filtry historii,
tabelę z saldami wspólnymi i osobistymi oraz eksport CSV.

**Co można zrobić:** dodać jednorazowy dochód lub wydatek; szukać po dacie,
kwocie, kategorii, domowniku lub rodzaju; wyeksportować przefiltrowane wiersze;
usunąć transakcję.

**Funkcje używane przez stronę:**

- app.py:transakcje() obsługuje dodawanie, filtrowanie i eksport.
- app.py:form_amount() oraz services.py:parse_amount() sprawdzają kwotę;
  services.py:parse_date() sprawdza datę; categories() przekazuje listę kategorii.
- services.py:filter_transactions() buduje zapytanie z wybranymi filtrami.
- services.py:transactions_with_running_balance() dopisuje salda do tabeli.
- services.py:balance() zwraca saldo pokazywane nad formularzem.
- app.py:usun_transakcje() obsługuje przycisk usuwania.
- JavaScript w templates/transakcje.html dopasowuje kategorie do rodzaju wpisu.

**Eksport:** app.py:transakcje() używa biblioteki csv i zwraca plik CSV z tymi
samymi filtrami co lista.

### 3. Płatności cykliczne — /platnosci

**Co widać:** formularz umowy oraz listę rachunków i regularnych wpływów. Umowa
może mieć częstotliwość tygodniową, miesięczną, kwartalną lub roczną, promocję,
koniec umowy i zaplanowaną zmianę kwoty.

**Co można zrobić:** dodać lub edytować umowę, odnowić ją albo zatrzymać kolejne
naliczanie. Wcześniejsze transakcje pozostają w historii.

**Funkcje używane przez stronę:**

- app.py:platnosci() sprawdza formularz i zapisuje nową umowę albo pokazuje listę.
- app.py:edytuj_platnosc() sprawdza i zapisuje zmiany kwot oraz dat.
- app.py:odnow_platnosc() wyznacza nowy okres umowy.
- app.py:zatrzymaj_platnosc() wyłącza kolejne naliczenia.
- services.py:recurring_items() przygotowuje dane do wyświetlenia umów.
- services.py:recurring_amount() wybiera kwotę obowiązującą w danym terminie.
- services.py:process_recurring_payments() zapisuje wymagalne terminy jako
  transakcje; wywołuje ją wspólny mechanizm przed obsługą stron.
- services.py:advance_due() wyznacza następny termin.

### 4. Domownicy — /domownicy

**Co widać:** formularz dodania osoby, karty domowników oraz poniżej porównanie
finansów. Porównanie ma wybór okresu i osób, podsumowania, wykresy, zestawienia
kategorii, największe wydatki i finanse wspólne.

**Co można zrobić:** dodać lub usunąć domownika, otworzyć jego statystyki,
wybrać osoby i okres do porównania.

**Funkcje używane przez stronę:**

- app.py:domownicy() dodaje osobę i pobiera dane do strony.
- app.py:_porownanie_domownikow_context() przygotowuje filtry i wyniki:
  wybiera osoby, pobiera transakcje z okresu, liczy sumy i kategorie oraz
  tworzy wykresy i automatyczne wnioski.
- app.py:usun_domownika() usuwa osobę, jej transakcje i płatności cykliczne.
- app.py:statystyki_domownika() otwiera podstronę wybranej osoby.
- services.py:parse_date() sprawdza niestandardowy zakres dat.
- templates/_porownanie_domownikow.html pokazuje porównanie i zawiera JavaScript
  rysujący wykresy.
- Stary adres /porownaj obsługuje app.py:porownaj_domownikow() i przekierowuje
  na /domownicy.

### 5. Statystyki domownika — /domownicy/<id>

To podstrona otwierana z karty domownika.

**Co widać:** sumy przychodów i wydatków z całej historii, saldo, wykres
ostatnich sześciu miesięcy, wydatki według kategorii i do 30 ostatnich wpisów.

**Funkcje używane przez stronę:**

- app.py:statystyki_domownika() sprawdza, czy osoba istnieje i otwiera widok.
- services.py:member_statistics() liczy sumy, dane wykresów, kategorie i listę
  transakcji.
- services.py:_sum_member() liczy miesięczne sumy osoby.
- services.py:transactions_with_running_balance() dopisuje salda do wpisów.
- JavaScript w templates/statystyki_domownika.html rysuje wykresy Chart.js.

### 6. Budżet i cele — /budzet

**Co widać:** limity wydatków, postęp celów, kwoty potrzebne do osiągnięcia
celu oraz podpowiedzi.

**Co można zrobić:** dodać lub zmienić limit, utworzyć cel, dopisać wpłatę albo
usunąć limit lub cel.

**Funkcje używane przez stronę:**

- app.py:budzet() rozpoznaje formularz po polu form i zapisuje limit, cel lub
  wpłatę.
- services.py:budget_overview() liczy wydatki, wykorzystanie limitu i prognozę.
- services.py:goals_overview() liczy postęp celów i wskazówki.
- services.py:deposit() sprawdza saldo i zapisuje wpłatę do celu.
- app.py:usun_limit() i app.py:usun_cel() obsługują usuwanie.
- services.py:averages() i budget_overview() są też używane do wyliczenia
  wskazówek dla celów.

### 7. Symulacje — /symulacje

**Co widać:** wybór utraty cyklicznego źródła dochodu albo niespodziewanego
wydatku, okres symulacji i tabelę sald miesiąc po miesiącu.

**Co można zrobić:** wskazać utracone źródła, określić czas utraty i długość
prognozy albo podać kwotę jednorazowego wydatku.

**Funkcje używane przez stronę:**

- app.py:symulacje() sprawdza formularz i przekazuje poprawne dane do obliczeń.
- services.py:simulate() liczy wariant bez zmian oraz wybrany scenariusz.
- services.py:irregular_monthly_averages() dostarcza średnie nieregularnych
  wpływów i wydatków z historii.
- services.py:recurring_occurrences_in_month() wybiera terminy umów w każdym
  miesiącu prognozy.
- services.py:recurring_amount() i advance_due() ustalają kwoty i daty.
- services.py:balance() podaje saldo początkowe; savings_total() jest używana
  przy podpowiedziach o oszczędnościach.
- JavaScript w templates/symulacje.html przełącza pola formularza.

W scenariuszu utraty dochodu wybór dotyczy cyklicznych źródeł. Średnie
nieregularnych wpływów z historii nadal są uwzględnione w prognozie.

