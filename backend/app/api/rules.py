"""规则引擎的可测入口。只转发 app.rules，不在这里掷骰或改等级。"""
import random

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.rules.combat import empty_magazine, note_spent_round, resolve_autofire, resolve_first_aid, resolve_maneuver, resolve_melee, resolve_seek_cover, resolve_semiauto, resolve_shot, turn_order
from app.rules.encounter import advance_encounter, start_encounter
from app.rules.creation import derive, roll_characteristics
from app.rules.development import add_mark, eligible_for_mark, resolve_development_phase
from app.rules.background import apply_background_edit
from app.rules.economy import derive_economy, resolve_economy_review
from app.rules.habit_fear import apply_habit_cap, tick_habit_fear
from app.rules.luck_recover import resolve_luck_recover
from app.rules.mythos_tomes import resolve_learn_spell, resolve_tome_reference, resolve_tome_skim, resolve_tome_study
from app.rules.training import resolve_training
from app.rules.dice import roll_bonus_penalty, roll_d100, select_bonus_penalty, skill_check
from app.rules.foes import get_foe, list_foes, spawn_foe
from app.rules.occupations import allocate_skills, list_occupations
from app.rules.weapons import get_weapon, list_weapons, reload_magazine
from app.rules.insanity_treatment import resolve_indefinite_treatment_month
from app.rules.self_help import resolve_self_help
from app.rules.sanity import resolve_insanity_insight, resolve_mania_roll, resolve_phobia_roll, resolve_sanity
from app.rules.symptom_penalty import symptom_penalty_dice

router = APIRouter()


class RollIn(BaseModel):
    seed: int | None = None
    bonus_dice: int = Field(default=0, ge=0)
    penalty_dice: int = Field(default=0, ge=0)
    queue: list[int] = Field(default_factory=list)


class SymptomIn(BaseModel):
    """缺省全关。旧请求不带这些字段时，惩罚枚数与原来相同。"""

    phobias: list[dict] = Field(default_factory=list)
    manias: list[dict] = Field(default_factory=list)
    underlying_insanity: bool = False
    bout_rounds: int | None = None
    symptom: str | None = None
    facing_phobia_trigger: bool = False
    phobia_fight_or_flee: bool = False
    facing_mania_trigger: bool = False
    mania_immersed: bool = False


class CheckIn(SymptomIn):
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


class MeleeIn(SymptomIn):
    attacker: dict
    defender: dict
    response: str
    attacker_roll: int | None = None
    defender_roll: int | None = None
    bonus_dice: int = Field(default=0, ge=0)
    penalty_dice: int = Field(default=0, ge=0)
    defenses_used_this_round: int = Field(default=0, ge=0)
    defender_attacks_per_round: int = Field(default=1, ge=0)
    immune_outnumbered: bool = False
    seed: int | None = None
    queue: list[int] = Field(default_factory=list)


class ManeuverIn(SymptomIn):
    attacker: dict
    defender: dict
    response: str
    effect: str
    defender_effect: str | None = None
    attacker_roll: int | None = None
    defender_roll: int | None = None
    bonus_dice: int = Field(default=0, ge=0)
    penalty_dice: int = Field(default=0, ge=0)
    defenses_used_this_round: int = Field(default=0, ge=0)
    defender_attacks_per_round: int = Field(default=1, ge=0)
    immune_outnumbered: bool = False
    disadvantage_mode: str = "penalty_on_target"
    fall_feet: int | None = Field(default=None, ge=0)
    fall_surface: str | None = None
    drain_characteristic: str | None = None
    drain_formula: str | None = None
    drain_permanent: bool = True
    opposed_pow: bool = False
    attacker_pow_roll: int | None = None
    defender_pow_roll: int | None = None
    seed: int | None = None
    queue: list[int] = Field(default_factory=list)


