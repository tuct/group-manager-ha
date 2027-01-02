// example answers for the page Lights and switches
export function lampsMock({Q,states,entities,L,areaOf}){
const ago=d=>new Date(Date.now()-d*864e5-1e6).toISOString();
const use=(kind,name)=>({kind,key:name,name,url:"/x"});
const r=(entity_id,name,state,uses,x={})=>({entity_id,name,state,since:null,before:false,longer:false,keep:false,setting:false,problem:false,uses,area_id:areaOf(entity_id),device_id:null,device:null,protocol:null,proposals:[],...x});
const AGAIN=Q.get("story")==="again";let fixed=false;
const plug=()=>[...(fixed?[]:[r("switch.star","Star plug","gone",[use("group","Living room"),use("scene","Movie"),use("automation","Evening lights"),use("dashboard","Home")],{problem:true,area_id:"living",proposals:[{entity_id:"switch.star_2",reason:"name"}]})]),
...Object.keys(states).filter(e=>/^(light|switch)\./.test(e)&&!/group_|counter$|couch$/.test(e)).map(e=>r(e,L(e),"ok",[use("automation","Evening lights")],{protocol:"zigbee"}))];
const lights=()=>AGAIN?plug():[
r("light.reading_lamp","Window lamp","gone",[use("scene","Cozy evening"),use("scene","Dinner"),use("dashboard","Home")],{problem:true,area_id:"kitchen",proposals:[{entity_id:"light.window",reason:"name"}]}),
r("switch.star_2","Star plug","gone",[use("automation","Evening lights")],{problem:true,area_id:"living",proposals:[{entity_id:"switch.star",reason:"id"}]}),
r("light.old_strip","Old light strip","orphan",[],{problem:true,area_id:"living",protocol:"wled",since:ago(40)}),
r("light.attic","Attic lamp","unavailable",[],{problem:true,longer:true,before:true,since:ago(10),protocol:"zigbee",area_id:"living"}),
r("switch.xmas","Outdoor plug","unavailable",[use("automation","Patio on at sunset")],{problem:true,longer:true,since:ago(23),protocol:"zigbee",area_id:"patio"}),
r("light.desk_strip","Desk strip","unavailable",[use("group","Living room")],{since:ago(1),protocol:"wled",area_id:"living"}),
...Object.keys(states).filter(e=>/^(light|switch)\./.test(e)&&!/group_|counter$|couch$/.test(e)).map(e=>r(e,L(e),"ok",[use("automation","Evening lights")],{protocol:"zigbee"}))];
const about=(e,n)=>({entity_id:e,name:n||L(e)||e,area_id:areaOf(e),device:null,only:true});
const auto=(from,to)=>{const b={id:"evening",alias:"Evening lights",triggers:[{trigger:"device",type:"turned_on",device_id:"84323453af23c1d2e3f4a5b6c7d8e9f0",entity_id:"5b1f0c9d8e7a6b5c4d3e2f1a0b9c8d7e",domain:"light"}],actions:[{action:"light.turn_on",target:{entity_id:from}}]};
const a={...b,triggers:[{trigger:"state",entity_id:[to],to:"on"}],actions:[{action:"light.turn_on",target:{entity_id:to}}]};return{id:"automation:evening",kind:"automation",key:"evening",name:"Evening lights",url:"/x",manual:false,change:true,notes:[],before:b,after:a}};
const scene=(from,to)=>({id:"scene:cozy",kind:"scene",key:"cozy",name:"Cozy evening",url:"/x",manual:false,change:true,notes:[],before:{entities:{[from]:"on"}},after:{entities:to?{[to]:"on"}:{}}});
const hand=(o,n)=>[{kind:"bilresa",key:"w",name:"Kitchen wheel · CH 1",url:"/ikea-bilresa",manual:true,change:false,notes:[],steps:[{place:"target",old:o,new:n},{place:"hold_target",old:o,new:n}]},{kind:"tessera",key:"t",name:"Hall",url:"/x",manual:true,change:false,notes:[],steps:[{place:"Evening",old:o,new:n}]}];
return m=>{const t=m.type.replace("group_manager/","");if(t==="by_hand/check")return[["done","open"],["done"]];
if(t==="lights"||t==="lights/keep")return{lights:lights(),undo:AGAIN?[]:[{record:"r1",kind:"replace",title:"Shelf lamp"}],internal:AGAIN?0:3,rest:[]};
if(t!=="lights/change")return;
const[old,now]=m.entities||[];
if(AGAIN&&m.kind==="replace"){const how=m.how||"id";if(m.step==="start"){fixed=true;return{record:"r3",items:[]}}
if(m.step==="preview")return{old:{...about(old,"Star plug"),area_id:"living"},new:about(now),same:true,how,no_id:null,old_moves:null,parts:[{entity_id:"sensor.star_power",name:"Power",uses:[use("dashboard","Home")],options:[{entity_id:"sensor.star_power_2",name:"Power"}],to:"sensor.star_power_2"}],take:[],takes:[],groups:[],native:[],items:[],names:{}}}
if(m.step==="start")return{record:"r2",items:[auto(...m.entities),scene(...m.entities),...hand(...m.entities)]};if(m.step!=="preview")return{items:[],groups:[],deleted:[],names:{}};
if(m.kind==="readable")return{groups:[],items:[auto("light.shelf","light.shelf"),{...auto("light.dining","light.dining"),id:"automation:b",key:"b",name:"Cooking"}],names:{}};
if(m.kind==="swap")return{old:about(old),new:about(now),pairs:[[old,now],["sensor.fence_power","sensor.tree_power"],["sensor.fence_energy","sensor.tree_energy"]].map(([a,b])=>({one:about(a),two:about(b)})),alone:[],groups:[],native:[],items:[{...auto("light.fence","light.fence")}],names:{}};
if(m.kind==="remove")return{entities:m.entities.map(e=>{const x=lights().find(l=>l.entity_id===e);return{...about(e,x.name),state:x.state,deletes:x.state==="orphan"}}),groups:[{id:"own:l",source:"own",entry_id:"l",name:"Living room",before:["light.couch",old],after:["light.couch"]}],items:[scene(old)],left:[use("automation","Patio on at sunset")],names:{}};
const how=m.how||"places",n=lights().find(l=>l.entity_id===old)?.name||L(old);
return{old:{...about(old,n),area_id:"kitchen"},new:{...about(now),area_id:null},same:null,how,no_id:null,old_moves:null,parts:[{entity_id:"sensor.reading_lamp_power",name:"Power",uses:[use("dashboard","Home")],options:[{entity_id:"sensor.window_power",name:"Power"},{entity_id:"sensor.window_energy",name:"Energy"}],to:m.parts?.["sensor.reading_lamp_power"]??"sensor.window_power"}],take:m.take||["area","labels"],takes:[{what:"area",from:null,to:"kitchen"},{what:"labels",labels:["a"],icon:"mdi:lamp",aliases:[]}],
groups:[{id:"own:k",source:"own",entry_id:"k",name:"Kitchen",before:["light.counter",old],after:["light.counter",now]}],native:how==="places"?[{id:"deconz:c",name:"Counter",source:"deconz"}]:[],
items:how==="places"?[auto(old,now),scene(old,now),...hand(old,now)]:[],names:{}}}}
