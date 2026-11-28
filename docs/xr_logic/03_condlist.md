# 03. Condlist: язык условий, эффектов и переходов

**Версия 1.0 — 2026-11-28.**
**Реализация:** `gamedata/scripts/xr_logic.script:580-1134`.
**Область:** синтаксис, реальный парсер, семантика, примеры, ловушки.

---

## 1. Где используется

Condlist — это строка в LTX, которая описывает:

- какая ветка сработает;
- какие infoportions проверить;
- какие infoportions/эффекты применить;
- в какую секцию перейти.

Пример из `mil_toad.ltx`:

```ini
[mob_trader@new_idle1]
on_signal = animation_end| {~25} mob_trader@new_idle1_to_idle3, {~50} mob_trader@new_idle1_to_idle5, {~75} mob_trader@new_idle1_to_idle2, mob_trader@new_idle1_to_idle1
on_info = {=talking} mob_trader@new_idle1_to_idle3
on_actor_dist_ge_nvis = 5 | {-esc_trader_bye_played +esc_trader_hello_played} mob_trader@new_bye %+esc_trader_bye_played%
on_actor_dist_ge_nvis2 = 12 | mob_trader@new_wait
```

Здесь:

- `on_signal` — условие перехода по сигналу; значение — `сигнал|condlist`;
- `{~25}` — вероятность;
- `on_info` — condlist без числового параметра;
- `on_actor_dist_ge_nvis` — `число|condlist`;
- `%+esc_trader_bye_played%` — эффект (выдать infoportion).

---

## 2. Общая грамматика

Упрощённо:

```text
condlist   := clause ("," clause)*
clause     := [ "{" checks "}" ] [ "%" sets "%" ] target
checks     := check (SPACE check)*
sets       := set (SPACE set)*
check      := "+" infop | "-" infop | "~" number | "=" func [ "(" params ")" ] | "!" func [ "(" params ")" ]
set        := "+" infop | "-" infop | "=" func [ "(" params ")" ] | "!" func [ "(" params ")" ]
target     := section_name | "never"
params     := param (":" param)*
```

Ключевые ограничения реального парсера:

1. **Разделитель веток — запятая.** Запятая внутри `(...)` не поддерживается: она разорвёт ветку. Параметры функции разделяются двоеточием.
2. **Проверочный блок `{...}` — только один.** Парсер ищет первый `{` и последний `}` (жадный `.*`).
3. **Блок эффектов `%...%` — только один.** Аналогично.
4. **Имя infoportion не может содержать `+ - ~ = !` и пробелы.**
5. **Имя секции не может содержать `{`, `}`, `%`.**
6. **Пробелы вокруг имён и параметров могут попадать в значения** (см. раздел 4).

---

## 3. Реальный парсер `parse_condlist`

`xr_logic.script:934-1005`.

```lua
local condlist_cache = {}

function parse_condlist(npc, section, field, src)
    if src == nil then return nil end
    local cached = condlist_cache[src]
    if cached ~= nil then return cached end

    local lst = {}
    local n = 1
    for fld in string.gfind(src, "%s*([^,]+)%s*") do
        lst[n] = {}

        -- 1. проверочный блок
        at, to, infop_check_lst = string.find(fld, "{%s*(.*)%s*}")
        if infop_check_lst then
            remainings = ssub(fld, 1, at - 1) .. ssub(fld, to + 1)
        else
            remainings = fld
        end

        -- 2. блок эффектов
        at, to, infop_set_lst = string.find(remainings, "%%%s*(.*)%s*%%")
        if infop_set_lst then
            newsect = ssub(remainings, 1, at - 1) .. ssub(remainings, to + 1)
        else
            newsect = remainings
        end

        -- 3. trim имени секции
        at, to, newsect = string.find(newsect, "%s*(.*)%s*")
        if not newsect then abort_syntax_error_in_cond(...) end

        lst[n].section = newsect
        lst[n].infop_check = {}
        parse_infop(lst[n].infop_check, infop_check_lst)
        lst[n].infop_set = {}
        parse_infop(lst[n].infop_set, infop_set_lst)
        n = n + 1
    end

    condlist_cache[src] = lst
    return lst
end
```

### 3.1. Кэш

Кэш по строке `src`, а не по `(section, field)`. Если две разные схемы используют одинаковую строку condlist, они получат одну и ту же таблицу. Таблица не должна мутироваться.

