import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { runInNewContext } from 'node:vm';

const source=(await readFile(new URL('../public/app.js',import.meta.url),'utf8')).split('const adviceUI =')[0].replace(/^import .*;\r?\n/gm,'');
function fixture() {
  const imageRequests=[],pending=[],nodes=new Map();let counter=0;
  let saved={pet_id:'pet',session_id:'session',session_version:1,species:'dog',photos:[],package:{image_results:[]}};
  class Element {
    constructor(tag){this.tag=tag;this.children=[];this.listeners={};this.value='';this.dataset={};this.files=[];this.attributes={};}
    append(...items){this.children.push(...items);}
    replaceChildren(...items){this.children=items;}
    setAttribute(k,v){this.attributes[k]=v;}
    addEventListener(k,v){this.listeners[k]=v;}
    set src(value){this._src=value;if(value.startsWith('/api/'))imageRequests.push({url:value,exists:saved.photos.some(p=>value.endsWith('/'+p.image_id))});}
    async decode(){}
  }
  const document={createElement:tag=>new Element(tag),querySelector:selector=>{if(!nodes.has(selector))nodes.set(selector,new Element('div'));return nodes.get(selector);}};
  const context={document,File,FormData,console,setTimeout:()=>1,clearTimeout(){},crypto:{randomUUID:()=>`local-${++counter}`},URL:{createObjectURL:()=>`blob:preview-${counter}`,revokeObjectURL(){}},
    async fetch(path,options){
      if(options?.method==='POST')return new Promise(resolve=>{
        if(typeof options.body==='string'){
          const imageId=path.split('/').at(-2),photo=saved.photos.find(p=>p.image_id===imageId);
          pending.push({resolve,kind:'retry',path,metadata:{body_part:photo.body_part,images:[{image_id:imageId,...(photo.body_part==='eye'?{view:photo.view}:{})}]},mode:JSON.parse(options.body).mode});
        }else pending.push({resolve,kind:'upload',metadata:JSON.parse(options.body.get('metadata')),mode:options.body.get('mode')});
      });
      return {ok:true,json:async()=>saved};
    },
  };
  runInNewContext(source+`
    render=()=>{renderResults();restoreSavedPreviews();}; updatePhotoControls=()=>{};schedulePhotoPoll=()=>{};globalThis.notices=[];notice=(...args)=>notices.push(args);
    session={pet_id:'pet',session_id:'session',session_version:1,species:'dog',photos:[],package:{image_results:[]}};config={labels:{eye:{},tongue:{}}};
    globalThis.choose=async(body,index=0)=>{const slot=slots.filter(s=>s.body===body)[index];if(slot.view)slot.view.value=index===0?'left':'right';slot.input.files=[new File(['synthetic'],'synthetic.png',{type:'image/png'})];await slot.input.listeners.change();};
    globalThis.upload=upload;globalThis.slots=slots;
    globalThis.selectMode=mode=>{document.querySelector('#mode').value=mode;document.querySelector('#mode').listeners.change();};
  `,context);
  function finish(success=true,resultStatus='ok'){for(const work of pending.splice(0)){
    if(success){const photos=work.metadata.images.map(d=>({...d,body_part:work.metadata.body_part,is_analyzing:false,last_error:null,result:{...d,meta:{source:'mock'},status:resultStatus,observations:null,retake_instructions:[]}}));saved={...saved,session_version:saved.session_version+1,photos:[...saved.photos.filter(p=>!photos.some(x=>x.image_id===p.image_id)),...photos]};}
    work.resolve({ok:success,status:success?200:500,json:async()=>success?saved:{error:{code:'test_upload_failed',message:'upload failed'}}});
  }}
  return {context,imageRequests,finish,pending,nodes};
}

test('selecting and uploading both eyes and tongue never reads unregistered originals; saved UI retains explicit photo state',async()=>{
 const h=fixture();await h.context.choose('eye',0);await h.context.choose('eye',1);await h.context.choose('tongue');
 const eye=h.context.upload('eye'),tongue=h.context.upload('tongue');
 assert.equal(h.imageRequests.length,0,'local preview must not request original before upload');
 h.finish();await Promise.all([eye,tongue]);
 assert.equal(h.imageRequests.some(x=>!x.exists),false);
 for(const slot of h.context.slots){assert.equal(slot.input.hidden,true);assert.equal(slot.input.value,'');assert.equal(slot.choose.textContent,'更換照片');assert.match(slot.selectionStatus.textContent,/照片已保存/);assert.ok(slot.savedImageId);}
});

