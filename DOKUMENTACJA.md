# Domowy Bilans — prosta dokumentacja

## Jak zapamiętać projekt?

**Modele przechowują. Services liczy. App obsługuje strony. Szablony pokazują.**

- **models.py** opisuje dane i tabele.
- **services.py** wykonuje obliczenia.
- **app.py** przyjmuje formularze, sprawdza dane i wybiera stronę.
- **templates/** to strony widoczne w przeglądarce.

## Uruchamianie

1. Zainstaluj biblioteki z requirements.txt.
2. Uruchom app.py poleceniem `python app.py`.
3. Aplikacja działa lokalnie i zapisuje dane w domowy_bilans.db.

Przy starcie aplikacja tworzy brakujące tabele i kolumny. Gdy baza nie ma
żadnego domownika, dodaje dane przykładowe. Uruchomienie `python seed.py`
usuwa bieżące tabele i wstawia przykłady od nowa — skasuje więc dane zapisane
przez użytkownika.

## Pliki projektu

### Python

- **app.py** — strony, adresy URL, formularze i zapisy.
- **services.py** — sumy, salda, prognozy i inne obliczenia.
- **models.py** — opis danych, które trafiają do bazy.
- **extensions.py** — wspólna obsługa bazy SQLAlchemy.
- **config.py** — ustawienia Flask i adres bazy.
- **seed.py** — przykładowi domownicy i dane demonstracyjne.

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

JavaScript jest wpisany bezpośrednio w plikach HTML. Wykresy korzystają z
Chart.js pobieranego z Internetu.

### Dane i narzędzia

- **domowy_bilans.db** — baza danych; zawiera właściwe dane użytkownika.
- **requirements.txt** — biblioteki potrzebne aplikacji.
- **DomowyBilans.pyproj** i **DomowyBilans.sln** — pliki projektu Visual Studio.
- **DOKUMENTACJA.md** — ten plik.
- **.git/**, **.vs/** i **__pycache__/** — pliki narzędziowe, nie strony aplikacji.

## Co się dzieje po kliknięciu?

Zapamiętaj: **strona → app.py → services.py → baza → strona**.

1. Przeglądarka wysyła żądanie do app.py.
2. app.py sprawdza formularz i pobiera potrzebne dane.
3. services.py liczy wyniki; models.py opisuje dane zapisane w bazie.
4. app.py przekazuje wyniki do szablonu HTML.
5. Przeglądarka pokazuje gotową stronę.

Przed obsługą strony aplikacja sprawdza, czy są płatności cykliczne do
zapisania w historii. Nie ma osobnego zegara działającego w tle.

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

## Strony aplikacji

- **Pulpit — /**: bieżące podsumowanie, prognoza miesiąca, wykres, terminy
  i ostatnie transakcje.
- **Transakcje — /transakcje**: dodawanie, filtrowanie, usuwanie i eksport CSV.
  CSV zawiera tylko wyniki aktualnego filtrowania.
- **Płatności cykliczne — /platnosci**: dodawanie i edycja umów, promocji,
  częstotliwości, końca umowy, odnowienia i zatrzymania płatności.
- **Domownicy — /domownicy**: dodawanie i usuwanie osób, indywidualne statystyki
  oraz porównanie finansów.
- **Statystyki osoby — /domownicy/<id>**: sumy historyczne, wykres z 6 miesięcy,
  kategorie wydatków i ostatnie transakcje.
- **Budżet — /budzet**: limity kategorii, cele oszczędnościowe i wpłaty.
- **Symulacje — /symulacje**: utrata wybranych cyklicznych wpływów albo
  jednorazowy wydatek; wynik pokazuje prognozę miesiąc po miesiącu.
- **/porownaj**: stary adres, który przekierowuje na /domownicy.

## Funkcje w app.py

### Wspólne

- **pln(value)** — udostępnia formatowanie złotówek w HTML; używa
  services.pln().
- **update_recurring_transactions()** — przed każdą stroną prosi services.py
  o dopisanie należnych płatności cyklicznych.
- **form_amount(field)** — pobiera kwotę z formularza i sprawdza ją przez
  services.parse_amount().