class ShotIn(SymptomIn):
    attacker: dict
    target: dict
    difficulty: str = "常规"
    roll: int | None = None
    bonus_dice: int = Field(default=0, ge=0)
    penalty_dice: int = Field(default=0, ge=0)
    accumulated_penalty: int = Field(default=0, ge=0)
    half_hidden: bool = False
    magazine: int | None = Field(default=None, ge=0)
    malfunction: int | None = Field(default=None, ge=0, le=100)
    fault_kind: str | None = None
    seed: int | None = None
    queue: list[int] = Field(default_factory=list)


class SemiautoIn(SymptomIn):
    attacker: dict
    target: dict
    shots: int = Field(ge=1, le=3)
    rolls: list[int | None] | None = None
    difficulty: str = "常规"
    bonus_dice: int = Field(default=0, ge=0)
    penalty_dice: int = Field(default=0, ge=0)
    half_hidden: bool = False
    magazine: int | None = Field(default=None, ge=0)
    seed: int | None = None
    queue: list[int] = Field(default_factory=list)


class AutofireIn(SymptomIn):
    attacker: dict
    targets: list[dict]
    mode: str = "full_auto"
    difficulty: str = "常规"
    burst_size: int | None = None
    bullets_per_target: int | None = None
    magazine: int | None = Field(default=None, ge=0)
    malfunction: int | None = Field(default=None, ge=0, le=100)
    fault_kind: str | None = None
    rolls: list[int] | None = None
    bonus_dice: int = Field(default=0, ge=0)
    penalty_dice: int = Field(default=0, ge=0)
    seed: int | None = None
    queue: list[int] = Field(default_factory=list)


class SeekCoverIn(BaseModel):
    actor: dict
    roll: int | None = None
    attacks_per_round: int = Field(default=1, ge=1)
    already_attacked_this_round: bool = False
    seed: int | None = None
    queue: list[int] = Field(default_factory=list)


class AidIn(BaseModel):
    actor: dict
    target: dict
    roll: int | None = None
    seed: int | None = None


class OrderIn(BaseModel):
    combatants: list[dict]


class EncounterStartIn(BaseModel):
    combatants: list[dict]
    notes: str = ""
    foes: list[dict] | None = None


class EncounterNextIn(BaseModel):
    encounter: dict
    combatants: list[dict] | None = None


class FoeSpawnIn(BaseModel):
    id: str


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
    symptom_table: str = "vii"
    expand_tables: bool = False
    phobia_roll: int | None = None
    mania_roll: int | None = None
    phobia_entry: int | None = None
    mania_entry: int | None = None
    seed: int | None = None
    queue: list[int] = Field(default_factory=list)


class TreatmentIn(BaseModel):
    care: str
    current: int = Field(ge=0)
    maximum: int = Field(default=99, ge=0)
    treatment_roll: int | None = None
    asylum_threshold: int = 50
    psychoanalysis: int | None = None
    psychoanalysis_roll: int | None = None
    blocked_this_month: bool = False
    seed: int | None = None
    queue: list[int] = Field(default_factory=list)


class SelfHelpIn(BaseModel):
    anchor: str
    current: int = 0
    roll: int | None = None
    queue: list[int] = Field(default_factory=list)
    seed: int | None = None
    san_max: int = 99
    mythos: int | None = None
    use_key_connection: bool = False
    key_connection: str | None = None
    underlying: bool = False
    new_key_connection: str | None = None
    promote_to_key_connection: bool = False
    forbidden: bool = False
    auto: bool = False


class DevelopmentEntryIn(BaseModel):
    label: str
    value: int = 0
    marked: bool = False


class DevelopmentIn(BaseModel):
    entries: list[DevelopmentEntryIn] = Field(default_factory=list)
    rolls: list[int] | None = None
    queue: list[int] = Field(default_factory=list)
    seed: int | None = None
    san: int = 0
    san_max: int = 99


