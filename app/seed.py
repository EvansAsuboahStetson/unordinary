# Fictional, editorial starter activities, not reported community submissions.
def item(id, title, description, category, setting, mood, minutes, low, high, materials, steps, safety, parent=None, change_note=None):
    return dict(id=id,title=title,description=description,category=category,setting=setting,mood=mood,minutes=minutes,min_players=low,max_players=high,materials=materials,steps=steps,safety=safety,parent_id=parent,change_note=change_note)

SEEDS = [
 item('cup-kingdom','Cup Kingdom','Build a tiny kingdom, then take turns gently rolling a ball to topple its towers.','game','either','playful',15,2,6,['cups','soft ball'],['Arrange three empty plastic cups on a clear floor.','Mark a starting spot a few steps away.','Take turns gently rolling the soft ball toward the cups.','Reset the towers and invent a new arrangement together.'],'Use a soft ball, clear the floor and keep throws low. An adult should supervise.'),
 item('seated-kingdom','Seated Kingdom','A tabletop variation of Cup Kingdom, designed for shared seated play.','game','indoors','playful',10,2,6,['cups','soft ball'],['Place empty cups on a stable table.','Sit comfortably around the table.','Gently roll a soft ball toward the cups, one person at a time.','Rebuild the towers together after each turn.'],'Use a stable table, soft ball and an adult nearby; adapt reach and distance.','cup-kingdom','Moved the towers to a table for seated play.'),
 item('invisible-restaurant','The Invisible Restaurant','Open an imaginary restaurant where the menu is limited only by your imagination.','creative','indoors','creative',20,2,8,[],['Choose a chef, a guest and a host; combine roles for two players.','Invent three imaginary meals and describe their ingredients.','Take turns ordering and pretending to serve meals.','Swap roles and invent a new restaurant theme.'],'Pretend only; no cooking, hot objects or real food preparation required.'),
 item('color-safari','Color Safari','Look at familiar surroundings with fresh eyes and find a rainbow hiding in plain sight.','adventure','either','adventurous',15,1,8,[],['Pick five colors to look for together.','Search in an approved, familiar area.','Point out an object of each color without collecting anything.','Invent a name for your favorite discovery.'],'Stay within adult-approved boundaries. Do not approach strangers, roads or private property.'),
 item('story-circle','The Story Circle','Create an absurd story together, one surprising sentence at a time.','game','either','playful',10,2,10,[],['Choose a friendly imaginary character.','Each player adds one sentence to the story.','Give the character an unexpected but harmless problem.','Finish with an ending everyone helps invent.'],'Keep stories kind and fictional; anyone can pass their turn.'),
 item('paper-city','Pocket City','Design a tiny imaginary town with a paper map and a place for everyone.','creative','indoors','creative',25,1,6,['paper','pencils'],['Draw a road, a park and three buildings on paper.','Invent a place that makes the town welcoming.','Take turns adding one new location.','Name the town and describe a day there.'],'Use ordinary drawing supplies and avoid sharing real home addresses or names.'),
 item('quiet-gallery','The Quiet Gallery','Notice small everyday treasures and give each an imaginative museum label.','adventure','indoors','calm',10,1,6,[],['Choose three safe everyday objects in your home.','Observe a detail you had never noticed before.','Make up a museum title for each object.','Share the tiny exhibition with your group.'],'Use only objects an adult has approved; do not move fragile or heavy items.'),
 item('memory-minute','Memory Minute','Create a small tradition of remembering something good from the day.','tradition','either','calm',5,1,10,[],['Choose a comfortable place to sit.','Think of one small moment you enjoyed today.','Share it if you want, or keep it to yourself.','Choose a time to try the tradition again.'],'Sharing is optional; never pressure someone to disclose private experiences.'),
 item('cardboard-world','Cardboard Worlds','Turn plain cardboard into a miniature imaginary landscape.','creative','indoors','creative',30,1,6,['cardboard','pencils'],['Choose clean, flat pieces of cardboard.','Draw a landscape with paths and buildings.','Arrange the pieces on a table.','Tell a story about the people or creatures who live there.'],'Use pre-cut cardboard; no blades, sharp tools or hot glue needed.'),
]

# Provisional editorial guidance, deliberately separate from immutable seed text.
# Each age band is a suggestion for adult-supervised participation, not a safety certificate.
def guidance(ages,prep,seated,adaptation):
    return dict(age_bands=ages,prep_minutes=prep,seated=seated,adaptation=adaptation)

_FAMILY=['5-8','9-12','13-17','adults']
EDITORIAL_SUITABILITY={
    'cup-kingdom':guidance(_FAMILY,3,False,'Shorten the rolling distance and use fewer cups. For seated play, choose Seated Kingdom instead.'),
    'seated-kingdom':guidance(_FAMILY,3,True,'Use a stable table at a comfortable height and place cups within a comfortable reach.'),
    'invisible-restaurant':guidance(_FAMILY,0,True,'Play around a table; use gestures or short descriptions instead of speaking if preferred.'),
    'color-safari':guidance(_FAMILY,0,False,'Use a familiar adult-approved area; shorten the search and describe patterns as well as colors.'),
    'story-circle':guidance(_FAMILY,0,True,'Stay seated and allow players to pass, gesture or offer a single word.'),
    'paper-city':guidance(_FAMILY,3,True,'Use a reachable work surface; a partner can draw or write dictated ideas.'),
    'quiet-gallery':guidance(_FAMILY,0,True,'An adult can bring approved objects to the table rather than asking players to move around.'),
    'memory-minute':guidance(['3-4',*_FAMILY],0,True,'Sit comfortably; use a word, gesture or drawing, and allow everyone to pass.'),
    'cardboard-world':guidance(_FAMILY,5,True,'An adult prepares flat pre-cut cardboard; arrange it on an accessible table.')
}


# Phase 2.5: additional locally authored editorial roots. Preserve the nine
# original payloads and their provenance; suitability remains separate.
from pathlib import Path
import json

_expansion = json.loads(Path(__file__).with_name('catalog_expansion.json').read_text(encoding='utf-8'))
for _entry in _expansion:
    _seed = {k:v for k,v in _entry.items() if k != 'suitability'}
    if _seed['id'] in EDITORIAL_SUITABILITY:
        raise ValueError('Duplicate editorial catalog ID')
    SEEDS.append(_seed)
    EDITORIAL_SUITABILITY[_seed['id']] = _entry['suitability']
del _expansion, _entry, _seed
