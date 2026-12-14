'use strict';
const $=s=>document.querySelector(s);
const chat=$('#chat'), home=$('#home'), form=$('form'), input=$('input'), progress=$('#status');
let turn=0;
function element(tag,cls,text){
  const n=document.createElement(tag);
  n.className=cls; n.textContent=text;
  return n;
}
async function asset(path){
  const res=await fetch(path);
  if(!res.ok)throw new Error('Cannot load '+path);
  return res;
}
const data=asset('index.json').then(res=>res.json()).catch(()=>null);
async function setup(){
  const script=document.createElement('script');
  script.src='ort.wasm.min.js';
  const runtime=new Promise((resolve,reject)=>{script.onload=resolve;script.onerror=reject});
  document.head.append(script);
  const [vocab,buffer,weights]=await Promise.all([
    asset('vocab.json').then(res=>res.json()),asset('vectors.bin').then(res=>res.arrayBuffer()),
    asset('mini.onnx').then(res=>res.arrayBuffer()),runtime
  ]);
  ort.env.wasm.numThreads=1;
  ort.env.wasm.wasmPaths=new URL('./',location.href).href;
  const model=await ort.InferenceSession.create(new Uint8Array(weights),{executionProviders:['wasm']});
  return {model,vocab,vectors:new Float32Array(buffer)};
}
const engine=setup().catch(()=>null);
const faq=h=>'FAQ '+String(h.row.id).padStart(3,'0');
function show(r){
  const brand=$('header .brand').cloneNode(true);
  chat.append(brand,element('p','answer',r.text));
  if(r.source){
    const h=r.source, box=document.createElement('details');
    box.append(element('summary','','Source · '+faq(h)+'  /  '+h.score.toFixed(3)+(r.semantic?' similarity':' keyword score')),
      element('p','',h.row.question),element('p','',h.row.answer));
    chat.append(box);
  }
  const box=document.createElement('details');
  box.append(element('summary','','How the answer was found'));
  let explanation=r.semantic?'MiniLM compared your question with the saved FAQ vectors.':'Keyword search compared your words with the FAQs.';
  if(!r.hits.length)explanation='Ask a complete question about a public university topic.';
  else if(!r.source)explanation+=' The matches did not provide enough evidence to answer your question.';
  else explanation+=' The answer is quoted from the cited FAQ. Scores measure similarity, not certainty.';
  box.append(element('p','note',explanation));
  for(const h of r.hits){
    const decision=h===r.source?'Selected':h.considered?'Considered':'Filtered out';
    box.append(element('p','rank',faq(h)+' · '+h.score.toFixed(3)+' · '+decision+' — '+h.row.question));
  }
  chat.append(box);
}
function busy(value){
  input.disabled=value;
  $('form button').disabled=value;
  if(!value)progress.textContent='';
}
async function ask(text){
  const q=text.trim().replace(/\s+/g,' ');
  if(!q||input.disabled)return;
  const id=++turn;
  home.hidden=true;chat.hidden=false;
  input.value='';busy(true);
  const mark=element('div','ask',q);
  chat.append(mark);
  progress.textContent='Searching the university FAQ…';
  window.scrollTo(0,document.body.scrollHeight);
  const timer=setTimeout(()=>{if(id===turn)progress.textContent='Loading MiniLM for the first search…'},700);
  try{
    const db=await data;
    if(!db)throw Error('Data unavailable');
    let vector=null;
    const e=await Promise.race([engine,new Promise(resolve=>setTimeout(()=>resolve(null),12000))]);
    if(id!==turn)return;
    if(e)try{vector=await encode(q,e.model,e.vocab,ort)}catch{}
    if(id===turn)show(answer(q,db,vector,e?.vectors));
  }catch{
    if(id===turn)chat.append(element('p','answer','Cannot load the FAQ. Please refresh the page and try again.'));
  }finally{
    clearTimeout(timer);
    if(id===turn){
      busy(false);
      if(matchMedia('(min-width: 700px)').matches)input.focus({preventScroll:true});
      window.scrollTo(0,Math.min(document.body.scrollHeight,mark.getBoundingClientRect().top+window.scrollY-22));
    }
  }
}
form.onsubmit=e=>{e.preventDefault();ask(input.value)};
for(const button of document.querySelectorAll('#suggest button'))button.onclick=()=>ask(button.textContent);
$('#clear').onclick=()=>{
  turn++;busy(false);input.value='';
  chat.replaceChildren(chat.firstElementChild);
  chat.hidden=true;home.hidden=false;window.scrollTo(0,0);
};
$('#about').onclick=()=>$('dialog').showModal();
$('#close').onclick=()=>$('dialog').close();
