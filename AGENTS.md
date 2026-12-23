# Instrukcje dla agentów

Ten plik uzupełnia globalne zasady agenta o wymagania repozytorium dotfiles.
Nie powtarzaj tu zasad globalnych ani dokumentacji narzędzi. Komentarze w kodzie
i konfiguracji pisz po angielsku, ten plik po polsku.

## Zakres, własność i źródła prawdy (MUST)

- Przed pracą dotyczącą `prv/` przeczytaj [prv/AGENTS.md](prv/AGENTS.md).
  To osobne repozytorium Git i submoduł. Edycja, commit w nim i aktualizacja
  gitlinka w repo nadrzędnym wymagają osobnej, jawnej autoryzacji.
- Przed zmianą zapisz `git status --short` w repo głównym i, jeśli zadanie
  dotyczy `prv/`, także w prywatnym. Zachowaj wszystkie zastane zmiany,
  w tym pliki nieśledzone i stan indeksu.
- Przed przekazaniem pracy lub publikacją porównaj `git rev-parse HEAD:prv`
  z `git -C prv rev-parse HEAD`. Główny `git status` może ukrywać różnicę.
  Najpierw sprawdź, czy `git -C prv rev-parse --show-toplevel` wskazuje na
  katalog `prv/`. Jeśli submodułu brakuje lub Git wskazuje repo nadrzędne,
  zgłoś brak weryfikacji. Nie inicjalizuj submodułu tylko do tej kontroli.
- Zewnętrzne submoduły dostarczające pluginy lub motywy deklaruj z
  `shallow = true` w `.gitmodules`; wersję przypinaj gitlinkiem repo nadrzędnego.
  Pełną historię pobieraj tylko, gdy wymaga jej zadanie. Ta zasada nie dotyczy
  prywatnego repozytorium `prv/`.
- Publiczne konfiguracje współdzielone przez desktop i serwery należą do
  głównego repo. Prywatne dane i konfiguracje tylko dla profilu `desktop`
  należą do `prv/`; instalator linkuje `prv/` wyłącznie dla tego profilu.
- GNU Stow służy do stabilnych, deklaratywnych plików należących do repo.
  Sekrety, cache, wygenerowany stan i pliki nadpisywane przez aplikacje nie
  powinny być przejmowane przez Stow. Wyjątki zapisuj deterministycznie w
  odpowiednim `.stow-local-ignore` albo w logice instalatora.
- Systemowe pliki `/etc`, mounty, credentials i sekretne wartości pozostają
  pod kontrolą operatora. Repo może dostarczać helper lub instrukcję, ale nie
  może zakładać prawa do ich odczytu, publikacji ani zastosowania.
- Bieżące wersje, backendy i listę narzędzi odczytuj z `Makefile`, `install`,
  `.config/mise/config.toml`, konfiguracji shella oraz live CLI. Nie kopiuj
  zmiennego stanu do zawsze ładowanych instrukcji.
- W głównym `README.md` opisuj, co użytkownik musi wiedzieć, wybrać lub
  zrobić. Zachowuj istotne wymagania, ostrzeżenia i kroki przywracania.
  Jeśli zmiana implementacji nie wpływa na użytkownika, nie aktualizuj
  z jej powodu README. Zamiast kopiować listy i ustawienia z kodu, w razie
  potrzeby odsyłaj do konfiguracji lub `--help`.
- Pomijaj jawne ustawienia powtarzające domyślne zachowanie aplikacji.
  Zachowaj świadomie wybrany default z krótkim komentarzem, gdy wyjaśnia
  nieoczywistą zależność, np. konflikt skrótu między terminalowym UI a edytorem.
- Zmieniaj minimalny, celowy zakres i zachowuj istniejący styl oraz komentarze.

## Wybór rozwiązań i praktyki społeczności (MUST)

Przy wyborze lub wymianie pluginu, CLI albo nietrywialnego wzorca konfiguracji
sprawdź praktyki społeczności, także zanim napiszesz własną integrację lub
obejście. Dostosuj zakres researchu do znaczenia decyzji; drobne poprawki bez
wyboru rozwiązania go nie wymagają.

Zacznij od czynności użytkownika lub skryptu, który korzysta z ustawienia.
Sprawdź, jak wykonuje ją dzisiaj. Przy upraszczaniu wskaż konkretną różnicę
w codziennej pracy i co przestaniemy utrzymywać.

