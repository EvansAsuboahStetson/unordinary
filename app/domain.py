from enum import StrEnum
from typing import Annotated, Literal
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

class AgeBand(StrEnum):
    PRESCHOOL='3-4'; EARLY='5-8'; LATER='9-12'; TEEN='13-17'; ADULT='adults'

class Suitability(BaseModel):
    model_config=ConfigDict(extra='forbid')
    age_bands: Annotated[list[AgeBand], Field(min_length=1,max_length=5)]
    prep_minutes: Annotated[int, Field(strict=True,ge=0,le=60)]
    seated: bool=False
    adaptation: Annotated[str,StringConstraints(strip_whitespace=True,max_length=300)]=''
    @model_validator(mode='after')
    def validate_details(self):
        if len(set(self.age_bands))!=len(self.age_bands):
            raise ValueError('Choose each age band once')
        if self.seated and len(self.adaptation)<8:
            raise ValueError('Describe how to adapt the activity for seated play')
        return self

Cover = Literal['auto', 'cup-kingdom', 'future-postcard', 'color-safari',
                'memory-minute', 'paper-city', 'sound-map', 'story-circle', 'secret-signal']


class Submission(BaseModel):
    cover: Cover = 'auto'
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
    suitability: Suitability | None = None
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
    source_token: Annotated[str, StringConstraints(min_length=64, max_length=64, pattern=r'^[a-f0-9]{64}$')] | None = None

class Discovery(BaseModel):
    model_config = ConfigDict(extra='forbid')
    players: Annotated[int, Field(ge=1, le=20)] = 3
    minutes: Annotated[int, Field(ge=5, le=120)] = 30
    setting: Setting = Setting.EITHER
    materials: Annotated[list[Material], Field(max_length=6)] = []
    mood: Mood | None = None
    category: Category | None = None
    age_band: AgeBand | None = None
    max_prep_minutes: Annotated[int, Field(strict=True,ge=0,le=60)] | None = None
    seated_only: bool = False

def matches(activity: dict, query: Discovery) -> bool:
    suitability=activity.get('suitability')
    if query.age_band is not None and (not suitability or query.age_band not in suitability['age_bands']): return False
    if query.max_prep_minutes is not None and (not suitability or suitability['prep_minutes']>query.max_prep_minutes): return False
    if query.seated_only and (not suitability or not suitability['seated']): return False
    return (activity['min_players'] <= query.players <= activity['max_players']
            and activity['minutes'] <= query.minutes
            and (query.setting == Setting.EITHER or activity['setting'] in (query.setting, Setting.EITHER))
            and set(activity['materials']).issubset(set(query.materials))
            and (query.mood is None or activity['mood'] == query.mood)
            and (query.category is None or activity['category'] == query.category))
