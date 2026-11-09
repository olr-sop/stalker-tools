# 07. Карта исходников (быстрый справочник)

## Движок

| Файл | Что смотреть |
|---|---|
| `olr_engine/xray/xrGame/trade2.cpp` | `CTrade::GetItemPrice` (149–251), `CanTrade` (17–62), `TransferItem` (64–124) |
| `olr_engine/xray/xrGame/trade.cpp` | `CTrade` ctor, `StartTrade`, `StopTrade`, `TradeCB`, `OnPerformTrade` |
| `olr_engine/xray/xrGame/trade.h` | `pThis`, `pPartner`, `TT_ACTOR/TT_TRADER/TT_STALKER` |
| `trade_parameters_inline.h` | `process` (109–135), `enabled` (82–92), `factors` (94–106), ctor (11–25) |
| `trade_action_parameters_inline.h` | `clear`, `enable`, `disable`, `enabled`, `factors`, `default_factors` |
| `trade_factor_parameters_inline.h` | точный map `section → CTradeFactors` |
| `trade_bool_parameters.h/.cpp` | список `NO TRADE` |
| `trade_factors_inline.h` | порядок `friend, enemy` |
| `purchase_list.cpp` | `process` (18–40), спавн/`randF`, `deficit` (42–70) |
| `InventoryOwner.cpp` | `net_Spawn` (108–163), `trade_section` (571–576), `buy_supplies` (586–592), `AllowItemToTrade` (615–623), `set_money` (625–641), `sell_useless_items` (594–613) |
| `InventoryOwner.h` | `get_money`, `InfinitiveMoney`, `GetMinMoney/GetMaxMoney`, `trade_parameters` |
| `script_game_object3.cpp` | `buy_condition`/`sell_condition`/`show_condition`/`buy_supplies` (785–905) |
| `script_game_object_inventory_owner.cpp` | `Money`, `TransferMoney`, `SetMoney`, `GetMinMoney`, `GetMaxMoney`, `GetGoodwill`, `SetGoodwill`, `ChangeGoodwill`, `GetAttitude` |
| `script_game_object_script3.cpp` | Luabind-регистрация `buy_condition`, `sell_condition`, `goodwill`, `general_goodwill`, `set_money_restore`, `inventory_for_each` |
| `ai_stalker_alife.cpp` | `tradable_item` (41–59), `fill_items` (61–75), `update_sell_info` (244–265), `can_sell` (267–273), `AllowItemToTrade` (275–281) |
| `ai/trader/ai_trader.cpp` | `AllowItemToTrade` (380–389), `ArtefactPrice` (342–345), `BuyArtefact` (348–352) |
| `ui/UITradeWnd.cpp` | `InitTrade` (159–185), `UpdatePrices` (450–474), `UpdateLists` (489–521), `FillList` (523–536), `CanMoveToOther` (300–319), `PerformTrade` (400–432) |
| `ui/UICarBodyWnd.cpp` | `AddAvailableItems(..., false)` для трупов (303–307) |
| `Inventory.cpp` | `AddAvailableItems` (1131–1177), `CanTrade` |
| `inventory_item.cpp` | `Load` (153–186), `CanTrade` (1378–1386), `Cost` |
| `specific_character.cpp` | `<money min max infinitive>` (192–203) |
| `xrServer_Objects_ALife_Monsters.cpp` | стартовые деньги (469–474) |
| `relation_registry_inline.h` | `GetAttitude` (69–91), `GetRelationType` (48–64), `SetRelationType` |
| `relation_registry.cpp` | `GetGoodwill`, `SetGoodwill`, `ChangeGoodwill`, `GetCommunityGoodwill`, `GetCommunityRelation` |
| `relation_registry_actions.cpp` | `Action` (ATTACK/KILL/FIGHT_HELP/SOS) |
| `xrServer_Objects_ALife_Monsters.h` | `eTraderFlagInfiniteAmmo`, `name_known` |

## Скрипты

| Файл | Что смотреть |
|---|---|
| `trade_manager.script` | `trade_init` (48–86), `update` (89–136), `save` (139–173), `load` (176–215), `parse_condlist1` (8–26) |
| `xr_logic.script` | `configure_schemes` (120–195, выбор `trade`), `pick_section_from_condlist` (548–653), `parse_infop` (843–888), `parse_condlist` (897+) |
| `xr_conditions.script` | `is_day` (636–638), `actor_in_dolg/freedom` (698–709), `npc_community/rank/profile`, `actor_has_item`, `trade_exchanged`, `trading` |
| `xr_effects.script` | функции для `%...%` |
| `xr_motivator.script` | спавн-гейты (85–110), ночной гейт (472–478), `trade_manager.update` (564), save/load (617/640) |
| `bind_monster.script` | `trade_manager.update` (213–220), ночной `disable_trade`, save/load (718/736) |
| `bind_stalker.script` | `trade_sell_buy_item` callback (164, 470–482), `OnTrdBtnClick` (409–411) |
| `xrs_trade.script` | пары, `celling_habar_svoi` (464–481) |
| `olr_ai_trade.script` | `sell_k`, `economy_mode`, `sell_habar` (491–524), `buy_habar` (547–579) |
| `olr_ai_trade_agree.script` | `enable_trade`/`disable_trade` (137–203) |
| `amk_offline_alife.script` | `sell_table` из `trade_generic` (373–388), `process_trade` (2167+) |
| `olr_trade_manager.script` | `trading_start` (12–83), тайники Бармена/Профессора |
| `olr_ofl_trade.script` | оффлайн-события Бара/Янтаря |
| `dialogs.script` | `trade_init` (359–364), `want_trade` (366–375) |
| `olr.script` | `check_time` (639–645) |
| `olr_pda.script` | ночная блокировка ПДА (28–36) |
| `xr_wounded.script` | `disable_trade` (112), `enable_trade` (212) |

## Конфиги

| Файл | Что смотреть |
|---|---|
| `config/misc/trade_*.ltx` | пресеты |
| `config/system.ltx` | `[trade]` defaults (294–300) |
| `config/creatures/game_relations.ltx` | `[communities_relations]`, `[rank_relations]`, `[reputation_relations]`, `[action_points]`, `[communities_sympathy]` |
| `config/scripts/levels/**/*.ltx` | `[logic] trade = ...` |
| `config/gameplay/npc_levels/character_desc_*.xml` | `<money min max infinitive>` |
| `config/gameplay/infoportions/*.xml` | инфопорции |
| `config/text/rus/*.xml` | `inv_name` → русское название |
| `gamedata_unpack_patch4/textures/ui/icons/icons_equipment.dds` | атлас иконок 1024×2048, сетка 50×50 |

## Формула в одну строку

```text
price = floor(cost * (0.9*cond+0.1)^0.75 * (enemy + (friend-enemy)*clamp((attitude+1000)/2000,0,1)))
```

## Где искать дальше

* `01_engine_trade_pipeline.md` — подробно про формулу и UI.
* `02_trade_manager_and_conditions.md` — condlist и таймеры.
* `03_trade_ltx_reference.md` — формат и пресеты.
* `04_relationships_and_dynamics.md` — отношение и ассортимент.
* `06_findings.md` — баги.
