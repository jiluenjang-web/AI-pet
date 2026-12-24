import {randomUUID} from 'node:crypto';
import {assert,validate} from '../validation.mjs';
import {photoInputs,resultFor} from './photos.mjs';
import {adopt} from '../vision/jobs.mjs';

export function editTestResult(s,imageId,payload,{restore=false,now=()=>new Date()}={}) {
  validate(restore?'image-test-result-restore':'image-test-result-request',payload);
  assert(s.session_version===payload.session_version,'資料已更新，請關閉編輯器並重新開啟。','session_version_conflict',409);
  const input=photoInputs(s).find(x=>x.image_id===imageId);
  assert(input,'找不到目前採用的照片。','image_not_found',404);
  assert(!s.image_analysis_operations?.some(x=>x.is_analyzing&&x.body_part===input.body_part),'這個部位仍在辨識，請完成或取消後再修改。','image_analysis_in_progress',409);
  const current=resultFor(s,imageId);
  assert(current,'這張照片尚無可修改的辨識結果。','image_result_not_found',409);
  const previous=s.test_result_edits?.find(x=>x.image_id===imageId);
  let result;
  if(restore){
    assert(previous,'這張照片沒有人工測試結果可還原。','image_test_edit_not_found',409);
    result=structuredClone(previous.original_result);
    s.test_result_edits=s.test_result_edits.filter(x=>x.image_id!==imageId);
  }else{
    const tongue=input.body_part==='tongue';
    assert(tongue||!Object.hasOwn(payload,'visible_regions'),'眼睛結果不接受舌像區域。');
    if(tongue)assert(Array.isArray(payload.visible_regions),'請提供舌像可見範圍。');
    if(tongue&&payload.status==='ok') for(const feature of Object.values(payload.observations)) {
      assert(feature.finding!=='observed'||feature.regions.every(region=>region==='unknown'||payload.visible_regions.includes(region)),'特徵位置必須在照片可見範圍內。');
    }
    const status=payload.status;
    result={image_id:imageId,...(tongue?{}:{view:input.view}),meta:{request_id:randomUUID(),analyzed_at:now().toISOString(),source:'manual_test',model:null},status,
      image_quality:status==='processing_failed'?null:{overall:status==='retake_required'?'poor':status==='unable_to_assess'?'unknown':'good',issues:status==='retake_required'?['blur']:[],...(tongue?{visible_regions:payload.visible_regions}:{})},
      observations:payload.observations,
      retake_instructions:status==='retake_required'?['測試：手動設定為需要重拍（模擬模糊）。']:[],
      error:status==='processing_failed'?{code:'manual_test_failure',message:'測試：手動設定為辨識失敗。'}:null};
    // Validate the full result, including observed regions versus visible regions.
    validate('image-reanalysis-response',{session_version:s.session_version,result:{pet_id:s.pet_id,session_id:s.session_id,body_part:input.body_part,images:[result]}});
    if(!previous){s.test_result_edits??=[];s.test_result_edits.push({image_id:imageId,original_result:structuredClone(current)});}
  }
  s.photo_results=[...(s.photo_results??[]).filter(x=>x.image_id!==imageId),{image_id:imageId,result}];
  adopt(s,input.body_part);
}
