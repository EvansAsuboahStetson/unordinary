// Mirror Phase 5.7's approved-contribution milestones for display only.
// The server remains the authority for event creation.
export function nextMilestone(count){
  return count<1?1:count<3?3:count<10?10:count<25?25:(Math.floor(count/25)+1)*25;
}
export function milestoneLabel(item){
  if(item.kind==='inspired')return 'First inspiration';
  if(item.kind==='legacy')return 'Earlier Homecoming';
  if(item.kind==='anniversary')return item.ordinal+'-year '+(item.legacy_start?'tracking ':'')+'anniversary';
  return ({3:'First Homecoming',10:'Second Homecoming',25:'Third Homecoming'})[item.reinventions]||item.reinventions+'-reinvention Homecoming';
}
export function calendarDate(seconds){
  return new Intl.DateTimeFormat(undefined,{month:'short',day:'numeric',year:'numeric'}).format(new Date(seconds*1000));
}