### 3.2. Жадные `.*`

`string.find(fld, "{%s*(.*)%s*}")` — `.*` жадный. Если в строке два блока `{...}`, захватится от первого `{` до последнего `}`, включая промежуточный текст. Это почти всегда ошибка в LTX.

### 3.3. Trim

`string.find(newsect, "%s*(.*)%s*")` вызывается без якорей. В Lua `%s*` в начале и конце съедает пробелы, `.*` забирает остальное; результат — имя секции без ведущих/замыкающих пробелов. Но если в имени есть `%` или `{}`, они останутся и приведут к ошибке поиска секции.

### 3.4. Пустые ветки

`string.gfind(src, "%s*([^,]+)%s*")` требует хотя бы один непробельный символ. Пустые ветки (`a,,b`) пропускаются, а не создают ошибку. Это может скрыть опечатку.

---

## 4. `parse_infop` и параметры

`xr_logic.script:876-918`.

```lua
for s in string.gfind(str, "%s*([%-%+%~%=%!][^%-%+%~%=%!%s]+)%s*") do
    sign = ssub(s, 1, 1)
    infop_name = ssub(s, 2)
    params = nil

    at = string.find(infop_name, "%(")
    if at then
        if ssub(infop_name, -1) ~= ")" then abort("wrong condlist %s", str) end
        if at < #infop_name - 1 then
            params = parse_func_params(ssub(infop_name, at + 1, -2))
        else
            params = {}
        end
        infop_name = ssub(infop_name, 1, at - 1)
    end

    if sign == "+" then rslt[infop_n] = { name = infop_name, required = true }
    elseif sign == "-" then rslt[infop_n] = { name = infop_name, required = false }
    elseif sign == "~" then rslt[infop_n] = { prob = tonumber(infop_name) }
    elseif sign == "=" then rslt[infop_n] = { func = infop_name, expected = true, params = params }
    elseif sign == "!" then rslt[infop_n] = { func = infop_name, expected = false, params = params }
    else abort_syntax_error_in_cond(...) end
end
```

### 4.1. Знаки

| Знак | Поле | Смысл в проверке | Смысл в эффектах |
|---|---|---|---|
| `+name` | `required = true` | infoportion должен быть у актора | выдать infoportion |
| `-name` | `required = false` | infoportion не должен быть у актора | убрать infoportion |
| `~N` | `prob = N` | вероятность N% (см. ниже) | **не используется**; в эффектах бессмысленно |
| `=func` | `expected = true` | `xr_conditions[func]` вернул true | `xr_effects[func]` выполнить |
| `!func` | `expected = false` | `xr_conditions[func]` вернул false | `xr_effects[func]` выполнить (знак `!` не инвертирует эффект) |

### 4.2. Параметры

`parse_func_params` (`:865-871`):

```lua
for par in string.gfind(str, "%s*([^:]+)%s*") do
    n = tonumber(par)
    if n then table.insert(lst, n) else table.insert(lst, par) end
end
```

- Разделитель — `:`.
- Числа преобразуются в `number`, остальное — строки.
- Пробелы могут остаться внутри строковых параметров; функции должны быть устойчивы (часто используют `tonumber`/`trim`).
- Пустые параметры (`func()`) дают `params = {}`.
- Незакрытая `)` — `abort("wrong condlist")`.

### 4.3. `~N`

`N` — число от 0 до 100 (ожидается). В `pick_section_from_condlist`:

```lua
if infop.prob then
    if not rval then rval = math.random(100) end
    if infop.prob < rval then
        infop_conditions_met = false
        break
    end
end
```

То есть:

- `rval` — одно случайное число на весь вызов `pick_section_from_condlist`;
- проходит, если `prob >= rval`;
- `~100` — всегда (кроме rval=100? `100 < 100` false → проходит);
- `~0` — только если rval=0, а `math.random(100)` даёт 1..100, значит никогда;
- `~25` — 25%.

**Важно:** если в одной ветке несколько `~`, они используют одно и то же `rval`. Если первая ветка уже выставила `rval`, последующие ветки используют его же. Это не «независимые броски».

---

## 5. `pick_section_from_condlist`

`xr_logic.script:580-682`.

### 5.1. Алгоритм

