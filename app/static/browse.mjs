import { invitationFor } from './invitations.mjs';
// Pure, deterministic catalog presentation. Never relax server filters.
const bands=['3-4','5-8','9-12','13-17','adults'];
const lower=[3,5,9,13],upper=[4,8,12,17];
export function compactAge(ages){
  if(!Array.isArray(ages)||!ages.length)return 'Age guidance unavailable';
  const selected=bands.map((b,i)=>ages.includes(b)?i:-1).filter(i=>i>=0);
  if(!selected.length)return 'Age guidance unavailable';
  if(selected.length===1&&selected[0]===4)return 'Adults';
  if(selected.every((x,i)=>i===0||x===selected[i-1]+1)){
    const start=selected[0],end=selected.at(-1);
    return 'Ages '+lower[start]+(end===4?'+':'–'+upper[end]);
  }
  return 'Ages '+selected.map(i=>i===4?'adults':lower[i]+'–'+upper[i]).join(', ');
}
export function directCountLabel(n){
  return Number.isInteger(n)&&n>0?n+' reinvention'+(n===1?'':'s'):'';
}
export function total(x){
  const prep=x.suitability?.prep_minutes;
  return Number.isFinite(prep)&&prep>=0?x.minutes+prep:Infinity;
}
function inCollection(x,collection){
  switch(collection){
    case 'quick':return total(x)<=10;
    case 'no-materials':return x.materials.length===0;
    case 'outdoors':return x.setting==='outdoors'||x.setting==='either';
    case 'calm':return x.mood==='calm';
    default:return true;
  }
}
function relevance(x,term){
  const title=x.title.toLowerCase();
  return !term?0:title===term?0:title.startsWith(term)?1:title.includes(term)?2:3;
}
export function browseItems(items,{category='',collection='',term='',sort='catalog',rank=new Map()}={}){
  term=term.trim().toLowerCase();
  const result=items.filter(x=>(!category||x.category===category)&&inCollection(x,collection)&&
    [x.title,x.description,invitationFor(x),...x.materials].some(value=>value.toLowerCase().includes(term)));
  // JS sort is stable; catalog order breaks otherwise equal scores.
  if(sort==='shortest')result.sort((a,b)=>total(a)===total(b)?0:total(a)-total(b));
  if(sort==='recent')result.sort((a,b)=>b.created_at.localeCompare(a.created_at)||a.id.localeCompare(b.id));
  if(sort==='best')result.sort((a,b)=>relevance(a,term)-relevance(b,term)||
    (rank.get(a.id)??Number.MAX_SAFE_INTEGER)-(rank.get(b.id)??Number.MAX_SAFE_INTEGER));
  return result;
}