- **categories()** — zwraca listę kategorii dla formularzy.

### Strony i działania

- **index()** — pobiera podsumowanie, prognozę, wykres, terminy i ostatnie
  transakcje; pokazuje pulpit.
- **transakcje()** — obsługuje stronę /transakcje.
  - Po wysłaniu formularza: czyta kwotę i datę, sprawdza rodzaj, kategorię i domownika.
  - Jeśli dane są dobre: zapisuje transakcję i wraca do listy.
  - Bez zapisu: filtruje historię. Gdy wybrano eksport, tworzy CSV z tymi samymi filtrami.
  - Używa: filter_transactions() i transactions_with_running_balance().
- **usun_transakcje(tx_id)** — usuwa wskazaną transakcję.
- **usun_stala_pozycje(item_id)** — usuwa pozycję z planu; nie usuwa historii.
- **platnosci()** — obsługuje stronę /platnosci.
  - Sprawdza rodzaj, nazwę, kwotę, osobę, częstotliwość i daty umowy.
  - Jeśli podano promocję, sprawdza, czy ma kwotę i prawidłowy termin.
  - Przy dobrych danych zapisuje umowę, dopisuje należne terminy i wraca na stronę.
  - Przy zwykłym otwarciu strony przygotowuje listę umów przez recurring_items().
- **edytuj_platnosc(item_id)** — zmienia ustawienia istniejącej umowy.
  - Pobiera umowę i odczytuje nowe kwoty oraz daty.
  - Sprawdza, czy promocja i przyszła zmiana kwoty mają kompletne, poprawne daty.
  - Zapisuje zmiany tylko wtedy, gdy wszystkie dane są prawidłowe.
  - Dawne transakcje pozostają w historii.
- **odnow_platnosc(item_id)** — przedłuża umowę.
  - Sprawdza wybrany okres odnowienia.
  - Ustala nowy początek po końcu starej umowy (albo od dziś, jeśli termin minął).
  - Zapisuje nowy koniec i następny termin, włącza umowę i przetwarza należne płatności.
- **zatrzymaj_platnosc(item_id)** — zatrzymuje przyszłe naliczenia.
- **domownicy()** — dodaje i pokazuje domowników oraz porównanie.
  - Przy dodawaniu usuwa spacje z początku/końca nazwy i sprawdza, czy nazwa nie jest pusta, za długa ani powtórzona.
  - Zapisuje poprawną osobę.
  - Przy wyświetlaniu pobiera listę i przygotowuje dane porównania.
- **usun_domownika(member_id)** — usuwa osobę, jej transakcje i płatności.
- **statystyki_domownika(member_id)** — pobiera liczby dla jednej osoby i pokazuje
  jej stronę statystyk.
- **budzet()** — obsługuje trzy formularze na stronie Budżet.
  - Formularz limitu sprawdza kategorię wydatku i kwotę; aktualizuje istniejący limit albo tworzy nowy.
  - Formularz celu sprawdza nazwę, kwotę i opcjonalny termin.
  - Formularz wpłaty sprawdza kwotę i przekazuje ją do deposit().
  - Po zapisie pobiera podsumowanie limitów i celów do widoku.
- **_porownanie_domownikow_context()** — przygotowuje całą sekcję porównania.
  1. Pobiera domowników; pomija osobę „Wspólne” w porównaniu indywidualnym.
  2. Odczytuje zakres dat i zaznaczone osoby. Niepoprawny zakres zastępuje bieżącym miesiącem.
  3. Tworzy listę miesięcy i pobiera transakcje z wybranego okresu.
  4. Sumuje dochody, wydatki, kategorie i liczbę transakcji każdej osoby.
  5. Wybiera największy wydatek, liczy różnice i przygotowuje wnioski.
  6. Oddzielnie sumuje transakcje przypisane do finansów wspólnych.
  Zwraca wyniki do templates/_porownanie_domownikow.html.