class TomeIn(BaseModel):
    tome: dict | None = None
    tome_id: str | None = None
    tomes: list[dict] = Field(default_factory=list)
    tome_study_active: str | None = None
    mythos: int = 0
    san: int = 0
    san_max: int | None = None
    language_value: int | None = None
    roll: int | None = None
    read_difficulty: str = "hard"
    skip_read_check: bool = False
    believer: bool = True
    abandon: bool = False
    study_pass: int | None = None
    extra_skill_marks: list[str] = Field(default_factory=list)
    skill_marks: list[str] = Field(default_factory=list)
    spell_name: str = ""
    spells: list[str] = Field(default_factory=list)
    intelligence: int | None = None
    weeks: int | None = None
    allow_any_spell: bool = False
    queue: list[int] = Field(default_factory=list)
    seed: int | None = None


class BackgroundIn(BaseModel):
    entries: list[dict] = Field(default_factory=list)
    key_connection: str | None = None
    key_connection_entry_id: str | None = None
    op: str
    entry_id: str | None = None
    category: str | None = None
    text: str = ""
    actor: str = "player"


class EconomyIn(BaseModel):
    credit: int
    cash: float | None = None
    assets: float | None = None
    outcome: str = "unchanged"
    era: str = "1920s"
    social_security: bool = False
    target_band: str | None = None
    queue: list[int] = Field(default_factory=list)
    seed: int | None = None


class LuckRecoverIn(BaseModel):
    luck: int
    roll: int | None = None
    queue: list[int] = Field(default_factory=list)
    seed: int | None = None


class HabitFearIn(BaseModel):
    entries: list[dict] = Field(default_factory=list)
    creature: str = ""
    cap: int | None = None
    loss: int = 0


class TrainingIn(BaseModel):
    skill_label: str
    skill_value: int = 0
    roll: int | None = None
    queue: list[int] = Field(default_factory=list)
    seed: int | None = None
    months: int = 4


class MarkIn(BaseModel):
    skill_label: str
    success: bool = False
    net_bonus: int = 0
    opposed_won: bool = True
    used_luck: bool = False
    marks: list[str] = Field(default_factory=list)


class SymptomRollIn(BaseModel):
    roll: int | None = None
    entry: int | None = None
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


def _symptom_penalty(body, kind: str) -> tuple[int, dict | None]:
    info = symptom_penalty_dice(
        phobias=body.phobias,
        manias=body.manias,
        underlying_insanity=body.underlying_insanity,
        bout_rounds=body.bout_rounds,
        symptom=body.symptom,
        facing_phobia_trigger=body.facing_phobia_trigger,
        phobia_fight_or_flee=body.phobia_fight_or_flee,
        facing_mania_trigger=body.facing_mania_trigger,
        mania_immersed=body.mania_immersed,
        kind=kind,
    )
    return body.penalty_dice + info["extra_penalty"], info if info["extra_penalty"] else None


def _annotate(result: dict, info: dict | None) -> dict:
    if not info:
        return result
    merged = dict(result)
    merged["symptom_penalty"] = info["symptom_penalty"]
    merged["symptom_penalty_reasons"] = list(info["reasons"])
    return merged


@router.post("/rules/check")
def check_skill(body: CheckIn) -> dict:
    penalty, info = _symptom_penalty(body, "skill")
    if body.ones is not None or body.tens_dice:
        picked = _call(select_bonus_penalty, body.ones, body.tens_dice, body.bonus_dice, penalty)
        checked = _call(skill_check, body.value, picked["roll"], body.difficulty)
        return _annotate({**checked, **picked}, info)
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


class ReloadIn(BaseModel):
    magazine: int | None = None
    capacity: int | None = None
    weapon_id: str | None = None
    load: str = "full"


@router.get("/rules/weapons")
def weapons(era: str | None = None) -> dict:
    return {"weapons": list_weapons(era)}


@router.post("/rules/weapons/reload")
def weapon_reload(body: ReloadIn) -> dict:
    """同一套装弹函数。这条不写会话。跑团页用 kind=reload。"""
    return _call(
        reload_magazine,
        body.magazine,
        weapon_id=body.weapon_id,
        capacity=body.capacity,
        load=body.load,
    )