test('failed upload keeps the selected file and does not pretend it was saved',async()=>{
 const h=fixture();await h.context.choose('tongue');const upload=h.context.upload('tongue');h.finish(false);await upload;
 const slot=h.context.slots.find(s=>s.body==='tongue');assert.ok(slot.file);assert.equal(slot.ready,true);assert.match(slot.selectionStatus.textContent,/尚未儲存至伺服器/);assert.equal(h.imageRequests.length,0);
});


test('choosing Groq sends the selected mode and shows Groq as the photo recipient while hiding demo controls',async()=>{
 const h=fixture();h.context.selectMode('groq');await h.context.choose('tongue');const upload=h.context.upload('tongue');
 assert.equal(h.pending[0].mode,'groq');assert.match(h.nodes.get('#mode-hint').textContent,/Groq/);
 assert.equal(h.context.slots.every(s=>s.demoLabel.hidden),true);h.finish();await upload;
 h.context.selectMode('live');assert.match(h.nodes.get('#mode-hint').textContent,/Google Gemini/);
 h.context.selectMode('mock');assert.equal(h.context.slots.every(s=>!s.demoLabel.hidden),true);
});


test('top analyze button reuses a saved retake photo with the newly selected provider without choosing another file',async()=>{
 const h=fixture();h.context.selectMode('groq');await h.context.choose('tongue');const first=h.context.upload('tongue');h.finish(true,'retake_required');await first;
 assert.equal(h.context.slots.find(s=>s.body==='tongue').file,null);
 h.context.selectMode('live');const rerun=h.context.upload('tongue');assert.equal(h.pending[0].kind,'retry');assert.equal(h.pending[0].mode,'live');assert.match(h.pending[0].path,/\/images\/local-1\/analyze$/);
 h.finish();await rerun;assert.equal(h.pending.length,0);
});

test('top eye analyze reuses both saved eyes once each and binds provider at click time',async()=>{
 const h=fixture();await h.context.choose('eye',0);await h.context.choose('eye',1);const first=h.context.upload('eye');h.finish();await first;
 h.context.selectMode('groq');const retry=h.context.upload('eye');assert.equal(h.pending[0].mode,'groq');assert.equal(h.pending[0].metadata.images[0].image_id,'local-1');
 h.context.selectMode('live');h.finish();
 for(let n=0;n<20&&!h.pending.length;n++)await new Promise(r=>setImmediate(r));
 assert.equal(h.pending.length,1);assert.equal(h.pending[0].mode,'groq');assert.equal(h.pending[0].metadata.images[0].image_id,'local-2');h.finish();await retry;
});

test('sending only one eye first says in plain words which eye is missing and uploads nothing',async()=>{
 const h=fixture();await h.context.choose('eye',0);
 await assert.rejects(h.context.upload('eye'),{message:'眼睛需要左右各一張，還缺右眼照片。'});assert.equal(h.pending.length,0);
 await h.context.choose('eye',1);const both=h.context.upload('eye');h.finish();await both;
 await h.context.choose('eye',0);const single=h.context.upload('eye');assert.equal(h.pending.length,1,'one eye can be replaced once both are saved');h.finish();await single;
});

test('a photo that cannot be used says so beside its button and in the notice instead of reporting success',async()=>{
 for(const [status,words] of [['retake_required',/舌頭照片需要重拍/],['unable_to_assess',/舌頭照片看不清楚/],['processing_failed',/舌頭照片辨識失敗/]]){
  const h=fixture();await h.context.choose('tongue');const upload=h.context.upload('tongue');h.finish(true,status);await upload;
  const slot=h.context.slots.find(s=>s.body==='tongue');assert.match(slot.selectionStatus.textContent,words);assert.equal(slot.selectionStatus.className,'photo-error');
  const [text,error]=h.context.notices.at(-1);assert.match(text,words);assert.equal(error,true);
 }
});
