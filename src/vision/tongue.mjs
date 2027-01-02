export const tongueFields = {
  pale_tongue: '舌體偏淡白', red_tongue: '舌體偏紅', blue_purple_tongue: '舌體偏藍紫', dark_pigmentation: '深色色素樣區', swollen_appearance: '腫大樣外觀', thin_appearance: '瘦薄樣外觀', scalloped_edge: '齒痕樣舌緣', notched_tip: '舌尖缺刻', fissures: '舌面裂溝', dry_appearance: '偏乾樣外觀', saliva_pooling: '唾液聚集', white_coating: '白色覆蓋層', yellow_coating: '黃色覆蓋層', thick_coating: '厚覆蓋層樣外觀', ulcer_like_defect: '潰瘍樣缺損', focal_mass: '局部腫塊樣隆起', petechiae_like_spots: '點狀出血樣斑', visible_blood: '可見血液樣物', visible_foreign_material: '可見異物樣材料',
};

export const tongueGuidance = "只評估實際入鏡的區域，區域為 tip舌尖/body中段/root舌根。天然色素區和非色素組織顏色分開；不把貓正常舌乳頭當厚覆蓋物或腫塊。深紅不另設欄位。健康的舌頭是粉紅到淡紅色，在這個範圍內 red_tongue 填 not_observed，不要因為看起來紅潤就算偏紅；非色素舌體明顯比粉紅更深更紅，或局部明顯比鄰近組織紅，才填 observed。判斷前先看光線：照片整體偏黃或偏紅（例如白毛、牙齒或背景的白色也帶黃或紅），或分不清是粉紅還是偏紅時，red_tongue 填 unclear 和 unknown。偏乾不能只靠缺少反光判斷。";
