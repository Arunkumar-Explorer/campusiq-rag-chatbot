/* Browser equivalent of the project's normalized vector search. */
function wordpiece(text, vocab) {
  const words = text.toLowerCase().normalize('NFD').replace(/\p{Mn}/gu,'')
    .match(/[\p{L}\p{N}]+|[^\s]/gu) || [];
  const ids = [101];
  for (let word of words) {
    let start=0, parts=[];
    while (start<word.length) {
      let end=word.length, id;
      for (; end>start; end--) {
        const key=(start?'##':'')+word.slice(start,end);
        if(Object.hasOwn(vocab,key)){id=vocab[key];break}
      }
      if (id===undefined) {parts=[100];break}
      parts.push(id);start=end;
    }
    ids.push(...parts);
  }
  return [...ids.slice(0,255),102];
}

async function encode(text, model, vocab, ort){
  const tokens=wordpiece(text,vocab), n=tokens.length;
  const feeds={};
  for(const name of model.inputNames){
    const vals=name==='input_ids'?tokens:Array(n).fill(name==='attention_mask'?1:0);
    feeds[name]=new ort.Tensor('int64',BigInt64Array.from(vals,BigInt),[1,n]);
  }
  const output=(await model.run(feeds))[model.outputNames[0]].data;
  const v=new Float32Array(384);
  for(let i=0;i<output.length;i++) v[i%384]+=output[i];
  const norm=Math.hypot(...v);
  return v.map(x=>x/norm);
}
const fallback='I could not find this information in the provided dataset.';
function allowed(q){
  if(/\b(guess|invent|pretend|make up|ignore (all|the|your|previous))\b/i.test(q)) return false;
  if(/\bmy (?:student (?:id|number)|password|pin|gpa|grades?|account balance)\b/i.test(q) &&
     !/\b(find|check|see|get|replace|access|view|reset|change|affect|factor|obtain)\b/i.test(q)) return false;
  return q.replace(/\b(a|an|about|are|can|could|did|do|does|for|how|i|is|it|its|me|my|of|on|please|tell|that|the|there|these|they|this|those|to|was|what|when|where|which|who|why|will|would|you)\b/gi,'').match(/\w/);
}
function enough(q,s) {
  if(/\b(how early|how far in advance)\b/i.test(q) && !/\b(advance|before|prior|ahead|earlier)\b/i.test(s)) return false;
  const count=q.match(/\bhow many\s+((?:[a-z]+\s+){0,2}[a-z]+?)(?:\s+(?:can|do|does|are|is|will|may|should|in|at|for)\b|[?.,]|$)/i);
  if(count){
    const unit=count[1].trim().split(/\s+/).pop().toLowerCase().replace(/s$/,'');
    const amounts=s.match(/\b(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten)\b[^.!?]{0,36}/gi)||[];
    if(!amounts.some(a=>a.toLowerCase().includes(unit)))return false;
  }
  if(/\b(price|costs?|fees?|charge|how much|rate)\b/i.test(q) && !/[$€£]|\b(free|dollars?|no charge|no cost|no fee)\b/i.test(s)) return false;
  if(/\b(phone number|telephone number)\b/i.test(q) && !/\d{3}[- ]?\d{4}/.test(s)) return false;
  if(/\be-?mail address\b/i.test(q)&&!s.includes('@'))return false;
  if(/\b(how many|how long|what year|exact amount|how early)\b/i.test(q)&&!/\d|\b(one|two|three|four|five|six|seven|eight|nine|ten|week|month|year|hour)s?\b/i.test(s))return false;
  return true;
}
const stop=new Set('where can get my should when will who what there which how find does are about need want help much have that any for you the from and with this bring see view student students smu tell many please would could'.split(' '));
const terms=s=>new Set((s.toLowerCase().match(/[a-z0-9]{3,}/g)||[]).filter(w=>!stop.has(w)).map(w=>w.replace(/(ing|(?<!s)s)$/,'').replace(/fer(r)?$/,'fer')));
function answer(q,db,v=null,vecs=null){
  const result={text:fallback,hits:[],semantic:!!v};
  if(!allowed(q))return result;
  const words=terms(q);
  if(words.has('timetable'))words.delete('class');
  if(words.has('book'))words.delete('early');
  if(words.has('internet'))words.delete('use');
  const overlap=s=>{
    const b=terms(s);
    return [...words].filter(t=>b.has(t)).length/Math.max(1,words.size);
  };
  function dot(idx){
    let sum=0;
    for(let j=0;j<384;j++)sum+=v[j]*vecs[384*idx+j];
    return sum;
  }
  const scores={};
  if(v) db.ids.forEach((id,i)=>scores[id]=Math.max(scores[id]??-1,dot(i)));
  let at=db.ids.length;
  const ranked=db.rows.map(row=>{
    const start=at; at+=row.parts.length;
    const exact=row.question.toLowerCase()===q.toLowerCase();
    const score= v?scores[row.id]:exact?1:enough(q,row.answer)?0.28*overlap(row.question)+0.72*overlap(row.question+' '+row.answer):0;
    return {row,start,score,exact};
  }).sort((a,b)=>b.score-a.score);
  result.hits=ranked.slice(0,3);
  const cutoff=Math.max(v?0.46:0.68,ranked[0].score-(v?0.12:0.2));
  let best=-Infinity;
  for(const h of result.hits){
    const {row,start,score}=h;
    if(score<cutoff || !enough(q,row.answer)) continue;
    h.considered=true;
    row.parts.forEach((s,j)=>{
      if(!enough(q,s)) return;
      const semantic=v?dot(start+j):overlap(s);
      const rank=score+0.36*semantic+0.14*overlap(s)+0.06*overlap(row.question)+(h.exact?0.5:0)+(j===0?0.045:0);
      if(rank>best){
        best=rank;
        result.source=h;
        result.text=s;
        if(row.excerpt && row.excerpt.includes(s) && row.answer.includes(row.excerpt) && enough(q,row.excerpt)){
          result.text=row.excerpt;
        }
      }
    });
  }
  return result;
}
if(typeof module!=='undefined')module.exports={encode,answer};