1. **Odkryj kandydatów.** Dla Neovima użyj
   [Dotfyle](https://dotfyle.com/neovim/configurations/top); dla pozostałych
   dotfiles pomocniczo [dotfiles.github.io](https://dotfiles.github.io/inspiration/).
2. **Znajdź konkretne ustawienia.** Używaj Grep MCP do rzeczywistych fragmentów
   konfiguracji; uzupełniaj wyniki przez
   [GitHub Code Search](https://github.com/search?type=code), także jako
   alternatywę przy braku dostępu do Grepa.
3. **Sprawdź kontekst.** Zweryfikuj aktywną konfigurację, historię danego pliku,
   warunki uruchomienia i ustawienia narzędzia w projekcie. W upstream sprawdź
   utrzymanie, zgodność wersji i informacje o migracjach lub deprecjacjach;
   szczegóły zachowania potwierdź w dokumentacji zgodnie z zasadami Context7.
4. **Porównaj rozwiązania.** Uwzględnij obecny wybór. Gdy oceniasz popularność,
   określ i podaj próbę niezależnych repozytoriów: licz repozytoria, nie trafienia,
   a kopiowane presety traktuj jako wspólne źródło wzorca. Ranking i taka próba
   nie są reprezentatywnym pomiarem całej społeczności. Przy małej liczbie
   przykładów podaj dostępne dowody i niepewność.
5. **Wyjaśnij wybór.** Krótko podaj powód i linki do źródeł; oddziel uzasadnienie
   autora od naszej oceny. Przy porównywalnym dopasowaniu preferuj szeroko używane,
   aktywnie wspierane rozwiązanie, uwzględniając profile, zależności i koszt
   utrzymania tego repo. Migrację uzasadnij korzyścią, nie samą nowością.

Przy braku dostępu do źródeł zgłoś luki i oprzyj rekomendację na dostępnych
dowodach, jawnie ograniczając wnioski. Wyjaśnienie wyboru jest częścią pracy,
bez dodatkowego wymogu oczekiwania na akceptację; obowiązują istniejące granice
autoryzacji.

## Instalacja, aktualizacje i profile (MUST)

- Przy zmianie sposobu instalacji ustal dla danego profilu, kto dostarcza
  binarkę, kto ją aktualizuje i skąd aplikacja ją uruchamia. Sprawdź także
  istniejącą instalację z lokalnymi nadpisaniami. Pakiety dołożone ręcznie
  mogą pozostać opcjonalne poza zestawem zarządzanym przez repo.
- Przy pierwszym użyciu automatycznie uzupełniaj brakujące pluginy, parsery
  i podobne komponenty zgodnie z profilem. Zwykły start i bootstrap nie mogą
  aktualizować ani przebudowywać sprawnych komponentów i ich zależności.
  Aktualizacje uruchamiaj jawnie przez `update-all` lub komendę narzędzia.
- Zależności, samodzielne CLI, runtime’y i kompilatory przygotowuj na jawnym
  etapie instalacji. Wyjątkiem są CLI stanowiące stałą część środowiska Zsh.
  Zachowaj ich dostępność i automatyczną instalację przez Zinit przy braku
  binarki. Zestaw odczytaj z konfiguracji Zsh z uwzględnieniem profilu.
- Nowe samodzielne CLI domyślnie dodawaj przez `mise`. Przy zmianie narzędzia
  preferuj zastąpienie dotychczasowego. Zestaw Zinit rozszerzaj tylko przy
  istotnej potrzebie. Uzasadnij, dlaczego narzędzie musi być stale dostępne
  w shellu i czemu nie wystarczy `mise` lub zamiana istniejącego CLI.
- Profil `server` projektuj pod konkretne potrzeby serwera, zamiast kopiować
  cały desktop. Przed dodaniem funkcji oceń jej zastosowanie i koszt zależności.
  Preferuj gotowe binarki i minimalny zestaw narzędzi.
- Na serwerze domyślnie pomijaj opcjonalne funkcje wymagające dodatkowego
  toolchainu lub pakietów deweloperskich. Przed dodaniem takich zależności
  (także przez pluginy, bootstrap i aktualizacje) wyjaśnij ich koszt, wskaż
  lżejszą alternatywę i uzyskaj jawną zgodę użytkownika. Nie dodawaj ich jako
  ukrytej zależności wspólnej konfiguracji.
- Kompilacja narzędziami już dostępnymi w danym profilu, np. wbudowanym
  w Zsh `zcompile`, nie wymaga osobnej zgody, jeśli nie dodaje zależności.

## Instalator i skrypty (MUST)

- W `install` poprzedzaj każdy większy etap czytelnym `print_banner`.
- W `install` informuj, co wykonujesz. Gdy pomijasz istotny krok, podaj jego
  nazwę i przyczynę, np. nieobsługiwaną architekturę lub brak opcjonalnej
  zależności. Jeśli użytkownik może usunąć przyczynę, wskaż jak. Pomijaj
  w komunikatach rutynowe operacje wewnętrzne i kroki wykluczone przez profil.
- Przy zmianach `install` zachowuj spójność pełnej instalacji, samodzielnych
  sekcji i `--help`, w tym kolejność etapów. Sekcje, poza wyborem profilu,
  wymagają zapisanego profilu i sprawdzają swoje zależności przed działaniem.
  Sekcje desktopowe odmawiają działania na serwerze i przy nieznanym profilu.
- Przy zmianie lub dodaniu jednostki w `prv/.config/systemd/user/` ustal,
  co ją uruchamia. Sam link Stow nie włącza autostartu. Autostart skonfiguruj
  w `setup_user_systemd_units()` w `install`. Dla usługi wyzwalanej timerem
  włączaj tylko timer. W sekcji `desktop` sprawdzaj obecność wymaganych
  jednostek przed pierwszą zmianą środowiska.
- W izolacji przetestuj aktywację po instalacji oraz przerwanie sekcji
  `desktop` bez zmian przy braku wymaganej jednostki. Dla opcjonalnego
  autostartu sprawdź, że odmowa nie włącza jednostki ani nie blokuje instalacji.
- Przy operacjach na plikach w `install` i helperach najpierw ustal, czy cel
  oznacza konkretny plik czy katalog oraz czy wolno go zastąpić. Wymuszaj ten
  kontrakt opcjami komendy w chwili zapisu, np. `ln -T` dla konkretnej ścieżki
  pliku. Wstępne sprawdzenie nie chroni przed zmianą celu przed zapisem.
  Przy zmianie takiej operacji sprawdź także konflikt powstający między kontrolą
  a zapisem; konflikt ma być widoczny, bez nadpisania niezarządzanych danych.
- Skrypty mają działać fail-fast dla komend krytycznych dla logiki. Nie ukrywaj
  ich błędów przez `2>/dev/null || true` ani zgadywany fallback; toleruj brak
  danych tylko wtedy, gdy jest prawidłowym, opcjonalnym stanem.

## Delegowanie (MUST)

- Subagenci nie zmieniają indeksu ani historii Git, nie publikują zmian, nie
  odczytują sekretów i nie mutują `$HOME` ani systemu. Nie uruchamiają
  `./install`, Stow bez dry-run, `mise use -g`, `:Lazy sync` ani instalacji lub
  aktualizacji narzędzi.
- Zmiany instalatora, topologii Stow, startu shella, managerów CLI, obsługi
  sekretów oraz konfiguracji obejmującej wiele profili wymagają niezależnego,
  read-only second-pass review przed commitem, publikacją lub zastosowaniem.

## Walidacja i granice zastosowania (MUST)

- Oceniaj regresje względem środowisk wspieranych przez repozytorium i
  rzeczywistych sposobów użycia. Przypadki wymagające niestandardowej
  konfiguracji, której nie używamy ani nie wspieramy, opisuj jako ograniczenia
  kompatybilności, bez blokowania zmiany. Przed klasyfikacją zweryfikuj
  założenia w konfiguracji i działającym środowisku.
- W iteracji uruchamiaj tylko sfokusowane sprawdzenia powiązane ze zmienionymi
  plikami. Raportuj dokładną komendę, wynik, ostrzeżenia i pominięte kroki.
- Dla zmian helperów Vault uruchom `make test`.
- Dla szerokich zmian shella, Stow lub Vault uruchom `make doctor`.
- Jeśli zmiana zależy od realnego środowiska lub użytkownik prosi o
  `make verify`, uruchom `make verify`. Obejmuje kontrole `doctor`, sprawdza
  też rozbieżności w środowisku i start interaktywnego shella. Nie powtarzaj
  osobno `doctor` dla tego samego stanu.
- Walidacja nie upoważnia do zastosowania konfiguracji. `./install`,
  `make install`, `make setup`, Stow bez dry-run, `mise use -g`, `:Lazy sync`
  i inne mutacje środowiska wymagają osobnej, jawnej autoryzacji.

## Neovim (MUST)

- Najpierw przeczytaj `.config/nvim/README.md`; to mapa konfiguracji i
  użytkowania. Kod pozostaje źródłem prawdy dla aktualnego zachowania.
- Współdzielone i przekrojowe keymapy trzymaj w `lua/config/keymaps.lua`.
  Plugin-local lazy-load triggers oraz mapowania ściśle związane z UI pluginu
  mogą pozostać w jego specu. Opcje trzymaj w `lua/config/options.lua`, a
  ustawienia per-filetype w `after/ftplugin/<filetype>.lua`, chyba że
  udokumentowany konflikt wymaga innego miejsca.
- Przy integracji z narzędziem projektu sprawdź zwykłą komendę w rzeczywistym
  repozytorium i użyj tej samej konfiguracji w edytorze. Dla formatowania
  sprawdź też pojedynczy plik poza projektem. Błąd wybranego formattera ma
  być widoczny. Domyślny formatter służy plikom bez konfiguracji projektu.
- Przy zmianie pluginu, keymapy, opcji, zachowania per-filetype lub struktury
  zaktualizuj odpowiadającą sekcję `.config/nvim/README.md`.
- Keymapy muszą mieć `desc`. Komentarze opisują krótko „dlaczego”, a spec
  pluginu ma zwięzły komentarz identyfikujący jego cel.
- `:Lazy sync` zmienia stan środowiska; nie uruchamiaj go bez osobnej zgody.

## Shell, Kubernetes i managery CLI (MUST)

- Utrzymuj szybki i deterministyczny start shella. Nie dodawaj synchronicznych
  probe'ów sieciowych, generowania cache, `direnv` ani nowych hooków
  prompt/`chpwd`; koszt startupu potwierdzaj pomiarem.
- Przy diagnozie startu Zsh lub pierwszego Tab oraz przed zmianą ich zachowania
  i po niej sprawdź, czy aktywne moduły `~/.zsh` pochodzą z badanego checkoutu.
  Jeśli nie, zgłoś brak wiarygodnego pomiaru. Nie przepinaj modułów bez zgody.
  Na przygotowanej instalacji uruchom `make shell-profile` przy diagnozie
  oraz przed i po zmianie. Na tej samej maszynie, z tym samym profilem
  i ustawieniem `REMOTE_FS`, porównaj medianę i p95 od startu do pierwszego
  znaku i do pierwszego uzupełnienia. Podaj też liczbę udanych Tab na 20 prób.
  Czas do Tab obejmuje tylko udane próby. Przy błędzie zgłoś diagnostykę
  i dostępne wyniki. Szybszy start nie rekompensuje niedziałającego Tab.
  Przy spowolnieniu powtórz pomiar. Kolumna `self` w osobnym raporcie `zprof`
  pokazuje koszt własny funkcji przed promptem. Nie włączaj `TRAPDEBUG`
  w zwykłych sesjach ani nie ustawiaj sztywnego progu czasu w CI.
- Generuj statyczne completions CLI przez `bin/update-shell-completions` po
  instalacji lub aktualizacji narzędzi. Podłącz ten krok do odpowiedniej
  ścieżki instalacji i aktualizacji; po ręcznej aktualizacji uruchom go jawnie.
  Przy starcie Zsh tylko rejestruj gotowe pliki przez `autoload` i `zpcompdef`.
  Nie uruchamiaj generatorów completion w `.zshrc`, hookach `precmd`/`chpwd`
  na ścieżce startu shella. Brak cache pozostaw do jawnego odświeżenia.
  Weryfikuj składnię generatora dla zainstalowanej wersji CLI; po błędzie
  zachowaj poprzedni plik i zgłoś niepowodzenie odświeżania.
- Narzędzia, aliasy i completions Kubernetes pozostają lazy-loadowane wewnątrz
  `start-k8s-work()` w `.zsh/kubernetes.zsh`, nie w głównym `.zshrc`.
- `mise` jest wymagane tylko dla profilu `desktop`; na `server` pozostaje
  opcjonalne, dopóki konkretny use case nie uzasadni zmiany polityki.
- CLI udostępniane przez Zinit wystawiaj przez `sbin`, nie przez
  `as"program"` i `pick`. Annexy Zinit ładuj synchronicznie, aby parser znał
  `sbin` od początku.
- Instalator i `update-all` używają `~/.config/mise` użytkownika docelowego,
  niezależnie od `MISE_CONFIG_DIR` wywołującego. Na desktopie instalator linkuje
  konfigurację z repozytorium; na serwerze opcjonalnym mise i jego konfiguracją
  zarządza Ansible. `.zshenv` dodaje binarkę i shims do statycznego `PATH`;
  nie dodawaj `mise activate` ani hooków odświeżających env.
- Ustawienia maszynowe profilu `desktop` należą do ignorowanego
  `.config/mise/config.local.toml`. Narzędzia serwera deklaruj w inventory
  Ansible przez `*_mise_tools__to_merge`. Przed zmianą składni lub backendu
  sprawdź aktualną dokumentację mise oraz bieżący config i live CLI.

## Wygląd

- Dla aplikacji z obsługą motywów preferuj Catppuccin Latte i przezroczyste
  tło, o ile aplikacja nie ma technicznego ograniczenia lub czytelność nie
  wymaga wyjątku.

## Decision log

- `docs/decision_log.md` jest krótkim inboxem trwałych decyzji, nie kroniką
  każdej naprawy. Po istotnym debugowaniu przygotuj propozycję opartą na
  dowodzie i poproś użytkownika o jawne zatwierdzenie przed dopisaniem.
- Powtarzalne zachowanie kieruj do jednego miejsca: tego pliku, zagnieżdżonego
  `AGENTS.md`, skilla, dokumentacji albo kodu/testu. Surowe batch'e zachowuj w
  `docs/decision_log/archive/`, a ich klasyfikację w indeksie obok archiwum.
