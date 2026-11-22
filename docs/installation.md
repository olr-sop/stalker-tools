# Установка

Это пошаговая инструкция для Windows 10/11. Для работы не нужны Visual
Studio, компилятор или установленная игра — нужны только Python и файлы
`gamedata`.

## 1. Что понадобится

| Компонент | Версия | Зачем |
|---|---|---|
| Windows | 10/11 (проверено на x64) | GUI на Tkinter |
| Python | **3.10+** | все инструменты |
| Tcl/Tk | входит в установщик Python | интерфейс `death_manager_lab` и `trade_editor` |
| Pillow | **10+** | иконки, конвертация DDS/PNG |
| gamedata | SoC / CS / CoP или мод на их основе | конфиги, скрипты, уровни, спавны |

`graph_viewer` не использует Pillow: ему хватает стандартной библиотеки.
Pillow всё равно ставится из общего `requirements.txt` и нужен двум другим
инструментам.

## 2. Установка Python

1. Скачайте установщик с [python.org](https://www.python.org/downloads/windows/).
   Подойдёт Python 3.10, 3.11, 3.12 или 3.13.
2. Запустите установщик и включите:
   - **Add python.exe to PATH**;
   - **tcl/tk and IDLE** (обычно включено по умолчанию);
   - **pip**.
3. Проверьте в новом окне `cmd` или PowerShell:

```bat
python --version
```

Если команда открывает Microsoft Store или пишет «не найден», используйте
лаунчер `py`:

```bat
py --version
py -3.13 --version
```

Дальше в инструкции можно заменять `python` на `py -3.13` (или вашу версию).

## 3. Проверка Tkinter

Tkinter входит в стандартную сборку Python для Windows, но иногда его
отключают при установке. Проверка:

```bat
python -c "import tkinter; print('tk', tkinter.TkVersion)"
```

Ожидаемый вывод — `tk 8.6` или новее. Если появляется
`ModuleNotFoundError: No module named 'tkinter'`, переустановите Python с
галочкой **tcl/tk and IDLE**.

## 4. Получение репозитория

Вариант A — git:

```bat
git clone <URL-репозитория> stalker_tools
cd stalker_tools
```

Вариант B — ZIP:

1. Скачайте архив репозитория.
2. Распакуйте в папку без пробелов и кириллицы, например
   `D:\Tools\stalker_tools`.
3. Откройте `cmd` в этой папке.

Проверьте, что видите `README.md`, `requirements.txt` и папки
`death_manager_lab`, `trade_editor`, `graph_viewer`, `shared`.

## 5. Виртуальное окружение

Виртуальное окружение изолирует Pillow от других проектов. Оно не
обязательно, но рекомендуется.

### cmd

```bat
cd /d D:\Tools\stalker_tools
python -m venv .venv
.venv\Scripts\activate.bat
python -m pip install --upgrade pip
```

### PowerShell

```powershell
cd D:\Tools\stalker_tools
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
```

Если PowerShell блокирует активацию:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\.venv\Scripts\Activate.ps1
```

После активации в приглашении появится `(.venv)`. Все команды `python` и
`pip` теперь относятся к окружению.

Чтобы выйти:

```bat
deactivate
```

## 6. Установка зависимостей

Из корня `stalker_tools`:

```bat
python -m pip install -r requirements.txt
```

Проверка:

```bat
python -c "import PIL; print('Pillow', PIL.__version__)"
```

Ожидается `Pillow 10.x` или новее. Если Pillow не нужен, `graph_viewer`
можно запускать и без него — он не импортирует Pillow.

## 7. Первый запуск

Из корня репозитория:

```bat
run_death_manager.cmd
run_trade_editor.cmd
run_graph_viewer.cmd
```

Или напрямую:

```bat
python death_manager_lab\main.py
python trade_editor\main.py
python graph_viewer\main.py
```

`.cmd`-файлы запускают `python` из активного окружения и ставят паузу при
ошибке, чтобы сообщение не исчезло. Если вы активировали `.venv`, запускайте
`.cmd` из того же окна.

### Какую папку выбирать

`death_manager_lab` и `trade_editor` просят **папку `gamedata`**:

```text
<gamedata>\
├── config\
│   └── system.ltx
└── scripts\
```

Можно выбрать:

- саму `gamedata`;
- папку, внутри которой есть `gamedata`.

`graph_viewer` принимает:

- файл `fsgame.ltx` или папку игры с ним;
- папку `gamedata`;
- папку, внутри которой лежит `gamedata`.

Viewer не ищет `fsgame.ltx` в родительских папках и типовых подпапках:
используется только выбранный путь. Если `fsgame.ltx` нет, берутся
стандартные `gamedata\config`, `gamedata\levels`, `gamedata\spawns` и
`gamedata\textures`.

### Где хранится путь

| Инструмент | Файл |
|---|---|
| death_manager lab | `death_manager_lab\settings.json` |
| trade editor | `trade_editor\settings.json` |
| graph viewer | `graph_viewer\settings.json` |

`settings.json` не входит в git. Чтобы сбросить выбор, удалите файл — при
следующем запуске программа снова попросит путь. `graph_viewer` всегда
открывает форму выбора пути; сохранённый путь только подставляется в поле,
загрузка выполняется кнопкой **«Загрузить»**.

## 8. Иконки

Атлас иконок лежит в `shared\assets\icons_equipment.png` и входит в
репозиторий. При необходимости его можно обновить:

1. Запустите `death_manager_lab` или `trade_editor`.
2. Откройте **Настройки → Обновить иконки…**.
3. Выберите `icons_equipment.dds` или PNG-атлас с сеткой 50×50.
4. Файл сохранится в `shared\assets\icons_equipment.png`.

Если файл отсутствует или повреждён, интерфейс покажет заглушки. Путь к
исходнику записывается в `settings.json` (`icon_source`).

## 9. Обновление

```bat
git pull
.venv\Scripts\activate
python -m pip install -r requirements.txt
```

Если обновились конфиги или кэш, удалите локальные `cache\` и `settings.json`
в папке нужного инструмента. Бэкапы `backups\` удалять не обязательно.

## 10. Офлайн-установка

На машине с интернетом и той же версией Python:

```bat
python -m pip download -r requirements.txt -d wheelhouse
```

Скопируйте папку `wheelhouse` вместе с репозиторием. На машине без
интернета:

```bat
python -m pip install --no-index --find-links wheelhouse -r requirements.txt
```

## 11. Удаление

1. Деактивируйте окружение: `deactivate`.
2. Удалите папку `stalker_tools` целиком.
3. При желании удалите `%LOCALAPPDATA%\pip\Cache`.

Инструменты не пишут в реестр и не устанавливают службы.

## 12. Если что-то пошло не так

Краткая таблица:

| Симптом | Что делать |
|---|---|
| `python` не найден | переустановить Python с «Add to PATH» или использовать `py` |
| `No module named tkinter` | переустановить Python с Tcl/Tk |
| `No module named PIL` | активировать `.venv` и `pip install -r requirements.txt` |
| «В папке нет config/system.ltx и scripts» | выбрать `gamedata` или папку с `gamedata` |
| Иконки пустые | проверить `shared\assets\icons_equipment.png`; при необходимости обновить через **Настройки → Обновить иконки…** |
| `graph_viewer` не открыл браузер | открыть `http://127.0.0.1:8765/` вручную |
| Порт 8765 занят | `python graph_viewer\main.py --port 8766` |
| Файл не сохраняется | проверить права на gamedata, антивирус и атрибут «только чтение» |

Полный список: [troubleshooting.md](troubleshooting.md).
