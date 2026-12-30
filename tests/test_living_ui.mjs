import test from 'node:test';
import assert from 'node:assert/strict';
import {nextMilestone,milestoneLabel} from '../app/static/living-ui.mjs';

test('next milestone follows the server celebration schedule',()=>{
  for(const [n,target] of [[0,1],[1,3],[2,3],[3,10],[9,10],[10,25],[12,25],[24,25],[25,50],[49,50],[50,75],[100,125]]){
    assert.equal(nextMilestone(n),target);
  }
});
test('milestone labels distinguish inspiration, historical and anniversary events',()=>{
  assert.equal(milestoneLabel({kind:'inspired'}),'First inspiration');
  assert.equal(milestoneLabel({kind:'milestone',reinventions:3}),'First Homecoming');
  assert.equal(milestoneLabel({kind:'milestone',reinventions:10}),'Second Homecoming');
  assert.equal(milestoneLabel({kind:'milestone',reinventions:25}),'Third Homecoming');
  assert.equal(milestoneLabel({kind:'milestone',reinventions:50}),'50-reinvention Homecoming');
  assert.equal(milestoneLabel({kind:'anniversary',ordinal:1,legacy_start:true}),'1-year tracking anniversary');
  assert.equal(milestoneLabel({kind:'legacy'}),'Earlier Homecoming');
});
