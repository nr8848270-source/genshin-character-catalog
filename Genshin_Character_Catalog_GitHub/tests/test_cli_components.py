import json

from cli_components import ArgsParser, ConsoleRenderer, JSONCatalogStorage
from main import Character, Item, Ability, CharactersSystem, CLI


def test_args_parser_handles_quotes_and_options():
    parsed = ArgsParser.parse('show "Diluc Ragnvindr" --full --id=abc')
    assert parsed.command == "show"
    assert parsed.positionals == ["Diluc Ragnvindr"]
    assert parsed.flags == {"--full"}
    assert parsed.options == {"--id": "abc"}


def test_console_renderer_displays_character_image():
    character = Character(
        "Amber", 900, 40, rarity=4,
        element="Pyro",
        description="Outrider",
        image_url="https://example.com/amber.png",
    )
    rendered = ConsoleRenderer().render(character)
    assert "Amber" in rendered
    assert "HP: 900" in rendered
    assert "https://example.com/amber.png" in rendered


def test_json_storage_round_trip_preserves_relationships(tmp_path):
    source = CharactersSystem()
    character = Character(
        "Kaeya", 1200, 55, rarity=4,
        element="Cryo",
        description="Captain",
        image_url="https://example.com/kaeya.png",
    )
    item = Item("Sword", "A blade")
    ability = Ability("Frost", 90, "Ice skill")

    item.owner = character
    ability.owner = character
    character.items.append(item)
    character.abilities.append(ability)

    source.characters.append(character)
    source.items.append(item)
    source.abilities.append(ability)

    storage = JSONCatalogStorage(tmp_path / "catalog.json")
    storage.save(source)

    restored = CharactersSystem()
    assert storage.load(restored, (Character, Item, Ability)) is True

    assert len(restored.characters) == 1
    assert len(restored.items) == 1
    assert len(restored.abilities) == 1

    loaded = restored.characters[0]
    assert loaded.name == "Kaeya"
    assert loaded.image_url == "https://example.com/kaeya.png"
    assert loaded.items[0].owner is loaded
    assert loaded.abilities[0].owner is loaded


def test_cli_registers_command_strategies():
    cli = CLI()
    cli.mode = "chars"
    cli.register_mode_commands()

    for name in (
        "create", "add", "act", "ls", "profile",
        "show", "image", "save-data", "load-data",
        "api-list", "api-create"
    ):
        assert name in cli.commands


def test_cli_exec_command_parses_and_dispatches():
    cli = CLI()
    captured = []
    cli.register("capture", lambda args: captured.extend(args), "Test")
    cli.execCommand('capture "two words" value')
    assert captured == ["two words", "value"]


def test_cli_image_command_persists_catalog(tmp_path):
    cli = CLI()
    cli.mode = "chars"
    cli.register_mode_commands()
    cli.storage = JSONCatalogStorage(tmp_path / "catalog.json")

    character = Character("Noelle", 1000, 45)
    cli.characters.characters.append(character)

    cli.execCommand(
        f"image {character.id} https://example.com/noelle.png"
    )

    saved = json.loads(
        (tmp_path / "catalog.json").read_text(encoding="utf-8")
    )
    assert saved["characters"][0]["image_url"] == (
        "https://example.com/noelle.png"
    )


def test_create_command_autosaves_catalog(tmp_path, monkeypatch):
    cli = CLI()
    cli.mode = "chars"
    cli.register_mode_commands()
    cli.storage = JSONCatalogStorage(tmp_path / "catalog.json")

    answers = iter(["Traveler", "1200", "50"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(answers))

    cli.execCommand("create char")

    saved = json.loads(
        (tmp_path / "catalog.json").read_text(encoding="utf-8")
    )
    assert saved["characters"][0]["name"] == "Traveler"