```lua
local rval = nil
for n, cond in pairs(condlist) do
    local infop_conditions_met = true
    for inum, infop in pairs(cond.infop_check) do
        if infop.prob then ... end
        elseif infop.func then ... end
        elseif has_alife_info(infop.name) then ... end
        else ... end
    end
    if infop_conditions_met then
        for inum, infop in pairs(cond.infop_set) do ... end
        if cond.section == "never" then return nil end
        return cond.section
    end
end
return nil
```

### 5.2. Порядок

1. Ветки перебираются в порядке массива (`pairs` для sequence обычно 1..n, но порядок не гарантирован спецификацией Lua; в LuaJIT для array part — по возрастанию).
2. Внутри ветки проверки перебираются в порядке массива.
3. Первая ветка, где все проверки истинны, выбирается.
4. Эффекты применяются **до** возврата секции.
5. `never` возвращает `nil` после эффектов.

### 5.3. Проверки

- `+name`: `has_alife_info(name)` должен быть true.
- `-name`: `has_alife_info(name)` должен быть false.
- `=func`: вызывает `xr_conditions[func](actor, npc[, params])`; если результат не совпадает с `expected` — ветка не проходит.
- `!func`: ожидает false.
- `~N`: вероятностная проверка.

Если функции нет в `xr_conditions` — `abort("function '%s' is not defined in xr_conditions.script")`.

### 5.4. Эффекты

- `+name`: если infoportion нет — `actor:give_info_portion(name)`.
- `-name`: если есть — `actor:disable_info_portion(name)`.
- `=func`: вызывает `xr_effects[func](actor, npc[, params])`.
- `!func`: тоже вызывает `xr_effects[func]`; знак не инвертирует эффект.
- `~N`: в эффектах не обрабатывается (ветка `else`? — в `pick_section` для infop_set проверяется `infop.func`, `infop.required`, иначе `disable_info_portion`; для `prob` будет `infop.required == nil` → `disable_info_portion(infop.name)` с `name == nil`! Это потенциальная ошибка, если написать `~` в `%...%`.)

### 5.5. `db.actor == nil`

Если в эффектах нужно выдать/убрать infoportion, а `db.actor == nil`, — `abort("TRYING TO SET INFOS THEN ACTOR IS NIL")`. В меню/загрузке это может быть проблемой.

### 5.6. Повторное применение

`on_info` проверяется каждый `update`. Если условия выполнены, эффекты применяются каждый раз, даже если целевая секция уже активна. `switch_to_section` вернёт `false`, но `infop_set` уже сработал.

Пример:

```ini
on_info = {+foo} same_section %=play_snd(...)%
```

Если `foo` есть, звук будет проигрываться каждый тик, пока секция активна. Это классическая ошибка.

---

## 6. Поля перехода и их параметры

`cfg_get_switch_conditions` (`:1100-1134`) читает поля в фиксированном порядке:

| Поле | Формат | Парсер |
|---|---|---|
| `on_actor_dist_le` | `number|condlist` | `cfg_get_number_and_condlist` |
| `on_actor_dist_le_nvis` | `number|condlist` | то же |
| `on_actor_dist_ge` | `number|condlist` | то же |
| `on_actor_dist_ge_nvis` | `number|condlist` | то же |
| `on_signal` | `string|condlist` | `cfg_get_string_and_condlist` |
| `on_info` | `condlist` | `cfg_get_condlist` |
| `on_timer` | `number|condlist` | `cfg_get_number_and_condlist` |
| `on_game_timer` | `number|condlist` | то же |
| `on_actor_in_zone` | `string|condlist` | `cfg_get_string_and_condlist` |
| `on_actor_not_in_zone` | `string|condlist` | то же |
| `on_actor_inside` | `condlist` | `cfg_get_condlist` |
| `on_actor_outside` | `condlist` | то же |
| `on_npc_in_zone` | `story_id|zone|condlist` | `cfg_get_npc_and_zone` |
| `on_npc_not_in_zone` | `story_id|zone|condlist` | то же |

Для каждого поля читаются суффиксы `2`, `3`, ... до первого отсутствующего. **Пропуск номера обрывает чтение.**

---

## 7. Примеры

### 7.1. Простой переход по infoportion

```ini
[walker]
path_walk = point_walk
on_info = {+quest_started} walker2
```

