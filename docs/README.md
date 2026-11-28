# Документация

| Документ | Для кого |
|---|---|
| [installation.md](installation.md) | установка Python, venv, Pillow, выбор gamedata, офлайн-установка |
| [death_manager_lab.md](death_manager_lab.md) | пошаговый туториал по луту, профилям, симуляции и правке конфигов |
| [trade_editor.md](trade_editor.md) | пошаговый туториал по витрине, условиям, ценам, поставкам и аудиту |
| [graph_viewer.md](graph_viewer.md) | пошаговый туториал по режимам, слоям, AI-сетке и симуляции пути |
| [architecture.md](architecture.md) | структура репозитория, модули, поток данных, тесты, расширение |
| [troubleshooting.md](troubleshooting.md) | типовые ошибки и диагностика |

## Глубокий ресёрч

- `death_manager_lab/docs/death_manager.md` — как работает `death_manager`.
- `death_manager_lab/docs/death_manager_issues.md` — найденные проблемы.
- `trade_editor/docs/README.md` — индекс ресёрча торговли.
- `graph_viewer/README.md` — полное описание graph viewer.
- `graph_viewer/docs/ai/README.md` — AI-графы, ST, оригинальная трилогия.

## Скриншоты

Лежат в `docs/assets/screenshots/`:

- `death_manager_lab.png`
- `trade_editor.png`
- `graph_viewer.png`
- `xr_logic_lab.jpg`
- `xr_logic_lab_manual.jpg`

Они показывают интерфейс с общим атласом иконок проекта.

---

## Обновление — 2026-11-28 — XR Logic

Добавлен исследовательский раздел [xr_logic/](xr_logic/README.md):

- [PLAN.md](xr_logic/PLAN.md) — план энциклопедии и интерактивного проверщика схем;
- [JOURNAL.md](xr_logic/JOURNAL.md) — пошаговый журнал изучения;
- [01_engine_runtime.md](xr_logic/01_engine_runtime.md) — движок, биндеры, planner, callbacks, save/load;
- [02_xr_logic_core.md](xr_logic/02_xr_logic_core.md) — ядро `xr_logic`;
- [03_condlist.md](xr_logic/03_condlist.md) — язык условий и эффектов;
- [04_lifecycle.md](xr_logic/04_lifecycle.md) — порядок вызовов по типам;
- [05_registry.md](xr_logic/05_registry.md) — реестр схем;
- [06](xr_logic/06_schemes_stalker.md)–[09](xr_logic/09_schemes_restrictor_heli.md) — каталог схем;
- [10_ltx_corpus.md](xr_logic/10_ltx_corpus.md) — статистика корпуса;
- [11_validation.md](xr_logic/11_validation.md) — правила проверки;
- [12_interactive_lab.md](xr_logic/12_interactive_lab.md) — ТЗ стенда;
- [13_examples.md](xr_logic/13_examples.md) — сквозные примеры;
- [14_glossary.md](xr_logic/14_glossary.md) — глоссарий;
- [REPORT.md](xr_logic/REPORT.md) — итоговый отчёт о работе.
- [ROADMAP.md](xr_logic/ROADMAP.md) — планы дальнейших работ.


---

## Обновление 2 — 2026-11-28 — AI-пути, spawn, редактор

- [TRACE.md](xr_logic/TRACE.md) — что такое трассировка и как её читать.
- [XL_CODES.md](xr_logic/XL_CODES.md) — расшифровка XL-кодов.
- [ROADMAP.md](xr_logic/ROADMAP.md) — статусы пунктов и второй срез.
- Скриншоты: `xr_logic_lab.jpg`, `xr_logic_lab_manual.jpg`.
- XR Logic Lab: 80/80 карточек, spawn custom data (1658 объектов), 1679 AI-путей,
  73 теста, 90 диагностик корпуса.

- [SPAWN_AND_PATHS.md](xr_logic/SPAWN_AND_PATHS.md) — spawn custom data и AI-пути.
- [OLR_TRADE_AND_FOLLOWERS.md](xr_logic/OLR_TRADE_AND_FOLLOWERS.md) — OLR-торговля, follower_agree и olr_hideout.

- `xr_logic_lab_check.jpg` — вкладка «Ошибки» с постоянным списком.
- `xr_logic_lab_spawn_cfg.jpg` — spawn + cfg preview.
- [GULAG_LTX.md](xr_logic/GULAG_LTX.md) — полный ресёрч `gulag_*.ltx` перед реализацией.
- `xr_logic_lab_gulag.jpg` — вкладка Gulag и разбор работы.
