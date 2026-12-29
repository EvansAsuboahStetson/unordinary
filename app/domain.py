from enum import StrEnum
from typing import Annotated
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

class Category(StrEnum):
    GAME='game'; ADVENTURE='adventure'; CREATIVE='creative'; TRADITION='tradition'
class Setting(StrEnum):
    INDOORS='indoors'; OUTDOORS='outdoors'; EITHER='either'
class Material(StrEnum):
    PAPER='paper'; CUPS='cups'; BALL='soft ball'; CHALK='chalk'; CARDBOARD='cardboard'; PENCILS='pencils'
class Mood(StrEnum):
    PLAYFUL='playful'; CREATIVE='creative'; ADVENTUROUS='adventurous'; CALM='calm'

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=80)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, min_length=12, max_length=400)]
Step = Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=220)]
Note = Annotated[str, StringConstraints(strip_whitespace=True, min_length=8, max_length=300)]

class Submission(BaseModel):
    model_config = ConfigDict(extra='forbid')
    title: Title
    description: Description
    category: Category
    setting: Setting
    mood: Mood
    minutes: Annotated[int, Field(strict=True, ge=5, le=120)]
    min_players: Annotated[int, Field(strict=True, ge=1, le=20)]
    max_players: Annotated[int, Field(strict=True, ge=1, le=20)]
    materials: Annotated[list[Material], Field(max_length=6)]
    steps: Annotated[list[Step], Field(min_length=2, max_length=8)]
    safety: Note
    @field_validator('materials')
    @classmethod
    def unique_materials(cls, value):
        if len(value)!=len(set(value)): raise ValueError('Materials must be unique')
        return value
    @model_validator(mode='after')
    def player_range(self):
        if self.min_players>self.max_players: raise ValueError('Minimum players cannot exceed maximum players')
        return self

class Remix(Submission):
    change_note: Note
    source_token: Annotated[str, StringConstraints(pattern=r'^[a-f0-9]{64}

class Discovery(BaseModel):
    model_config = ConfigDict(extra='forbid')
    players: Annotated[int, Field(ge=1, le=20)] = 3
    minutes: Annotated[int, Field(ge=5, le=120)] = 30
    setting: Setting = Setting.EITHER
    materials: Annotated[list[Material], Field(max_length=6)] = []
    mood: Mood | None = None
    category: Category | None = None

def matches(activity: dict, query: Discovery) -> bool:
    return (activity['min_players'] <= query.players <= activity['max_players']
            and activity['minutes'] <= query.minutes
            and (query.setting == Setting.EITHER or activity['setting'] in (query.setting, Setting.EITHER))
            and set(activity['materials']).issubset(set(query.materials))
            and (query.mood is None or activity['mood'] == query.mood)
            and (query.category is None or activity['category'] == query.category))
)] | None = None

class Discovery(BaseModel):
    model_config = ConfigDict(extra='forbid')
    players: Annotated[int, Field(ge=1, le=20)] = 3
    minutes: Annotated[int, Field(ge=5, le=120)] = 30
    setting: Setting = Setting.EITHER
    materials: Annotated[list[Material], Field(max_length=6)] = []
    mood: Mood | None = None
    category: Category | None = None

def matches(activity: dict, query: Discovery) -> bool:
    return (activity['min_players'] <= query.players <= activity['max_players']
            and activity['minutes'] <= query.minutes
            and (query.setting == Setting.EITHER or activity['setting'] in (query.setting, Setting.EITHER))
            and set(activity['materials']).issubset(set(query.materials))
            and (query.mood is None or activity['mood'] == query.mood)
            and (query.category is None or activity['category'] == query.category))