- Если у актора есть `quest_started`, перейти в `walker2`.
- Если нет — остаться в `walker`.
- Нет `else` — это нормально для `on_info`: `pick_section` вернёт `nil`, `switch_to_section` ничего не сделает.

### 7.2. `else` в `active`

```ini
[logic]
active = {+quest_started} walker2, walker
```

- Если `quest_started` есть — `walker2`.
- Иначе — `walker`.
- Последняя ветка без условий обязательна, иначе `abort`.

### 7.3. Вероятностный выбор

```ini
on_signal = animation_end| {~25} idle3, {~50} idle5, {~75} idle2, idle1
```

Один `rval`:

- `rval <= 25` → `idle3`;
- `25 < rval <= 50` → `idle5`;
- `50 < rval <= 75` → `idle2`;
- `rval > 75` → `idle1`.

Это корректный способ задать распределение 25/25/25/25.

### 7.4. Эффект при переходе

```ini
on_actor_dist_ge_nvis = 5 | {-esc_trader_bye_played +esc_trader_hello_played} mob_trader@new_bye %+esc_trader_bye_played%
```

- Проверить: `esc_trader_bye_played` нет, `esc_trader_hello_played` есть.
- Выдать `esc_trader_bye_played`.
- Перейти в `mob_trader@new_bye`.

### 7.5. Функция с параметрами

```ini
on_info = {=dist_to_actor_le(10)} near
```

В `xr_conditions`:

```lua
function dist_to_actor_le(actor, npc, p)
    return distance_between(actor, npc) <= p[1]
end
```

`p[1]` — число 10 (парсер преобразовал в number).

### 7.6. `never`

```ini
on_info = {+quest_failed} never %+quest_failed_marked%
```

- Выдать `quest_failed_marked`.
- Вернуть `nil` — остаться в текущей секции.

---

## 8. Условия и эффекты: каталог

### 8.1. `xr_conditions.script`

Функции получают `(actor, npc, p)` или `(actor, npc)`. Основные:

| Функция | Параметры | Смысл |
|---|---|---|
| `actor_alive` / `actor_dead` | — | жив ли актор |
| `see_npc` | — | видит ли NPC актора (или наоборот, уточнить) |
| `is_wounded` | — | ранен ли NPC |
| `dist_to_actor_le` / `_ge` | `number` | дистанция до актора |
| `distance_to_obj_le` / `_ge` | `story_id:number` | дистанция до объекта |
| `obj_in_zone` | `story_id:zone` | объект в зоне |
| `actor_in_zone` / `actor_out_zone` | `zone` | актор в зоне |
| `health_le` | `number` | здоровье NPC |
| `enemy_group` / `enemy_gulag` | `string` | враг из группы/гулага |
| `gulag_state` | `string` | состояние гулага |
| `npc_community` / `npc_rank` / `npc_profile` | `string` | характеристики NPC |
| `hitted_by` / `killed_by` | `string` | кто ударил/убил |
| `is_alive_all` / `is_alive_one` / `is_alive` | `story_id...` | группа жива |
| `is_dead_all` / `is_dead_one` / `is_dead` | `story_id...` | группа мертва |
| `check_fighting` | — | идёт ли бой |
| `gulag_empty` / `gulag_population_le` / `_ge` | `number` | население гулага |
| `actor_has_item` | `section` | предмет у актора |
| `signal` | `string` | сигнал (см. `xr_logic`) |
| `counter_greater` | `name:number` | счётчик |
| `odd_time_interval` | `number` | интервал времени |
| `talking` / `talking_or_tutor` | — | идёт диалог |
| `see_actor` / `actor_enemy` | — | видимость/враг |
| `trade_exchanged` / `trading` | — | торговля |
| `hit_by_actor` / `killed_by_actor` | — | кто ударил/убил |
| `actor_has_weapon` | — | оружие у актора |
| `heavy_wounded` | — | тяжёлое ранение |
| `time_period` | `string` | время суток |
| `is_day` | — | день |
| `mob_has_enemy` / `mob_actor_nearest` / `mob_was_hit` | — | монстры |
| `fighting_actor` / `dont_fighting_actor` | — | бой с актором |
| `dist_to_enemy_ge` / `_le` | `number` | дистанция до врага |
| `actor_in_dolg` / `actor_in_freedom` | — | фракция актора |
| `actor_on_level` | `level` | уровень |
| `treasure_exist` | `string` | тайник |
| `can_send_tutorial` | `string` | туториал |