@router.get("/rules/weapons/{weapon_id}")
def weapon(weapon_id: str) -> dict:
    try:
        return get_weapon(weapon_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/rules/foes")
def foes() -> dict:
    return {"foes": list_foes()}


@router.get("/rules/foes/{foe_id}")
def foe(foe_id: str) -> dict:
    try:
        return get_foe(foe_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/rules/foes/spawn")
def foe_spawn(body: FoeSpawnIn) -> dict:
    try:
        return spawn_foe(body.id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/rules/combat/order")
def combat_order(body: OrderIn) -> dict:
    return {"order": turn_order(body.combatants)}


@router.post("/rules/combat/encounter/start")
def encounter_start(body: EncounterStartIn) -> dict:
    return start_encounter(body.combatants, notes=body.notes, foes=body.foes)


@router.post("/rules/combat/encounter/next")
def encounter_next(body: EncounterNextIn) -> dict:
    return advance_encounter(body.encounter, body.combatants)


@router.post("/rules/combat/melee")
def combat_melee(body: MeleeIn) -> dict:
    penalty, info = _symptom_penalty(body, "melee")
    return _annotate(_call(
        resolve_melee,
        body.attacker,
        body.defender,
        body.response,
        body.attacker_roll,
        body.defender_roll,
        _rng(body.seed),
        list(body.queue),
        bonus_dice=body.bonus_dice,
        penalty_dice=penalty,
        defenses_used_this_round=body.defenses_used_this_round,
        defender_attacks_per_round=body.defender_attacks_per_round,
        immune_outnumbered=body.immune_outnumbered,
    ), info)


@router.post("/rules/combat/maneuver")
def combat_maneuver(body: ManeuverIn) -> dict:
    penalty, info = _symptom_penalty(body, "maneuver")
    return _annotate(_call(
        resolve_maneuver,
        body.attacker,
        body.defender,
        body.response,
        body.effect,
        body.attacker_roll,
        body.defender_roll,
        body.bonus_dice,
        penalty,
        body.defender_effect,
        _rng(body.seed),
        list(body.queue),
        defenses_used_this_round=body.defenses_used_this_round,
        defender_attacks_per_round=body.defender_attacks_per_round,
        immune_outnumbered=body.immune_outnumbered,
        disadvantage_mode=body.disadvantage_mode,
        fall_feet=body.fall_feet,
        fall_surface=body.fall_surface,
        drain_characteristic=body.drain_characteristic,
        drain_formula=body.drain_formula,
        drain_permanent=body.drain_permanent,
        opposed_pow=body.opposed_pow,
        attacker_pow_roll=body.attacker_pow_roll,
        defender_pow_roll=body.defender_pow_roll,
    ), info)


@router.post("/rules/combat/shot")
def combat_shot(body: ShotIn) -> dict:
    penalty, info = _symptom_penalty(body, "shot")
    if body.magazine == 0:
        return _annotate(empty_magazine(body.attacker, body.target), info)
    result = _call(
        resolve_shot,
        body.attacker,
        body.target,
        body.difficulty,
        body.roll,
        _rng(body.seed),
        list(body.queue),
        body.bonus_dice,
        penalty,
        body.accumulated_penalty,
        body.half_hidden,
        body.malfunction,
        body.fault_kind,
    )
    return _annotate(note_spent_round(result, body.magazine, 1), info)


@router.post("/rules/combat/semiauto")
def combat_semiauto(body: SemiautoIn) -> dict:
    penalty, info = _symptom_penalty(body, "semiauto")
    return _annotate(_call(
        resolve_semiauto,
        body.attacker,
        body.target,
        body.shots,
        rolls=body.rolls,
        difficulty=body.difficulty,
        bonus_dice=body.bonus_dice,
        penalty_dice=penalty,
        half_hidden=body.half_hidden,
        magazine=body.magazine,
        rng=_rng(body.seed),
        queue=list(body.queue),
    ), info)


@router.post("/rules/combat/autofire")
def combat_autofire(body: AutofireIn) -> dict:
    penalty, info = _symptom_penalty(body, "autofire")
    return _annotate(_call(
        resolve_autofire,
        body.attacker,
        body.targets,
        mode=body.mode,
        difficulty=body.difficulty,
        burst_size=body.burst_size,
        bullets_per_target=body.bullets_per_target,
        magazine=body.magazine,
        malfunction=body.malfunction,
        fault_kind=body.fault_kind,
        rolls=body.rolls,
        rng=_rng(body.seed),
        queue=list(body.queue),
        bonus_dice=body.bonus_dice,
        penalty_dice=penalty,
    ), info)


@router.post("/rules/combat/seek-cover")
def combat_seek_cover(body: SeekCoverIn) -> dict:
    return _call(
        resolve_seek_cover,
        body.actor,
        body.roll,
        _rng(body.seed),
        list(body.queue),
        attacks_per_round=body.attacks_per_round,
        already_attacked_this_round=body.already_attacked_this_round,
    )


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
        symptom_table=body.symptom_table,
        expand_tables=body.expand_tables,
        phobia_roll=body.phobia_roll,
        mania_roll=body.mania_roll,
        phobia_entry=body.phobia_entry,
        mania_entry=body.mania_entry,
    )


@router.post("/rules/sanity/treatment")
def sanity_treatment(body: TreatmentIn) -> dict:
    return _call(
        resolve_indefinite_treatment_month,
        care=body.care,
        current_san=body.current,
        maximum_san=body.maximum,
        treatment_roll=body.treatment_roll,
        asylum_threshold=body.asylum_threshold,
        psychoanalysis=body.psychoanalysis,
        psychoanalysis_roll=body.psychoanalysis_roll,
        blocked_this_month=body.blocked_this_month,
        rng=_rng(body.seed),
        queue=list(body.queue),
    )


@router.post("/rules/self-help")
def self_help(body: SelfHelpIn) -> dict:
    return _call(
        resolve_self_help,
        anchor=body.anchor,
        current_san=body.current,
        roll=body.roll,
        rng=_rng(body.seed),
        queue=list(body.queue),
        san_max=body.san_max,
        mythos=body.mythos,
        use_key_connection=body.use_key_connection,
        key_connection=body.key_connection,
        underlying=body.underlying,
        new_key_connection=body.new_key_connection,
        promote_to_key_connection=body.promote_to_key_connection,
        forbidden=body.forbidden,
        auto=body.auto,
    )


@router.post("/rules/tomes/skim")
def tome_skim(body: TomeIn) -> dict:
    return _call(
        resolve_tome_skim,
        tome=body.tome,
        tome_id=body.tome_id,
        tomes=body.tomes,
        tome_study_active=body.tome_study_active,
        mythos=body.mythos,
        san=body.san,
        san_max=body.san_max,
        language_value=body.language_value,
        roll=body.roll,
        read_difficulty=body.read_difficulty,
        skip_read_check=body.skip_read_check,
        believer=body.believer,
        abandon=body.abandon,
        rng=_rng(body.seed),
        queue=list(body.queue),
    )


@router.post("/rules/tomes/study")
def tome_study(body: TomeIn) -> dict:
    return _call(
        resolve_tome_study,
        tome=body.tome,
        tome_id=body.tome_id,
        tomes=body.tomes,
        tome_study_active=body.tome_study_active,
        mythos=body.mythos,
        san=body.san,
        san_max=body.san_max,
        believer=body.believer,
        abandon=body.abandon,
        study_pass=body.study_pass,
        extra_skill_marks=body.extra_skill_marks,
        skill_marks=body.skill_marks,
        rng=_rng(body.seed),
        queue=list(body.queue),
    )


@router.post("/rules/tomes/learn-spell")
def tome_learn(body: TomeIn) -> dict:
    return _call(
        resolve_learn_spell,
        tome=body.tome,
        tome_id=body.tome_id,
        tomes=body.tomes,
        tome_study_active=body.tome_study_active,
        spell_name=body.spell_name,
        spells=body.spells,
        intelligence=body.intelligence,
        roll=body.roll,
        weeks=body.weeks,
        allow_any_spell=body.allow_any_spell,
        san=body.san,
        san_max=body.san_max,
        mythos=body.mythos,
        abandon=body.abandon,
        rng=_rng(body.seed),
        queue=list(body.queue),
    )


@router.post("/rules/tomes/reference")
def tome_reference(body: TomeIn) -> dict:
    return _call(
        resolve_tome_reference,
        tome=body.tome,
        tome_id=body.tome_id,
        tomes=body.tomes,
        roll=body.roll,
        rng=_rng(body.seed),
        queue=list(body.queue),
    )


@router.post("/rules/background")
def background_edit(body: BackgroundIn) -> dict:
    return _call(
        apply_background_edit,
        entries=body.entries,
        key_connection=body.key_connection,
        key_connection_entry_id=body.key_connection_entry_id,
        op=body.op,
        entry_id=body.entry_id,
        category=body.category,
        text=body.text,
        actor=body.actor,
    )


@router.post("/rules/economy/derive")
def economy_derive(body: EconomyIn) -> dict:
    return _call(derive_economy, body.credit, body.era)


@router.post("/rules/economy/review")
def economy_review(body: EconomyIn) -> dict:
    return _call(
        resolve_economy_review,
        credit=body.credit,
        cash=body.cash,
        assets=body.assets,
        outcome=body.outcome,
        era=body.era,
        social_security=body.social_security,
        target_band=body.target_band or None,
        rng=_rng(body.seed),
        queue=list(body.queue),
    )


@router.post("/rules/luck-recover")
def luck_recover(body: LuckRecoverIn) -> dict:
    return _call(resolve_luck_recover, body.luck, body.roll, _rng(body.seed), list(body.queue))


@router.post("/rules/habit-fear/tick")
def habit_fear_tick(body: HabitFearIn) -> dict:
    return _call(tick_habit_fear, body.entries)


@router.post("/rules/habit-fear/record")
def habit_fear_record(body: HabitFearIn) -> dict:
    return _call(apply_habit_cap, body.entries, body.creature, body.loss, cap=body.cap)


@router.post("/rules/training")
def training(body: TrainingIn) -> dict:
    return _call(
        resolve_training,
        body.skill_label,
        body.skill_value,
        body.roll,
        _rng(body.seed),
        list(body.queue),
        months=body.months,
    )


@router.post("/rules/development")
def development_phase(body: DevelopmentIn) -> dict:
    return _call(
        resolve_development_phase,
        [item.model_dump() for item in body.entries],
        body.rolls,
        _rng(body.seed),
        list(body.queue),
        san=body.san,
        san_max=body.san_max,
    )


@router.post("/rules/development/mark")
def development_mark(body: MarkIn) -> dict:
    eligible = eligible_for_mark(
        body.skill_label,
        success=body.success,
        net_bonus=body.net_bonus,
        opposed_won=body.opposed_won,
        used_luck=body.used_luck,
    )
    marks = add_mark(list(body.marks), body.skill_label) if eligible else list(body.marks)
    return {"eligible": eligible, "marks": marks}


@router.post("/rules/sanity/phobia")
def sanity_phobia(body: SymptomRollIn) -> dict:
    return _call(resolve_phobia_roll, body.roll, body.entry, _rng(body.seed), list(body.queue))


@router.post("/rules/sanity/mania")
def sanity_mania(body: SymptomRollIn) -> dict:
    return _call(resolve_mania_roll, body.roll, body.entry, _rng(body.seed), list(body.queue))


def _rng(seed: int | None) -> random.Random:
    if seed is None:
        return random.Random()
    return random.Random(seed)


def _call(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
