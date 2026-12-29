import test from 'node:test';
import assert from 'node:assert/strict';
import { browseItems, compactAge, directCountLabel } from '../app/static/browse.mjs';

const sample=(id,extra={})=>({id,title:id,description:'A friendly game',category:'game',setting:'either',mood:'playful',minutes:5,materials:[],created_at:'2026-01-01T00:00:00Z',suitability:{age_bands:['5-8','9-12'],prep_minutes:0,seated:true},...extra});
const items=[sample('alpha'),sample('beta',{minutes:8,suitability:{prep_minutes:4,age_bands:['5-8']}}),sample('gamma',{category:'creative',mood:'calm',materials:['paper']}),sample('unknown',{suitability:null}),sample('outside',{setting:'outdoors',created_at:'2026-02-01T00:00:00Z'})];
const ids=x=>x.map(a=>a.id);

test('quick collections intersect existing filters and never assume preparation',()=>{
  assert.deepEqual(ids(browseItems(items,{collection:'quick'})),['alpha','gamma','outside']);
  assert.deepEqual(ids(browseItems(items,{collection:'no-materials',category:'game',term:'alpha'})),['alpha']);
  assert.deepEqual(ids(browseItems(items,{collection:'calm',category:'game'})),[]);
  assert.deepEqual(ids(browseItems(items,{collection:'outdoors'})),['alpha','beta','gamma','unknown','outside']);
  assert.deepEqual(ids(browseItems(items.filter(x=>x.id==='gamma'),{collection:'no-materials'})),[]);
});
test('sorts without mutating input or inventing relevance',()=>{
  assert.deepEqual(ids(browseItems(items,{sort:'shortest'})),['alpha','gamma','outside','beta','unknown']);
  assert.equal(browseItems(items,{sort:'recent'})[0].id,'outside');
  assert.deepEqual(ids(browseItems(items,{sort:'best',rank:new Map([['beta',0],['alpha',1]])})).slice(0,2),['beta','alpha']);
  assert.deepEqual(ids(items),['alpha','beta','gamma','unknown','outside']);
});
test('age labels are truthful for contiguous and noncontiguous bands',()=>{
  assert.equal(compactAge(['5-8','9-12','13-17','adults']),'Ages 5+');
  assert.equal(compactAge(['5-8','9-12']),'Ages 5–12');
  assert.equal(compactAge(['3-4','9-12','adults']),'Ages 3–4, 9–12, adults');
  assert.equal(compactAge(['adults']),'Adults');
  assert.equal(compactAge([]),'Age guidance unavailable');
  assert.equal(directCountLabel(0),'');
  assert.equal(directCountLabel(1),'1 reinvention');
  assert.equal(directCountLabel(3),'3 reinventions');
});

import { invitationFor } from '../app/static/invitations.mjs';
test('editorial copy is searchable alongside instructions and never assigned by title', () => {
  const seed = {id:'shadow-safari',title:'Shadow Safari',description:'Look at familiar surfaces.',materials:[]};
  const remix = {...seed,id:'custom',description:'Use the garden wall.'};
  assert.match(invitationFor(seed), /creatures/);
  assert.equal(invitationFor(remix), remix.description);
  for (const term of ['creatures','surfaces']) {
    assert.deepEqual(browseItems([seed,remix],{term}),[seed]);
  }
});