- **porownaj_domownikow()** — przekierowuje stary adres /porownaj na /domownicy.
- **usun_limit(budget_id)** — usuwa limit z budżetu.
- **usun_cel(goal_id)** — usuwa cel oszczędnościowy.
- **symulacje()** — sprawdza formularz i uruchamia symulację.
  - Pobiera aktywne cykliczne źródła dochodu do wyboru.
  - Sprawdza scenariusz, długość prognozy i wymagane pola.
  - Przy utracie dochodu sprawdza, czy wybrano aktywne źródło; przy wydatku sprawdza kwotę.
  - Przekazuje poprawne dane do services.simulate() i pokazuje wynik.

## Funkcje w services.py

Pamiętaj: ten plik **liczy i przygotowuje dane**. Funkcje są pogrupowane według
tego, co robią. Przy każdej jest podane, kto jej używa.

### Kwoty, daty i kategorie

- **r2(x)** — zamienia pustą kwotę na zero i zaokrągla do groszy. Używana
  w obliczeniach.
- **pln(value)** — zapisuje kwotę w formie „1 234,56 zł”. Używana przez filtr
  w app.py.
- **fmt(d)** — zmienia datę na DD.MM.RRRR. Używana w listach umów i celów.
- **add_months(d, n)** — przesuwa datę o podaną liczbę miesięcy. Jeśli dzień
  nie mieści się w miesiącu, wybiera jego ostatni dzień.
- **clamp_day(y, m, day)** — dopasowuje dzień do długości miesiąca.
- **month_label(d)** — tworzy polską nazwę miesiąca do wykresu.
- **parse_amount(raw)** — czyta kwotę z przecinkiem lub kropką; odrzuca zły
  zapis, zero, kwotę ujemną i kwotę od 1 000 000 zł wzwyż. Używana przez
  formularze i filtr kwoty.
- **parse_date(raw)** — czyta datę RRRR-MM-DD; przy błędnej dacie zwraca None.
  Używana przez formularze i filtry.

### Transakcje i salda

- **_sum(kind, start, end)** — sumuje dochody albo wydatki w podanym czasie.
  Używana przez summary(), monthly_series() i averages().
- **savings_total()** — sumuje kwoty odłożone na wszystkie cele. Używana
  przez balance() i symulacje.
- **balance()** — liczy: dochody − wydatki − oszczędności. Używana na pulpicie,
  w budżecie i w prognozie.
- **summary()** — liczy dochody i wydatki bieżącego miesiąca. Używana na pulpicie.
- **monthly_series(n)** — liczy dochody i wydatki dla ostatnich miesięcy.
  Dane trafiają do wykresu na pulpicie.
- **averages(n)** — liczy średnie z ostatnich pełnych miesięcy. Używana przez
  prognozę i podsumowanie celów.
- **row(t)** — zamienia transakcję na prosty zestaw danych dla strony.
  Używana przez transactions_with_running_balance().
- **transactions_with_running_balance(query)** — dopisuje salda do wierszy transakcji.
  1. Pobiera wiersze, które mają być pokazane.
  2. Przechodzi przez całą historię od najstarszej transakcji.
  3. Dodaje dochód i odejmuje wydatek, osobno dla całego domu i każdej osoby.
  4. Do wybranych wierszy dopisuje wyliczone salda.
  Używana na liście transakcji, pulpicie i w statystykach domownika.
- **recent_transactions(n)** — pobiera n najnowszych wpisów. Używana na pulpicie.
- **filter_transactions(args)** — buduje listę pasującą do filtrów.
  - Dodaje tylko te warunki, które użytkownik podał i które są poprawne.
  - Sprawdza daty, kwoty, kategorię, rodzaj i domownika.
  - Sortuje wyniki od najnowszych.
  Używana na stronie transakcji i przy eksporcie CSV.
- **member_statistics(member_id)** — przygotowuje stronę jednej osoby.
  1. Szuka domownika; jeśli go nie ma, zwraca None.
  2. Sumuje jego dochody i wydatki z całej historii.
  3. Liczy wpływy i wydatki z ostatnich sześciu miesięcy do wykresu.
  4. Sumuje wydatki według kategorii.
  5. Pobiera do 30 najnowszych transakcji z saldami.
  Używana przez trasę /domownicy/<id>.
- **_sum_member(member_id, kind, start, end)** — sumuje jeden rodzaj transakcji
  danej osoby w jednym przedziale. Używana do wykresu tej osoby.

