"""Polski."""

T = {
    # ---- общее ----
    "Да": "Tak",
    "Нет": "Nie",
    "Отмена": "Anuluj",
    "Удалить": "Usuń",
    "Выйти": "Wyloguj",
    "Убрать": "Usuń z listy",
    "Продолжить": "Kontynuuj",
    "Восстановить": "Przywróć",
    "Заменить": "Zastąp",
    "Сбросить": "Resetuj",
    "Очистить": "Wyczyść",
    "Ошибка": "Błąd",
    "Б": "B",
    "КБ": "KB",
    "МБ": "MB",
    "ГБ": "GB",
    "сегодня {time}": "dziś {time}",
    "вчера {time}": "wczoraj {time}",
    "файл|файла|файлов": "plik|pliki|plików",
    "папка|папки|папок": "folder|foldery|folderów",
    "поток|потока|потоков": "wątek|wątki|wątków",

    # ---- ошибки Telegram ----
    "Неверный номер телефона. Укажите его в формате +380XXXXXXXXX.": "Nieprawidłowy numer telefonu. Podaj go w formacie +48XXXXXXXXX.",
    "Неверный код подтверждения.": "Nieprawidłowy kod potwierdzenia.",
    "Срок действия кода истёк. Запросите новый.": "Kod wygasł. Poproś o nowy.",
    "Неверный облачный пароль Telegram.": "Nieprawidłowe hasło chmurowe Telegram.",
    "Неверные api_id / api_hash. Проверьте их на my.telegram.org.": "Nieprawidłowe api_id / api_hash. Sprawdź je na my.telegram.org.",
    "Этот номер заблокирован в Telegram.": "Ten numer jest zablokowany w Telegramie.",
    "Сессия Telegram завершена. Войдите заново.": "Sesja Telegram wygasła. Zaloguj się ponownie.",
    "Telegram просит подождать {n} с перед повтором.": "Telegram prosi o odczekanie {n} s przed ponowną próbą.",
    "Нет соединения с Telegram: {error}": "Brak połączenia z Telegramem: {error}",

    # ---- просмотр изменений ----
    "Файл слишком большой для просмотра ({size}).": "Plik jest za duży do podglądu ({size}).",
    "Бинарный файл: {old} → {new}": "Plik binarny: {old} → {new}",
    "Содержимое не изменилось.": "Zawartość się nie zmieniła.",
    "Выберите файл, чтобы увидеть изменения": "Wybierz plik, aby zobaczyć zmiany",

    # ---- браузер проекта ----
    "версий пока нет": "brak wersji",
    "ещё не отправлен в Telegram": "jeszcze nie wysłany do Telegrama",
    "синхронизировано": "zsynchronizowano",
    "есть неотправленные версии": "są niewysłane wersje",
    "в Telegram есть новые версии": "w Telegramie są nowe wersje",
    "разошёлся с Telegram — синхронизируйте": "rozbieżny z Telegramem — zsynchronizuj",
    "открыта старая версия": "otwarta jest stara wersja",
    "Ветка проекта": "Gałąź projektu",
    "Изменения": "Zmiany",
    "Изменения ({n})": "Zmiany ({n})",
    "Несохранённые изменения и сохранение версии": "Niezapisane zmiany i zapisywanie wersji",
    "История версий проекта": "Historia wersji projektu",
    "Синхронизировать": "Synchronizuj",
    "Получить новые версии из Telegram и отправить свои": "Pobierz nowe wersje z Telegrama i wyślij swoje",
    "Загрузить": "Prześlij",
    "Загрузить папку…": "Prześlij folder…",
    "Новая папка…": "Nowy folder…",
    "Открыть в проводнике": "Otwórz w Eksploratorze",
    "Получить из Telegram": "Pobierz z Telegrama",
    "Отправить в Telegram": "Wyślij do Telegrama",
    "Новая ветка…": "Nowa gałąź…",
    "Слить ветку в текущую…": "Scal gałąź z bieżącą…",
    "Удалить ветку…": "Usuń gałąź…",
    "Убрать проект из списка": "Usuń projekt z listy",
    "загрузка…": "ładowanie…",
    "Загрузка проекта…": "Ładowanie projektu…",
    "версия {id}": "wersja {id}",
    "Ничего не найдено по запросу «{query}»": "Nic nie znaleziono dla „{query}”",
    "Результаты поиска": "Wyniki wyszukiwania",
    "Открыть": "Otwórz",
    "Показать в проводнике": "Pokaż w Eksploratorze",
    "Версии файла…": "Wersje pliku…",
    "Переименовать…": "Zmień nazwę…",
    "Переименовать": "Zmień nazwę",
    "Новое имя:": "Nowa nazwa:",
    "Файл или папка с таким именем уже есть.": "Plik lub folder o tej nazwie już istnieje.",
    "Переместить папку «{name}» в корзину?": "Przenieść folder „{name}” do Kosza?",
    "Переместить файл «{name}» в корзину?": "Przenieść plik „{name}” do Kosza?",
    "Сохранённые версии останутся в истории проекта.": "Zapisane wersje pozostaną w historii projektu.",
    "Не удалось переместить в корзину.": "Nie udało się przenieść do Kosza.",
    "Новая папка": "Nowy folder",
    "Имя папки:": "Nazwa folderu:",
    "Папка создана. Пустые папки не хранятся в версиях — загрузите в неё файлы.":
        "Folder utworzony. Puste foldery nie są zapisywane w wersjach — prześlij do niego pliki.",
    "Выберите файлы для загрузки": "Wybierz pliki do przesłania",
    "Выберите папку для загрузки": "Wybierz folder do przesłania",
    "Загрузка": "Przesyłanie",
    "Эти файлы уже находятся в папке проекта.": "Te pliki są już w folderze projektu.",
    "Файлы уже есть": "Pliki już istnieją",
    "Заменить новыми версиями?": "Zastąpić nowymi wersjami?",
    "Прежние версии останутся в истории.": "Poprzednie wersje pozostaną w historii.",
    " и ещё {n}": " i jeszcze {n}",
    "Загружено: {files}": "Przesłano: {files}",
    "Загружено и отправлено в Telegram: {files}": "Przesłano i wysłano do Telegrama: {files}",
    "Файлы не изменились": "Pliki się nie zmieniły",
    "Загрузка файлов…": "Przesyłanie plików…",
    "Конфликты": "Konflikty",
    "Одни и те же места изменены в обеих версиях:": "Te same miejsca zmieniono w obu wersjach:",
    "Откройте эти файлы, оставьте нужный вариант между маркерами <<<<<<< ======= >>>>>>> и сохраните версию.":
        "Otwórz te pliki, zostaw właściwy wariant między znacznikami <<<<<<< ======= >>>>>>> i zapisz wersję.",
    "Отправка в Telegram…": "Wysyłanie do Telegrama…",
    "Получение из Telegram…": "Pobieranie z Telegrama…",
    "Синхронизация с Telegram…": "Synchronizacja z Telegramem…",
    "Несохранённые изменения": "Niezapisane zmiany",
    "Есть несохранённые изменения. Отбросить их и переключиться?": "Są niezapisane zmiany. Odrzucić je i przełączyć?",
    "Чтобы не потерять их, нажмите «Отмена» и сначала сохраните версию.": "Aby ich nie stracić, kliknij „Anuluj” i najpierw zapisz wersję.",
    "Переключение…": "Przełączanie…",
    "Новая ветка": "Nowa gałąź",
    "Имя новой ветки (от текущего состояния):": "Nazwa nowej gałęzi (od bieżącego stanu):",
    "Создание ветки…": "Tworzenie gałęzi…",
    "Слияние": "Scalanie",
    "Других веток нет.": "Brak innych gałęzi.",
    "Слить в «{branch}» ветку:": "Scal z „{branch}” gałąź:",
    "Слияние…": "Scalanie…",
    "Удаление ветки": "Usuwanie gałęzi",
    "Нет веток для удаления (текущую удалить нельзя).": "Brak gałęzi do usunięcia (bieżącej nie można usunąć).",
    "Удалить локальную ветку:": "Usuń lokalną gałąź:",
    "Ветка {name} удалена": "Gałąź {name} usunięta",

    # ---- карточки ----
    "Загрузить файлы": "Prześlij pliki",
    "новый": "nowy",
    "изменён": "zmieniony",

    # ---- вход ----
    "Далее": "Dalej",
    "Вход через Telegram": "Logowanie przez Telegram",
    "Отсканируйте QR-код в приложении Telegram на телефоне.": "Zeskanuj kod QR w aplikacji Telegram na telefonie.",
    "Загрузка QR-кода…": "Ładowanie kodu QR…",
    "Откройте Telegram на телефоне": "Otwórz Telegram na telefonie",
    "Настройки → Устройства": "Ustawienia → Urządzenia",
    "Подключить устройство": "Połącz urządzenie",
    "Наведите камеру на этот код": "Skieruj aparat na ten kod",
    "Войти по номеру телефона": "Zaloguj się numerem telefonu",
    "Обновить код": "Odśwież kod",
    "Использовать свой api_id…": "Użyj własnego api_id…",
    "Контроль версий в вашем «Избранном» Telegram": "Kontrola wersji w Twoich Zapisanych wiadomościach Telegram",
    "Хранится в «Избранном»": "Przechowywane w Zapisanych",
    "Никаких каналов и сторонних серверов": "Żadnych kanałów ani zewnętrznych serwerów",
    "AES-256 на компьютере, до отправки": "AES-256 na komputerze, przed wysłaniem",
    "Версии и ветки": "Wersje i gałęzie",
    "История, откат и синхронизация": "Historia, przywracanie i synchronizacja",
    "Язык системы": "Język systemu",
    "Вход выполняется напрямую в Telegram. Пароли не покидают этот компьютер.":
        "Logujesz się bezpośrednio w Telegramie. Hasła nie opuszczają tego komputera.",
    "{app} — вход": "{app} — logowanie",
    "Подключение к Telegram…": "Łączenie z Telegramem…",
    "Секунду, устанавливаем соединение.": "Chwileczkę, nawiązujemy połączenie.",
    "Повторить": "Ponów",
    "Свой api_id": "Własne api_id",
    "Получите <b>api_id</b> и <b>api_hash</b> на <a href='https://my.telegram.org'>my.telegram.org</a> → API development tools. Они хранятся только на этом компьютере.":
        "Uzyskaj <b>api_id</b> i <b>api_hash</b> na <a href='https://my.telegram.org'>my.telegram.org</a> → API development tools. Są przechowywane tylko na tym komputerze.",
    "Подключиться": "Połącz",
    "число": "liczba",
    "32 символа": "32 znaki",
    "Назад": "Wstecz",
    "Вход по номеру телефона": "Logowanie numerem telefonu",
    "Код подтверждения придёт в приложение Telegram.": "Kod potwierdzenia przyjdzie w aplikacji Telegram.",
    "Получить код": "Pobierz kod",
    "Телефон": "Telefon",
    "Вход по QR-коду": "Logowanie kodem QR",
    "Код подтверждения": "Kod potwierdzenia",
    "Введите код из сообщения от Telegram.": "Wpisz kod z wiadomości od Telegrama.",
    "Войти": "Zaloguj",
    "Код": "Kod",
    "Изменить номер": "Zmień numer",
    "Облачный пароль": "Hasło chmurowe",
    "На аккаунте включена двухэтапная аутентификация. Введите облачный пароль Telegram.":
        "Na koncie włączona jest weryfikacja dwuetapowa. Wpisz hasło chmurowe Telegram.",
    "Пароль": "Hasło",
    "Пароль шифрования": "Hasło szyfrowania",
    "В вашем «Избранном» уже есть ключ {app}. Введите пароль шифрования, который вы задали при первом входе.":
        "W Twoich Zapisanych jest już klucz {app}. Wpisz hasło szyfrowania ustawione przy pierwszym logowaniu.",
    "Разблокировать": "Odblokuj",
    "Создайте пароль шифрования": "Utwórz hasło szyfrowania",
    "Им шифруются все данные перед отправкой в Telegram — даже Telegram не сможет их прочитать. <b>Без этого пароля восстановить данные невозможно</b>, запишите его в надёжном месте.":
        "Szyfruje ono wszystkie dane przed wysłaniem do Telegrama — nawet Telegram nie może ich odczytać. <b>Bez tego hasła nie da się odzyskać danych</b>, zapisz je w bezpiecznym miejscu.",
    "Создать ключ": "Utwórz klucz",
    "не короче {n} символов": "co najmniej {n} znaków",
    "Повторите": "Powtórz",
    "Подключение…": "Łączenie…",
    "Проверьте api_id (число) и api_hash (32 символа).": "Sprawdź api_id (liczba) i api_hash (32 znaki).",
    "Отправка кода…": "Wysyłanie kodu…",
    "Вход…": "Logowanie…",
    "Проверка пароля…": "Sprawdzanie hasła…",
    "Поиск ключа в «Избранном»…": "Szukanie klucza w Zapisanych…",
    "Пароли не совпадают.": "Hasła nie są zgodne.",
    "Пароль должен быть не короче {n} символов.": "Hasło musi mieć co najmniej {n} znaków.",
    "Создание ключа…": "Tworzenie klucza…",

    # ---- главное окно ----
    "Контроль версий в Telegram": "Kontrola wersji w Telegramie",
    "Проекты": "Projekty",
    "Избранное": "Ulubione",
    "Настройки": "Ustawienia",
    "подключение…": "łączenie…",
    "вход не выполнен": "niezalogowano",
    "подключено": "połączono",
    "нет связи": "brak połączenia",
    "Проверка обновлений в Telegram…": "Sprawdzanie aktualizacji w Telegramie…",
    "Обновлено из Telegram: {names}": "Zaktualizowano z Telegrama: {names}",
    "Переподключение к Telegram…": "Ponowne łączenie z Telegramem…",
    "Поиск в {app}…": "Szukaj w {app}…",
    "Новый проект": "Nowy projekt",
    "Открыть существующий проект…": "Otwórz istniejący projekt…",
    "Обновить список из Telegram": "Odśwież listę z Telegrama",
    "Выберите проект или создайте новый": "Wybierz projekt lub utwórz nowy",
    "Проект — это папка на компьютере, все версии которой хранятся в вашем «Избранном» Telegram.":
        "Projekt to folder na komputerze, którego wszystkie wersje są przechowywane w Twoich Zapisanych wiadomościach Telegram.",
    "в Telegram · не скачан": "w Telegramie · nie pobrany",
    "Проект есть в «Избранном», но не скачан на этот компьютер": "Projekt jest w Zapisanych, ale nie został pobrany na ten komputer",
    "Среди проектов ничего не найдено.": "Nie znaleziono pasujących projektów.",
    "В избранном пока нет проектов — добавьте их через меню «⋯» на карточке.":
        "Brak ulubionych projektów — dodaj je z menu „⋯” na karcie.",
    "Проектов пока нет. Нажмите «Новый проект», чтобы начать.": "Brak projektów. Kliknij „Nowy projekt”, aby zacząć.",
    "Скачать проект…": "Pobierz projekt…",
    "Скачать папку или файл…": "Pobierz folder lub plik…",
    "Убрать из избранного": "Usuń z ulubionych",
    "Добавить в избранное": "Dodaj do ulubionych",
    "Цвет папки": "Kolor folderu",
    "Убрать из списка": "Usuń z listy",
    "Убрать проект из списка? Папка на компьютере и данные в Telegram останутся.":
        "Usunąć projekt z listy? Folder na komputerze i dane w Telegramie pozostaną.",
    "Папка проекта (существующая или новая пустая)": "Folder projektu (istniejący lub nowy pusty)",
    "Название проекта:": "Nazwa projektu:",
    "Проект создан. Загрузите файлы или сохраните первую версию.": "Projekt utworzony. Prześlij pliki lub zapisz pierwszą wersję.",
    "Папка проекта": "Folder projektu",
    "Куда скачать проект «{name}»?": "Gdzie pobrać projekt „{name}”?",
    "Папка {path} уже существует и не пуста.": "Folder {path} już istnieje i nie jest pusty.",
    "Проект скачан в {path}": "Projekt pobrano do {path}",
    "Скачивание «{name}»…": "Pobieranie „{name}”…",
    "Скачать часть проекта": "Pobierz część projektu",
    "Путь внутри проекта (например src/app или README.md).": "Ścieżka wewnątrz projektu (np. src/app lub README.md).",
    "Пусто — весь проект без истории:": "Puste — cały projekt bez historii:",
    "Куда сохранить?": "Gdzie zapisać?",
    "Скачано файлов: {n}": "Pobrano plików: {n}",
    "Скачивание…": "Pobieranie…",
    "Выход": "Wylogowanie",
    "Выйти из аккаунта Telegram на этом компьютере?": "Wylogować się z konta Telegram na tym komputerze?",
    "Проекты на компьютере и данные в «Избранном» останутся.": "Projekty na komputerze i dane w Zapisanych pozostaną.",

    # ---- настройки ----
    "Документация": "Dokumentacja",
    "Сообщить о проблеме": "Zgłoś problem",
    "Недавно открытые": "Ostatnio otwierane",
    "По названию": "Według nazwy",
    "По дате изменения": "Według daty modyfikacji",
    "Подключение к аккаунту, в «Избранном» которого хранятся проекты": "Konto, w którego Zapisanych przechowywane są projekty",
    "Переподключить": "Połącz ponownie",
    "Выйти из аккаунта": "Wyloguj się",
    "Подключено как {name}": "Połączono jako {name}",
    "Вход не выполнен": "Niezalogowano",
    "Нет связи с Telegram": "Brak połączenia z Telegramem",
    "Переподключение…": "Ponowne łączenie…",
    "Синхронизация": "Synchronizacja",
    "Как проекты обмениваются версиями с Telegram": "Jak projekty wymieniają wersje z Telegramem",
    "Автоотправка": "Automatyczne wysyłanie",
    "Сразу отправлять в Telegram после сохранения версии и загрузки файлов": "Wysyłaj do Telegrama zaraz po zapisaniu wersji i przesłaniu plików",
    "Обновлять при запуске": "Aktualizuj przy uruchomieniu",
    "Скачивать новые версии проектов из Telegram, если на компьютере нет несохранённых изменений":
        "Pobieraj nowe wersje projektów z Telegrama, jeśli na komputerze nie ma niezapisanych zmian",
    "Проекты из Telegram": "Projekty z Telegrama",
    "Показывать в списке проекты, которых ещё нет на этом компьютере": "Pokazuj projekty, których jeszcze nie ma na tym komputerze",
    "Поведение по умолчанию и порядок": "Domyślne zachowanie i kolejność",
    "Папка для проектов": "Folder projektów",
    "Сюда по умолчанию создаются и скачиваются проекты": "Tu domyślnie tworzone i pobierane są projekty",
    "Сортировка проектов": "Sortowanie projektów",
    "Показывать расширения файлов": "Pokazuj rozszerzenia plików",
    "Например «отчёт.pdf» вместо «отчёт»": "Na przykład „raport.pdf” zamiast „raport”",
    "Имя в истории версий": "Imię w historii wersji",
    "Автор версий": "Autor wersji",
    "Это имя видно в истории версий": "To imię jest widoczne w historii wersji",
    "Оформление": "Wygląd",
    "Внешний вид и язык приложения": "Wygląd i język aplikacji",
    "Системная": "Systemowy",
    "Светлая": "Jasny",
    "Тёмная": "Ciemny",
    "Тема": "Motyw",
    "Язык": "Język",
    "Изменения применятся после перезапуска.": "Zmiany zostaną zastosowane po ponownym uruchomieniu.",
    "Перезапустить": "Uruchom ponownie",
    "О программе": "O programie",
    "Rust-ядро": "Rdzeń Rust",
    "Rust-ядро не найдено": "Nie znaleziono rdzenia Rust",
    "Версия {v}": "Wersja {v}",
    "Контроль версий для ваших файлов прямо в «Избранном» Telegram: проекты, история, ветки и синхронизация. Данные шифруются на компьютере.":
        "Kontrola wersji Twoich plików bezpośrednio w Zapisanych wiadomościach Telegram: projekty, historia, gałęzie i synchronizacja. Dane są szyfrowane na komputerze.",
    "Данные": "Dane",
    "Локальные данные приложения и кеш": "Lokalne dane aplikacji i pamięć podręczna",
    "Очистить кеш": "Wyczyść pamięć podręczną",
    "Сбросить данные приложения": "Resetuj dane aplikacji",
    "Настройки, вход и ключ хранятся в папке данных приложения.": "Ustawienia, logowanie i klucz są przechowywane w folderze danych aplikacji.",
    "Открыть папку": "Otwórz folder",
    "Кеш скачанных данных: {size}. Его можно удалить — при необходимости он скачается из Telegram заново.":
        "Pamięć podręczna pobranych danych: {size}. Można ją usunąć — w razie potrzeby zostanie pobrana z Telegrama ponownie.",
    "Очистка кеша": "Czyszczenie pamięci podręcznej",
    "Дождитесь окончания текущей операции.": "Poczekaj na zakończenie bieżącej operacji.",
    "Удалить кеш ({size})? Проекты, версии и данные в Telegram не затрагиваются.":
        "Usunąć pamięć podręczną ({size})? Projekty, wersje i dane w Telegramie pozostaną nietknięte.",
    "Очистка кеша…": "Czyszczenie pamięci podręcznej…",
    "Будут удалены настройки, список проектов, кеш и вход в Telegram на этом компьютере. Приложение перезапустится и попросит войти заново.":
        "Zostaną usunięte ustawienia, lista projektów, pamięć podręczna i logowanie do Telegrama na tym komputerze. Aplikacja uruchomi się ponownie i poprosi o zalogowanie.",
    "Папки проектов на компьютере и все данные в «Избранном» Telegram останутся.":
        "Foldery projektów na komputerze i wszystkie dane w Zapisanych wiadomościach Telegram pozostaną.",

    # ---- версии ----
    "Файл добавлен": "Plik dodany",
    "Файл изменён": "Plik zmieniony",
    "Файл удалён": "Plik usunięty",
    "Изменения и история": "Zmiany i historia",
    "История": "Historia",
    "{name} — изменения и история": "{name} — zmiany i historia",
    "Изменённых файлов: {n}": "Zmienione pliki: {n}",
    "Все изменения зафиксированы": "Wszystkie zmiany zapisane",
    "Сохранить версию ({n})": "Zapisz wersję ({n})",
    "Сохранить версию": "Zapisz wersję",
    "Идёт слияние с конфликтами. Исправьте отмеченные файлы (маркеры <<<<<<< ======= >>>>>>>) и сохраните версию.":
        "Trwa scalanie z konfliktami. Popraw oznaczone pliki (znaczniki <<<<<<< ======= >>>>>>>) i zapisz wersję.",
    "Что изменилось? (Ctrl+Enter — сохранить)": "Co się zmieniło? (Ctrl+Enter — zapisz)",
    "Сразу отправить в Telegram": "Od razu wyślij do Telegrama",
    "Файл слишком большой для построчного просмотра: {old} → {new}": "Plik jest za duży do podglądu wiersz po wierszu: {old} → {new}",
    "Нечего сохранять": "Nie ma czego zapisać",
    "Изменений нет.": "Brak zmian.",
    "Сначала опишите, что изменилось": "Najpierw opisz, co się zmieniło",
    "Версия {id} сохранена.": "Wersja {id} zapisana.",
    "Сохранение версии…": "Zapisywanie wersji…",
    "Открыть эту версию": "Otwórz tę wersję",
    "Переключить папку проекта на выбранную версию (только просмотр)": "Przełącz folder projektu na wybraną wersję (tylko podgląd)",
    "Новая ветка отсюда…": "Nowa gałąź stąd…",
    "Описание": "Opis",
    "Автор": "Autor",
    "Дата": "Data",
    "Версия": "Wersja",
    "Выберите версию и файл": "Wybierz wersję i plik",
    "Файл слишком большой для построчного просмотра.": "Plik jest za duży do podglądu wiersz po wierszu.",
    "Выберите версию в списке.": "Wybierz wersję z listy.",
    "Незафиксированные изменения": "Niezapisane zmiany",
    "Есть несохранённые изменения. Отбросить их и открыть выбранную версию?": "Są niezapisane zmiany. Odrzucić je i otworzyć wybraną wersję?",
    "Переключение версии…": "Przełączanie wersji…",
    "Имя ветки (от версии {id}):": "Nazwa gałęzi (od wersji {id}):",
    "Версии файла — {name}": "Wersje pliku — {name}",
    "Размер": "Rozmiar",
    "Файл ещё не сохранялся в истории": "Plik nie był jeszcze zapisany w historii",
    "Сохранить как…": "Zapisz jako…",
    "Восстановить эту версию": "Przywróć tę wersję",
    "Закрыть": "Zamknij",
    "Версии": "Wersje",
    "Выберите версию.": "Wybierz wersję.",
    "Сохранить версию как": "Zapisz wersję jako",
    "Восстановить версию": "Przywróć wersję",
    "Заменить текущий файл выбранной версией?": "Zastąpić bieżący plik wybraną wersją?",
    "Текущее содержимое останется в истории, если оно было сохранено.": "Bieżąca zawartość pozostanie w historii, jeśli była zapisana.",
    "Восстановлена версия файла {name}": "Przywrócono wersję pliku {name}",

    # ---- приложение ----
    "Выход…": "Wylogowywanie…",
    "Сброс данных…": "Resetowanie danych…",

    # ---- перетаскивание файлов ----
    'Или просто перетащите файлы и папки в это окно.': 'Albo po prostu przeciągnij pliki i foldery do tego okna.',
    'Отпустите, чтобы загрузить': 'Upuść, aby przesłać',
    'Отпустите, чтобы создать проект': 'Upuść, aby utworzyć projekt',
    'Проект не открыт — файлы можно сделать новым проектом или добавить в существующий.': 'Żaden projekt nie jest otwarty — z plików można utworzyć nowy projekt lub dodać je do istniejącego.',
    'Куда загрузить файлы?': 'Gdzie przesłać pliki?',
    'Сейчас не открыт ни один проект. Создайте из этих файлов новый проект или добавьте их в существующий.': 'Żaden projekt nie jest teraz otwarty. Utwórz z tych plików nowy projekt lub dodaj je do istniejącego.',
    'Добавить в проект…': 'Dodaj do projektu…',
    'Создать проект': 'Utwórz projekt',
    'Первая версия': 'Pierwsza wersja',
    'Проект «{name}» создан в {path}': 'Projekt „{name}” utworzono w {path}',
    'и отправлен в Telegram.': 'i wysłano do Telegrama.',
    'Отправить в Telegram не удалось: {error}': 'Nie udało się wysłać do Telegrama: {error}',
    'Создание проекта…': 'Tworzenie projektu…',
    'Добавить в проект': 'Dodaj do projektu',
    'Проект:': 'Projekt:',

    'Просмотреть': 'Przejrzyj',
    'Есть несохранённые изменения': 'Są niezapisane zmiany',
    'Сохранить и отправить': 'Zapisz i wyślij',
    'Изменено: {files}': 'Zmieniono: {files}',
    'Копии файлов попадут в «{place}» и сохранятся как новая версия. Дальше T-Hub отслеживает именно эти копии.': 'Kopie plików trafią do „{place}” i zostaną zapisane jako nowa wersja. Od tej chwili T-Hub śledzi właśnie te kopie.',
    '«Отслеживать папку» — T-Hub будет следить за изменениями прямо в этой папке, как GitHub Desktop. «Скопировать в проект» — создаст отдельную копию.': '„Śledź folder” — T-Hub będzie śledzić zmiany bezpośrednio w tym folderze, jak GitHub Desktop. „Kopiuj do projektu” — utworzy osobną kopię.',
    'Скопировать в проект': 'Kopiuj do projektu',
    'Отслеживать папку': 'Śledź folder',
    'Папка «{name}» теперь отслеживается.': 'Folder „{name}” jest teraz śledzony.',
    'Первая версия отправлена в Telegram.': 'Pierwszą wersję wysłano do Telegrama.',

    # ---- сообщения ядра ----
    "Это не проект T-Hub (папка .tgvc не найдена). Выполните tgvc init или tgvc clone.":
        "To nie jest projekt T-Hub (brak folderu .tgvc). Uruchom tgvc init lub tgvc clone.",
    "В {path} уже есть проект T-Hub.": "W {path} jest już projekt T-Hub.",
    "Префикс {name} неоднозначен.": "Prefiks {name} jest niejednoznaczny.",
    "Не найдена ветка или коммит: {name}": "Nie znaleziono gałęzi ani wersji: {name}",
    "Есть незафиксированные изменения. Сделайте commit или используйте --force.":
        "Są niezapisane zmiany. Zapisz wersję lub użyj --force.",
    "Ветка {name} уже существует.": "Gałąź {name} już istnieje.",
    "Создана и выбрана ветка {name}": "Utworzono i wybrano gałąź {name}",
    "Выбрана ветка {name}": "Wybrano gałąź {name}",
    "Создана локальная ветка {name} из Telegram": "Utworzono lokalną gałąź {name} z Telegrama",
    "Выбран коммит {id} (вне ветки)": "Otwarto wersję {id} (poza gałęzią)",
    "Нет ни одного коммита — сначала сделайте commit.": "Nie ma jeszcze żadnej wersji — najpierw ją zapisz.",
    "Нельзя удалить текущую ветку.": "Nie można usunąć bieżącej gałęzi.",
    "Ветки {name} нет.": "Gałąź {name} nie istnieje.",
    "Предыдущее слияние не завершено: разрешите конфликты и сделайте commit.":
        "Poprzednie scalanie nie zostało zakończone: rozwiąż konflikty i zapisz wersję.",
    "Есть незафиксированные изменения. Сначала сделайте commit.": "Są niezapisane zmiany. Najpierw zapisz wersję.",
    "Ветка установлена на {id}": "Gałąź ustawiona na {id}",
    "Уже актуально.": "Już aktualne.",
    "Перемотка вперёд до {id}": "Przewinięto do {id}",
    "Слияние выполнено: {id}": "Scalanie zakończone: {id}",
    "Слияние с конфликтами": "Scalanie z konfliktami",
    "Проект «{name}» не найден в «Избранном». Список: tgvc projects":
        "Nie znaleziono projektu „{name}” w Zapisanych. Lista: tgvc projects",
    "Несколько проектов с именем «{name}». Укажите id: {ids}": "Kilka projektów ma nazwę „{name}”. Podaj id: {ids}",
    "Сообщение проекта в «Избранном» не найдено — возможно, оно удалено.":
        "Nie znaleziono wiadomości projektu w Zapisanych — mogła zostać usunięta.",
    "Проект зашифрован другим ключом (другой пароль T-Hub).": "Projekt jest zaszyfrowany innym kluczem (inne hasło T-Hub).",
    "Сообщение-голова принадлежит другому проекту.": "Wiadomość główna należy do innego projektu.",
    "Проект создан более новой версией T-Hub. Обновите программу.": "Projekt utworzono nowszą wersją T-Hub. Zaktualizuj aplikację.",
    "Сообщение проекта в «Избранном» удалено.": "Wiadomość projektu w Zapisanych została usunięta.",
    "Проект в Telegram изменился с другого устройства. Выполните tgvc pull и повторите push.":
        "Projekt w Telegramie zmieniono z innego urządzenia. Pobierz nowe wersje z Telegrama i wyślij ponownie.",
    "Объект {id} отсутствует в Telegram — данные проекта повреждены.": "Brak obiektu {id} w Telegramie — dane projektu są uszkodzone.",
    "скачивание пакета": "pobieranie paczki",
    "загрузка пакета {n}": "wysyłanie paczki {n}",
    "Объект {id} должен быть деревом.": "Obiekt {id} musi być drzewem.",
    "Объект {id} должен быть коммитом.": "Obiekt {id} musi być wersją.",
    "Вы не на ветке. Укажите ветку: tgvc push <ветка>": "Nie jesteś na gałęzi. Podaj gałąź: tgvc push <gałąź>",
    "Локальной ветки {name} нет или в ней нет коммитов.": "Lokalna gałąź {name} nie istnieje lub nie ma wersji.",
    "В Telegram в ветке {name} есть коммиты, которых нет у вас. Выполните tgvc pull.":
        "Gałąź {name} w Telegramie ma wersje, których nie masz. Najpierw pobierz je z Telegrama.",
    "Всё актуально, отправлять нечего.": "Wszystko aktualne, nie ma czego wysłać.",
    "Отправлено: {list}": "Wysłano: {list}",
    "Вы не на ветке. Выберите ветку: tgvc checkout <ветка>": "Nie jesteś na gałęzi. Wybierz gałąź: tgvc checkout <gałąź>",
    "Проект ещё не отправлен в Telegram (сделайте push).": "Projekt nie został jeszcze wysłany do Telegrama (najpierw go wyślij).",
    "Ветки {name} в Telegram нет.": "Gałęzi {name} nie ma w Telegramie.",
    "Папка {path} не пуста.": "Folder {path} nie jest pusty.",
    "Ветки {name} нет. Есть: {list}": "Gałąź {name} nie istnieje. Dostępne: {list}",
    "Ветка или коммит {name} не найдены.": "Nie znaleziono gałęzi ani wersji {name}.",
    "{path} — это файл, а не папка.": "{path} to plik, a nie folder.",
    "Путь не найден: {path}": "Nie znaleziono ścieżki: {path}",
    "Неверный пароль шифрования.": "Nieprawidłowe hasło szyfrowania.",
    "Пароль не подошёл.": "Hasło nie pasuje.",
    "Ключ шифрования не настроен. Выполните: tgvc login": "Klucz szyfrowania nie jest skonfigurowany. Uruchom: tgvc login",
    "Объект {id} повреждён (хеш не совпадает).": "Obiekt {id} jest uszkodzony (niezgodny skrót).",
    "Объект {id} отсутствует локально.": "Brak obiektu {id} lokalnie.",
    "Объект {id} имеет тип {t}, ожидался {expected}.": "Obiekt {id} ma typ {t}, oczekiwano {expected}.",
    "Объект {id} не является файлом.": "Obiekt {id} nie jest plikiem.",
    "Не удалось расшифровать данные: неверный ключ или данные повреждены.":
        "Nie udało się odszyfrować danych: nieprawidłowy klucz lub uszkodzone dane.",

    # ---- шифрование на выбор ----
    'Показать':
        'Pokaż',
    'Скрыть':
        'Ukryj',
    '<b>С шифрованием</b> файлы уходят в «Избранное» зашифрованными пакетами — прочитать их можно только в {app} с вашим паролем.<br><br><b>Без шифрования</b> каждый файл виден в «Избранном» как обычный документ: его можно открыть и скачать прямо в Telegram.<br><br>Выбор можно изменить в настройках. Уже отправленные проекты сохраняют свой режим.':
        '<b>Z szyfrowaniem</b> pliki trafiają do „Zapisanych wiadomości” jako zaszyfrowane paczki — odczyta je tylko {app} z Twoim hasłem.<br><br><b>Bez szyfrowania</b> każdy plik widać w „Zapisanych wiadomościach” jako zwykły dokument: można go otworzyć i pobrać bezpośrednio w Telegramie.<br><br>Wybór można zmienić w ustawieniach. Wysłane już projekty zachowują swój tryb.',
    'Шифровать данные?':
        'Szyfrować dane?',
    'Не шифровать':
        'Nie szyfruj',
    'Отключить шифрование?':
        'Wyłączyć szyfrowanie?',
    'Шифровать (рекомендуется)':
        'Szyfruj (zalecane)',
    'Новые проекты будут храниться в «Избранном» открыто: каждый файл — обычным документом, который видит любой, у кого есть доступ к вашему Telegram.<br><br>Уже отправленные проекты останутся зашифрованными.':
        'Nowe projekty będą przechowywane w „Zapisanych wiadomościach” jawnie: każdy plik jako zwykły dokument, który widzi każdy z dostępem do Twojego Telegrama.<br><br>Wysłane już projekty pozostaną zaszyfrowane.',
    'Отключить':
        'Wyłącz',
    'Шифрование — на ваш выбор':
        'Szyfrowanie — według uznania',
    'Не шифровать — видеть файлы в «Избранном»':
        'Nie szyfruj — widzę pliki w „Zapisanych wiadomościach”',
    '{app} — пароль шифрования':
        '{app} — hasło szyfrowania',
    'Шифрование':
        'Szyfrowanie',
    'Как файлы хранятся в «Избранном»':
        'Jak pliki są przechowywane w „Zapisanych wiadomościach”',
    'Шифровать новые проекты':
        'Szyfruj nowe projekty',
    'Выключите, чтобы файлы были видны в «Избранном» как обычные документы. Уже отправленные проекты сохраняют свой режим.':
        'Wyłącz, aby pliki były widoczne w „Zapisanych wiadomościach” jako zwykłe dokumenty. Wysłane już projekty zachowują swój tryb.',
    'Проект «{name}» зашифрован. Чтобы открыть его, включите шифрование в настройках и введите пароль T-Hub.':
        'Projekt „{name}” jest zaszyfrowany. Aby go otworzyć, włącz szyfrowanie w ustawieniach i wpisz hasło T-Hub.',
    'Для большого файла нужно локальное хранилище.':
        'Duży plik wymaga lokalnego magazynu.',
    'Файл {id} в «Избранном» изменён или повреждён.':
        'Plik {id} w „Zapisanych wiadomościach” został zmieniony lub uszkodzony.',
    'загрузка файла {name}':
        'wysyłanie pliku {name}',
    'скачивание файла':
        'pobieranie pliku',

    # ---- очередь отправки, реклама и Pro ----
    'Pro активен навсегда. Спасибо за поддержку!':
        'Pro aktywny na zawsze. Dziękujemy za wsparcie!',
    'Реклама':
        'Reklama',
    'Скрыть до перезапуска':
        'Ukryj do ponownego uruchomienia',
    'T-Hub Pro — без рекламы':
        'T-Hub Pro — bez reklam',
    'Уже купили? Введите ключ из письма:':
        'Już kupione? Wpisz klucz z e-maila:',
    'Активировать':
        'Aktywuj',
    'Pro активен до {date}. Спасибо за поддержку!':
        'Pro aktywny do {date}. Dziękujemy za wsparcie!',
    'Проверка ключа…':
        'Sprawdzanie klucza…',
    'Поддержите разработку и уберите рекламу. Все функции T-Hub остаются бесплатными — Pro только отключает баннеры.':
        'Wesprzyj rozwój i usuń reklamy. Wszystkie funkcje T-Hub pozostają darmowe — Pro tylko wyłącza banery.',
    'Подписка':
        'Subskrypcja',
    'Навсегда':
        'Na zawsze',
    'Оплата скоро будет доступна.':
        'Płatność będzie wkrótce dostępna.',
    'Оплата скоро будет доступна':
        'Płatność będzie wkrótce dostępna',
    'Убрать рекламу':
        'Usuń reklamy',
    'Убрать рекламу…':
        'Usuń reklamy…',
    'Показать оставшиеся файлы':
        'Pokaż pozostałe pliki',
    'Без рекламы — подписка или разовая покупка':
        'Bez reklam — subskrypcja lub jednorazowy zakup',
    'Отвязать от компьютера':
        'Odłącz od tego komputera',
    'Бесплатная версия: в боковой панели показывается небольшой баннер.':
        'Wersja darmowa: na pasku bocznym wyświetlany jest mały baner.',
    'Подробнее':
        'Szczegóły',
    'Отвязать ключ?':
        'Odłączyć klucz?',
    'Ключ освободится, и его можно будет активировать на другом компьютере. Здесь снова появится реклама.':
        'Klucz zostanie zwolniony i będzie można go aktywować na innym komputerze. Tutaj znów pojawią się reklamy.',
    'Файлы: {done} из {total} · осталось {left}':
        'Pliki: {done} z {total} · zostało {left}',
    'Отправка «{project}»':
        'Wysyłanie „{project}”',
    'Отправка завершена':
        'Wysyłanie zakończone',
    '…и ещё {n}':
        '…i jeszcze {n}',
    'Отправляется сейчас':
        'Wysyłany teraz',
    'Нравится T-Hub?':
        'Podoba Ci się T-Hub?',
    'Поставьте звезду на GitHub — это очень помогает':
        'Daj gwiazdkę na GitHubie — to bardzo pomaga',
    'Идея или ошибка?':
        'Pomysł lub błąd?',
    'Расскажите нам на GitHub':
        'Napisz do nas na GitHubie',
    'Сервер лицензий ответил ошибкой {code}.':
        'Serwer licencji zwrócił błąd {code}.',
    'Нет связи с сервером лицензий. Проверьте интернет.':
        'Brak połączenia z serwerem licencji. Sprawdź internet.',
    'Введите ключ.':
        'Wpisz klucz.',
    'Ключ не подошёл.':
        'Klucz nie pasuje.',
    'Этот ключ не от T-Hub.':
        'Ten klucz nie jest od T-Hub.',
    'Этот ключ не от T-Hub Pro.':
        'Ten klucz nie jest od T-Hub Pro.',
    'Срок действия ключа истёк.':
        'Klucz wygasł.',
    # ---- докачка ----
    'Отправка остановлена. Уже отправленные файлы сохранены — следующая отправка продолжится с этого места.':
        'Wysyłanie zatrzymane. Wysłane już pliki są zapisane — następne wysyłanie będzie kontynuowane od tego miejsca.',
    'Остановить отправку':
        'Zatrzymaj wysyłanie',
    'Остановка…':
        'Zatrzymywanie…',
    'Уже отправленные файлы сохранятся — следующая отправка продолжится с этого места':
        'Wysłane już pliki zostaną zachowane — następne wysyłanie będzie kontynuowane od tego miejsca',
    # ---- автосинхронизация, удаление версий ----
    '«{name}»: сохранено {files}':
        '„{name}”: zapisano {files}',
    'и отправлено в Telegram.':
        'i wysłano do Telegrama.',
    'Автосохранение: {files}':
        'Autozapis: {files}',
    '«{name}»: отправка продолжена':
        '„{name}”: wysyłanie wznowione',
    'Действия':
        'Akcje',
    'Автосинхронизация включена: изменения в папке сами сохраняются и отправляются в Telegram. Нажмите, чтобы выключить.':
        'Autosynchronizacja włączona: zmiany w folderze są same zapisywane i wysyłane do Telegrama. Kliknij, aby wyłączyć.',
    'Включить автосинхронизацию: любые изменения в папке на компьютере будут сами сохраняться и отправляться в Telegram.':
        'Włącz autosynchronizację: każda zmiana w tym folderze na komputerze będzie sama zapisywana i wysyłana do Telegrama.',
    'Автосинхронизация «{name}»: {error}':
        'Autosynchronizacja „{name}”: {error}',
    'Автосинхронизация с Telegram':
        'Autosynchronizacja z Telegramem',
    'Автосинхронизация «{name}» включена: изменения в папке будут сами сохраняться и отправляться в Telegram.':
        'Autosynchronizacja „{name}” włączona: zmiany w folderze będą same zapisywane i wysyłane do Telegrama.',
    'Автосинхронизация «{name}» выключена.':
        'Autosynchronizacja „{name}” wyłączona.',
    'Версия файла «{name}» будет удалена из истории проекта. Это нельзя отменить.':
        'Ta wersja pliku „{name}” zostanie usunięta z historii projektu. Tego nie można cofnąć.',
    'Удалить версию':
        'Usuń wersję',
    'Версия удалена из истории.':
        'Wersja usunięta z historii.',
    'Текущую версию удалить нельзя — сначала восстановите другую':
        'Nie można usunąć bieżącej wersji — najpierw przywróć inną',
    'Удалить эту версию файла из истории':
        'Usuń tę wersję pliku z historii',
    'История в Telegram тоже обновится. В проекте без шифрования документ этой версии удалится из «Избранного»; в зашифрованном — данные станут недоступны, но место освободится только после очистки (в планах).':
        'Historia w Telegramie też zostanie zaktualizowana. W projekcie bez szyfrowania dokument tej wersji zostanie usunięty z „Zapisanych wiadomości”; w zaszyfrowanym dane staną się niedostępne, ale miejsce zwolni się dopiero po czyszczeniu (planowane).',
    'Удалить версию?':
        'Usunąć wersję?',
    'Эта версия уже удалена.':
        'Ta wersja jest już usunięta.',
    'Удаление версии…':
        'Usuwanie wersji…',
    'История в Telegram обновлена.':
        'Historia w Telegramie zaktualizowana.',
    'текущая':
        'bieżąca',
    'Это текущая версия файла. Сначала восстановите другую версию или измените файл.':
        'To bieżąca wersja pliku. Najpierw przywróć inną wersję lub zmień plik.',
    'Эта версия сейчас лежит в папке проекта. Сначала сохраните или измените файл.':
        'Ta wersja jest teraz w folderze projektu. Najpierw zapisz lub zmień plik.',
    'История проекта в Telegram изменена (удалены версии файлов). Сначала сохраните изменения в папке проекта, затем получите обновления.':
        'Historia projektu w Telegramie się zmieniła (usunięto wersje plików). Najpierw zapisz zmiany w folderze projektu, potem pobierz aktualizacje.',
    'История проекта обновлена: на другом компьютере удалены версии файлов.':
        'Historia projektu zaktualizowana: na innym komputerze usunięto wersje plików.',
    # ---- окно входа: примеры и тема ----
    'облачный пароль Telegram': 'hasło chmurowe Telegram',
    'пароль, заданный при первом входе': 'hasło ustawione przy pierwszym logowaniu',
    'тот же пароль ещё раз': 'to samo hasło jeszcze raz',
    'Светлая тема': 'Jasny motyw',
    'Тёмная тема': 'Ciemny motyw',
    # ---- строка пути ----
    'Перейти в «{name}»':
        'Przejdź do „{name}”',
    'Вверх: в папку «{name}» (Alt+↑)':
        'W górę: do folderu „{name}” (Alt+↑)',
    'Вы в корне проекта':
        'Jesteś w katalogu głównym projektu',
    'Папки внутри':
        'Foldery w środku',
    # ---- слайдер темы ----
    'Светлая / тёмная тема':
        'Jasny / ciemny motyw',
    'Тема сменится, как только закончится текущая операция.':
        'Motyw zmieni się, gdy tylko zakończy się bieżąca operacja.',
    # ---- дерево папок ----
    'Папки':
        'Foldery',
    'Откройте проект — здесь появятся его папки.':
        'Otwórz projekt — tutaj pojawią się jego foldery.',
    # ---- фильтр и сортировка в папке ----
    'Показывать только файлы выбранного типа':
        'Pokaż tylko pliki wybranego typu',
    'Порядок файлов в папке':
        'Kolejność plików w folderze',
    'В этой папке нет таких файлов ({kind}).':
        'W tym folderze nie ma takich plików ({kind}).',
    'Все файлы':
        'Wszystkie pliki',
    'Изображения':
        'Obrazy',
    'Видео':
        'Wideo',
    'Аудио':
        'Audio',
    'Документы':
        'Dokumenty',
    'Код':
        'Kod',
    'Архивы':
        'Archiwa',
    'Только изменённые':
        'Tylko zmienione',
    'По имени':
        'Nazwa',
    'По дате изменения':
        'Data modyfikacji',
    'По размеру':
        'Rozmiar',
    'По типу':
        'Typ',
    'По возрастанию':
        'Rosnąco',
    'По убыванию':
        'Malejąco',
    # ---- анонимная статистика и страница администратора ----
    'Статистика':
        'Statystyki',
    'Статистика использования':
        'Statystyki użycia',
    'Помогает понять, что улучшать в T-Hub':
        'Pomaga zrozumieć, co ulepszać w T-Hub',
    'Отправлять статистику использования':
        'Wysyłaj statystyki użycia',
    'Страна, версия, запуски и время в приложении, какие функции используются, округлённые объёмы и типы ошибок. Никогда — имена файлов и проектов, содержимое, номер телефона или аккаунт Telegram. IP-адрес сервер хранит 90 дней только для защиты от злоупотреблений.':
        'Kraj, wersja, uruchomienia i czas w aplikacji, używane funkcje, zaokrąglone rozmiary i typy błędów. Nigdy nazwy plików i projektów, zawartość, numer telefonu ani konto Telegram. Adres IP serwer przechowuje przez 90 dni wyłącznie w celu ochrony przed nadużyciami.',
    'Нет связи с сервером статистики.':
        'Brak połączenia z serwerem statystyk.',
    'Сервер статистики ответил ошибкой {code}.':
        'Serwer statystyk zwrócił błąd {code}.',
    'T-Hub отправляет статистику использования: версию, запуски, какие функции используются, округлённые объёмы и типы ошибок. Ваши файлы и данные Telegram никуда не отправляются. Для защиты от злоупотреблений сервер хранит IP-адрес 90 дней. Статистику можно выключить, а данные — удалить в Настройках.':
        'T-Hub wysyła statystyki użycia: wersję, uruchomienia, używane funkcje, zaokrąglone rozmiary i typy błędów. Twoje pliki i dane Telegram nigdy nie są wysyłane. W celu ochrony przed nadużyciami serwer przechowuje adres IP przez 90 dni. Statystyki można wyłączyć, a dane usunąć w Ustawieniach.',
    'Конфиденциальность':
        'Prywatność',
    'Политика конфиденциальности':
        'Polityka prywatności',
    'Принять':
        'Akceptuję',
    'Отклонить':
        'Odrzuć',
    'Чтобы отклонить, дочитайте политику до конца':
        'Aby odrzucić, przeczytaj politykę do końca',
    'Открыть в браузере':
        'Otwórz w przeglądarce',
    'Связь прервалась — загрузка продолжится сама…':
        'Połączenie przerwane — pobieranie zostanie wznowione automatycznie…',
    'Нет связи с сервером загрузки. Скачанное сохранено — нажмите «Повторить», и загрузка продолжится с этого места.':
        'Brak połączenia z serwerem pobierania. Pobrane dane zachowano — kliknij „Ponów”, aby kontynuować od tego miejsca.',
    'Telegram разрешает менять это не раньше чем через сутки после входа. Попробуйте завтра.':
        'Telegram pozwala to zmienić dopiero dobę po zalogowaniu. Spróbuj jutro.',
    'Завершать неактивные входы через':
        'Kończ nieaktywne sesje po',
    'Если столько не открывать T-Hub, Telegram попросит войти заново. Это настройка Telegram: она действует на все ваши устройства':
        'Jeśli T-Hub nie będzie otwierany przez ten czas, Telegram poprosi o ponowne logowanie. To ustawienie Telegrama: dotyczy wszystkich Twoich urządzeń',
    '1 неделю':
        '1 tygodniu',
    '1 месяц':
        '1 miesiącu',
    '3 месяца':
        '3 miesiącach',
    '6 месяцев':
        '6 miesiącach',
    '1 год':
        '1 roku',
    '{n} дн.':
        '{n} dniach',
    'Telegram завершает входы, которыми не пользовались {n} дн. Срок можно увеличить: Настройки → Telegram.':
        'Telegram kończy sesje nieużywane przez {n} dni. Możesz wydłużyć ten czas: Ustawienia → Telegram.',
    'Работать без связи':
        'Pracuj offline',
    'Telegram долго не отвечает. Можно подождать или открыть проекты без связи.':
        'Telegram długo nie odpowiada. Możesz poczekać lub otworzyć projekty offline.',
    'Этот проект принадлежит другому аккаунту Telegram. Чтобы открыть его, войдите в тот аккаунт.':
        'Ten projekt należy do innego konta Telegram. Aby go otworzyć, zaloguj się na tamto konto.',
    'Скрыты проекты другого аккаунта Telegram: {n}. Папки на месте.':
        'Ukryto projekty innego konta Telegram: {n}. Foldery pozostały na miejscu.',
    'В Telegram новые версии: {n} — чтобы забрать их, нажмите «Скачать изменения» в панели справа.':
        'Nowe wersje w Telegramie: {n} — aby je pobrać, kliknij „Pobierz zmiany” w panelu po prawej.',
    'Новые версии в Telegram: {names} — проекты отмечены точкой. Откройте проект и нажмите «Скачать изменения» справа.':
        'Nowe wersje w Telegramie: {names} — projekty oznaczono kropką. Otwórz projekt i kliknij „Pobierz zmiany” po prawej.',
    'В Telegram новые версии: {n} — откройте проект и нажмите «Скачать изменения» справа':
        'Nowe wersje w Telegramie: {n} — otwórz projekt i kliknij „Pobierz zmiany” po prawej',
    'Проверять новые версии':
        'Sprawdzaj nowe wersje',
    'При запуске и раз в 5 минут проверять Telegram и отмечать проекты с новыми версиями (скачиваете вы сами — в панели справа)':
        'Przy uruchomieniu i co 5 minut sprawdzaj Telegram i oznaczaj projekty z nowymi wersjami (pobierasz je sam — w panelu po prawej)',
    'Удалить версию v{v} файла «{name}» из хранилища? Она будет удалена из «Избранного» Telegram на всех устройствах, восстановить её будет нельзя. Остальные версии останутся.':
        'Usunąć wersję v{v} pliku „{name}” z magazynu? Zostanie usunięta z Zapisanych wiadomości Telegrama na wszystkich urządzeniach i nie da się jej przywrócić. Pozostałe wersje zostaną.',
    'Файл с тем же именем, загруженный снова, становится новой версией. Каждая версия хранится в Telegram целиком.':
        'Plik o tej samej nazwie przesłany ponownie staje się nową wersją. Każda wersja jest przechowywana w Telegramie w całości.',
    'Удалить «{name}» из хранилища вместе со всеми версиями ({n})? Файлы будут удалены из «Избранного» Telegram на всех устройствах, восстановить их будет нельзя.':
        'Usunąć „{name}” z magazynu razem ze wszystkimi wersjami ({n})? Pliki zostaną usunięte z Zapisanych wiadomości Telegrama na wszystkich urządzeniach i nie da się ich przywrócić.',
    'Версии ({n})…':
        'Wersje ({n})…',
    'Версий: {n} — меню «⋯» → «Версии»':
        'Wersje: {n} — menu „⋯” → „Wersje”',
    'уже были в хранилище, не загружены повторно: {n}':
        'już były w magazynie, nie przesłano ponownie: {n}',
    'Версия v{v} файла «{name}» удалена':
        'Usunięto wersję v{v} pliku „{name}”',
    'последняя':
        'najnowsza',
    'старых версий: {n}':
        'starszych wersji: {n}',
    'уже есть в хранилище — не загружен повторно':
        'już jest w magazynie — nie przesłano ponownie',
    'Проверка {name}':
        'Sprawdzanie {name}',
    'Скачивание новых версий…':
        'Pobieranie nowych wersji…',
    'Скачать их в папки проектов на этом компьютере?':
        'Pobrać je do folderów projektów na tym komputerze?',
    'Новые версии не скачаны — их можно скачать в панели справа у каждого проекта.':
        'Nowe wersje nie zostały pobrane — możesz je pobrać w panelu po prawej w każdym projekcie.',
    'Нужно ваше участие (несохранённые изменения или слияние): {names} — откройте проект и нажмите «Скачать изменения» в панели справа.':
        'Wymaga Twojej uwagi (niezapisane zmiany lub scalanie): {names} — otwórz projekt i kliknij „Pobierz zmiany” w panelu po prawej.',
    'С других компьютеров пришли новые версии проектов:':
        'Z innych komputerów przyszły nowe wersje projektów:',
    'Проверять при запуске':
        'Sprawdzaj przy uruchomieniu',
    'При запуске проверять Telegram и спрашивать, скачивать ли новые версии проектов':
        'Przy uruchomieniu sprawdzaj Telegram i pytaj, czy pobrać nowe wersje projektów',
    'Проверить Telegram: новые версии скачаются только после вашего согласия; свои сохранённые версии отправятся':
        'Sprawdź Telegram: nowe wersje zostaną pobrane dopiero po Twojej zgodzie; Twoje zapisane wersje zostaną wysłane',
    'Новые версии в Telegram':
        'Nowe wersje w Telegramie',
    'Скачать их в папку проекта?\n{path}':
        'Pobrać je do folderu projektu?\n{path}',
    'Новые версии не скачаны — их можно скачать позже в панели справа.':
        'Nowe wersje nie zostały pobrane — możesz pobrać je później w panelu po prawej.',
    'Новых версий в Telegram нет.':
        'Brak nowych wersji w Telegramie.',
    'В Telegram есть новые версии с других компьютеров: {n}.':
        'W Telegramie są nowe wersje z innych komputerów: {n}.',
    'В Telegram есть новые версии, а в папке — несохранённые изменения ({n}). Сохранить их как версию и затем синхронизировать?':
        'W Telegramie są nowe wersje, a w folderze — niezapisane zmiany ({n}). Zapisać je jako wersję i potem zsynchronizować?',
    'Несохранённых изменений: {n} — сохраните версию, чтобы отправить их.':
        'Niezapisane zmiany: {n} — zapisz wersję, aby je wysłać.',
    'Панель изменений справа: сохранить версию, скачать новые версии из Telegram':
        'Panel zmian po prawej: zapisz wersję, pobierz nowe wersje z Telegrama',
    'Изменения по строкам и история версий':
        'Zmiany wiersz po wierszu i historia wersji',
    'Нет несохранённых изменений.\nПравьте файлы в папке проекта — изменения появятся здесь.':
        'Brak niezapisanych zmian.\nEdytuj pliki w folderze projektu — zmiany pojawią się tutaj.',
    'Описание (необязательно)':
        'Opis (opcjonalnie)',
    'Проверить':
        'Sprawdź',
    'Спросить Telegram, есть ли новые версии с других компьютеров':
        'Zapytaj Telegram o nowe wersje z innych komputerów',
    'Проверка Telegram…':
        'Sprawdzanie Telegrama…',
    'Скачать новые версии из Telegram в папку проекта: {path}':
        'Pobierz nowe wersje z Telegrama do folderu projektu: {path}',
    'Описание версии':
        'Opis wersji',
    'Сохранить состояние папки как новую версию':
        'Zapisz stan folderu jako nową wersję',
    'Версий пока нет':
        'Brak wersji',
    'Проект ещё не отправлен в Telegram':
        'Projekt nie został jeszcze wysłany do Telegrama',
    'Всё синхронизировано':
        'Wszystko zsynchronizowane',
    'Есть неотправленные версии':
        'Są niewysłane wersje',
    'В Telegram есть новые версии':
        'W Telegramie są nowe wersje',
    'Новые версии и здесь, и в Telegram':
        'Nowe wersje i tutaj, i w Telegramie',
    'Открыта старая версия':
        'Otwarta jest stara wersja',
    'С других компьютеров: {n}. «Скачать» сохранит их в папку проекта.':
        'Z innych komputerów: {n}. „Pobierz” zapisze je w folderze projektu.',
    'Скачать изменения':
        'Pobierz zmiany',
    'Открыта старая версия — выберите ветку, чтобы сохранять':
        'Otwarta jest stara wersja — wybierz gałąź, aby zapisywać',
    'Проверено в {time}':
        'Sprawdzono o {time}',
    'без описания':
        'bez opisu',
    'Скачать изменения ({n})':
        'Pobierz zmiany ({n})',
    'Отправить в Telegram ({n})':
        'Wyślij do Telegrama ({n})',
    'Если одни и те же места изменены и здесь, и на другом компьютере, T-Hub покажет конфликты.':
        'Jeśli te same miejsca zmieniono tutaj i na innym komputerze, T-Hub pokaże konflikty.',
    'версия|версии|версий':
        'wersja|wersje|wersji',
    'Отправьте проект, чтобы он был доступен на других компьютерах.':
        'Wyślij projekt, aby był dostępny na innych komputerach.',
    'В папке есть несохранённые изменения ({n}). Сначала сохранить их как версию, а потом скачать новые версии из Telegram?':
        'W folderze są niezapisane zmiany ({n}). Najpierw zapisać je jako wersję, a potem pobrać nowe wersje z Telegrama?',
    'удалён':
        'usunięty',
    'Показать очередь: пауза, продолжение, отмена':
        'Pokaż kolejkę: pauza, wznowienie, anulowanie',
    'В очереди на загрузку: {n}':
        'W kolejce do przesłania: {n}',
    '«{name}» уже в очереди скачивания — её видно внизу слева.':
        '„{name}” jest już w kolejce pobierania — widać ją w lewym dolnym rogu.',
    'Не удалось: {name} — {error}':
        'Nie udało się: {name} — {error}',
    'Отменить':
        'Anuluj',
    'Загрузки и скачивания':
        'Przesyłanie i pobieranie',
    'Сейчас ничего не загружается и не скачивается.':
        'Teraz nic nie jest przesyłane ani pobierane.',
    'Отменить всё':
        'Anuluj wszystko',
    'Очистить список':
        'Wyczyść listę',
    'Убрать завершённые и отменённые':
        'Usuń zakończone i anulowane',
    'на паузе: {n}':
        'wstrzymane: {n}',
    'ошибки: {n}':
        'błędy: {n}',
    'загрузка':
        'przesyłanie',
    'скачивание':
        'pobieranie',
    'ставится на паузу…':
        'wstrzymywanie…',
    'Пауза для всех':
        'Wstrzymaj wszystko',
    'Продолжить все':
        'Wznów wszystko',
    'загрузка: {n}':
        'przesyłanie: {n}',
    'скачивание: {n}':
        'pobieranie: {n}',
    'отменяется…':
        'anulowanie…',
    'Пауза':
        'Wstrzymaj',
    'Отправка «{project}»: {done} из {total}, осталось {left}  ›':
        'Wysyłanie „{project}”: {done} z {total}, zostało {left}  ›',
    'Всё готово':
        'Wszystko gotowe',
    'ошибка':
        'błąd',
    'в очереди':
        'w kolejce',
    'на паузе':
        'wstrzymane',
    'готово':
        'gotowe',
    'отменено':
        'anulowane',
    'Порядок файлов':
        'Kolejność plików',
    'Служебные и скрытые файлы показаны (.env, .gitignore, desktop.ini…). Нажмите, чтобы скрыть.':
        'Pliki systemowe i ukryte są widoczne (.env, .gitignore, desktop.ini…). Kliknij, aby je ukryć.',
    'Служебные и скрытые файлы скрыты (.env, .gitignore, desktop.ini…). Нажмите, чтобы показать.':
        'Pliki systemowe i ukryte są ukryte (.env, .gitignore, desktop.ini…). Kliknij, aby je pokazać.',
    'В хранилище нет таких файлов ({kind}).':
        'W magazynie nie ma takich plików ({kind}).',
    'Здесь только служебные и скрытые файлы — нажмите на «глазик», чтобы их показать.':
        'Są tu tylko pliki systemowe i ukryte — kliknij oko, aby je pokazać.',
    'Потяните, чтобы изменить размер зон':
        'Przeciągnij, aby zmienić rozmiar obszarów',
    'Сбросить размеры зон':
        'Przywróć rozmiary obszarów',
    'Проекты слева':
        'Projekty po lewej',
    'Проекты сверху':
        'Projekty u góry',
    'Служебные и скрытые файлы показаны (.tgvcignore, .gitignore, .env…). Нажмите, чтобы скрыть.':
        'Pliki systemowe i ukryte są widoczne (.tgvcignore, .gitignore, .env…). Kliknij, aby je ukryć.',
    'Служебные и скрытые файлы скрыты (.tgvcignore, .gitignore, .env…). Нажмите, чтобы показать. В версиях они сохраняются как обычно.':
        'Pliki systemowe i ukryte są ukryte (.tgvcignore, .gitignore, .env…). Kliknij, aby je pokazać. W wersjach są zapisywane jak zwykle.',
    'Создайте из этих файлов новый проект или добавьте их в существующий.':
        'Utwórz z tych plików nowy projekt lub dodaj je do istniejącego.',
    'Папка или файлы станут новым проектом — T-Hub спросит, как его назвать.':
        'Folder lub pliki staną się nowym projektem — T-Hub zapyta o jego nazwę.',
    'Ошибка файла на компьютере: {error}':
        'Błąd pliku na komputerze: {error}',
    'Отпустите, чтобы загрузить в хранилище':
        'Upuść, aby przesłać do magazynu',
    'Файлы сохранятся в вашем «Избранном» Telegram и будут доступны в T-Hub на любом вашем компьютере.':
        'Pliki zostaną zapisane w Twoich „Zapisanych” w Telegramie i będą dostępne w T-Hub na każdym Twoim komputerze.',
    'Обновить до {v}':
        'Aktualizuj do {v}',
    'Вышла новая версия T-Hub — скачать и установить':
        'Wyszła nowa wersja T-Hub — pobierz i zainstaluj',
    'Обновление T-Hub':
        'Aktualizacja T-Hub',
    'Загрузка версии {v}…':
        'Pobieranie wersji {v}…',
    '{done} из {total} МБ':
        '{done} z {total} MB',
    '{done} МБ':
        '{done} MB',
    'Не удалось загрузить обновление.':
        'Nie udało się pobrać aktualizacji.',
    'Версия {v} загружена и проверена. Приложение закроется, обновится и откроется снова.':
        'Wersja {v} została pobrana i sprawdzona. Aplikacja zamknie się, zaktualizuje i otworzy ponownie.',
    'Перезапустить сейчас':
        'Uruchom ponownie teraz',
    'Подождите':
        'Poczekaj',
    'Сейчас идёт работа с Telegram. Перезапустите после её завершения.':
        'T-Hub właśnie pracuje z Telegramem. Uruchom ponownie po zakończeniu.',
    'Не удалось установить обновление':
        'Nie udało się zainstalować aktualizacji',
    'Не удалось обновить T-Hub':
        'Nie udało się zaktualizować T-Hub',
    'Осталась версия {cur}. Попробуйте ещё раз или скачайте новую версию со страницы релиза.':
        'Nadal masz wersję {cur}. Spróbuj ponownie lub pobierz nową wersję ze strony wydania.',
    'T-Hub обновлён до версии {v}':
        'T-Hub zaktualizowany do wersji {v}',
    'Что нового:':
        'Co nowego:',
    'Исправления и улучшения.':
        'Poprawki i ulepszenia.',
    'Отлично':
        'Świetnie',
    'Политика конфиденциальности обновлена':
        'Polityka prywatności została zaktualizowana',
    'Мы обновили политику конфиденциальности. Прочитайте новую редакцию и примите её или отклоните — при отказе статистика выключится, приложение продолжит работать.':
        'Zaktualizowaliśmy politykę prywatności. Przeczytaj nową wersję i zaakceptuj ją lub odrzuć — po odrzuceniu statystyki zostaną wyłączone, a aplikacja będzie działać dalej.',
    'Доступна новая версия T-Hub':
        'Dostępna jest nowa wersja T-Hub',
    'Вышла версия {new}, у вас — {cur}. Обновите приложение: в новой версии исправления и актуальная политика конфиденциальности.':
        'Wyszła wersja {new}, a Ty masz {cur}. Zaktualizuj aplikację: nowa wersja zawiera poprawki i aktualną politykę prywatności.',
    'Позже':
        'Później',
    'Скачать':
        'Pobierz',
    'Удалить мои данные с сервера?':
        'Usunąć moje dane z serwera?',
    'С сервера статистики будут удалены все события, IP-адреса и отчёты этого компьютера. Ваши проекты и файлы в Telegram это не затронет.':
        'Z serwera statystyk zostaną usunięte wszystkie zdarzenia, adresy IP i zgłoszenia z tego komputera. Twoich projektów i plików w Telegram to nie dotyczy.',
    'Данные удалены':
        'Dane usunięte',
    'Данные этого компьютера удалены с сервера. Если статистика включена, новые события будут собираться заново — её можно выключить выше.':
        'Dane tego komputera zostały usunięte z serwera. Jeśli statystyki są włączone, nowe zdarzenia będą zbierane od nowa — możesz je wyłączyć powyżej.',
    'Не удалось удалить данные':
        'Nie udało się usunąć danych',
    'ID установки: {id}':
        'ID instalacji: {id}',
    'Укажите его в запросе о ваших данных':
        'Podaj go w zapytaniu dotyczącym Twoich danych',
    'Удалить мои данные с сервера':
        'Usuń moje dane z serwera',
    'Неизвестно':
        'Nieznany',
    'Обновить':
        'Odśwież',
    'Активность по дням':
        'Aktywność dzienna',
    'Загрузка…':
        'Ładowanie…',
    'Обновлено в {time}':
        'Zaktualizowano o {time}',
    'Пока нет данных за этот период.':
        'Brak danych za ten okres.',
    'Нет данных':
        'Brak danych',
    'Столбцы — активные установки, линия — запуски.':
        'Słupki — aktywne instalacje, linia — uruchomienia.',
    'Сколько раз / сколько пользователей':
        'Ile razy / ilu użytkowników',
    '7 дней':
        '7 dni',
    '30 дней':
        '30 dni',
    '90 дней':
        '90 dni',
    'Год':
        'Rok',
    'Установок всего':
        'Instalacje łącznie',
    'Новых за период':
        'Nowe w okresie',
    'Активны сегодня':
        'Aktywne dziś',
    'Активны за 7 дней':
        'Aktywne w 7 dni',
    'Активны за 30 дней':
        'Aktywne w 30 dni',
    'Запусков за период':
        'Uruchomienia w okresie',
    'Запусков на человека в неделю':
        'Uruchomienia na osobę tygodniowo',
    'Среднее время в приложении, мин':
        'Średni czas w aplikacji, min',
    'Страны':
        'Kraje',
    'Использование функций':
        'Użycie funkcji',
    'Ошибки':
        'Błędy',
    'Версии T-Hub':
        'Wersje T-Hub',
    'Системы':
        'Systemy',
    'Языки интерфейса':
        'Języki interfejsu',
    'Темы':
        'Motywy',
    'Объёмы и режимы':
        'Rozmiary i tryby',
    'Сохранение версии':
        'Zapis wersji',
    'Отправка в Telegram':
        'Wysyłanie do Telegram',
    'Получение из Telegram':
        'Pobieranie z Telegram',
    'Скачивание проекта':
        'Pobranie projektu',
    'Удаление версии':
        'Usunięcie wersji',
    'Восстановление версии':
        'Przywrócenie wersji',
    'Автосинхронизация вкл/выкл':
        'Autosynchronizacja wł./wył.',
    'Автосинхронизация сработала':
        'Autosynchronizacja zadziałała',
    'Смена темы':
        'Zmiana motywu',
    'Фильтр в папке':
        'Filtr w folderze',
    'Сортировка в папке':
        'Sortowanie w folderze',
    'Остановка загрузки':
        'Zatrzymanie wysyłania',
    'Активация Pro':
        'Aktywacja Pro',
    'Вы вошли аккаунтом администратора — открыт раздел «Статистика».':
        'Zalogowano kontem administratora — dostępna jest sekcja „Statystyki”.',
    'Нет доступа к статистике.':
        'Brak dostępu do statystyk.',
    'Доступ к статистике истёк — он восстановится при следующем входе.':
        'Dostęp do statystyk wygasł — zostanie przywrócony przy następnym logowaniu.',
    # ---- отчёт о проблеме ----
    'Сообщить о проблеме…':
        'Zgłoś problem…',
    'Опишите, что случилось и что вы делали перед этим. Отчёт получит разработчик T-Hub.':
        'Opisz, co się stało i co robiłeś wcześniej. Zgłoszenie trafi do twórcy T-Hub.',
    'Например: нажал «Синхронизировать», появилась ошибка, файлы не отправились.':
        'Na przykład: kliknąłem „Synchronizuj”, pojawił się błąd i pliki się nie wysłały.',
    'Как с вами связаться (необязательно): @тег в Telegram или e-mail':
        'Jak się z tobą skontaktować (opcjonalnie): @nazwa w Telegram lub e-mail',
    'Приложить журнал приложения':
        'Dołącz dziennik aplikacji',
    'Посмотреть':
        'Pokaż',
    'Отправить':
        'Wyślij',
    'Журнал приложения':
        'Dziennik aplikacji',
    'Так журнал будет выглядеть в отчёте (последние записи).':
        'Tak dziennik będzie wyglądał w zgłoszeniu (ostatnie wpisy).',
    'Отправка…':
        'Wysyłanie…',
    'Журнал пуст.':
        'Dziennik jest pusty.',
    'Опишите проблему хотя бы парой слов.':
        'Opisz problem choćby kilkoma słowami.',
    'Отчёт отправлен':
        'Zgłoszenie wysłane',
    'Спасибо! Отчёт №{n} получен — разработчик разберётся с проблемой.':
        'Dziękujemy! Zgłoszenie nr {n} zostało odebrane — twórca zajmie się problemem.',
    'Также отправятся версия T-Hub и Windows, язык и тема. В журнале могут быть названия файлов и папок; домашняя папка и имя пользователя Windows скрыты.':
        'Wysłane zostaną też wersje T-Hub i Windows, język i motyw. Dziennik może zawierać nazwy plików i folderów; folder domowy i nazwa użytkownika Windows są ukryte.',
    'К отчёту будет приложен текст ошибки:':
        'Do zgłoszenia zostanie dołączona treść błędu:',
    'Слишком много отчётов подряд. Попробуйте через час.':
        'Zbyt wiele zgłoszeń z rzędu. Spróbuj za godzinę.',
    'Сервер не принял отчёт (ошибка {code}).':
        'Serwer nie przyjął zgłoszenia (błąd {code}).',
    'Нет связи с сервером. Проверьте интернет и попробуйте ещё раз.':
        'Brak połączenia z serwerem. Sprawdź internet i spróbuj ponownie.',
    'Отчёт о проблеме':
        'Zgłoszenie problemu',
    # ---- папка проекта удалена ----
    'папка не найдена': 'nie znaleziono folderu',
    'Папка не найдена': 'Nie znaleziono folderu',
    'Папки проекта «{name}» больше нет на компьютере — её удалили или переместили:\n{path}\n\nУбрать проект из списка? Данные в Telegram останутся, проект можно будет скачать заново.': 'Folderu projektu „{name}” nie ma już na tym komputerze — został usunięty lub przeniesiony:\n{path}\n\nUsunąć projekt z listy? Dane w Telegramie zostaną, projekt można pobrać ponownie.',
    # ---- хранилище ----
    'Хранилище': 'Magazyn',
    'Поиск по файлам…': 'Szukaj plików…',
    'Обновить список': 'Odśwież listę',
    'Загрузка списка файлов…': 'Wczytywanie listy plików…',
    'Чтение хранилища…': 'Odczyt magazynu…',
    'Зашифрованный файл': 'Zaszyfrowany plik',
    'зашифрован другим паролем': 'zaszyfrowany innym hasłem',
    'загрузка не завершена — можно удалить': 'przesyłanie niedokończone — można usunąć',
    'Скачан на этот компьютер': 'Pobrany na ten komputer',
    'Здесь пока пусто.\n\nЗагрузите файлы кнопкой «Загрузить файлы» или перетащите их в окно — они сохранятся в вашем «Избранном» Telegram и будут доступны в {app} на любом вашем компьютере.': 'Na razie pusto.\n\nPrześlij pliki przyciskiem „Prześlij pliki” lub przeciągnij je do okna — zostaną zapisane w Zapisanych wiadomościach Telegrama i będą dostępne w {app} na każdym Twoim komputerze.',
    'Ничего не найдено.': 'Nic nie znaleziono.',
    'хранится в «Избранном» Telegram': 'w Zapisanych wiadomościach Telegrama',
    'Выберите файлы для хранилища': 'Wybierz pliki do magazynu',
    'Папки в хранилище не загружаются — выберите сами файлы.': 'Folderów nie można przesłać do magazynu — wybierz same pliki.',
    'Загрузка {name}': 'Przesyłanie {name}',
    'Загружено в хранилище: {n}': 'Przesłano do magazynu: {n}',
    'папки пропущены: {n}': 'pominięte foldery: {n}',
    'Загрузка в хранилище…': 'Przesyłanie do magazynu…',
    'Скачивание {name}': 'Pobieranie {name}',
    'Сохранить файл': 'Zapisz plik',
    'Файл сохранён: {path}': 'Plik zapisany: {path}',
    'Удалить файл': 'Usuń plik',
    'Удалить «{name}» из хранилища? Файл будет удалён из «Избранного» Telegram на всех устройствах, восстановить его будет нельзя.': 'Usunąć „{name}” z magazynu? Plik zostanie usunięty z Zapisanych wiadomości Telegrama na wszystkich urządzeniach i nie będzie można go przywrócić.',
    'Файл «{name}» удалён': 'Plik „{name}” usunięty',
    'Удаление…': 'Usuwanie…',
    'Этот файл загружен не полностью — его можно только удалить.': 'Ten plik nie został w pełni przesłany — można go tylko usunąć.',
    'Файл зашифрован другим паролем шифрования — открыть его нельзя, можно только удалить.': 'Plik jest zaszyfrowany innym hasłem — nie można go otworzyć, tylko usunąć.',
    'Скачать…': 'Pobierz…',
    'Файл {name} пустой — Telegram не принимает пустые файлы.': 'Plik {name} jest pusty — Telegram nie przyjmuje pustych plików.',
    'Слишком длинное имя файла — переименуйте его и загрузите снова.': 'Nazwa pliku jest za długa — zmień ją i prześlij ponownie.',
    'Файл загружен не полностью — его можно только удалить.': 'Plik nie został w pełni przesłany — można go tylko usunąć.',
    'Файл зашифрован другим паролем шифрования — открыть его с этим ключом нельзя.': 'Plik jest zaszyfrowany innym hasłem — nie da się go otworzyć tym kluczem.',
    'Файл зашифрован, а шифрование сейчас выключено — включите его в настройках.': 'Plik jest zaszyfrowany, a szyfrowanie jest wyłączone — włącz je w ustawieniach.',
    'Файл скачан не полностью или повреждён — попробуйте ещё раз.': 'Plik pobrano niekompletnie lub jest uszkodzony — spróbuj ponownie.',
    'Файл не найден: {path}': 'Nie znaleziono pliku: {path}',
    'Папка проекта не найдена: {path}. Её удалили или переместили.': 'Nie znaleziono folderu projektu: {path}. Został usunięty lub przeniesiony.',
    'Мелкие значки': 'Małe ikony',
    'Средние значки': 'Średnie ikony',
    'Крупные значки': 'Duże ikony',
    'Огромные значки': 'Bardzo duże ikony',
    'Размер значков (Ctrl + колесо мыши)': 'Rozmiar ikon (Ctrl + kółko myszy)',
    'Значок папки': 'Ikona folderu',
    'Значки': 'Ikony',
    'Эмодзи': 'Emoji',
    'Свой эмодзи…': 'Własne emoji…',
    'Без значка': 'Bez ikony',
    'Вставьте эмодзи или символ (Win + . — панель эмодзи):': 'Wklej emoji lub znak (Win + . — panel emoji):',
}
