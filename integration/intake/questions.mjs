// Stable values are separate from the wording shown to owners.
const single = (id, label, choices, hint) => ({id,label,type:"single_choice",choices,hint});
const multi = (...args) => ({...single(...args),type:"multiple_choice"});
// A long list kept folded until the owner opens it.
const menu = (...args) => ({...multi(...args),menu:true});
const note = (id,label,hint) => ({id,label,type:"text",hint});
const change = (id,label) => single(id,label,{same:"和平常一樣",more:"增加",less:"減少",variable:"忽多忽少"});
// Whole numbers with − / ＋ buttons. The box starts empty: a skipped question is not a zero.
const count = (id,label,unit,max,hint) => ({id,label,type:"number",unit,max,hint});
const yesNo = {yes:"有",no:"沒有"};
export const groups = [
  ["基本資料", [
    single("species","物種（必答）",{dog:"狗",cat:"貓"}),
    {id:"age",label:"目前年齡（必答，可估計）",type:"age"},
    note("pet_name","寵物稱呼"),
    note("breed","品種或混種（米克斯可直接填寫）"),
    single("sex","性別",{male:"公",female:"母"}),
    single("neutered","是否已結紮？",{yes:"已結紮",no:"未結紮"}),
    {id:"weight_kg",label:"最近量到的體重（公斤）",type:"number"},
    single("weight_recency","這次體重是多久前量的？",{recent:"30 天內",months:"31～90 天",older:"超過 90 天",estimate:"僅估計，未實測"}),
    single("weight_trend","過去一個月的體重趨勢",{stable:"大致穩定",up:"增加",down:"減少",variable:"有增有減",unmeasured:"沒有量過"})
  ]],
  ["本次紀錄與生活環境", [
    single("purpose","這次拍照的主要原因",{routine:"日常紀錄",change:"注意到變化",review:"持續追蹤",other:"其他"}),
    note("concern","這次最想記錄什麼？可用自己的話描述"),
    single("observer","過去 7 天你有幾天親自照顧牠？",{all:"每天",some:"4～6 天",few:"1～3 天",none:"沒有，依他人轉述"}),
    single("living_environment","平常主要生活在哪裡？",{indoor:"室內",outdoor:"戶外",both:"室內與戶外都有"}),
    multi("environment_changes","近一個月的生活變動",{home:"搬家或寄宿",family:"家庭成員或寵物改變",schedule:"作息改變",travel:"旅行",diet:"換食",other:"其他",none:"沒有變動"}),
    single("temperature_preference","平常同時有涼處和暖處可選時，牠常在哪裡休息？",{cool:"陰涼處或涼地板",warm:"陽光下或溫暖處",neutral:"無明顯偏好",season:"依季節而變",unseen:"沒有機會觀察"}),
    single("strangers","平常遇到陌生人，最常有什麼反應？",{approach:"主動接近",watch:"先觀察再靠近",ignore:"少有反應",hide:"躲避",warn:"吠叫或發出警告",varies:"依情境而異"})
  ]],
  ["日常飲食與飲水", [
    multi("diet","平常吃哪些主食？",{dry:"乾糧",wet:"罐頭或濕糧",cooked:"熟鮮食",raw:"生食",milk:"母乳或代乳",other:"其他"}),
    note("ration","主食名稱、主要食材、每餐份量與單位、每天餐數、已吃多久"),
    note("extras","平常的零食、潔牙骨、人食或包藥食物，請寫種類、份量及頻率"),
    menu("food_allergies","牠對哪些食物過敏，或吃了會不舒服？",{poultry:"雞、鴨等家禽",beef:"牛肉",pork:"豬肉",lamb:"羊肉",fish:"魚",shellfish:"蝦、蟹等甲殼類",egg:"蛋",dairy:"牛奶或乳製品",wheat:"小麥",corn:"玉米",rice:"米",soy:"大豆",other:"其他食物",none:"沒有已知的食物過敏"},"選到的食材會從推薦商品排除。選「其他食物」時，請在最後的「其他補充」寫「對什麼過敏」。"),
    single("feeding","平常如何餵食？",{meals:"定時分餐",free:"自由取食",mixed:"兩者都有",other:"其他"}),
    single("appetite","近期食慾",{same:"和平常一樣",more:"增加",less:"減少",variable:"忽多忽少",refuse:"給牠食物也完全不吃"},
      "還沒到用餐時間不算不吃。不確定牠有沒有吃到，請選「不確定」。"),
    count("hours_since_meal","你上次親眼看到牠吃東西，大約是幾小時前？","小時前",168,"睡覺的時間也算進去。記不清楚請選「不確定」，超過 7 天請填 168。"),
    change("food_intake","近期實際吃下的食量"),
    change("water_intake","近期主動喝水的量"),
    single("water_source","如何觀察飲水量？",{measured:"單獨量過",estimated:"單獨飲水，目測估計",shared:"多隻共用或有其他水源",unseen:"未觀察"}),
    note("water_notes","若有紀錄，請寫每日飲水量（毫升）、量測天數與是否包含食物加水")
  ]],
  ["近期排泄與消化", [
    change("stool_frequency","近期每天排便次數"),
    multi("stool","近期看過的糞便外觀",{formed:"成形",hard:"乾硬",soft:"偏軟",liquid:"水樣",mucus:"有黏液",blood:"可見血色",black:"黑色",none:"未看到糞便"}),
    change("urine_frequency","近期每天排尿次數"),
    change("urine_volume","近期每日總尿量或貓砂尿塊總量"),
    multi("urination","近期曾注意到哪些排尿情況？",{effort:"反覆擺姿勢或用力",drops:"每次只有幾滴",leak:"漏尿",outside:"在平常地點以外排尿",pink:"尿液呈粉紅或紅色",none:"以上皆未見"}),
    count("vomiting_days","過去 7 天內，有幾天出現嘔吐？","天",7,"請填天數，不是次數。沒有嘔吐請填 0。"),
    count("vomiting_24h","最近 24 小時內吐了幾次？","次",99,"最近 24 小時沒有吐請填 0。")
  ]],
  ["活動、行為與身體狀況", [
    single("activity_baseline","平常每天主動散步、玩耍或奔跑多久？",{short:"少於 15 分鐘",medium:"15～29 分鐘",long:"30～59 分鐘",extended:"至少 60 分鐘"}),
    change("energy","近期精神與互動意願"),
    change("activity","近期活動量"),
    change("sleep","近期睡眠總時間"),
    multi("behavior","近期與平常相比，有哪些行為變化？",{night:"夜間醒來或叫喚",hide:"較常躲藏",restless:"較難安定",groom:"理毛習慣改變",stiff:"起身較慢或僵硬",jump:"較少跳上跳下",tire:"容易停下休息",irritable:"易怒或有攻擊性",fearful:"變得膽小、怕聲音",limp:"走路一跛一跛",none:"沒有以上變化"}),
    multi("skin_coat","近期皮膚與毛髮有哪些狀況？",{itchy:"很癢",red:"發紅或流膿",greasy:"毛油膩或有異味",flaky:"毛乾、有細屑",shedding:"掉毛變多",none:"都沒有"},"換毛期的正常掉毛不用選。"),
    multi("ear_airway","近期耳朵、口鼻與呼吸有哪些狀況？",{ear_discharge:"耳朵分泌物多或有臭味",ear_dry:"耳朵乾、發紅或脫屑",bad_breath:"口臭",sneeze:"流鼻涕或常打噴嚏",dry_cough:"乾咳",wet_cough:"有痰的濕咳",none:"都沒有"}),
    note("patterns","若有變化，常出現在何時？可記錄早晚、氣溫、潮濕或活動前後的差異")
  ]],
  ["既往病史與照護", [
    single("history","過去是否有獸醫確診的疾病、重大外傷或手術？",yesNo),
    note("history_notes","如有，請記錄名稱、約略年份、目前是否仍在追蹤及最近檢查結果"),
    multi("medications","目前或過去 30 天使用過哪些產品？",{oral:"口服藥",topical:"外用藥或滴劑",injection:"注射藥",herbs:"中藥或草本",supplement:"營養補充品",preventive:"驅蟲或預防用藥",other:"其他",none:"沒有使用"}),
    note("medication_notes","如有，請逐項寫名稱、每次用量與單位、使用頻率、開始或停用日期"),
    single("reactions","過去是否曾對藥物、食物或疫苗出現疑似不良反應？",yesNo),
    note("reaction_notes","如有，請記錄接觸項目、看到的反應及發生時間"),
    single("vaccination","是否曾接種疫苗？",yesNo),
    {id:"vaccine_date",label:"最近一次接種日期",type:"date"},
    // Answers saved before 2027-01-02 may also hold the date in this text.
    note("vaccine_notes","疫苗名稱","只填名稱就好，例如八合一、狂犬病疫苗。"),
    note("notes","其他希望補充的日常觀察或照護紀錄")
  ]]
];
// No longer asked, kept so that old answers stay readable.
export const retired = [
  // Replaced by vomiting_days on 2026-12-27.
  single("vomiting","過去 7 天有幾天看到嘔吐？",{zero:"沒有",one:"1 天",few:"2～3 天",many:"4～7 天"}),
  // Removed on 2027-01-02: we do not ask questions only to screen for emergencies. A saved answer still
  // makes the report a see-a-vet-now notice. Codes: EMERGENCY_CODES in red_flags.py.
  multi("emergency_signs","現在或最近 24 小時內，牠有沒有以下緊急狀況？",{seizure:"抽搐、抽筋或口吐白沫",unresponsive:"突然昏倒、叫不醒或沒反應",breathing:"呼吸困難、張口喘或休息時也很喘",stand:"站不起來或後腳拖地",gums:"牙齦或舌頭發白、發紫",no_urine:"一直想尿卻尿不出來",bleeding:"吐血、咳血或流血停不下來",bloat:"肚子突然鼓脹，或一直乾嘔吐不出來",ate:"吃到有毒的東西、藥物或異物",injury:"被撞、摔下、被咬、觸電或燒燙傷",swelling:"臉突然腫起來或全身起疹子",eye:"眼球突出或突然看不見",none:"以上都沒有"})
];
