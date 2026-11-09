# shared

Общие, не зависящие от конкретной программы модули `stalker_tools`.

| Модуль | Назначение |
|---|---|
| `paths.py` | поиск воркспейса, валидация `gamedata`, путь к общему атласу иконок |
| `settings.py` | чтение/запись `settings.json`, проверка и поиск `gamedata` |
| `icons.py` | конвертация DDS/PNG-атласа в локальный PNG |
| `style.py` | общий светлый Tk-стиль (clam, Segoe UI) и палитра карточек |
| `assets/icons_equipment.png` | единый атлас иконок для обеих программ (сетка 50×50) |

Инструменты добавляют корень `stalker_tools` в `sys.path` и импортируют:

```python
from shared.paths import ICONS_PNG, find_workspace
from shared.settings import load_settings, coerce_gamedata
from shared.icons import convert_icon_atlas
from shared.style import apply_style, apply_tool_style, dpi_aware
```

Специфичный код (парсеры, модели, UI конкретной программы) остаётся в
`death_manager_lab/core|ui` и `trade_editor/core|ui`.