Полный список — `appendix/condlist_functions.md` (будет сгенерирован).

### 8.2. `xr_effects.script`

Функции получают `(actor, npc, p)`. Основные:

| Функция | Параметры | Смысл |
|---|---|---|
| `disable_ui_elements` / `enable_ui_elements` | `string` | UI-элементы |
| `disable_ui` / `enable_ui` | — | весь UI |
| `run_cam_effector` / `stop_cam_effector` | `string` | камера |
| `run_postprocess` / `stop_postprocess` | `string` | постобработка |
| `run_tutorial` | `string` | туториал |
| `teleport_actor` / `teleport_npc` | `path` | телепорт |
| `teleport_npc_by_story_id` | `story_id:path` | телепорт по story_id |
| `drop_actor_inventory` / `drop_npc_inventory` | — | выбросить инвентарь |
| `drop_npc_item` / `drop_npc_items` | `section` | выбросить предметы |
| `give_item` / `give_items` | `section` | выдать предмет |
| `respawner_spawn` | `name` | спавн |
| `play_particle_on_path` | `path` | партикл |
| `send_tip` | `text` | подсказка |
| `hit_npc` / `hit_obj` | `power:bone` | удар |
| `set_friends` / `set_enemies` | `string` | отношения |
| `play_snd` / `play_snd_from_obj` / `play_snd_now` | `path` | звук |
| `inc_counter` / `dec_counter` | `name` | счётчик |
| `actor_punch` | — | удар актора |
| `clearAbuse` | — | сброс abuse |
| `turn_off` / `turn_on` | `string` | выключить/включить |
| `disable_combat_handler` / `disable_combat_ignore_handler` | — | бой |
| `psi_hit_npc` | `number` | пси-удар |
| `enable_level_changer` / `disable_level_changer` | `string` | переход уровня |
| `scenario_autosave` | — | автосейв |
| `kill` / `kill_actor` | — | убить |
| `heli_set_enemy_actor` / `heli_set_enemy` / `heli_clear_enemy` | — | вертолёт |
| `heli_start_flame` / `heli_die` | — | вертолёт |
| `game_over` / `game_credits` | — | конец игры |
| `sound_event` / `sound_event_restart` / `sound_event_stop` | `string` | звуковые события |
| `use_spat_hata` и др. | — | сон |
| много квестовых функций | — | см. исходник |

Полный список — `appendix/condlist_functions.md`.

---

## 9. Ошибки и антипаттерны

### 9.1. Запятая в параметрах

```ini
; ПЛОХО: запятая разорвёт ветку
on_info = {=distance_to_obj_le(123, 10)} near
```

```ini
; ХОРОШО: параметры через двоеточие
on_info = {=distance_to_obj_le(123:10)} near
```

### 9.2. Пропущенный номер

```ini
; ПЛОХО: on_info2 не будет прочитан
on_info2 = {+foo} bar
```

```ini
; ХОРОШО
on_info = {+foo} bar
```

### 9.3. `~` в эффектах

```ini
; ПЛОХО: ~ в %...% не имеет смысла и может привести к disable_info_portion(nil)
on_info = {+foo} bar %~50%
```

Вероятность допустима только в проверочном блоке `{...}`.

### 9.4. Повторный эффект

```ini
; ПЛОХО: звук каждый тик, пока foo есть
on_info = {+foo} same_section %=play_snd(device\door\door_servomotor)%
```

```ini
; ХОРОШО: одноразовый флаг
on_info = {+foo -foo_played} same_section %+foo_played =play_snd(...)%
```

### 9.5. `never` без эффектов

```ini
; Бесполезно: ничего не делает
on_info = {+foo} never
```

```ini
; Полезно: пометить и остаться
on_info = {+foo} never %+foo_marked%
```

### 9.6. Несколько `{}` или `%%`

```ini
; ПЛОХО: жадный парсер захватит лишнее
on_info = {+a} x {+b} y
```

Используйте отдельные поля/ветки.

### 9.7. Пробелы в имени секции

```ini
; Может не найти секцию, если пробелы остались
on_info = {+a}  walker2
```

Парсер тримит, но лучше не полагаться; имена секций — без пробелов.

### 9.8. `on_signal` без сброса

