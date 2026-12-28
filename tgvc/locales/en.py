"""English."""

T = {
    # ---- общее ----
    "Да": "Yes",
    "Нет": "No",
    "Отмена": "Cancel",
    "Удалить": "Delete",
    "Выйти": "Log out",
    "Убрать": "Remove",
    "Продолжить": "Continue",
    "Восстановить": "Restore",
    "Заменить": "Replace",
    "Сбросить": "Reset",
    "Очистить": "Clear",
    "Ошибка": "Error",
    "Б": "B",
    "КБ": "KB",
    "МБ": "MB",
    "ГБ": "GB",
    "сегодня {time}": "today {time}",
    "вчера {time}": "yesterday {time}",
    "файл|файла|файлов": "file|files",
    "папка|папки|папок": "folder|folders",
    "поток|потока|потоков": "thread|threads",

    # ---- ошибки Telegram ----
    "Неверный номер телефона. Укажите его в формате +380XXXXXXXXX.": "Invalid phone number. Use the format +380XXXXXXXXX.",
    "Неверный код подтверждения.": "Invalid confirmation code.",
    "Срок действия кода истёк. Запросите новый.": "The code has expired. Request a new one.",
    "Неверный облачный пароль Telegram.": "Wrong Telegram cloud password.",
    "Неверные api_id / api_hash. Проверьте их на my.telegram.org.": "Invalid api_id / api_hash. Check them at my.telegram.org.",
    "Этот номер заблокирован в Telegram.": "This number is banned in Telegram.",
    "Сессия Telegram завершена. Войдите заново.": "The Telegram session has ended. Please log in again.",
    "Telegram просит подождать {n} с перед повтором.": "Telegram asks to wait {n} s before retrying.",
    "Нет соединения с Telegram: {error}": "No connection to Telegram: {error}",

    # ---- просмотр изменений ----
    "Файл слишком большой для просмотра ({size}).": "The file is too large to preview ({size}).",
    "Бинарный файл: {old} → {new}": "Binary file: {old} → {new}",
    "Содержимое не изменилось.": "The content has not changed.",
    "Выберите файл, чтобы увидеть изменения": "Select a file to see its changes",

    # ---- браузер проекта ----
    "версий пока нет": "no versions yet",
    "ещё не отправлен в Telegram": "not sent to Telegram yet",
    "синхронизировано": "synced",
    "есть неотправленные версии": "has unsent versions",
    "в Telegram есть новые версии": "new versions in Telegram",
    "разошёлся с Telegram — синхронизируйте": "diverged from Telegram — sync it",
    "открыта старая версия": "an old version is open",
    "Ветка проекта": "Project branch",
    "Изменения": "Changes",
    "Изменения ({n})": "Changes ({n})",
    "Несохранённые изменения и сохранение версии": "Unsaved changes and saving a version",
    "История версий проекта": "Project version history",
    "Синхронизировать": "Sync",
    "Получить новые версии из Telegram и отправить свои": "Get new versions from Telegram and send yours",
    "Загрузить": "Upload",
    "Загрузить папку…": "Upload folder…",
    "Новая папка…": "New folder…",
    "Открыть в проводнике": "Open in Explorer",
    "Получить из Telegram": "Get from Telegram",
    "Отправить в Telegram": "Send to Telegram",
    "Новая ветка…": "New branch…",
    "Слить ветку в текущую…": "Merge a branch into the current one…",
    "Удалить ветку…": "Delete branch…",
    "Убрать проект из списка": "Remove project from the list",
    "загрузка…": "loading…",
    "Загрузка проекта…": "Loading project…",
    "версия {id}": "version {id}",
    "Ничего не найдено по запросу «{query}»": "Nothing found for “{query}”",
    "Результаты поиска": "Search results",
    "Открыть": "Open",
    "Показать в проводнике": "Show in Explorer",
    "Версии файла…": "File versions…",
    "Переименовать…": "Rename…",
    "Переименовать": "Rename",
    "Новое имя:": "New name:",
    "Файл или папка с таким именем уже есть.": "A file or folder with this name already exists.",
    "Переместить папку «{name}» в корзину?": "Move the folder “{name}” to the Recycle Bin?",
    "Переместить файл «{name}» в корзину?": "Move the file “{name}” to the Recycle Bin?",
    "Сохранённые версии останутся в истории проекта.": "Saved versions will stay in the project history.",
    "Не удалось переместить в корзину.": "Could not move to the Recycle Bin.",
    "Новая папка": "New folder",
    "Имя папки:": "Folder name:",
    "Папка создана. Пустые папки не хранятся в версиях — загрузите в неё файлы.":
        "Folder created. Empty folders are not stored in versions — upload some files into it.",
    "Выберите файлы для загрузки": "Choose files to upload",
    "Выберите папку для загрузки": "Choose a folder to upload",
    "Загрузка": "Upload",
    "Эти файлы уже находятся в папке проекта.": "These files are already in the project folder.",
    "Файлы уже есть": "Files already exist",
    "Заменить новыми версиями?": "Replace them with the new versions?",
    "Прежние версии останутся в истории.": "Previous versions will stay in the history.",
    " и ещё {n}": " and {n} more",
    "Загружено: {files}": "Uploaded: {files}",
    "Загружено и отправлено в Telegram: {files}": "Uploaded and sent to Telegram: {files}",
    "Файлы не изменились": "Files have not changed",
    "Загрузка файлов…": "Uploading files…",
    "Конфликты": "Conflicts",
    "Одни и те же места изменены в обеих версиях:": "The same places were changed in both versions:",
    "Откройте эти файлы, оставьте нужный вариант между маркерами <<<<<<< ======= >>>>>>> и сохраните версию.":
        "Open these files, keep the right variant between the <<<<<<< ======= >>>>>>> markers and save a version.",
    "Отправка в Telegram…": "Sending to Telegram…",
    "Получение из Telegram…": "Getting from Telegram…",
    "Синхронизация с Telegram…": "Syncing with Telegram…",
    "Несохранённые изменения": "Unsaved changes",
    "Есть несохранённые изменения. Отбросить их и переключиться?": "There are unsaved changes. Discard them and switch?",
    "Чтобы не потерять их, нажмите «Отмена» и сначала сохраните версию.": "To keep them, click “Cancel” and save a version first.",
    "Переключение…": "Switching…",
    "Новая ветка": "New branch",
    "Имя новой ветки (от текущего состояния):": "Name of the new branch (from the current state):",
    "Создание ветки…": "Creating branch…",
    "Слияние": "Merge",
    "Других веток нет.": "There are no other branches.",
    "Слить в «{branch}» ветку:": "Merge into “{branch}” the branch:",
    "Слияние…": "Merging…",
    "Удаление ветки": "Delete branch",
    "Нет веток для удаления (текущую удалить нельзя).": "No branches to delete (the current one cannot be deleted).",
    "Удалить локальную ветку:": "Delete local branch:",
    "Ветка {name} удалена": "Branch {name} deleted",

    # ---- карточки ----
    "Загрузить файлы": "Upload files",
    "новый": "new",
    "изменён": "modified",

    # ---- вход ----
    "Далее": "Next",
    "Вход через Telegram": "Log in with Telegram",
    "Отсканируйте QR-код в приложении Telegram на телефоне.": "Scan the QR code with the Telegram app on your phone.",
    "Загрузка QR-кода…": "Loading QR code…",
    "Откройте Telegram на телефоне": "Open Telegram on your phone",
    "Настройки → Устройства": "Settings → Devices",
    "Подключить устройство": "Link Desktop Device",
    "Наведите камеру на этот код": "Point the camera at this code",
    "Войти по номеру телефона": "Log in with phone number",
    "Обновить код": "Refresh code",
    "Использовать свой api_id…": "Use your own api_id…",
    "Контроль версий в вашем «Избранном» Telegram": "Version control in your Telegram Saved Messages",
    "Хранится в «Избранном»": "Stored in Saved Messages",
    "Никаких каналов и сторонних серверов": "No channels or third-party servers",
    "AES-256 на компьютере, до отправки": "AES-256 on your computer, before upload",
    "Версии и ветки": "Versions and branches",
    "История, откат и синхронизация": "History, rollback and sync",
    "Язык системы": "System language",
    "Вход выполняется напрямую в Telegram. Пароли не покидают этот компьютер.":
        "You log in directly to Telegram. Passwords never leave this computer.",
    "{app} — вход": "{app} — log in",
    "Подключение к Telegram…": "Connecting to Telegram…",
    "Секунду, устанавливаем соединение.": "One moment, establishing a connection.",
    "Повторить": "Retry",
    "Свой api_id": "Your own api_id",
    "Получите <b>api_id</b> и <b>api_hash</b> на <a href='https://my.telegram.org'>my.telegram.org</a> → API development tools. Они хранятся только на этом компьютере.":
        "Get an <b>api_id</b> and <b>api_hash</b> at <a href='https://my.telegram.org'>my.telegram.org</a> → API development tools. They are stored only on this computer.",
    "Подключиться": "Connect",
    "число": "number",
    "32 символа": "32 characters",
    "Назад": "Back",
    "Вход по номеру телефона": "Log in with phone number",
    "Код подтверждения придёт в приложение Telegram.": "The confirmation code will arrive in the Telegram app.",
    "Получить код": "Get code",
    "Телефон": "Phone",
    "Вход по QR-коду": "Log in with QR code",
    "Код подтверждения": "Confirmation code",
    "Введите код из сообщения от Telegram.": "Enter the code from the Telegram message.",
    "Войти": "Log in",
    "Код": "Code",
    "Изменить номер": "Change number",
    "Облачный пароль": "Cloud password",
    "На аккаунте включена двухэтапная аутентификация. Введите облачный пароль Telegram.":
        "Two-step verification is enabled on this account. Enter your Telegram cloud password.",
    "Пароль": "Password",
    "Пароль шифрования": "Encryption password",
    "В вашем «Избранном» уже есть ключ {app}. Введите пароль шифрования, который вы задали при первом входе.":
        "Your Saved Messages already contain a {app} key. Enter the encryption password you set at your first login.",
    "Разблокировать": "Unlock",
    "Создайте пароль шифрования": "Create an encryption password",
    "Им шифруются все данные перед отправкой в Telegram — даже Telegram не сможет их прочитать. <b>Без этого пароля восстановить данные невозможно</b>, запишите его в надёжном месте.":
        "It encrypts all data before it is sent to Telegram — even Telegram cannot read it. <b>Without this password your data cannot be recovered</b>, so keep it somewhere safe.",
    "Создать ключ": "Create key",
    "не короче {n} символов": "at least {n} characters",
    "Повторите": "Repeat",
    "Подключение…": "Connecting…",
    "Проверьте api_id (число) и api_hash (32 символа).": "Check the api_id (a number) and api_hash (32 characters).",
    "Отправка кода…": "Sending code…",
    "Вход…": "Logging in…",
    "Проверка пароля…": "Checking password…",
    "Поиск ключа в «Избранном»…": "Looking for the key in Saved Messages…",
    "Пароли не совпадают.": "Passwords do not match.",
    "Пароль должен быть не короче {n} символов.": "The password must be at least {n} characters long.",
    "Создание ключа…": "Creating key…",

    # ---- главное окно ----
    "Контроль версий в Telegram": "Version control in Telegram",
    "Проекты": "Projects",
    "Избранное": "Favorites",
    "Настройки": "Settings",
    "подключение…": "connecting…",
    "вход не выполнен": "not logged in",
    "подключено": "connected",
    "нет связи": "offline",
    "Проверка обновлений в Telegram…": "Checking Telegram for updates…",
    "Обновлено из Telegram: {names}": "Updated from Telegram: {names}",
    "Переподключение к Telegram…": "Reconnecting to Telegram…",
    "Поиск в {app}…": "Search {app}…",
    "Новый проект": "New project",
    "Открыть существующий проект…": "Open existing project…",
    "Обновить список из Telegram": "Refresh list from Telegram",
    "Выберите проект или создайте новый": "Choose a project or create a new one",
    "Проект — это папка на компьютере, все версии которой хранятся в вашем «Избранном» Telegram.":
        "A project is a folder on your computer whose versions are all stored in your Telegram Saved Messages.",
    "в Telegram · не скачан": "in Telegram · not downloaded",
    "Проект есть в «Избранном», но не скачан на этот компьютер": "The project is in Saved Messages but not downloaded to this computer",
    "Среди проектов ничего не найдено.": "No matching projects.",
    "В избранном пока нет проектов — добавьте их через меню «⋯» на карточке.":
        "No favorite projects yet — add them from the “⋯” menu on a card.",
    "Проектов пока нет. Нажмите «Новый проект», чтобы начать.": "No projects yet. Click “New project” to get started.",
    "Скачать проект…": "Download project…",
    "Скачать папку или файл…": "Download a folder or file…",
    "Убрать из избранного": "Remove from favorites",
    "Добавить в избранное": "Add to favorites",
    "Цвет папки": "Folder color",
    "Убрать из списка": "Remove from list",
    "Убрать проект из списка? Папка на компьютере и данные в Telegram останутся.":
        "Remove the project from the list? The folder on your computer and the data in Telegram will stay.",
    "Папка проекта (существующая или новая пустая)": "Project folder (existing or a new empty one)",
    "Название проекта:": "Project name:",
    "Проект создан. Загрузите файлы или сохраните первую версию.": "Project created. Upload files or save the first version.",
    "Папка проекта": "Project folder",
    "Куда скачать проект «{name}»?": "Where to download the project “{name}”?",
    "Папка {path} уже существует и не пуста.": "The folder {path} already exists and is not empty.",
    "Проект скачан в {path}": "Project downloaded to {path}",
    "Скачивание «{name}»…": "Downloading “{name}”…",
    "Скачать часть проекта": "Download part of a project",
    "Путь внутри проекта (например src/app или README.md).": "Path inside the project (for example src/app or README.md).",
    "Пусто — весь проект без истории:": "Leave empty for the whole project without history:",
    "Куда сохранить?": "Where to save?",
    "Скачано файлов: {n}": "Files downloaded: {n}",
    "Скачивание…": "Downloading…",
    "Выход": "Log out",
    "Выйти из аккаунта Telegram на этом компьютере?": "Log out of your Telegram account on this computer?",
    "Проекты на компьютере и данные в «Избранном» останутся.": "Projects on your computer and data in Saved Messages will stay.",

    # ---- настройки ----
    "Документация": "Documentation",
    "Сообщить о проблеме": "Report an issue",
    "Недавно открытые": "Recently opened",
    "По названию": "By name",
    "По дате изменения": "By date modified",
    "Подключение к аккаунту, в «Избранном» которого хранятся проекты": "The account whose Saved Messages store your projects",
    "Переподключить": "Reconnect",
    "Выйти из аккаунта": "Log out",
    "Подключено как {name}": "Connected as {name}",
    "Вход не выполнен": "Not logged in",
    "Нет связи с Telegram": "No connection to Telegram",
    "Переподключение…": "Reconnecting…",
    "Синхронизация": "Sync",
    "Как проекты обмениваются версиями с Telegram": "How projects exchange versions with Telegram",
    "Автоотправка": "Auto send",
    "Сразу отправлять в Telegram после сохранения версии и загрузки файлов": "Send to Telegram right after saving a version or uploading files",
    "Обновлять при запуске": "Sync on startup",
    "Скачивать новые версии проектов из Telegram, если на компьютере нет несохранённых изменений":
        "Download new project versions from Telegram when there are no unsaved changes on this computer",
    "Проекты из Telegram": "Projects from Telegram",
    "Показывать в списке проекты, которых ещё нет на этом компьютере": "Show projects that are not on this computer yet",
    "Поведение по умолчанию и порядок": "Defaults and order",
    "Папка для проектов": "Projects folder",
    "Сюда по умолчанию создаются и скачиваются проекты": "Projects are created and downloaded here by default",
    "Сортировка проектов": "Sort projects",
    "Показывать расширения файлов": "Show file extensions",
    "Например «отчёт.pdf» вместо «отчёт»": "For example “report.pdf” instead of “report”",
    "Имя в истории версий": "Name in version history",
    "Автор версий": "Version author",
    "Это имя видно в истории версий": "This name is shown in the version history",
    "Оформление": "Appearance",
    "Внешний вид и язык приложения": "Look and language of the app",
    "Системная": "System",
    "Светлая": "Light",
    "Тёмная": "Dark",
    "Тема": "Theme",
    "Язык": "Language",
    "Изменения применятся после перезапуска.": "Changes will apply after a restart.",
    "Перезапустить": "Restart",
    "О программе": "About",
    "Rust-ядро": "Rust core",
    "Rust-ядро не найдено": "Rust core not found",
    "Версия {v}": "Version {v}",
    "Контроль версий для ваших файлов прямо в «Избранном» Telegram: проекты, история, ветки и синхронизация. Данные шифруются на компьютере.":
        "Version control for your files right in your Telegram Saved Messages: projects, history, branches and sync. Data is encrypted on your computer.",
    "Данные": "Data",
    "Локальные данные приложения и кеш": "Local app data and cache",
    "Очистить кеш": "Clear cache",
    "Сбросить данные приложения": "Reset app data",
    "Настройки, вход и ключ хранятся в папке данных приложения.": "Settings, login and the key are stored in the app data folder.",
    "Открыть папку": "Open folder",
    "Кеш скачанных данных: {size}. Его можно удалить — при необходимости он скачается из Telegram заново.":
        "Downloaded data cache: {size}. You can delete it — it will be downloaded from Telegram again when needed.",
    "Очистка кеша": "Clearing cache",
    "Дождитесь окончания текущей операции.": "Wait for the current operation to finish.",
    "Удалить кеш ({size})? Проекты, версии и данные в Telegram не затрагиваются.":
        "Delete the cache ({size})? Projects, versions and data in Telegram are not affected.",
    "Очистка кеша…": "Clearing cache…",
    "Будут удалены настройки, список проектов, кеш и вход в Telegram на этом компьютере. Приложение перезапустится и попросит войти заново.":
        "Settings, the project list, the cache and the Telegram login on this computer will be deleted. The app will restart and ask you to log in again.",
    "Папки проектов на компьютере и все данные в «Избранном» Telegram останутся.":
        "Project folders on your computer and all data in Telegram Saved Messages will stay.",

    # ---- версии ----
    "Файл добавлен": "File added",
    "Файл изменён": "File modified",
    "Файл удалён": "File deleted",
    "Изменения и история": "Changes and history",
    "История": "History",
    "{name} — изменения и история": "{name} — changes and history",
    "Изменённых файлов: {n}": "Changed files: {n}",
    "Все изменения зафиксированы": "All changes are saved",
    "Сохранить версию ({n})": "Save version ({n})",
    "Сохранить версию": "Save version",
    "Идёт слияние с конфликтами. Исправьте отмеченные файлы (маркеры <<<<<<< ======= >>>>>>>) и сохраните версию.":
        "A merge with conflicts is in progress. Fix the marked files (<<<<<<< ======= >>>>>>> markers) and save a version.",
    "Что изменилось? (Ctrl+Enter — сохранить)": "What changed? (Ctrl+Enter to save)",
    "Сразу отправить в Telegram": "Send to Telegram right away",
    "Файл слишком большой для построчного просмотра: {old} → {new}": "The file is too large for a line-by-line view: {old} → {new}",
    "Нечего сохранять": "Nothing to save",
    "Изменений нет.": "No changes.",
    "Сначала опишите, что изменилось": "Describe what changed first",
    "Версия {id} сохранена.": "Version {id} saved.",
    "Сохранение версии…": "Saving version…",
    "Открыть эту версию": "Open this version",
    "Переключить папку проекта на выбранную версию (только просмотр)": "Switch the project folder to the selected version (view only)",
    "Новая ветка отсюда…": "New branch from here…",
    "Описание": "Description",
    "Автор": "Author",
    "Дата": "Date",
    "Версия": "Version",
    "Выберите версию и файл": "Select a version and a file",
    "Файл слишком большой для построчного просмотра.": "The file is too large for a line-by-line view.",
    "Выберите версию в списке.": "Select a version in the list.",
    "Незафиксированные изменения": "Uncommitted changes",
    "Есть несохранённые изменения. Отбросить их и открыть выбранную версию?": "There are unsaved changes. Discard them and open the selected version?",
    "Переключение версии…": "Switching version…",
    "Имя ветки (от версии {id}):": "Branch name (from version {id}):",
    "Версии файла — {name}": "File versions — {name}",
    "Размер": "Size",
    "Файл ещё не сохранялся в истории": "The file has not been saved in the history yet",
    "Сохранить как…": "Save as…",
    "Восстановить эту версию": "Restore this version",
    "Закрыть": "Close",
    "Версии": "Versions",
    "Выберите версию.": "Select a version.",
    "Сохранить версию как": "Save version as",
    "Восстановить версию": "Restore version",
    "Заменить текущий файл выбранной версией?": "Replace the current file with the selected version?",
    "Текущее содержимое останется в истории, если оно было сохранено.": "The current content stays in the history if it was saved.",
    "Восстановлена версия файла {name}": "Restored a version of {name}",

    # ---- приложение ----
    "Выход…": "Logging out…",
    "Сброс данных…": "Resetting data…",

    # ---- перетаскивание файлов ----
    'Или просто перетащите файлы и папки в это окно.': 'Or just drag files and folders into this window.',
    'Отпустите, чтобы загрузить': 'Drop to upload',
    'Отпустите, чтобы создать проект': 'Drop to create a project',
    'Проект не открыт — файлы можно сделать новым проектом или добавить в существующий.': 'No project is open — you can turn the files into a new project or add them to an existing one.',
    'Куда загрузить файлы?': 'Where to upload the files?',
    'Сейчас не открыт ни один проект. Создайте из этих файлов новый проект или добавьте их в существующий.': 'No project is open right now. Create a new project from these files or add them to an existing one.',
    'Добавить в проект…': 'Add to project…',
    'Создать проект': 'Create project',
    'Первая версия': 'First version',
    'Проект «{name}» создан в {path}': 'Project “{name}” created in {path}',
    'и отправлен в Telegram.': 'and sent to Telegram.',
    'Отправить в Telegram не удалось: {error}': 'Could not send to Telegram: {error}',
    'Создание проекта…': 'Creating project…',
    'Добавить в проект': 'Add to project',
    'Проект:': 'Project:',

    'Просмотреть': 'Review',
    'Есть несохранённые изменения': 'Unsaved changes',
    'Сохранить и отправить': 'Save and send',
    'Изменено: {files}': 'Changed: {files}',
    'Копии файлов попадут в «{place}» и сохранятся как новая версия. Дальше T-Hub отслеживает именно эти копии.': 'Copies of the files will go to “{place}” and be saved as a new version. From then on T-Hub tracks these copies.',
    '«Отслеживать папку» — T-Hub будет следить за изменениями прямо в этой папке, как GitHub Desktop. «Скопировать в проект» — создаст отдельную копию.': '“Track folder” — T-Hub will watch for changes right in this folder, like GitHub Desktop. “Copy to project” — creates a separate copy.',
    'Скопировать в проект': 'Copy to project',
    'Отслеживать папку': 'Track folder',
    'Папка «{name}» теперь отслеживается.': 'The folder “{name}” is now tracked.',
    'Первая версия отправлена в Telegram.': 'The first version was sent to Telegram.',

    # ---- сообщения ядра ----
    "Это не проект T-Hub (папка .tgvc не найдена). Выполните tgvc init или tgvc clone.":
        "This is not a T-Hub project (no .tgvc folder). Run tgvc init or tgvc clone.",
    "В {path} уже есть проект T-Hub.": "{path} already contains a T-Hub project.",
    "Префикс {name} неоднозначен.": "The prefix {name} is ambiguous.",
    "Не найдена ветка или коммит: {name}": "Branch or commit not found: {name}",
    "Есть незафиксированные изменения. Сделайте commit или используйте --force.":
        "There are uncommitted changes. Save a version or use --force.",
    "Ветка {name} уже существует.": "Branch {name} already exists.",
    "Создана и выбрана ветка {name}": "Created and switched to branch {name}",
    "Выбрана ветка {name}": "Switched to branch {name}",
    "Создана локальная ветка {name} из Telegram": "Created local branch {name} from Telegram",
    "Выбран коммит {id} (вне ветки)": "Opened version {id} (outside any branch)",
    "Нет ни одного коммита — сначала сделайте commit.": "There are no versions yet — save one first.",
    "Нельзя удалить текущую ветку.": "You cannot delete the current branch.",
    "Ветки {name} нет.": "There is no branch {name}.",
    "Предыдущее слияние не завершено: разрешите конфликты и сделайте commit.":
        "The previous merge is not finished: resolve the conflicts and save a version.",
    "Есть незафиксированные изменения. Сначала сделайте commit.": "There are uncommitted changes. Save a version first.",
    "Ветка установлена на {id}": "Branch set to {id}",
    "Уже актуально.": "Already up to date.",
    "Перемотка вперёд до {id}": "Fast-forwarded to {id}",
    "Слияние выполнено: {id}": "Merge completed: {id}",
    "Слияние с конфликтами": "Merge with conflicts",
    "Проект «{name}» не найден в «Избранном». Список: tgvc projects":
        "Project “{name}” was not found in Saved Messages. List: tgvc projects",
    "Несколько проектов с именем «{name}». Укажите id: {ids}": "Several projects are named “{name}”. Specify the id: {ids}",
    "Сообщение проекта в «Избранном» не найдено — возможно, оно удалено.":
        "The project message in Saved Messages was not found — it may have been deleted.",
    "Проект зашифрован другим ключом (другой пароль T-Hub).": "The project is encrypted with another key (a different T-Hub password).",
    "Сообщение-голова принадлежит другому проекту.": "The head message belongs to another project.",
    "Проект создан более новой версией T-Hub. Обновите программу.": "The project was created by a newer T-Hub version. Update the app.",
    "Сообщение проекта в «Избранном» удалено.": "The project message in Saved Messages has been deleted.",
    "Проект в Telegram изменился с другого устройства. Выполните tgvc pull и повторите push.":
        "The project in Telegram was changed from another device. Get the new versions from Telegram and send again.",
    "Объект {id} отсутствует в Telegram — данные проекта повреждены.": "Object {id} is missing in Telegram — the project data is damaged.",
    "скачивание пакета": "downloading pack",
    "загрузка пакета {n}": "uploading pack {n}",
    "Объект {id} должен быть деревом.": "Object {id} must be a tree.",
    "Объект {id} должен быть коммитом.": "Object {id} must be a commit.",
    "Вы не на ветке. Укажите ветку: tgvc push <ветка>": "You are not on a branch. Specify a branch: tgvc push <branch>",
    "Локальной ветки {name} нет или в ней нет коммитов.": "Local branch {name} does not exist or has no versions.",
    "В Telegram в ветке {name} есть коммиты, которых нет у вас. Выполните tgvc pull.":
        "Branch {name} in Telegram has versions you do not have. Get them from Telegram first.",
    "Всё актуально, отправлять нечего.": "Everything is up to date, nothing to send.",
    "Отправлено: {list}": "Sent: {list}",
    "Вы не на ветке. Выберите ветку: tgvc checkout <ветка>": "You are not on a branch. Choose a branch: tgvc checkout <branch>",
    "Проект ещё не отправлен в Telegram (сделайте push).": "The project has not been sent to Telegram yet (send it first).",
    "Ветки {name} в Telegram нет.": "There is no branch {name} in Telegram.",
    "Папка {path} не пуста.": "The folder {path} is not empty.",
    "Ветки {name} нет. Есть: {list}": "There is no branch {name}. Available: {list}",
    "Ветка или коммит {name} не найдены.": "Branch or version {name} not found.",
    "{path} — это файл, а не папка.": "{path} is a file, not a folder.",
    "Путь не найден: {path}": "Path not found: {path}",
    "Неверный пароль шифрования.": "Wrong encryption password.",
    "Пароль не подошёл.": "The password did not match.",
    "Ключ шифрования не настроен. Выполните: tgvc login": "The encryption key is not set up. Run: tgvc login",
    "Объект {id} повреждён (хеш не совпадает).": "Object {id} is damaged (hash mismatch).",
    "Объект {id} отсутствует локально.": "Object {id} is missing locally.",
    "Объект {id} имеет тип {t}, ожидался {expected}.": "Object {id} has type {t}, expected {expected}.",
    "Объект {id} не является файлом.": "Object {id} is not a file.",
    "Не удалось расшифровать данные: неверный ключ или данные повреждены.":
        "Could not decrypt the data: wrong key or damaged data.",

    # ---- шифрование на выбор ----
    'Показать':
        'Show',
    'Скрыть':
        'Hide',
    '<b>С шифрованием</b> файлы уходят в «Избранное» зашифрованными пакетами — прочитать их можно только в {app} с вашим паролем.<br><br><b>Без шифрования</b> каждый файл виден в «Избранном» как обычный документ: его можно открыть и скачать прямо в Telegram.<br><br>Выбор можно изменить в настройках. Уже отправленные проекты сохраняют свой режим.':
        '<b>With encryption</b>, files go to Saved Messages as encrypted packs — only {app} can read them, with your password.<br><br><b>Without encryption</b>, every file appears in Saved Messages as a regular document: you can open and download it right in Telegram.<br><br>You can change this in Settings. Projects already sent keep their mode.',
    'Шифровать данные?':
        'Encrypt your data?',
    'Не шифровать':
        "Don't encrypt",
    'Отключить шифрование?':
        'Turn off encryption?',
    'Шифровать (рекомендуется)':
        'Encrypt (recommended)',
    'Новые проекты будут храниться в «Избранном» открыто: каждый файл — обычным документом, который видит любой, у кого есть доступ к вашему Telegram.<br><br>Уже отправленные проекты останутся зашифрованными.':
        'New projects will be stored in Saved Messages openly: every file as a regular document that anyone with access to your Telegram can see.<br><br>Projects already sent stay encrypted.',
    'Отключить':
        'Turn off',
    'Шифрование — на ваш выбор':
        'Encryption is your choice',
    'Не шифровать — видеть файлы в «Избранном»':
        "Don't encrypt — see files in Saved Messages",
    '{app} — пароль шифрования':
        '{app} — encryption password',
    'Шифрование':
        'Encryption',
    'Как файлы хранятся в «Избранном»':
        'How files are stored in Saved Messages',
    'Шифровать новые проекты':
        'Encrypt new projects',
    'Выключите, чтобы файлы были видны в «Избранном» как обычные документы. Уже отправленные проекты сохраняют свой режим.':
        'Turn off to see files in Saved Messages as regular documents. Projects already sent keep their mode.',
    'Проект «{name}» зашифрован. Чтобы открыть его, включите шифрование в настройках и введите пароль T-Hub.':
        'Project “{name}” is encrypted. To open it, turn on encryption in Settings and enter your T-Hub password.',
    'Для большого файла нужно локальное хранилище.':
        'A large file needs a local store.',
    'Файл {id} в «Избранном» изменён или повреждён.':
        'File {id} in Saved Messages was changed or damaged.',
    'загрузка файла {name}':
        'uploading file {name}',
    'скачивание файла':
        'downloading file',

    # ---- очередь отправки, реклама и Pro ----
    'Pro активен навсегда. Спасибо за поддержку!':
        'Pro is active forever. Thank you for your support!',
    'Реклама':
        'Ad',
    'Скрыть до перезапуска':
        'Hide until restart',
    'T-Hub Pro — без рекламы':
        'T-Hub Pro — no ads',
    'Уже купили? Введите ключ из письма:':
        'Already bought? Enter the key from the email:',
    'Активировать':
        'Activate',
    'Pro активен до {date}. Спасибо за поддержку!':
        'Pro is active until {date}. Thank you for your support!',
    'Проверка ключа…':
        'Checking the key…',
    'Поддержите разработку и уберите рекламу. Все функции T-Hub остаются бесплатными — Pro только отключает баннеры.':
        'Support development and remove ads. All T-Hub features stay free — Pro only turns off the banners.',
    'Подписка':
        'Subscription',
    'Навсегда':
        'Lifetime',
    'Оплата скоро будет доступна.':
        'Payment will be available soon.',
    'Оплата скоро будет доступна':
        'Payment will be available soon',
    'Убрать рекламу':
        'Remove ads',
    'Убрать рекламу…':
        'Remove ads…',
    'Показать оставшиеся файлы':
        'Show remaining files',
    'Без рекламы — подписка или разовая покупка':
        'No ads — subscription or one-time purchase',
    'Отвязать от компьютера':
        'Unlink from this computer',
    'Бесплатная версия: в боковой панели показывается небольшой баннер.':
        'Free version: a small banner is shown in the sidebar.',
    'Подробнее':
        'Details',
    'Отвязать ключ?':
        'Unlink the key?',
    'Ключ освободится, и его можно будет активировать на другом компьютере. Здесь снова появится реклама.':
        'The key will be freed so you can activate it on another computer. Ads will appear here again.',
    'Файлы: {done} из {total} · осталось {left}':
        'Files: {done} of {total} · {left} left',
    'Отправка «{project}»':
        'Sending “{project}”',
    'Отправка завершена':
        'Sending finished',
    '…и ещё {n}':
        '…and {n} more',
    'Отправляется сейчас':
        'Sending now',
    'Нравится T-Hub?':
        'Like T-Hub?',
    'Поставьте звезду на GitHub — это очень помогает':
        'Star it on GitHub — it really helps',
    'Идея или ошибка?':
        'An idea or a bug?',
    'Расскажите нам на GitHub':
        'Tell us on GitHub',
    'Сервер лицензий ответил ошибкой {code}.':
        'The license server returned error {code}.',
    'Нет связи с сервером лицензий. Проверьте интернет.':
        'Cannot reach the license server. Check your internet connection.',
    'Введите ключ.':
        'Enter the key.',
    'Ключ не подошёл.':
        'The key did not work.',
    'Этот ключ не от T-Hub.':
        'This key is not for T-Hub.',
    'Этот ключ не от T-Hub Pro.':
        'This key is not for T-Hub Pro.',
    'Срок действия ключа истёк.':
        'The key has expired.',
    # ---- докачка ----
    'Отправка остановлена. Уже отправленные файлы сохранены — следующая отправка продолжится с этого места.':
        'Sending stopped. Files already sent are saved — the next send will continue from here.',
    'Остановить отправку':
        'Stop sending',
    'Остановка…':
        'Stopping…',
    'Уже отправленные файлы сохранятся — следующая отправка продолжится с этого места':
        'Files already sent are kept — the next send continues from here',
    # ---- автосинхронизация, удаление версий ----
    '«{name}»: сохранено {files}':
        '“{name}”: saved {files}',
    'и отправлено в Telegram.':
        'and sent to Telegram.',
    'Автосохранение: {files}':
        'Auto-save: {files}',
    '«{name}»: отправка продолжена':
        '“{name}”: upload resumed',
    'Действия':
        'Actions',
    'Автосинхронизация включена: изменения в папке сами сохраняются и отправляются в Telegram. Нажмите, чтобы выключить.':
        'Auto-sync is on: changes in the folder are saved and sent to Telegram automatically. Click to turn it off.',
    'Включить автосинхронизацию: любые изменения в папке на компьютере будут сами сохраняться и отправляться в Telegram.':
        'Turn on auto-sync: any change in this folder on your computer will be saved and sent to Telegram automatically.',
    'Автосинхронизация «{name}»: {error}':
        'Auto-sync “{name}”: {error}',
    'Автосинхронизация с Telegram':
        'Auto-sync with Telegram',
    'Автосинхронизация «{name}» включена: изменения в папке будут сами сохраняться и отправляться в Telegram.':
        'Auto-sync for “{name}” is on: changes in the folder will be saved and sent to Telegram automatically.',
    'Автосинхронизация «{name}» выключена.':
        'Auto-sync for “{name}” is off.',
    'Версия файла «{name}» будет удалена из истории проекта. Это нельзя отменить.':
        'This version of “{name}” will be removed from the project history. This cannot be undone.',
    'Удалить версию':
        'Delete version',
    'Версия удалена из истории.':
        'The version was removed from the history.',
    'Текущую версию удалить нельзя — сначала восстановите другую':
        'The current version cannot be deleted — restore another one first',
    'Удалить эту версию файла из истории':
        'Delete this file version from the history',
    'История в Telegram тоже обновится. В проекте без шифрования документ этой версии удалится из «Избранного»; в зашифрованном — данные станут недоступны, но место освободится только после очистки (в планах).':
        'The history in Telegram is updated too. In an unencrypted project the document of this version is deleted from Saved Messages; in an encrypted one the data becomes unreachable, but the space is freed only after a cleanup (planned).',
    'Удалить версию?':
        'Delete version?',
    'Эта версия уже удалена.':
        'This version is already deleted.',
    'Удаление версии…':
        'Deleting version…',
    'История в Telegram обновлена.':
        'The history in Telegram is updated.',
    'текущая':
        'current',
    'Это текущая версия файла. Сначала восстановите другую версию или измените файл.':
        'This is the current version of the file. Restore another version or change the file first.',
    'Эта версия сейчас лежит в папке проекта. Сначала сохраните или измените файл.':
        'This version is in the project folder right now. Save or change the file first.',
    'История проекта в Telegram изменена (удалены версии файлов). Сначала сохраните изменения в папке проекта, затем получите обновления.':
        'The project history in Telegram has changed (file versions were deleted). Save the changes in the project folder first, then get updates.',
    'История проекта обновлена: на другом компьютере удалены версии файлов.':
        'Project history updated: file versions were deleted on another computer.',
    # ---- окно входа: примеры и тема ----
    'облачный пароль Telegram': 'your Telegram cloud password',
    'пароль, заданный при первом входе': 'the password you set at first sign-in',
    'тот же пароль ещё раз': 'the same password again',
    'Светлая тема': 'Light theme',
    'Тёмная тема': 'Dark theme',
    # ---- строка пути ----
    'Перейти в «{name}»':
        'Go to “{name}”',
    'Вверх: в папку «{name}» (Alt+↑)':
        'Up to “{name}” (Alt+↑)',
    'Вы в корне проекта':
        'You are at the project root',
    'Папки внутри':
        'Folders inside',
    # ---- слайдер темы ----
    'Светлая / тёмная тема':
        'Light / dark theme',
    'Тема сменится, как только закончится текущая операция.':
        'The theme will change as soon as the current operation finishes.',
    # ---- дерево папок ----
    'Папки':
        'Folders',
    'Откройте проект — здесь появятся его папки.':
        'Open a project to see its folders here.',
    # ---- фильтр и сортировка в папке ----
    'Показывать только файлы выбранного типа':
        'Show only files of the selected type',
    'Порядок файлов в папке':
        'Order of files in the folder',
    'В этой папке нет таких файлов ({kind}).':
        'No such files in this folder ({kind}).',
    'Все файлы':
        'All files',
    'Изображения':
        'Images',
    'Видео':
        'Video',
    'Аудио':
        'Audio',
    'Документы':
        'Documents',
    'Код':
        'Code',
    'Архивы':
        'Archives',
    'Только изменённые':
        'Changed only',
    'По имени':
        'Name',
    'По дате изменения':
        'Date modified',
    'По размеру':
        'Size',
    'По типу':
        'Type',
    'По возрастанию':
        'Ascending',
    'По убыванию':
        'Descending',
    # ---- анонимная статистика и страница администратора ----
    'Статистика':
        'Statistics',
    'Статистика использования':
        'Usage statistics',
    'Помогает понять, что улучшать в T-Hub':
        'Helps us understand what to improve in T-Hub',
    'Отправлять статистику использования':
        'Send usage statistics',
    'Страна, версия, запуски и время в приложении, какие функции используются, округлённые объёмы и типы ошибок. Никогда — имена файлов и проектов, содержимое, номер телефона или аккаунт Telegram. IP-адрес сервер хранит 90 дней только для защиты от злоупотреблений.':
        'Country, version, launches and time in the app, which features are used, rounded sizes and error types. Never file or project names, contents, phone number or Telegram account. The server keeps the IP address for 90 days, only to protect against abuse.',
    'Нет связи с сервером статистики.':
        "Can't reach the statistics server.",
    'Сервер статистики ответил ошибкой {code}.':
        'The statistics server returned error {code}.',
    'T-Hub отправляет статистику использования: версию, запуски, какие функции используются, округлённые объёмы и типы ошибок. Ваши файлы и данные Telegram никуда не отправляются. Для защиты от злоупотреблений сервер хранит IP-адрес 90 дней. Статистику можно выключить, а данные — удалить в Настройках.':
        'T-Hub sends usage statistics: version, launches, which features are used, rounded sizes and error types. Your files and Telegram data are never sent. To protect against abuse, the server keeps the IP address for 90 days. You can turn statistics off and delete the data in Settings.',
    'Конфиденциальность':
        'Privacy',
    'Политика конфиденциальности':
        'Privacy policy',
    'Принять':
        'Accept',
    'Отклонить':
        'Decline',
    'Чтобы отклонить, дочитайте политику до конца':
        'To decline, read the policy to the end',
    'Открыть в браузере':
        'Open in browser',
    'Связь прервалась — загрузка продолжится сама…':
        'Connection lost — the download will resume by itself…',
    'Нет связи с сервером загрузки. Скачанное сохранено — нажмите «Повторить», и загрузка продолжится с этого места.':
        'No connection to the download server. What was downloaded is kept — click “Retry” to continue from there.',
    'Telegram разрешает менять это не раньше чем через сутки после входа. Попробуйте завтра.':
        'Telegram allows changing this only a day after login. Try again tomorrow.',
    'Завершать неактивные входы через':
        'End inactive logins after',
    'Если столько не открывать T-Hub, Telegram попросит войти заново. Это настройка Telegram: она действует на все ваши устройства':
        'If T-Hub is not opened for this long, Telegram will ask you to log in again. This is a Telegram setting: it applies to all your devices',
    '1 неделю':
        '1 week',
    '1 месяц':
        '1 month',
    '3 месяца':
        '3 months',
    '6 месяцев':
        '6 months',
    '1 год':
        '1 year',
    '{n} дн.':
        '{n} days',
    'Telegram завершает входы, которыми не пользовались {n} дн. Срок можно увеличить: Настройки → Telegram.':
        'Telegram ends logins not used for {n} days. You can make this longer: Settings → Telegram.',
    'Работать без связи':
        'Work offline',
    'Telegram долго не отвечает. Можно подождать или открыть проекты без связи.':
        'Telegram is taking long to respond. You can wait or open your projects offline.',
    'Этот проект принадлежит другому аккаунту Telegram. Чтобы открыть его, войдите в тот аккаунт.':
        'This project belongs to another Telegram account. To open it, log in to that account.',
    'Скрыты проекты другого аккаунта Telegram: {n}. Папки на месте.':
        'Projects of another Telegram account are hidden: {n}. The folders are still in place.',
    'В Telegram новые версии: {n} — чтобы забрать их, нажмите «Скачать изменения» в панели справа.':
        'New versions in Telegram: {n} — to get them, click “Download changes” in the panel on the right.',
    'Новые версии в Telegram: {names} — проекты отмечены точкой. Откройте проект и нажмите «Скачать изменения» справа.':
        'New versions in Telegram: {names} — these projects are marked with a dot. Open a project and click “Download changes” on the right.',
    'В Telegram новые версии: {n} — откройте проект и нажмите «Скачать изменения» справа':
        'New versions in Telegram: {n} — open the project and click “Download changes” on the right',
    'Проверять новые версии':
        'Check for new versions',
    'При запуске и раз в 5 минут проверять Telegram и отмечать проекты с новыми версиями (скачиваете вы сами — в панели справа)':
        'On startup and every 5 minutes, check Telegram and mark projects that have new versions (you download them yourself in the panel on the right)',
    'Удалить версию v{v} файла «{name}» из хранилища? Она будет удалена из «Избранного» Telegram на всех устройствах, восстановить её будет нельзя. Остальные версии останутся.':
        "Delete version v{v} of “{name}” from Storage? It will be deleted from Telegram Saved Messages on all devices and can't be restored. The other versions stay.",
    'Файл с тем же именем, загруженный снова, становится новой версией. Каждая версия хранится в Telegram целиком.':
        'A file with the same name uploaded again becomes a new version. Each version is stored in Telegram in full.',
    'Удалить «{name}» из хранилища вместе со всеми версиями ({n})? Файлы будут удалены из «Избранного» Telegram на всех устройствах, восстановить их будет нельзя.':
        "Delete “{name}” from Storage together with all its versions ({n})? The files will be deleted from Telegram Saved Messages on all devices and can't be restored.",
    'Версии ({n})…':
        'Versions ({n})…',
    'Версий: {n} — меню «⋯» → «Версии»':
        'Versions: {n} — “⋯” menu → “Versions”',
    'уже были в хранилище, не загружены повторно: {n}':
        'already in Storage, not uploaded again: {n}',
    'Версия v{v} файла «{name}» удалена':
        'Version v{v} of “{name}” deleted',
    'последняя':
        'latest',
    'старых версий: {n}':
        'older versions: {n}',
    'уже есть в хранилище — не загружен повторно':
        'already in Storage — not uploaded again',
    'Проверка {name}':
        'Checking {name}',
    'Скачивание новых версий…':
        'Downloading new versions…',
    'Скачать их в папки проектов на этом компьютере?':
        'Download them into the project folders on this computer?',
    'Новые версии не скачаны — их можно скачать в панели справа у каждого проекта.':
        "New versions were not downloaded — you can download them in each project's panel on the right.",
    'Нужно ваше участие (несохранённые изменения или слияние): {names} — откройте проект и нажмите «Скачать изменения» в панели справа.':
        'Needs your attention (unsaved changes or a merge): {names} — open the project and click “Download changes” in the panel on the right.',
    'С других компьютеров пришли новые версии проектов:':
        'New project versions arrived from other computers:',
    'Проверять при запуске':
        'Check on startup',
    'При запуске проверять Telegram и спрашивать, скачивать ли новые версии проектов':
        'On startup, check Telegram and ask whether to download new project versions',
    'Проверить Telegram: новые версии скачаются только после вашего согласия; свои сохранённые версии отправятся':
        'Check Telegram: new versions are downloaded only after you agree; your saved versions are sent',
    'Новые версии в Telegram':
        'New versions in Telegram',
    'Скачать их в папку проекта?\n{path}':
        'Download them into the project folder?\n{path}',
    'Новые версии не скачаны — их можно скачать позже в панели справа.':
        'New versions were not downloaded — you can download them later in the panel on the right.',
    'Новых версий в Telegram нет.':
        'No new versions in Telegram.',
    'В Telegram есть новые версии с других компьютеров: {n}.':
        'Telegram has new versions from other computers: {n}.',
    'В Telegram есть новые версии, а в папке — несохранённые изменения ({n}). Сохранить их как версию и затем синхронизировать?':
        'There are new versions in Telegram and unsaved changes in the folder ({n}). Save them as a version and then sync?',
    'Несохранённых изменений: {n} — сохраните версию, чтобы отправить их.':
        'Unsaved changes: {n} — save a version to send them.',
    'Панель изменений справа: сохранить версию, скачать новые версии из Telegram':
        'Changes panel on the right: save a version, download new versions from Telegram',
    'Изменения по строкам и история версий':
        'Line-by-line changes and version history',
    'Нет несохранённых изменений.\nПравьте файлы в папке проекта — изменения появятся здесь.':
        'No unsaved changes.\nEdit files in the project folder — the changes will appear here.',
    'Описание (необязательно)':
        'Description (optional)',
    'Проверить':
        'Check',
    'Спросить Telegram, есть ли новые версии с других компьютеров':
        'Ask Telegram for new versions from other computers',
    'Проверка Telegram…':
        'Checking Telegram…',
    'Скачать новые версии из Telegram в папку проекта: {path}':
        'Download new versions from Telegram into the project folder: {path}',
    'Описание версии':
        'Version summary',
    'Сохранить состояние папки как новую версию':
        'Save the folder as a new version',
    'Версий пока нет':
        'No versions yet',
    'Проект ещё не отправлен в Telegram':
        "The project hasn't been sent to Telegram yet",
    'Всё синхронизировано':
        'Everything is in sync',
    'Есть неотправленные версии':
        'There are unsent versions',
    'В Telegram есть новые версии':
        'New versions in Telegram',
    'Новые версии и здесь, и в Telegram':
        'New versions both here and in Telegram',
    'Открыта старая версия':
        'An old version is open',
    'С других компьютеров: {n}. «Скачать» сохранит их в папку проекта.':
        'From other computers: {n}. “Download” saves them into the project folder.',
    'Скачать изменения':
        'Download changes',
    'Открыта старая версия — выберите ветку, чтобы сохранять':
        'An old version is open — choose a branch to save',
    'Проверено в {time}':
        'Checked at {time}',
    'без описания':
        'no description',
    'Скачать изменения ({n})':
        'Download changes ({n})',
    'Отправить в Telegram ({n})':
        'Send to Telegram ({n})',
    'Если одни и те же места изменены и здесь, и на другом компьютере, T-Hub покажет конфликты.':
        'If the same places were changed both here and on the other computer, T-Hub will show the conflicts.',
    'версия|версии|версий':
        'version|versions',
    'Отправьте проект, чтобы он был доступен на других компьютерах.':
        'Send the project to make it available on other computers.',
    'В папке есть несохранённые изменения ({n}). Сначала сохранить их как версию, а потом скачать новые версии из Telegram?':
        'The folder has unsaved changes ({n}). Save them as a version first and then download the new versions from Telegram?',
    'удалён':
        'deleted',
    'Показать очередь: пауза, продолжение, отмена':
        'Show the queue: pause, resume, cancel',
    'В очереди на загрузку: {n}':
        'Queued for upload: {n}',
    '«{name}» уже в очереди скачивания — её видно внизу слева.':
        '“{name}” is already in the download queue — see the bottom left corner.',
    'Не удалось: {name} — {error}':
        'Failed: {name} — {error}',
    'Отменить':
        'Cancel',
    'Загрузки и скачивания':
        'Uploads and downloads',
    'Сейчас ничего не загружается и не скачивается.':
        'Nothing is uploading or downloading right now.',
    'Отменить всё':
        'Cancel all',
    'Очистить список':
        'Clear list',
    'Убрать завершённые и отменённые':
        'Remove finished and cancelled',
    'на паузе: {n}':
        'paused: {n}',
    'ошибки: {n}':
        'errors: {n}',
    'загрузка':
        'uploading',
    'скачивание':
        'downloading',
    'ставится на паузу…':
        'pausing…',
    'Пауза для всех':
        'Pause all',
    'Продолжить все':
        'Resume all',
    'загрузка: {n}':
        'uploading: {n}',
    'скачивание: {n}':
        'downloading: {n}',
    'отменяется…':
        'cancelling…',
    'Пауза':
        'Pause',
    'Отправка «{project}»: {done} из {total}, осталось {left}  ›':
        'Sending “{project}”: {done} of {total}, {left} left  ›',
    'Всё готово':
        'All done',
    'ошибка':
        'error',
    'в очереди':
        'queued',
    'на паузе':
        'paused',
    'готово':
        'done',
    'отменено':
        'cancelled',
    'Порядок файлов':
        'File order',
    'Служебные и скрытые файлы показаны (.env, .gitignore, desktop.ini…). Нажмите, чтобы скрыть.':
        'Service and hidden files are shown (.env, .gitignore, desktop.ini…). Click to hide them.',
    'Служебные и скрытые файлы скрыты (.env, .gitignore, desktop.ini…). Нажмите, чтобы показать.':
        'Service and hidden files are hidden (.env, .gitignore, desktop.ini…). Click to show them.',
    'В хранилище нет таких файлов ({kind}).':
        'There are no such files in Storage ({kind}).',
    'Здесь только служебные и скрытые файлы — нажмите на «глазик», чтобы их показать.':
        'Only service and hidden files are here — click the eye to show them.',
    'Потяните, чтобы изменить размер зон':
        'Drag to resize the areas',
    'Сбросить размеры зон':
        'Reset area sizes',
    'Проекты слева':
        'Projects on the left',
    'Проекты сверху':
        'Projects on top',
    'Служебные и скрытые файлы показаны (.tgvcignore, .gitignore, .env…). Нажмите, чтобы скрыть.':
        'Service and hidden files are shown (.tgvcignore, .gitignore, .env…). Click to hide them.',
    'Служебные и скрытые файлы скрыты (.tgvcignore, .gitignore, .env…). Нажмите, чтобы показать. В версиях они сохраняются как обычно.':
        'Service and hidden files are hidden (.tgvcignore, .gitignore, .env…). Click to show them. They are still saved in versions as usual.',
    'Создайте из этих файлов новый проект или добавьте их в существующий.':
        'Make these files a new project or add them to an existing one.',
    'Папка или файлы станут новым проектом — T-Hub спросит, как его назвать.':
        'The folder or files will become a new project — T-Hub will ask what to call it.',
    'Ошибка файла на компьютере: {error}':
        'File error on this computer: {error}',
    'Отпустите, чтобы загрузить в хранилище':
        'Drop to upload to Storage',
    'Файлы сохранятся в вашем «Избранном» Telegram и будут доступны в T-Hub на любом вашем компьютере.':
        'The files will be kept in your Telegram Saved Messages and available in T-Hub on any of your computers.',
    'Обновить до {v}':
        'Update to {v}',
    'Вышла новая версия T-Hub — скачать и установить':
        'A new version of T-Hub is out — download and install',
    'Обновление T-Hub':
        'T-Hub update',
    'Загрузка версии {v}…':
        'Downloading version {v}…',
    '{done} из {total} МБ':
        '{done} of {total} MB',
    '{done} МБ':
        '{done} MB',
    'Не удалось загрузить обновление.':
        "Couldn't download the update.",
    'Версия {v} загружена и проверена. Приложение закроется, обновится и откроется снова.':
        'Version {v} is downloaded and verified. The app will close, update and open again.',
    'Перезапустить сейчас':
        'Restart now',
    'Подождите':
        'Please wait',
    'Сейчас идёт работа с Telegram. Перезапустите после её завершения.':
        "T-Hub is working with Telegram right now. Restart when it's done.",
    'Не удалось установить обновление':
        "Couldn't install the update",
    'Не удалось обновить T-Hub':
        "Couldn't update T-Hub",
    'Осталась версия {cur}. Попробуйте ещё раз или скачайте новую версию со страницы релиза.':
        'You still have version {cur}. Try again or download the new version from the release page.',
    'T-Hub обновлён до версии {v}':
        'T-Hub updated to version {v}',
    'Что нового:':
        "What's new:",
    'Исправления и улучшения.':
        'Fixes and improvements.',
    'Отлично':
        'Great',
    'Политика конфиденциальности обновлена':
        'Privacy policy updated',
    'Мы обновили политику конфиденциальности. Прочитайте новую редакцию и примите её или отклоните — при отказе статистика выключится, приложение продолжит работать.':
        "We've updated our privacy policy. Please read the new version and accept or decline it — if you decline, statistics will be turned off and the app keeps working.",
    'Доступна новая версия T-Hub':
        'A new version of T-Hub is available',
    'Вышла версия {new}, у вас — {cur}. Обновите приложение: в новой версии исправления и актуальная политика конфиденциальности.':
        'Version {new} is out; you have {cur}. Please update: the new version brings fixes and the current privacy policy.',
    'Позже':
        'Later',
    'Скачать':
        'Download',
    'Удалить мои данные с сервера?':
        'Delete my data from the server?',
    'С сервера статистики будут удалены все события, IP-адреса и отчёты этого компьютера. Ваши проекты и файлы в Telegram это не затронет.':
        'All events, IP addresses and reports of this computer will be deleted from the statistics server. Your projects and files in Telegram are not affected.',
    'Данные удалены':
        'Data deleted',
    'Данные этого компьютера удалены с сервера. Если статистика включена, новые события будут собираться заново — её можно выключить выше.':
        "This computer's data has been deleted from the server. If statistics are on, new events will be collected again — you can turn them off above.",
    'Не удалось удалить данные':
        "Couldn't delete the data",
    'ID установки: {id}':
        'Install ID: {id}',
    'Укажите его в запросе о ваших данных':
        'Include it in any request about your data',
    'Удалить мои данные с сервера':
        'Delete my data from the server',
    'Неизвестно':
        'Unknown',
    'Обновить':
        'Refresh',
    'Активность по дням':
        'Daily activity',
    'Загрузка…':
        'Loading…',
    'Обновлено в {time}':
        'Updated at {time}',
    'Пока нет данных за этот период.':
        'No data for this period yet.',
    'Нет данных':
        'No data',
    'Столбцы — активные установки, линия — запуски.':
        'Bars — active installs, line — launches.',
    'Сколько раз / сколько пользователей':
        'Times used / users',
    '7 дней':
        '7 days',
    '30 дней':
        '30 days',
    '90 дней':
        '90 days',
    'Год':
        'Year',
    'Установок всего':
        'Total installs',
    'Новых за период':
        'New in period',
    'Активны сегодня':
        'Active today',
    'Активны за 7 дней':
        'Active in 7 days',
    'Активны за 30 дней':
        'Active in 30 days',
    'Запусков за период':
        'Launches in period',
    'Запусков на человека в неделю':
        'Launches per user per week',
    'Среднее время в приложении, мин':
        'Average time in app, min',
    'Страны':
        'Countries',
    'Использование функций':
        'Feature usage',
    'Ошибки':
        'Errors',
    'Версии T-Hub':
        'T-Hub versions',
    'Системы':
        'Operating systems',
    'Языки интерфейса':
        'Interface languages',
    'Темы':
        'Themes',
    'Объёмы и режимы':
        'Sizes and modes',
    'Сохранение версии':
        'Save version',
    'Отправка в Telegram':
        'Upload to Telegram',
    'Получение из Telegram':
        'Get from Telegram',
    'Скачивание проекта':
        'Project download',
    'Удаление версии':
        'Delete version',
    'Восстановление версии':
        'Restore version',
    'Автосинхронизация вкл/выкл':
        'Auto-sync on/off',
    'Автосинхронизация сработала':
        'Auto-sync ran',
    'Смена темы':
        'Theme change',
    'Фильтр в папке':
        'Folder filter',
    'Сортировка в папке':
        'Folder sort',
    'Остановка загрузки':
        'Upload stopped',
    'Активация Pro':
        'Pro activation',
    'Вы вошли аккаунтом администратора — открыт раздел «Статистика».':
        'You are signed in with the administrator account — the Statistics section is available.',
    'Нет доступа к статистике.':
        'No access to statistics.',
    'Доступ к статистике истёк — он восстановится при следующем входе.':
        'Access to statistics has expired — it will be restored next time you sign in.',
    # ---- отчёт о проблеме ----
    'Сообщить о проблеме…':
        'Report an issue…',
    'Опишите, что случилось и что вы делали перед этим. Отчёт получит разработчик T-Hub.':
        'Describe what happened and what you were doing before it. The report goes to the T-Hub developer.',
    'Например: нажал «Синхронизировать», появилась ошибка, файлы не отправились.':
        "For example: I clicked “Sync”, an error appeared and the files weren't uploaded.",
    'Как с вами связаться (необязательно): @тег в Telegram или e-mail':
        'How to reach you (optional): Telegram @username or e-mail',
    'Приложить журнал приложения':
        'Attach the app log',
    'Посмотреть':
        'View',
    'Отправить':
        'Send',
    'Журнал приложения':
        'App log',
    'Так журнал будет выглядеть в отчёте (последние записи).':
        'This is how the log will look in the report (latest entries).',
    'Отправка…':
        'Sending…',
    'Журнал пуст.':
        'The log is empty.',
    'Опишите проблему хотя бы парой слов.':
        'Please describe the problem in at least a few words.',
    'Отчёт отправлен':
        'Report sent',
    'Спасибо! Отчёт №{n} получен — разработчик разберётся с проблемой.':
        'Thank you! Report #{n} has been received — the developer will look into it.',
    'Также отправятся версия T-Hub и Windows, язык и тема. В журнале могут быть названия файлов и папок; домашняя папка и имя пользователя Windows скрыты.':
        'The T-Hub and Windows versions, language and theme are sent too. The log may contain file and folder names; your home folder and Windows user name are hidden.',
    'К отчёту будет приложен текст ошибки:':
        'The error text will be attached to the report:',
    'Слишком много отчётов подряд. Попробуйте через час.':
        'Too many reports in a row. Please try again in an hour.',
    'Сервер не принял отчёт (ошибка {code}).':
        "The server didn't accept the report (error {code}).",
    'Нет связи с сервером. Проверьте интернет и попробуйте ещё раз.':
        "Can't reach the server. Check your internet connection and try again.",
    'Отчёт о проблеме':
        'Problem report',
    # ---- папка проекта удалена ----
    'папка не найдена': 'folder not found',
    'Папка не найдена': 'Folder not found',
    'Папки проекта «{name}» больше нет на компьютере — её удалили или переместили:\n{path}\n\nУбрать проект из списка? Данные в Telegram останутся, проект можно будет скачать заново.': 'The folder of project “{name}” is no longer on this computer — it was deleted or moved:\n{path}\n\nRemove the project from the list? Its data in Telegram stays, and you can download the project again.',
    # ---- хранилище ----
    'Хранилище': 'Storage',
    'Поиск по файлам…': 'Search files…',
    'Обновить список': 'Refresh list',
    'Загрузка списка файлов…': 'Loading the file list…',
    'Чтение хранилища…': 'Reading storage…',
    'Зашифрованный файл': 'Encrypted file',
    'зашифрован другим паролем': 'encrypted with another password',
    'загрузка не завершена — можно удалить': 'upload not finished — can be deleted',
    'Скачан на этот компьютер': 'Downloaded to this computer',
    'Здесь пока пусто.\n\nЗагрузите файлы кнопкой «Загрузить файлы» или перетащите их в окно — они сохранятся в вашем «Избранном» Telegram и будут доступны в {app} на любом вашем компьютере.': 'Nothing here yet.\n\nUpload files with “Upload files” or drag them into the window — they are kept in your Telegram Saved Messages and available in {app} on any of your computers.',
    'Ничего не найдено.': 'Nothing found.',
    'хранится в «Избранном» Telegram': 'kept in Telegram Saved Messages',
    'Выберите файлы для хранилища': 'Choose files for storage',
    'Папки в хранилище не загружаются — выберите сами файлы.': 'Folders can’t be uploaded to storage — choose the files themselves.',
    'Загрузка {name}': 'Uploading {name}',
    'Загружено в хранилище: {n}': 'Uploaded to storage: {n}',
    'папки пропущены: {n}': 'folders skipped: {n}',
    'Загрузка в хранилище…': 'Uploading to storage…',
    'Скачивание {name}': 'Downloading {name}',
    'Сохранить файл': 'Save file',
    'Файл сохранён: {path}': 'File saved: {path}',
    'Удалить файл': 'Delete file',
    'Удалить «{name}» из хранилища? Файл будет удалён из «Избранного» Telegram на всех устройствах, восстановить его будет нельзя.': 'Delete “{name}” from storage? It will be removed from Telegram Saved Messages on all devices and can’t be restored.',
    'Файл «{name}» удалён': 'File “{name}” deleted',
    'Удаление…': 'Deleting…',
    'Этот файл загружен не полностью — его можно только удалить.': 'This file wasn’t fully uploaded — it can only be deleted.',
    'Файл зашифрован другим паролем шифрования — открыть его нельзя, можно только удалить.': 'The file is encrypted with another encryption password — it can’t be opened, only deleted.',
    'Скачать…': 'Download…',
    'Файл {name} пустой — Telegram не принимает пустые файлы.': 'File {name} is empty — Telegram doesn’t accept empty files.',
    'Слишком длинное имя файла — переименуйте его и загрузите снова.': 'The file name is too long — rename the file and upload it again.',
    'Файл загружен не полностью — его можно только удалить.': 'The file wasn’t fully uploaded — it can only be deleted.',
    'Файл зашифрован другим паролем шифрования — открыть его с этим ключом нельзя.': 'The file is encrypted with another encryption password — it can’t be opened with this key.',
    'Файл зашифрован, а шифрование сейчас выключено — включите его в настройках.': 'The file is encrypted, but encryption is off — turn it on in Settings.',
    'Файл скачан не полностью или повреждён — попробуйте ещё раз.': 'The file was downloaded incompletely or is damaged — try again.',
    'Файл не найден: {path}': 'File not found: {path}',
    'Папка проекта не найдена: {path}. Её удалили или переместили.': 'Project folder not found: {path}. It was deleted or moved.',
    'Мелкие значки': 'Small icons',
    'Средние значки': 'Medium icons',
    'Крупные значки': 'Large icons',
    'Огромные значки': 'Extra large icons',
    'Размер значков (Ctrl + колесо мыши)': 'Icon size (Ctrl + mouse wheel)',
    'Значок папки': 'Folder icon',
    'Значки': 'Icons',
    'Эмодзи': 'Emoji',
    'Свой эмодзи…': 'Custom emoji…',
    'Без значка': 'No icon',
    'Вставьте эмодзи или символ (Win + . — панель эмодзи):': 'Paste an emoji or a character (Win + . opens the emoji panel):',
}
