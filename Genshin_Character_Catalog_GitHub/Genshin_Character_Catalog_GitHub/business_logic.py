"""Business logic: API profile parsing and turn-based combat."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
from pathlib import Path
from typing import Any


def _ratio(value: float | int) -> float:
    number = float(value)
    return number / 100.0 if abs(number) > 1 else number


@dataclass
class CharacterProfile:
    slug: str
    name: str
    rarity: int | None = None
    element: str | None = None
    weapon: str | None = None
    nation: str | None = None
    affiliation: str | None = None
    title: str | None = None
    description: str = ""
    birthday: str | None = None
    constellation: str | None = None
    image_url: str | None = None
    skills: list[dict[str, Any]] = field(default_factory=list)
    passive_talents: list[dict[str, Any]] = field(default_factory=list)
    constellations: list[dict[str, Any]] = field(default_factory=list)
    raw_data: dict[str, Any] = field(default_factory=dict)


@dataclass
class CharacterViewModel:
    """Presentation-ready character data for a GUI or another UI."""
    identifier: str
    name: str
    subtitle: str
    rarity_label: str
    description: str
    image_url: str | None
    stats: dict[str, Any]
    skills: list[dict[str, Any]]

    @classmethod
    def from_profile(cls, profile: CharacterProfile) -> "CharacterViewModel":
        parts = [x for x in (profile.element, profile.weapon, profile.nation) if x]
        return cls(
            identifier=profile.slug,
            name=profile.name,
            subtitle=" • ".join(parts) if parts else "Character",
            rarity_label=f"{profile.rarity}-star" if profile.rarity else "Unknown rarity",
            description=profile.description,
            image_url=profile.image_url,
            stats={
                "rarity": profile.rarity,
                "element": profile.element,
                "weapon": profile.weapon,
                "nation": profile.nation,
                "affiliation": profile.affiliation,
                "birthday": profile.birthday,
                "constellation": profile.constellation,
            },
            skills=list(profile.skills),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class CharacterProfileParser:
    """Validates and normalizes a character JSON response from the API."""

    @staticmethod
    def _records(value: Any) -> list[dict[str, Any]]:
        return [dict(x) for x in value if isinstance(x, dict)] if isinstance(value, list) else []

    @staticmethod
    def parse_character_ids(payload: Any) -> list[str]:
        if not isinstance(payload, list) or not all(isinstance(x, str) and x.strip() for x in payload):
            raise ValueError("Character list must contain non-empty string IDs.")
        return payload

    def parse(self, payload: dict[str, Any] | str, slug: str | None = None) -> CharacterProfile:
        if isinstance(payload, str):
            payload = json.loads(payload)
        if not isinstance(payload, dict):
            raise ValueError("Character API response must be a JSON object.")
        name = payload.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Character API response has no valid name.")
        try:
            rarity = int(payload["rarity"]) if payload.get("rarity") is not None else None
        except (TypeError, ValueError):
            rarity = None
        images = payload.get("images")
        image_url = payload.get("image_url") or payload.get("image") or payload.get("icon")
        if not image_url and isinstance(images, dict):
            image_url = images.get("icon") or images.get("portrait") or images.get("card")
        if not isinstance(image_url, str):
            image_url = None
        return CharacterProfile(
            slug=str(slug or payload.get("slug") or name.lower().replace(" ", "-")),
            name=name.strip(),
            rarity=rarity,
            element=payload.get("vision") or payload.get("element"),
            weapon=payload.get("weapon"),
            nation=payload.get("nation"),
            affiliation=payload.get("affiliation"),
            title=payload.get("title"),
            description=str(payload.get("description") or ""),
            birthday=payload.get("birthday"),
            constellation=payload.get("constellation"),
            image_url=image_url,
            skills=self._records(payload.get("skillTalents") or payload.get("skills")),
            passive_talents=self._records(payload.get("passiveTalents")),
            constellations=self._records(payload.get("constellations")),
            raw_data=dict(payload),
        )

    def parse_json(self, raw_json: str, slug: str | None = None) -> CharacterProfile:
        return self.parse(raw_json, slug)


class GenshinCatalogService:
    """Coordinates API access, JSON parsing and GUI-ready models."""

    def __init__(self, api: Any, parser: CharacterProfileParser | None = None):
        self.api = api
        self.parser = parser or CharacterProfileParser()

    def list_slugs(self) -> list[str]:
        return self.parser.parse_character_ids(self.api.get_character_ids())

    def get_profile(self, slug: str) -> CharacterProfile:
        return self.parser.parse(self.api.get_character(slug), slug)

    def get_view_model(self, slug: str) -> CharacterViewModel:
        return CharacterViewModel.from_profile(self.get_profile(slug))

    def get_profiles(self, slugs: list[str] | None = None) -> list[CharacterProfile]:
        return [self.get_profile(x) for x in (slugs if slugs is not None else self.list_slugs())]


@dataclass
class GameConfig:
    round_timeline: float = 100.0
    base_heal: int = 20
    max_resistance: float = 0.90


@dataclass
class BattleCharacter:
    character_id: str
    name: str
    hp: int
    damage: float
    max_hp: int | None = None
    armor: float = 0.0
    resist: float = 0.0
    speed: float = 100.0
    resistance_penetration: float = 0.0
    damage_bonus: float = 0.0
    damage_reduction: float = 0.0

    def __post_init__(self):
        self.hp = int(self.hp)
        self.max_hp = int(self.max_hp if self.max_hp is not None else self.hp)
        self.damage = float(self.damage)
        self.armor = max(0.0, float(self.armor))
        self.speed = float(self.speed)
        if not self.character_id or not self.name.strip():
            raise ValueError("Battle character requires ID and name.")
        if self.max_hp <= 0 or self.hp < 0 or self.speed <= 0:
            raise ValueError("Invalid HP or speed.")
        self.hp = min(self.hp, self.max_hp)

    @classmethod
    def from_character(cls, character: Any) -> "BattleCharacter":
        hp = int(character.hp)
        return cls(
            character_id=str(character.id), name=character.name, hp=hp,
            max_hp=max(hp, int(getattr(character, "max_hp", hp))),
            damage=character.attack,
            armor=getattr(character, "armor", 0),
            resist=getattr(character, "resist", 0),
            speed=getattr(character, "speed", 100),
            resistance_penetration=getattr(character, "resistance_penetration", 0),
            damage_bonus=getattr(character, "damage_bonus", 0),
            damage_reduction=getattr(character, "damage_reduction", 0),
        )

    @classmethod
    def from_profile(cls, profile: CharacterProfile) -> "BattleCharacter":
        rarity = max(1, min(5, profile.rarity or 4))
        hp = 800 + rarity * 100
        return cls(
            character_id=profile.slug, name=profile.name, hp=hp, max_hp=hp,
            damage=40 + rarity * 10, armor=4 * rarity,
            resist=0.05 * rarity, speed=100 + 5 * (rarity - 1),
        )


class DamageCalculator:
    """Physical and magical formulas shared by all battle actions."""

    @staticmethod
    def _resistance(attacker: BattleCharacter, target: BattleCharacter, config: GameConfig) -> float:
        effective = max(0.0, _ratio(target.resist) - _ratio(attacker.resistance_penetration))
        return min(config.max_resistance, effective)

    @staticmethod
    def _apply(raw: float, attacker: BattleCharacter, target: BattleCharacter, config: GameConfig) -> int:
        reduction = min(0.90, max(0.0, _ratio(target.damage_reduction)))
        value = max(0.0, raw) * (1 - DamageCalculator._resistance(attacker, target, config))
        value *= 1 - reduction
        return max(0, int(round(value)))

    @staticmethod
    def physical(attacker: BattleCharacter, target: BattleCharacter, config: GameConfig | None = None) -> int:
        config = config or GameConfig()
        bonus = max(-0.90, _ratio(attacker.damage_bonus))
        after_armor = max(0.0, attacker.damage * (1 + bonus) - target.armor)
        return DamageCalculator._apply(after_armor, attacker, target, config)

    @staticmethod
    def magical(attacker: BattleCharacter, target: BattleCharacter, config: GameConfig | None = None, power: float | None = None) -> int:
        config = config or GameConfig()
        bonus = max(-0.90, _ratio(attacker.damage_bonus))
        base = attacker.damage if power is None else max(0.0, float(power))
        # Magical damage bypasses flat armor; resistance and penetration still apply.
        return DamageCalculator._apply(base * (1 + bonus), attacker, target, config)


@dataclass
class Turn:
    number: int
    schedule: list[dict[str, Any]]
    actions: list[dict[str, Any]] = field(default_factory=list)
    cursor: int = 0


class Game:
    """Turn-based game engine with speed scheduling, action history and JSON saves."""

    def __init__(self, characters: list[BattleCharacter] | None = None, config: GameConfig | None = None):
        self.characters = list(characters or [])
        self.config = config or GameConfig()
        self.turns: list[Turn] = []

    @property
    def active_turn(self) -> Turn | None:
        return self.turns[-1] if self.turns else None

    def find_character(self, identifier: str) -> BattleCharacter | None:
        for item in self.characters:
            if item.character_id == identifier or item.name.lower() == identifier.lower():
                return item
        return None

    def add_character(self, character: BattleCharacter) -> None:
        if self.find_character(character.character_id):
            raise ValueError(f"Character already exists: {character.character_id}")
        self.characters.append(character)

    def current_actor(self) -> BattleCharacter | None:
        turn = self.active_turn
        if turn is None:
            return None
        while turn.cursor < len(turn.schedule):
            unit = self.find_character(turn.schedule[turn.cursor]["character_id"])
            if unit is not None and unit.hp > 0:
                return unit
            turn.cursor += 1
        return None

    def start_round(self) -> Turn:
        if self.turns and self.current_actor() is not None:
            raise RuntimeError("Finish the current round before starting another.")
        alive = [x for x in self.characters if x.hp > 0]
        if len(alive) < 2:
            raise RuntimeError("At least two living characters are required.")
        schedule = []
        timeline = float(self.config.round_timeline)
        for unit in alive:
            action_count = max(1, int((unit.speed + 99.999999) // 100))
            for action_index in range(action_count):
                moment = action_index * timeline / unit.speed
                schedule.append({"character_id": unit.character_id, "time": round(moment, 6)})
        schedule.sort(key=lambda e: (
            e["time"],
            -self.find_character(e["character_id"]).speed,
            self.find_character(e["character_id"]).name.lower(),
        ))
        turn = Turn(len(self.turns) + 1, schedule)
        self.turns.append(turn)
        return turn

    def get_turn_order(self) -> list[str]:
        turn = self.active_turn
        if turn is None:
            return []
        return [
            unit.name for entry in turn.schedule[turn.cursor:]
            if (unit := self.find_character(entry["character_id"])) is not None and unit.hp > 0
        ]

    def perform_action(self, actor_id: str, target_id: str, action: str, amount: float | None = None) -> dict[str, Any]:
        turn = self.active_turn
        if turn is None:
            raise RuntimeError("Start a round first.")
        actor = self.current_actor()
        requested = self.find_character(actor_id)
        target = self.find_character(target_id)
        if actor is None:
            raise RuntimeError("Round complete. Start the next round.")
        if requested is None or requested.character_id != actor.character_id:
            raise ValueError(f"It is {actor.name}'s turn.")
        if target is None or target.hp <= 0:
            raise ValueError("Target not found or already defeated.")
        action = action.lower()
        before = target.hp
        if action == "attack":
            value = DamageCalculator.physical(actor, target, self.config)
            target.hp = max(0, target.hp - value)
        elif action in ("magic", "magical"):
            value = DamageCalculator.magical(actor, target, self.config, amount)
            target.hp = max(0, target.hp - value)
        elif action == "heal":
            requested_heal = self.config.base_heal if amount is None else max(0, int(amount))
            value = min(requested_heal, target.max_hp - target.hp)
            target.hp += value
        else:
            raise ValueError("Action must be attack, magic or heal.")
        record = {
            "actor_id": actor.character_id, "actor": actor.name,
            "target_id": target.character_id, "target": target.name,
            "action": action, "amount": value,
            "hp_before": before, "hp_after": target.hp,
            "timeline": turn.schedule[turn.cursor]["time"],
        }
        turn.actions.append(record)
        turn.cursor += 1
        return record

    def format_history(self) -> str:
        lines = []
        for turn in self.turns:
            lines.append(f"Round {turn.number}:")
            if not turn.actions:
                lines.append("  No actions.")
            for item in turn.actions:
                lines.append(
                    f"  {item['actor']} -> {item['target']}: {item['action']} "
                    f"{item['amount']}; HP {item['hp_before']}->{item['hp_after']}"
                )
        return "\n".join(lines) if lines else "Battle history is empty."

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": 1,
            "config": asdict(self.config),
            "characters": [asdict(x) for x in self.characters],
            "turns": [asdict(x) for x in self.turns],
        }

    def save(self, path: str | Path) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_suffix(path.suffix + ".tmp")
        temp.write_text(json.dumps(self.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
        temp.replace(path)
        return path

    @classmethod
    def load(cls, path: str | Path) -> "Game":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if data.get("version") != 1:
            raise ValueError("Unsupported game save version.")
        game = cls(
            [BattleCharacter(**x) for x in data.get("characters", [])],
            GameConfig(**data.get("config", {})),
        )
        game.turns = [
            Turn(x["number"], x.get("schedule", []), x.get("actions", []), x.get("cursor", 0))
            for x in data.get("turns", [])
        ]
        return game


class GameCommandStrategy:
    commands = (
        ("api-view", "api_view", "Build a UI-ready character ViewModel from API"),
        ("battle-start", "battle_start", "Start a turn-based battle"),
        ("battle-add", "battle_add_api", "Load a new character from API into battle"),
        ("battle-order", "battle_order", "Show the current round order"),
        ("battle-next", "battle_next", "Start the next round"),
        ("battle-act", "battle_act", "Perform attack, magic or heal"),
        ("battle-history", "battle_history", "Show battle history"),
        ("battle-save", "battle_save", "Save battle state"),
        ("battle-load", "battle_load", "Load battle state"),
    )

    def register(self, cli: Any) -> None:
        for name, handler_name, description in self.commands:
            cli.register(name, getattr(cli, handler_name), description)