### Płatności i prognoza

- **advance_due(due, frequency, anchor_day)** — oblicza kolejny termin płatności.
  - Przy cyklu tygodniowym dodaje 7 dni.
  - Przy cyklu miesięcznym, kwartalnym lub rocznym przesuwa datę o właściwą liczbę miesięcy.
  - Jeśli danego dnia nie ma w miesiącu, wybiera jego ostatni dzień.
  Używana przez procesor płatności, kalendarz i symulację.
- **recurring_amount(item, due)** — ustala kwotę dla jednego terminu.
  1. Zaczyna od zwykłej kwoty umowy.
  2. Jeśli zaplanowana zmiana już obowiązuje, wybiera nową kwotę.
  3. Jeśli termin wypada w czasie promocji, promocja ma pierwszeństwo.
  Używana przy naliczaniu i wyświetlaniu płatności.
- **process_recurring_payments(today)** — zamienia należne terminy umów na transakcje.
  1. Pobiera aktywne płatności cykliczne.
  2. Dla każdej przechodzi przez terminy, które już nadeszły.
  3. Sprawdza, czy transakcja dla danego terminu już istnieje; nie tworzy duplikatu.
  4. Jeśli jej nie ma, zapisuje ją z właściwą kwotą i domownikiem.
  5. Przesuwa następny termin i wyłącza umowę po jej końcu.
  Uruchamia ją app.py przed stronami oraz po dodaniu/odnowieniu umowy.
- **recurring_items()** — przygotowuje dane listy umów.
  Dla każdej umowy ustala wyświetlane daty, kwotę w następnym terminie, status
  promocji, możliwość odnowienia i ostrzeżenie o zbliżającym się końcu.
  Używana przez stronę Płatności cykliczne.
- **next_date(day, today)** — znajduje najbliższy dzień miesiąca z planu.
  Używana w nadchodzących terminach.
- **upcoming_events(days)** — tworzy listę tego, co niedługo wpłynie lub będzie do zapłaty.
  - Sprawdza plany oraz aktywne umowy cykliczne.
  - Odrzuca terminy poza wybranym okresem i terminy po końcu umowy.
  - Sortuje pozostałe wpisy po dacie i przygotowuje je do pokazania.
  Używana na pulpicie.
- **forecast()** — szacuje saldo na koniec bieżącego miesiąca.
  1. Zaczyna od dostępnego salda.
  2. Dodaje wpływy, które jeszcze nadejdą.
  3. Odejmuje rachunki, które jeszcze nie zostały zapłacone.
  4. Szacuje wydatki zmienne na podstawie średniej z trzech pełnych miesięcy.
  5. Odejmuje część tych wydatków, która przypada do końca bieżącego miesiąca.
  Zwraca saldo i rozbicie kwot. Używana na pulpicie.

### Limity i cele

- **budget_overview()** — pokazuje, jak idzie wydawanie pieniędzy w każdej kategorii.
  1. Sumuje wydatki bieżącego miesiąca.
  2. Liczy średnią z trzech poprzednich pełnych miesięcy.
  3. Porównuje wydatki z zapisanym limitem i szacuje wynik na koniec miesiąca.
  4. Nadaje status: w porządku, blisko limitu albo ponad limit. Ostrzega też,
     gdy wykorzystano co najmniej 80% limitu albo prognoza go przekracza.
  5. Dla wybranych kategorii podpowiada możliwy limit.
  Używana na stronie Budżet i przy wskazówkach dla celów.
- **goals_overview()** — oblicza postęp każdego celu.
  - Liczy, ile brakuje do celu i jaki procent już odłożono.
  - Jeśli jest termin, oblicza potrzebną kwotę miesięczną.
  - Porównuje potrzebne tempo ze średnią nadwyżką i tworzy wskazówki.
  - Oznacza cel jako osiągnięty, po terminie, zagrożony albo na dobrej drodze.
  Używana na stronie Budżet.
- **deposit(goal_id, amount)** — zapisuje wpłatę do celu.
  1. Sprawdza, czy cel istnieje.
  2. Sprawdza, czy dostępne saldo wystarczy.
  3. Dodaje kwotę do celu i zapisuje zmianę; w razie problemu zwraca komunikat.
  Używana przez formularz wpłaty na stronie Budżet.