Сигнал остаётся `true` до активации новой схемы. Если целевая секция та же, сигнал не сбросится, и условие будет срабатывать каждый тик (но `switch_to_section` вернёт `false`; эффекты уже применены).

---

## 10. Как читать condlist в отладке

1. Найти строку в LTX.
2. Разбить по запятым (вне `{}`/`%%`, но парсер этого не умеет — значит, запятых внутри быть не должно).
3. Для каждой ветки:
   - выписать проверки;
   - выписать эффекты;
   - выписать цель.
4. Проверить, что все функции есть в `xr_conditions`/`xr_effects`.
5. Проверить, что цель существует.
6. Проверить, что нет повторяющихся эффектов.
7. Проверить, что `~` только в проверках.

---

## 11. Ссылки

- `xr_logic.script:580-682` — `pick_section_from_condlist`.
- `xr_logic.script:830-918` — `parse_infop`, `parse_func_params`.
- `xr_logic.script:934-1005` — `parse_condlist`.
- `xr_logic.script:1007-1134` — `cfg_get_*`, `cfg_get_switch_conditions`.
- `xr_logic.script:717-816` — `try_switch_to_another_section`.
- `xr_conditions.script` — условия.
- `xr_effects.script` — эффекты.
- `_g.script:838-855` — `distance_between`, `has_alife_info`.

---

## 12. Открытые вопросы

- Точный порядок `pairs` для condlist в LuaJIT: array part обычно по возрастанию, но спецификация не гарантирует. Для валидатора считать порядок объявления.
- Поведение `~` в `%...%`: проверить, действительно ли `disable_info_portion(nil)` или ошибка. Нужен тест в игре/эмуляторе.
- Пробелы в параметрах функций: проверить на реальных вызовах, не ломают ли `tonumber`.
- `parse_func_params` не поддерживает вложенные скобки; если функция принимает `func(a(b))`, парсер сломается.

---

## Обновление 1 — 2026-11-28 — пустая цель и реальные `on_info2`

### 1. Пустая цель — легальна

В `mil_toad.ltx:241` есть:

```ini
on_actor_dist_ge_nvis2 = 3 | %-esc_trader_hello_played -esc_trader_bye_played%
```

У ветки есть только `%...%`, цели нет. Реальный `parse_condlist` допускает `target == ""`; `pick_section_from_condlist` применит эффекты и вернёт пустую строку, а `switch_to_section("")` вернёт `false`. Это **легальный способ применить эффекты, не переключаясь**.

Поэтому:

- пустая цель в `on_*` — не ошибка;
- пустая цель в `active` — ошибка (там `activate_by_section("")` → `abort`);
- в валидаторе пустая цель больше не считается `XL024`.

### 2. Реальные пропуски `on_info2`

Валидатор нашёл три места, где `on_info2` не будет прочитан, потому что нет `on_info`:

- `deadcity/cit_sr_psy_zone_intelligent_bog_2.ltx:10` — `[sr_psy_antenna@good_psy_helmet]` содержит только `on_info2`; переход `nil` не сработает;
- `escape/esc_rupor.ltx:13` — `[ph_idle@wait]` содержит только `on_info2`;
- `escape/esc_rupor.ltx:25` — `[ph_idle@wait2]` содержит только `on_info2`.

Это не гипотезы: `cfg_get_switch_conditions` останавливается на первом отсутствующем суффиксе.

### 3. Вывод для правила XL018

Правило нужно оставить P1: это реальные логические ошибки, а не стиль. Для исправления достаточно переименовать `on_info2` в `on_info` (если других условий нет).

---

## Обновление 2 — 2026-11-28 — уточнение про `~` в эффектах

В разделе 9.3 сказано, что `~` в `%...%` «может привести к `disable_info_portion(nil)`». Это неточно.

Реальный `pick_section_from_condlist` для элемента `infop_set`:

```lua
if infop.func then ...
elseif infop.required then ...
else
    if has_alife_info(infop.name) then
        actor:disable_info_portion(infop.name)
    end
end
```

У `~N` нет `func`, нет `required`, нет `name`. Значит, вызывается `has_alife_info(nil)` — это уже ошибка/неопределённое поведение; до `disable_info_portion` дело дойдёт только если `has_alife_info(nil)` вернёт true (маловероятно).

Вывод не меняется: `~` в `%...%` — ошибка (XL017), но формулировка «disable_info_portion(nil)» была неточной.
