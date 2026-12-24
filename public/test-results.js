const el=(tag,text)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;return n;};
const findings=[['observed','有觀察到'],['not_observed','可判讀範圍未見'],['unknown','無法判讀']];
const regions=[['tip','舌尖'],['body','舌體中段'],['root','舌根'],['unknown','位置不確定']];
export function createTestResultEditor({getLabels,onSave,onRestore}) {
  const dialog=el('dialog');dialog.className='test-result-editor';document.body.append(dialog);
  function close(){dialog.close();}
  return {open(photo,sessionVersion){
    dialog.replaceChildren();const form=el('form');form.addEventListener('submit',e=>e.preventDefault());
    const title=el('h2','測試：手動修改判讀');dialog.setAttribute('aria-label',title.textContent);
    form.append(title,el('p','人工設定會重新計算補充問題，並標示為人工測試結果；原模型結果會保留，可還原。'));
    const statusLabel=el('label','判讀狀態'),status=el('select');status.setAttribute('aria-label','測試判讀狀態');
    for(const [value,label]of[['ok','可判讀'],['retake_required','需要重拍（模擬模糊）'],['unable_to_assess','無法判讀'],['processing_failed','辨識失敗']]){const option=el('option',label);option.value=value;status.append(option);}status.value=photo.result.status;statusLabel.append(status);form.append(statusLabel);
    const tongue=photo.body_part==='tongue',visible=[],rows=[];
    if(tongue){const group=el('fieldset');group.append(el('legend','照片可見範圍'));
      for(const[value,label]of regions){const holder=el('label'),input=el('input');input.type='checkbox';input.checked=(photo.result.image_quality?.visible_regions??['tip','body']).includes(value);holder.append(input,el('span',label));group.append(holder);visible.push({value,input});}form.append(group);
    }
    const observationFields=el('fieldset');observationFields.append(el('legend','外觀特徵（可判讀時使用）'));
    for(const[key,label]of Object.entries(getLabels(photo.body_part))){
      const row=el('div');row.className='test-feature-row';const name=el('label',label),select=el('select');select.setAttribute('aria-label',`測試${label}`);
      for(const[value,text]of findings){const option=el('option',text);option.value=value;select.append(option);}
      const original=photo.result.observations?.[key];select.value=(tongue?original?.finding:original)||'unknown';name.append(select);row.append(name);const position=[];
      if(tongue){const box=el('div');box.className='test-feature-regions';
        for(const[value,text]of regions){const holder=el('label'),input=el('input');input.type='checkbox';input.checked=original?.regions?.includes(value)??false;input.setAttribute('aria-label',`${label}：${text}`);holder.append(input,el('span',text));box.append(holder);position.push({value,input});}
        const sync=()=>{for(const{input}of position)input.disabled=select.value!=='observed';};select.addEventListener('change',sync);sync();row.append(box);
      }
      rows.push({key,select,position});observationFields.append(row);
    }
    const syncStatus=()=>{observationFields.hidden=status.value!=='ok';};status.addEventListener('change',syncStatus);syncStatus();form.append(observationFields);
    const error=el('p','');error.setAttribute('role','alert');error.className='question-error';form.append(error);
    const actions=el('div');actions.className='question-actions';const save=el('button','套用測試結果'),cancel=el('button','關閉');save.type=cancel.type='button';actions.append(save,cancel);
    const buttons=[save,cancel];let busy=false;
    async function work(fn){if(busy)return;busy=true;for(const b of buttons)b.disabled=true;error.textContent='';try{await fn();close();}catch(e){error.textContent=e.message;}finally{busy=false;for(const b of buttons)b.disabled=false;}}
    dialog.oncancel=e=>{if(busy)e.preventDefault();};cancel.addEventListener('click',close);
    save.addEventListener('click',()=>work(()=>{
      const observations=status.value==='ok'?Object.fromEntries(rows.map(({key,select,position})=>[key,tongue?{finding:select.value,regions:select.value==='observed'?position.filter(x=>x.input.checked).map(x=>x.value):[]}:select.value])):null;
      return onSave(photo,{session_version:sessionVersion,status:status.value,observations,...(tongue?{visible_regions:visible.filter(x=>x.input.checked).map(x=>x.value)}:{})});
    }));
    if(photo.is_test_edited){const restore=el('button','還原模型結果');restore.type='button';buttons.push(restore);actions.append(restore);restore.addEventListener('click',()=>work(()=>onRestore(photo,{session_version:sessionVersion})));}
    form.append(actions);dialog.append(form);dialog.showModal();
  }};
}
