import json
import pytest

from business_logic import (
    BattleCharacter, CharacterProfileParser, CharacterViewModel,
    DamageCalculator, Game, GameConfig, GenshinCatalogService,
)


def payload():
    return {
        "name": "Albedo", "rarity": 5, "vision": "Geo",
        "weapon": "Sword", "nation": "Mondstadt",
        "description": "Chief alchemist.",
        "images": {"icon": "https://example.test/albedo.png"},
        "skillTalents": [{"name": "Favonius Bladework"}],
    }


def test_parser_normalizes_api_json():
    model = CharacterProfileParser().parse(payload(), "albedo")
    assert (model.name, model.rarity, model.element) == ("Albedo", 5, "Geo")
    assert model.skills[0]["name"] == "Favonius Bladework"
    assert model.image_url.endswith("albedo.png")


def test_parser_accepts_json_string_and_rejects_invalid_payload():
    parser = CharacterProfileParser()
    assert parser.parse_json(json.dumps(payload())).slug == "albedo"
    with pytest.raises(ValueError):
        parser.parse({"rarity": 5})


def test_view_model_is_ready_for_ui():
    model = CharacterViewModel.from_profile(CharacterProfileParser().parse(payload(), "albedo")).to_dict()
    assert model["subtitle"] == "Geo • Sword • Mondstadt"
    assert model["rarity_label"] == "5-star"
    assert model["image_url"].endswith("albedo.png")


def test_catalog_service_connects_api_and_parser():
    class FakeAPI:
        def get_character_ids(self):
            return ["albedo"]
        def get_character(self, slug):
            assert slug == "albedo"
            return payload()
    service = GenshinCatalogService(FakeAPI())
    assert service.list_slugs() == ["albedo"]
    assert service.get_view_model("albedo").name == "Albedo"


def test_physical_damage_formula():
    attacker = BattleCharacter("a", "A", 100, 100, damage_bonus=.20, resistance_penetration=.10)
    target = BattleCharacter("b", "B", 100, 1, armor=20, resist=.25, damage_reduction=.08)
    assert DamageCalculator.physical(attacker, target) == 78


def test_magic_bypasses_armor_but_not_resistance():
    attacker = BattleCharacter("a", "Mage", 100, 100, resistance_penetration=.10)
    target = BattleCharacter("b", "Target", 100, 1, armor=999, resist=.25)
    assert DamageCalculator.magical(attacker, target) == 85


def test_speed_100_150_200_schedule():
    units = [
        BattleCharacter("n", "Normal", 100, 10, speed=100),
        BattleCharacter("q", "Quick", 100, 10, speed=150),
        BattleCharacter("f", "Fast", 100, 10, speed=200),
    ]
    game = Game(units)
    turn = game.start_round()
    names = [game.find_character(x["character_id"]).name for x in turn.schedule]
    assert names == ["Fast", "Quick", "Normal", "Fast", "Quick"]


def test_game_enforces_turn_order_and_writes_history():
    game = Game([
        BattleCharacter("a", "Alpha", 100, 25),
        BattleCharacter("b", "Bravo", 100, 10),
    ])
    game.start_round()
    with pytest.raises(ValueError, match="Alpha"):
        game.perform_action("b", "a", "attack")
    result = game.perform_action("a", "b", "attack")
    assert result["amount"] == 25
    game.perform_action("b", "a", "attack")
    assert "Alpha -> Bravo" in game.format_history()


def test_game_save_load_preserves_round_history(tmp_path):
    game = Game([
        BattleCharacter("a", "Alpha", 100, 25, speed=150),
        BattleCharacter("b", "Bravo", 120, 10),
    ], GameConfig(base_heal=30))
    game.start_round()
    game.perform_action("a", "b", "attack")
    path = tmp_path / "saves" / "game.json"
    game.save(path)
    restored = Game.load(path)
    assert restored.characters[1].hp == 95
    assert restored.config.base_heal == 30
    assert restored.turns[0].actions[0]["actor"] == "Alpha"
    assert restored.get_turn_order()


def test_api_profile_can_be_loaded_as_battle_character():
    profile = CharacterProfileParser().parse(payload(), "albedo")
    unit = BattleCharacter.from_profile(profile)
    assert unit.character_id == "albedo"
    assert unit.max_hp > 0 and unit.speed > 0
