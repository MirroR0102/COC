"""规则引擎的可测入口。只转发 app.rules，不在这里掷骰或改等级。"""
import random

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.rules.combat import resolve_first_aid, resolve_maneuver, resolve_melee, resolve_shot, turn_order
from app.rules.creation import derive, roll_characteristics
from app.rules.dice import roll_bonus_penalty, roll_d100, select_bonus_penalty, skill_check
from app.rules.occupations import allocate_skills, list_occupations
from app.rules.sanity import resolve_insanity_insight, resolve_sanity

router = APIRouter()


class RollIn(BaseModel):
    seed: int | None = None
    bonus_dice: int = Field(default=0, ge=0)
    penalty_dice: int = Field(default=0, ge=0)
    queue: list[int] = Field(default_factory=list)


class CheckIn(BaseModel):
    value: int = Field(ge=0)
    roll: int | None = Field(default=None, ge=1, le=100)
    difficulty: str = "常规"
    bonus_dice: int = Field(default=0, ge=0)
    penalty_dice: int = Field(default=0, ge=0)
    ones: int | None = Field(default=None, ge=0, le=9)
    tens_dice: list[int] = Field(default_factory=list)


class DeriveIn(BaseModel):
    STR: int
    CON: int
    SIZ: int
    DEX: int
    APP: int
    INT: int
    POW: int
    EDU: int
    LUCK: int | None = None
    age: int | None = None


class CharacteristicsIn(BaseModel):
    seed: int | None = None
    luck_rolls: int = Field(default=1, ge=1, le=2)


class MeleeIn(BaseModel):
    attacker: dict
    defender: dict
    response: str
    attacker_roll: int | None = None
    defender_roll: int | None = None
    seed: int | None = None
    queue: list[int] = Field(default_factory=list)


class ManeuverIn(BaseModel):
    attacker: dict
    defender: dict
    response: str
    effect: str
    defender_effect: str | None = None
    attacker_roll: int | None = None
    defender_roll: int | None = None
    bonus_dice: int = Field(default=0, ge=0)
    penalty_dice: int = Field(default=0, ge=0)
    seed: int | None = None
    queue: list[int] = Field(default_factory=list)


class ShotIn(BaseModel):
    attacker: dict
    target: dict
    difficulty: str = "常规"
    roll: int | None = None
    seed: int | None = None
    queue: list[int] = Field(default_factory=list)


class AidIn(BaseModel):
    actor: dict
    target: dict
    roll: int | None = None
    seed: int | None = None


class OrderIn(BaseModel):
    combatants: list[dict]


class SanityIn(BaseModel):
    current: int = Field(ge=0)
    maximum: int = Field(default=99, ge=0)
    success: str
    failure: str
    roll: int | None = None
    auto: bool = False
    seed: int | None = None
    queue: list[int] = Field(default_factory=list)
    day_start: int | None = None
    lost_today: int = 0


class InsightIn(BaseModel):
    intelligence: int = Field(ge=0)
    roll: int | None = None
    auto: bool = False
    seed: int | None = None
    queue: list[int] = Field(default_factory=list)


class SkillsIn(BaseModel):
    occupation: str
    stats: dict
    choice: str | None = None
    occupation_points: dict = Field(default_factory=dict)
    interest_points: dict = Field(default_factory=dict)


@router.post("/rules/roll")
def roll_percentile(body: RollIn) -> dict:
    if body.bonus_dice or body.penalty_dice or body.queue:
        return _call(roll_bonus_penalty, body.bonus_dice, body.penalty_dice, _rng(body.seed), list(body.queue))
    return roll_d100(_rng(body.seed))


@router.post("/rules/check")
def check_skill(body: CheckIn) -> dict:
    if body.ones is not None or body.tens_dice:
        picked = _call(select_bonus_penalty, body.ones, body.tens_dice, body.bonus_dice, body.penalty_dice)
        checked = _call(skill_check, body.value, picked["roll"], body.difficulty)
        return {**checked, **picked}
    if body.roll is None:
        raise HTTPException(status_code=400, detail="检定需要出目，或个位与十位")
    checked = _call(skill_check, body.value, body.roll, body.difficulty)
    return checked


@router.post("/rules/derive")
def derive_sheet(body: DeriveIn) -> dict:
    stats = body.model_dump()
    age = stats.pop("age")
    if stats["LUCK"] is None:
        stats.pop("LUCK")
    return _call(derive, stats, age)


@router.post("/rules/characteristics")
def roll_sheet(body: CharacteristicsIn) -> dict:
    return _call(roll_characteristics, _rng(body.seed), luck_rolls=body.luck_rolls)


@router.get("/rules/occupations")
def occupations(source: str | None = None) -> dict:
    return {"occupations": list_occupations(source)}


@router.post("/rules/skills")
def skills(body: SkillsIn) -> dict:
    return _call(
        allocate_skills,
        body.occupation,
        body.stats,
        body.occupation_points,
        body.interest_points,
        body.choice,
    )


@router.post("/rules/combat/order")
def combat_order(body: OrderIn) -> dict:
    return {"order": turn_order(body.combatants)}


@router.post("/rules/combat/melee")
def combat_melee(body: MeleeIn) -> dict:
    return _call(
        resolve_melee,
        body.attacker,
        body.defender,
        body.response,
        body.attacker_roll,
        body.defender_roll,
        _rng(body.seed),
        list(body.queue),
    )


@router.post("/rules/combat/maneuver")
def combat_maneuver(body: ManeuverIn) -> dict:
    return _call(
        resolve_maneuver,
        body.attacker,
        body.defender,
        body.response,
        body.effect,
        body.attacker_roll,
        body.defender_roll,
        body.bonus_dice,
        body.penalty_dice,
        body.defender_effect,
        _rng(body.seed),
        list(body.queue),
    )


@router.post("/rules/combat/shot")
def combat_shot(body: ShotIn) -> dict:
    return _call(resolve_shot, body.attacker, body.target, body.difficulty, body.roll, _rng(body.seed), list(body.queue))


@router.post("/rules/combat/first-aid")
def combat_first_aid(body: AidIn) -> dict:
    return _call(resolve_first_aid, body.actor, body.target, body.roll, _rng(body.seed))


@router.post("/rules/sanity")
def sanity_check(body: SanityIn) -> dict:
    return _call(
        resolve_sanity,
        current=body.current,
        maximum=body.maximum,
        success=body.success,
        failure=body.failure,
        roll=body.roll,
        auto=body.auto,
        rng=_rng(body.seed),
        queue=list(body.queue),
        day_start=body.day_start,
        lost_today=body.lost_today,
    )


@router.post("/rules/sanity/insight")
def sanity_insight(body: InsightIn) -> dict:
    return _call(
        resolve_insanity_insight,
        body.intelligence,
        body.roll,
        _rng(body.seed),
        list(body.queue),
        auto=body.auto,
    )


def _rng(seed: int | None) -> random.Random:
    if seed is None:
        return random.Random()
    return random.Random(seed)


def _call(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
