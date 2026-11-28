# OLR-схемы: торговля, помощь и укрытие

**Версия 1.0 — 2026-11-28.**
Разбор по исходникам `gamedata/scripts`, а не по названиям полей.

## 1. Важное различие

В OLR есть четыре разных механизма, которые легко перепутать:

| Механизм | Кто с кем торгует | Файл |
|---|---|---|
| `trade` в `[logic]` | актор с NPC | `xr_logic.script` + `trade_manager.script` |
| `trade_agree` | актор с NPC через диалог | `olr_ai_trade_agree.script` |
| `ai_tradings` | NPC идёт к торговцу и продаёт хабар | `olr_ai_trade.script` |
| `trader` | NPC с NPC (бартер) | `xrs_trade.script` |

`trade = ...` — это **путь к файлу ассортимента**, а не имя схемы и не `trade_generic` как секция.

## 2. `trade` в `[logic]`

`xr_logic.script:189`:

```lua
local trade_ini = utils.cfg_get_string(actual_ini, section_logic, "trade", npc, false, "", "misc\\trade_generic.ltx")
trade_manager.trade_init(npc, trade_ini)
```

- поле читается из `[logic]`, а не из state-секции;
- значение — путь относительно `config`, например `misc\trade_generic.ltx`;
- если поля нет, используется `misc\trade_generic.ltx`;
- `trade_manager.trade_init` читает секцию `[trader]` (`buy_condition`, `sell_condition`, `buy_supplies`).

### `xr_motivator` и ранг

`xr_motivator.script:85-111`:

```lua
if profile == "bar_duty_medic" or community == "trader" then
    self.object:enable_trade()
elseif community == "deads" or ... then
    self.object:disable_trade()
elseif act_rank <= stk_rank then
    if math.random(1, 2) == 1 then
        self.object:disable_trade()
    else
        self.object:enable_trade()
    end
end
```

То есть при `act_rank <= stk_rank` торговля включается/отключается случайно 50/50.
Для `zombied`/`monolith` дополнительно вызывается `disable_talk()`.

## 3. `trade_agree` — OLR custom

`olr_ai_trade_agree.script`:

- включается диалогом через `enable_scheme`, не через `active`;
- `shake_hand:initialize` делает `npc:enable_talk()` и `npc:enable_trade()`;
- это **обходит** случайное отключение торговли/разговора из `xr_motivator`;
- торговля держится `anim_time = 600000` мс (30 минут), затем `disable_trade()`;
- `disable_talk()` намеренно **не** вызывается: разговор остаётся доступным;
- схема снимается при бое/опасности/диалоге/финализации;
- в сейв не пишется.

## 4. `ai_tradings` — OLR custom

`olr_ai_trade.script`:

- NPC идёт к торговцу и продаёт **свой** хабар;
- физическая очередь: `max_at_point` 1..3, остальные ждут рядом;
- сцена у торговца, случайная анимация, решение yes/no по стоимости хабара;
- экономика `economy_mode = abstract | real`;
- настройки: `config/olr_script_configs.ltx -> [olr_ai_trade_settings]`;
- включается автоматически в `enable_generic_schemes` для stalker;
- в LTX отдельных полей нет.

## 5. `trader` — OLR custom (`xrs_trade`)

`xrs_trade.script`:

- бартер между двумя NPC (торговец и клиент), не актор;
- максимум 2 пары на уровне;
- исключены `zombied`, `sin`, `military`, `bandit`, `voenstals`, `trader`, `monolith`, `killer`;
- пары не сохраняются в сейв.

## 6. `follower_agree` — OLR custom

`olr_ai_follower_agree.script`:

- это **не** компаньон `follower`;
- вызов помощи через ПДА: NPC бежит к игроку, пока тот в бою;
- включается диалогом/ПДА через `enable_scheme`, не через `active`;
- `assist_timeout = 120000` мс (2 минуты), `hard_timeout = 600000` мс (10 минут);
- добежал на 5 м, увидел врага/опасность, начал разговор — схема выключается;
- аддитивная: не трогает `active_scheme` и `pstor`.

## 7. `olr_hideout` — OLR custom

`olr_ai_hideout.script`:

- укрытие во время **выброса**, а не боя;
- список укрытий у `surge_manager` (`covers`, `count`, `cover_allowed`);
- гейт `olr_blowout_phase_1/2/3`;
- торговцы и зомбированные не убегают;
- защищённые NPC исключаются динамически.

## 8. Что исправлено в карточках

- `ai_tradings` больше не называется торговлей актора;
- `trader` больше не называется торговым диалогом актора;
- `trade_agree` описан как диалоговый обход рангового запрета;
- `follower_agree` описан как вызов помощи, а не компаньон;
- `olr_hideout` описан как укрытие от выброса.

## 9. Ссылки

- `scripts/xr_logic.script:185-191`
- `scripts/xr_motivator.script:85-111`
- `scripts/trade_manager.script:48-80`
- `scripts/olr_ai_trade_agree.script:97-199`
- `scripts/olr_ai_trade.script:1-19`, `:850-887`
- `scripts/xrs_trade.script:1-34`, `:523-560`
- `scripts/olr_ai_follower_agree.script:1-29`, `:97-199`
- `scripts/olr_ai_hideout.script:1-20`
