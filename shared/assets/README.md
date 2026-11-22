# shared/assets

Здесь лежит общий атлас иконок `icons_equipment.png` (сетка 50×50), который
используют `death_manager_lab` и `trade_editor`.

Атлас входит в репозиторий. Обновить его можно в любом инструменте:

1. Запустите `death_manager_lab` или `trade_editor`.
2. Откройте **Настройки → Обновить иконки…**.
3. Выберите `icons_equipment.dds` или PNG-атлас с сеткой 50×50.
4. Программа сохранит результат в `shared/assets/icons_equipment.png`.

Путь к исходному атласу сохраняется в `settings.json` соответствующего
инструмента (`icon_source`).