### Symulacje

- **irregular_monthly_averages()** — liczy przeciętne nieregularne wpływy i wydatki.
  - Bierze do 12 pełnych miesięcy przed bieżącym miesiącem.
  - Uwzględnia transakcje oznaczone jako zmienne; pomija saldo początkowe i regularne plany.
  - Dzieli sumę przez liczbę miesięcy, więc miesiące bez wpisów oznaczają zero.
  Zwraca średnie i liczbę miesięcy historii. Używana przez symulację.
- **recurring_occurrences_in_month(item, start, end)** — wybiera terminy jednej umowy w danym miesiącu.
  Pomija nieaktywne umowy, zaczyna od najbliższego możliwego terminu i przechodzi
  po kolejnych datach aż do końca miesiąca lub umowy. Używana przez symulację.
- **simulate(source_ids, loss_months, expense, horizon)** — liczy salda dla wybranego scenariusza.
  1. Zaczyna od obecnego dostępnego salda.
  2. Pobiera aktywne umowy oraz średnie nieregularnych wpływów i wydatków z historii.
  3. Dla każdego miesiąca dodaje wpływy i odejmuje wydatki cykliczne oraz średnie historyczne.
  4. W scenariuszu utraty odejmuje zaznaczone cykliczne źródła dochodu przez wskazany czas.
  5. Średnie nieregularnych wpływów pozostawia w prognozie, także w scenariuszu utraty.
  6. W scenariuszu wydatku odejmuje dodatkową kwotę tylko w pierwszym miesiącu.
  7. Zwraca salda miesiąc po miesiącu, najniższe saldo i wskazówki.
  Używana przez stronę Symulacje.

### Stałe w services.py

- **CATEGORIES** — wszystkie kategorie.
- **EXPENSE_CATEGORIES** — kategorie wydatków, bez Wynagrodzenia.
- **FIXED_CATEGORIES** — kategorie wyłączone z sugestii oszczędzania.
- **MONTHS** — polskie skróty nazw miesięcy.
- **STATUS_LABELS** — teksty statusów celów.

## Pozostałe pliki Pythona

### seed.py

- **seed(reset)** — tworzy przykładowych domowników, plany, transakcje, limity
  i cele. Gdy reset=True, najpierw kasuje całą bazę. Używana przy pustej bazie
  oraz przy ręcznym uruchomieniu seed.py.
- **seed_if_empty()** — uruchamia seed(), gdy baza nie ma domowników. Wywołuje
  ją app.py podczas startu.

### config.py

BASE_DIR wskazuje folder projektu. Config podaje Flaskowi klucz, adres bazy i
ustawienie SQLAlchemy. Wczytuje go app.py.

### extensions.py

Tworzy wspólny obiekt db. Korzystają z niego app.py, models.py i services.py.

### models.py

- **money()** — ustawia typ pól przechowujących kwoty.
- **Member, Transaction, Planned, RecurringPayment, Budget, SavingsGoal** —
  modele, czyli klasy opisujące tabele. Korzystają z nich trasy, obliczenia
  i dane przykładowe.

## JavaScript i CSS

- index.html rysuje wykres pulpitu.
- statystyki_domownika.html rysuje wykres osoby i jej kategorii.
- _porownanie_domownikow.html rysuje wykresy porównania.
- transakcje.html dopasowuje kategorie i regularność do rodzaju wpisu.
- symulacje.html pokazuje pola formularza właściwe dla scenariusza.
- style.css ustawia wygląd stron i dostosowuje je do mniejszych ekranów.

## Co warto pamiętać

- Płatność cykliczna trafia do historii dopiero, gdy termin minie i aplikacja
  obsłuży żądanie strony.
- Zatrzymanie płatności nie usuwa jej wcześniejszych wpisów.
- Usunięcie domownika usuwa jego transakcje i płatności.
- Usunięcie celu usuwa także zapisane w nim oszczędności.
- Eksport CSV pobiera tylko aktualnie przefiltrowane transakcje.
- Ponowne seedowanie usuwa dotychczasowe dane.
