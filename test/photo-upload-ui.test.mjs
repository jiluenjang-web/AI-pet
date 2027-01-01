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
    render=()=>{renderResults();restoreSavedPreviews();}; updatePhotoControls=()=>{};schedulePhotoPoll=()=>{};notice=()=>{};
    session={pet_id:'pet',session_id:'session',session_version:1,species:'dog',photos:[],package:{image_results:[]}};config={labels:{eye:{},tongue:{}}};
    globalThis.choose=async(body,index=0)=>{const slot=slots.filter(s=>s.body===body)[index];if(slot.view)slot.view.value=index===0?'left':'right';slot.input.files=[new File(['synthetic'],'synthetic.png',{type:'image/png'})];await slot.input.listeners.change();};
    globalThis.restoreSavedPreviews=restoreSavedPreviews;globalThis.upload=upload;globalThis.slots=slots;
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

test('a single eye photo names the missing side before anything is sent',async()=>{
 const h=fixture();await h.context.choose('eye',0);
 assert.match(h.nodes.get('#eye-hint').textContent,/還缺右眼的照片/);assert.equal(h.nodes.get('#eye-hint').hidden,false);
 await assert.rejects(h.context.upload('eye'),/還缺右眼的照片/);assert.equal(h.pending.length,0);
 await h.context.choose('eye',1);assert.equal(h.nodes.get('#eye-hint').hidden,true);
 const both=h.context.upload('eye');h.finish();await both;
 await h.context.choose('eye',0);assert.equal(h.nodes.get('#eye-hint').hidden,true,'the saved other side counts');
 const one=h.context.upload('eye');assert.equal(h.pending.length,1);h.finish();await one;
});

test('a rejected new photo blocks analysis of the old one until the owner picks again or keeps the old one',async()=>{
 const h=fixture();await h.context.choose('tongue');const first=h.context.upload('tongue');h.finish();await first;
 const slot=h.context.slots.find(s=>s.body==='tongue');
 const pick=async file=>{slot.input.files=[file];await slot.input.listeners.change();};
 const shown=()=>slot.keep.hidden;
 assert.equal(shown(),true);
 await pick(new File(['x'],'貓.heic',{type:'image/heic'}));
 assert.match(slot.problem,/舌像照片」沒有換成功.*沿用原本的照片/);assert.equal(shown(),false);
 h.context.restoreSavedPreviews();assert.match(slot.selectionStatus.textContent,/沒有選用/,'a poll must not put the old photo back');
 await assert.rejects(h.context.upload('tongue'),/沒有換成功/);assert.equal(h.pending.length,0);
 slot.keep.focus=slot.choose.focus=()=>{};slot.keep.listeners.click();
 assert.equal(slot.problem,'');assert.match(slot.selectionStatus.textContent,/照片已保存/);
 const again=h.context.upload('tongue');assert.equal(h.pending[0].kind,'retry');h.finish();await again;
 await pick(new File([new Uint8Array(10*1024*1024+1)],'big.png',{type:'image/png'}));
 await assert.rejects(h.context.upload('tongue'),/沒有換成功/);
 await h.context.choose('tongue');assert.equal(slot.problem,'');
 const fresh=h.context.upload('tongue');assert.equal(h.pending[0].kind,'upload');h.finish();await fresh;
});

test('one rejected eye photo also stops the other new eye photo',async()=>{
 const h=fixture();await h.context.choose('eye',0);await h.context.choose('eye',1);const first=h.context.upload('eye');h.finish();await first;
 await h.context.choose('eye',1);const slot=h.context.slots[0];slot.input.files=[new File(['x'],'a.txt',{type:'text/plain'})];await slot.input.listeners.change();
 await assert.rejects(h.context.upload('eye'),/眼睛照片 1」沒有換成功/);assert.equal(h.pending.length,0);
});
