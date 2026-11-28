# Инструменты исследования XR Logic

## `scan_corpus.py`

Read-only инвентаризация `gamedata/config/scripts` и `gamedata/scripts/modules.script`.

```powershell
python docs/xr_logic/tools/scan_corpus.py `
  --gamedata Q:\OLRDev\OLR\gamedata `
  --json  C:\temp\scan.json `
  --md    C:\temp\scan.md
```

Что делает:

- читает `modules.script` (CP1251) и считает `load_scheme`;
- рекурсивно читает все `.ltx` в `config/scripts`;
- находит `[logic] active`, определяет схему через префикс до `@` без цифр;
- считает использование схем, состояния и ключи;
- проверяет, что `active` указывает на существующую секцию в том же файле;
- пишет JSON и Markdown (UTF-8).

Ограничения:

- не разворачивает `#include` и наследование;
- не читает spawn custom data и динамические `gulag_tasks`;
- `active` с condlist берёт последнюю ветку (обычно else);
- не проверяет цели `on_*`.

Скрипт не пишет в `gamedata`.
