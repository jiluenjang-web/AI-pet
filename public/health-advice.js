// 送出需要至少一張可判讀的照片；說明目前卡在哪裡、該怎麼做。
export function photoReason(session) {
  const results=(session?.photos??[]).map(photo=>photo.result).filter(Boolean);
  if(!results.length)return '還沒有辨識過的照片。請到照片區上傳左右眼各一張，或一張舌頭照片，再按「辨識」。';
  const names=results.map(x=>(x.view==='left'?'左眼':x.view==='right'?'右眼':'舌頭')+(x.status==='retake_required'?'需要重拍':x.status==='processing_failed'?'辨識失敗':x.status==='unable_to_assess'?'無法判讀':'已辨識'));
  return `至少要有一張可以判讀的照片，目前：${names.join('、')}。請到照片區更換照片或重試。`;
}
export function createHealthAdviceUI({ beforeSubmit=async()=>true, api, notice, getSession, getPhotoBusy, refreshSession, onChange, getLabel }) {
  const $ = selector => document.querySelector(selector);
  const view = $('#health-advice-view');
  let report=null;
  let requestId = null, status = null, delivery = null, stream = null, generation = 0;
  let intent = null, creating = false, createUnconfirmed = false, cancelRequested = false, cancelTimer = null, cancelRetryReady = false, cancelSending = false;
  const key = 'ai-pet-health-advice-intent';
  const encode = value => encodeURIComponent(value);
  const endpoint = suffix => `/api/health-advice-requests/${encode(requestId)}${suffix}`;
  const active = () => creating || ['processing', 'cancelling'].includes(status);
  function remember() { if (intent) localStorage.setItem(key, JSON.stringify({ session_id: getSession().session_id, payload: intent, cancel_requested: cancelRequested })); }
  function closeStream() { generation++; stream?.close(); stream = null; }
  function clearCancelTimer() { clearTimeout(cancelTimer); cancelTimer = null; cancelRetryReady = false; }
  function render() {
    const visible = Boolean(requestId);
    view.hidden = !visible;
    if (getSession()) $('#workflow').hidden = visible;
    if (!visible) { onChange(); return; }
    const cancelling = status === 'cancelling' || cancelRequested;
    const titles = { completed: report?.startsWith('【展示')?'展示摘要已完成':'健康建議分析已完成', failed: '健康建議分析失敗' };
    $('#health-title').textContent = titles[status] || (cancelling ? '正在中斷分析' : '正在分析');
    $('#health-service-label').textContent = `目前服務：${getLabel()}`;
    $('#health-spinner').hidden = !active();
    $('#health-request-id').textContent = requestId;
    $('#health-message').textContent = status === 'completed' ? (report||'服務已回報完成，未附文字報告。') : status === 'failed' ? ($('#health-message').dataset.failure || '健康建議分析失敗，請稍後再試。') : cancelling ? '正在確認下游分析已停止，原資料會保留。' : createUnconfirmed ? '尚未確認送出狀態，重試送出會沿用同一請求。' : '資料已配對保存，正在等待健康建議服務。';
    $('#health-cancel').hidden = !active(); $('#health-cancel').disabled = cancelling; $('#health-cancel').textContent = cancelling ? '正在中斷分析…' : '中斷分析';
    $('#health-cancel-retry').hidden = !cancelling || !cancelRetryReady; $('#health-cancel-retry').disabled = cancelSending;
    $('#health-retry-create').hidden = !createUnconfirmed; $('#health-retry-create').disabled = creating;
    $('#health-retry-analysis').hidden = status !== 'failed'; $('#health-retry-analysis').disabled = getPhotoBusy();
    $('#health-back').hidden = active();
    $('#health-report-link').hidden = status !== 'completed'; $('#health-report-link').href = `/report.html?id=${encode(requestId)}`;
    const deliveryFailed = status === 'processing' && delivery?.request_status === 'failed';
    $('#health-dispatch').hidden = !deliveryFailed;
    $('#health-delivery').hidden = !active() || cancelling || !delivery;
    if (delivery) $('#health-delivery').textContent = delivery.request_status === 'delivered' ? '請求已送達，等待分析結果。' : delivery.request_status === 'failed' ? `${delivery.last_request_error || '尚未取得送達確認。'} 可按「再通知一次」，沿用原資料與請求。` : '正在通知健康建議服務…';
    onChange();
  }
  // 報告做好後，重新整理或返回資料都還找得到。用最近一份完成的，後來送出失敗也不影響。
  async function showReport() {
    const s = getSession(); if (!s) return;
    const box = $('#report-ready'), link = $('#report-ready-link');
    try {
      const rows = await api(`/api/sessions/${encode(s.session_id)}/history`);
      if (getSession()?.session_id !== s.session_id) return;
      const done = rows.find(row => row.status === 'completed');
      box.hidden = !done; if (!done) return;
      link.hidden = false; link.href = `/report.html?id=${encode(done.health_advice_request_id)}`;
      $('#report-ready-text').textContent = `體質調養報告已完成，依 ${new Date(done.created_at).toLocaleString('zh-TW', { dateStyle: 'medium', timeStyle: 'short' })} 送出的資料產生。`;
    } catch { if (!link.getAttribute('href').includes('?id=')) { box.hidden = false; link.hidden = true; $('#report-ready-text').textContent = '暫時讀不到之前的報告，請重新整理再試一次。'; } }
  }
  function hide() {
    closeStream(); clearCancelTimer(); requestId = null; status = null; delivery = null; intent = null; creating = false; createUnconfirmed = false; cancelRequested = false; cancelSending = false;
    localStorage.removeItem(key); $('#health-connection').textContent = ''; render();
  }
  function applyState(data) {
    if (data.health_advice_request_id !== requestId || !['processing','cancelling','cancelled','completed','failed'].includes(data.status)) return;
    if (['completed','failed','cancelled'].includes(status) && data.status !== status) return;
    status = data.status; report=data.report||null;
    if (status === 'failed') $('#health-message').dataset.failure = data.error?.message || '健康建議分析失敗，請稍後再試。';
    if (status === 'cancelled') { const sessionId = getSession().session_id; hide(); refreshSession(sessionId).catch(error => notice(error.message,true)); notice('分析已中斷，原資料已保留。'); return; }
    if (['completed','failed'].includes(status)) { closeStream(); clearCancelTimer(); creating = false; createUnconfirmed = false; cancelRequested = false; localStorage.removeItem(key); }
    if (status === 'completed') showReport();
    if (status === 'cancelling' && !cancelTimer) armCancelTimer();
    render();
  }
  function subscribe() {
    closeStream(); const token = generation; const id = requestId;
    stream = new EventSource(endpoint('/events'));
    stream.addEventListener('status', event => { if (token !== generation || requestId !== id) return; try { $('#health-connection').textContent = ''; applyState(JSON.parse(event.data)); } catch { $('#health-connection').textContent = '狀態資料無法讀取，請重新整理。'; } });
    stream.addEventListener('delivery', event => { if (token !== generation || requestId !== id) return; try { const data = JSON.parse(event.data); if (data.health_advice_request_id === id) { delivery = data; render(); } } catch {} });
    stream.onerror = () => { if (token === generation && active()) $('#health-connection').textContent = '連線中斷，正在重新連線。'; };
  }
  function armCancelTimer() {
    clearCancelTimer();
    cancelTimer = setTimeout(() => { cancelRetryReady = true; render(); }, 10000);
  }
  async function sendCancel() {
    if (!requestId || cancelSending || ['completed','failed','cancelled'].includes(status)) return;
    cancelRequested = true; status = 'cancelling'; remember(); armCancelTimer(); render();
    if (creating) return;
    if (createUnconfirmed) {
      try {
        const saved = await api(endpoint('/status'));
        createUnconfirmed = false;
        if (['completed','failed','cancelled'].includes(saved.status)) { applyState(saved); return; }
        subscribe();
      } catch (error) {
        if (error.status === 404 && intent) { await createRequest(); return; }
        $('#health-connection').textContent = '正在中斷分析，請稍後重試中斷。'; render(); return;
      }
    }
    cancelSending = true; render();
    try { applyState(await api(endpoint('/cancel'), { method:'POST', signal:AbortSignal.timeout(12000) })); }
    catch { $('#health-connection').textContent = '正在中斷分析，可稍後按「重試中斷」再次確認。'; }
    finally { cancelSending = false; render(); }
  }
  async function createRequest() {
    if (creating || !intent) return;
    const id = requestId, sessionId = getSession().session_id;
    creating = true; createUnconfirmed = false; status = cancelRequested ? 'cancelling' : 'processing'; remember(); render();
    try {
      const result = await api('/api/health-advice-requests', { method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(intent), signal:AbortSignal.timeout(15000) });
      if (result.health_advice_request_id !== id) throw new Error('送出回覆的請求 ID 不符。');
      creating = false;
      subscribe();
      if (cancelRequested) await sendCancel();
    } catch (error) {
      creating = false;
      if (error.status && error.status < 500) {
        const code = error.code; hide(); await refreshSession(sessionId).catch(()=>{}); notice(error.message,true);
        if (code === 'health_advice_request_in_progress') await restore();
      } else { createUnconfirmed = true; $('#health-connection').textContent = '連線中斷，尚未確認送出；請重試送出，不會建立重複請求。'; }
    }
    render();
  }
  async function begin(source) {
    closeStream(); clearCancelTimer();
    requestId = crypto.randomUUID(); status = 'processing'; delivery = null; cancelRequested = false; createUnconfirmed = false;
    intent = { health_advice_request_id:requestId, source };
    $('#health-connection').textContent = ''; delete $('#health-message').dataset.failure;
    await createRequest();
  }
  function missing(s) {
    const items=[];
    for (const [part,label] of [['eye','眼睛'],['tongue','舌像']]) {
      const block=s.package.image_results.find(x=>x.body_part===part);
      if (!block) items.push(`尚未提供可交接的${label}辨識結果。`);
      else for (const image of block.images) if (image.status!=='ok') items.push(`${part==='eye'?(image.view==='left'?'左眼':'右眼'):label}尚無可用觀察，會保留原失敗或重拍狀態。`);
    }
    const generalAnswers=s.package.questionnaire_responses.find(x=>x.questionnaire_id==='general')?.answers??[];
    const generalMissing=(s.general_questions?.questions??[]).filter(q=>!generalAnswers.some(a=>a.question_instance_id===q.question_instance_id)).length;
    if(!s.layout&&generalMissing)items.push(`一般問卷 Demo 還有 ${generalMissing} 題未保存回答；可確認後使用部分資料送出。`);
    if (s.pending.questions.length) items.push(`照片下方的補充資料還有 ${s.pending.questions.length} 題沒有回答。`);
    if (document.querySelector('form[data-question-instance][data-dirty="true"]')) items.push('有尚未儲存的回答變更；本次只會送出已保存的內容。');
    return items;
  }
  let confirmationVersion = null;
  function showMissing(s) {
    const list=$('#health-missing-list'); list.replaceChildren();
    for (const text of missing(s)) { const li=document.createElement('li');li.textContent=text;list.append(li); }
    confirmationVersion=s.session_version;
    if (!$('#health-missing').open) $('#health-missing').showModal();
  }
  async function submit(confirmed=false) {
    if (getPhotoBusy() || active() || !await beforeSubmit()) return;
    const sessionId=getSession().session_id;
    await refreshSession(sessionId);
    const s=getSession();
    if (!await beforeSubmit() || s.session_version!==getSession().session_version) return;
    if (getPhotoBusy()) { notice('照片仍在辨識或資料仍在保存，請稍候。',true);return; }
    if (!s.package.image_results.some(block=>block.images.some(x=>x.status==='ok'))) { notice('請先完成至少一張可判讀的照片辨識。',true);return; }
    if (missing(s).length && (!confirmed || confirmationVersion!==s.session_version)) { showMissing(s);return; }
    if ($('#health-missing').open) $('#health-missing').close();
    await begin({ use_previous_snapshot:false, session_id:s.session_id, session_version:s.session_version });
  }
  async function restore() {
    const s=getSession(); if (!s) return;
    let saved;try { saved=JSON.parse(localStorage.getItem(key)||'null'); } catch { localStorage.removeItem(key); }
    const pending=saved?.session_id===s.session_id?saved:null;
    const id=pending?.payload?.health_advice_request_id || s.health_advice_request_id;
    if (!id) return;
    showReport();
    requestId=id; intent=pending?.payload||null;cancelRequested=Boolean(pending?.cancel_requested);status='processing';delivery=null;
    try {
      const data=await api(endpoint('/status'));
      if (data.status==='cancelled') { hide();return; }
      if(!pending && ['completed','failed'].includes(data.status)){hide();return;}
      applyState(data);
      if (active()) {
        try { delivery=await api(endpoint('/delivery')); } catch { $('#health-connection').textContent='連線中斷，正在重新連線。'; }
        subscribe();if(cancelRequested&&data.status!=='cancelling')await sendCancel();
      }
    } catch (error) {
      if (error.status===404&&intent) { createUnconfirmed=true;render(); }
      else if (error.status===404) { hide();notice(error.message,true); }
      else { status=cancelRequested?'cancelling':'processing';render();subscribe();$('#health-connection').textContent='連線中斷，正在重新連線。'; }
    }
  }
  $('#health-submit').addEventListener('click',()=>submit().catch(error=>notice(error.message,true)));
  $('#health-submit-photos').addEventListener('click',()=>$('#photo-panel').scrollIntoView());
  $('#health-missing-confirm').addEventListener('click',()=>submit(true).catch(error=>notice(error.message,true)));
  $('#health-missing-back').addEventListener('click',()=>{$('#health-missing').close();if(getSession().pending.questions.length)$('#follow-panel').scrollIntoView();});
  $('#health-cancel').addEventListener('click',()=>sendCancel());
  $('#health-cancel-retry').addEventListener('click',()=>sendCancel());
  $('#health-retry-create').addEventListener('click',()=>createRequest());
  $('#health-retry-analysis').addEventListener('click',()=>begin({ use_previous_snapshot:true, health_advice_request_id:requestId }));
  $('#health-dispatch').addEventListener('click',async()=>{ const button=$('#health-dispatch');button.disabled=true;try{await api(endpoint('/dispatch'),{method:'POST'});}catch(error){$('#health-connection').textContent=error.message;}finally{button.disabled=false;} });
  $('#health-back').addEventListener('click',()=>{hide();if(!$('#report-ready').hidden)$('#session-summary').scrollIntoView({block:'center'});refreshSession(getSession().session_id).catch(e=>notice(e.message,true));});
  return {
    active, visible:()=>Boolean(requestId), restore,
    reset:hide,
    sync() {
      const s=getSession();
      const usable=s?.package.image_results.some(block=>block.images.some(x=>x.status==='ok'));
      const saving=Boolean(document.querySelector('form[data-saving="true"]'));
      const reason=getPhotoBusy()?'照片還在辨識，完成後就可以送出。':!usable?photoReason(s):saving?'回答還在儲存，完成後就可以送出。':'';
      $('#health-submit').disabled=Boolean(reason)||active();
      $('#health-submit-hint').className=reason?'blocked':'';
      $('#health-submit-title').hidden=!reason;$('#health-submit-title').textContent=reason?'現在還不能送出':'';
      const text=reason||'送出的是已保存的觀察與問卷資料。';
      if($('#health-submit-reason').textContent!==text)$('#health-submit-reason').textContent=text;
      $('#health-submit-photos').hidden=usable||getPhotoBusy();
      if (requestId) view.hidden=false;
    },
  };
}
