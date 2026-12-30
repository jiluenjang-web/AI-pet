// 體質調養報告：唯讀頁面，只讀 /report-view，不改任何檢查資料。
const $ = selector => document.querySelector(selector);
// 內容一律用 textContent 放入，報告文字不會被當成 HTML。
function el(tag, props = {}, ...children) {
  const { class: cls, ...rest } = props, node = document.createElement(tag);
  if (cls) node.className = cls;
  Object.assign(node, rest);
  node.append(...children.flat().filter(child => child !== null && child !== undefined && child !== ''));
  return node;
}
const art = id => $('#' + id).content.cloneNode(true);
const bullets = items => el('ul', {}, items.map(item => el('li', {}, item)));
const day = value => new Intl.DateTimeFormat('zh-TW', { year: 'numeric', month: 'long', day: 'numeric' }).format(new Date(value));
const moment = value => new Intl.DateTimeFormat('zh-TW', { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(value));

function section(seal, title, lead, ...body) {
  return el('section', {},
    el('div', { class: 'title' }, el('span', { class: 'seal', ariaHidden: 'true' }, seal),
      el('div', {}, el('h2', {}, title), el('p', { class: 'small' }, lead))),
    body);
}
const sources = items => items.length ? el('details', { class: 'sources' }, el('summary', {}, '查看出處'), bullets(items)) : null;

function pattern(p, index) {
  const level = { 高: 3, 中: 2, 低: 1 }[p.confidence] ?? 0;
  return el('article', { class: index ? 'pattern' : 'pattern lead' },
    el('h3', {}, p.name),
    el('div', {},
      el('p', { class: 'level' }, `可能性：${p.confidence}`, el('span', { class: 'dots', ariaHidden: 'true' }, [1, 2, 3].map(i => el('i', { class: i <= level ? 'on' : '' })))),
      p.explain && el('p', {}, p.explain),
      p.evidence.length ? el('div', {}, el('p', { class: 'why' }, '為什麼這樣推測'), bullets(p.evidence)) : null,
      sources(p.sources)));
}
function photo(p) {
  const frame = el('div', { class: 'frame' });
  const image = el('img', { alt: `${p.title}照片`, src: p.src });
  image.addEventListener('error', () => frame.replaceChildren(el('p', { class: 'small' }, '原圖已過期或無法讀取')));
  frame.append(image);
  return el('article', { class: p.title === '舌頭' ? 'photo wide' : 'photo' }, frame,
    el('div', { class: 'body' }, el('h3', {}, p.title),
      p.note ? el('p', {}, p.note)
        : p.seen.length ? el('div', { class: 'chips' }, p.seen.map(x => el('span', {}, x)))
          : el('p', {}, '沒有看到需要記錄的特徵。'),
      p.unclear.length ? el('p', { class: 'small' }, `無法判斷：${p.unclear.join('、')}`) : null));
}
const diet = d => el('article', { class: 'drawer' },
  el('div', { class: 'front' }, el('h3', {}, d.advice), art('pull')),
  el('div', { class: 'body' }, d.reason && el('p', {}, d.reason), sources(d.sources)));
const product = p => el('article', { class: 'product' },
  el('div', { class: 'pack' }, art(p.form === '濕糧' ? 'can' : 'bag'), p.form && el('span', {}, p.form)),
  el('div', { class: 'body' }, el('h3', {}, p.name), p.reason && el('p', {}, p.reason), p.caution && el('p', { class: 'small' }, p.caution),
    p.url ? el('a', { class: 'button plain', href: p.url, target: '_blank', rel: 'noopener noreferrer' }, '前往官網') : null));

const answered = data => el('dl', {}, data.answers.map(a => el('div', {}, el('dt', {}, a.label), el('dd', {}, a.value))));
const looking = data => data.photos.length ? section('望', '望診：照片看到什麼', '只列出看到的特徵。照片光線可能影響顏色判斷。', el('div', { class: 'row' }, data.photos.map(photo))) : null;
const asking = data => data.answers.length ? section('問', '問診：飼主的回答', '來自這次送出的問卷。', answered(data), el('p', { class: 'small' }, '中獸醫四診還包含聞診和切診（把脈），需要由獸醫現場進行，這份報告沒有包含。')) : null;

function referral(data) {
  const a = data.analysis;
  return [
    el('section', { class: 'urgent' }, el('h2', {}, '請盡快帶牠就醫'), el('p', {}, '這次的資料出現需要獸醫盡快檢查的狀況：'), bullets(a.warnings)),
    data.answers.length ? el('section', {}, el('h2', { class: 'plain' }, '可以告訴獸醫的資訊'), el('p', { class: 'small' }, '來自這次送出的問卷。'), answered(data)) : null,
    el('p', {}, `為了不耽誤就醫，這次不提供體質分析、飲食建議和推薦商品。${a.disclaimer}`),
  ];
}
function full(data) {
  const a = data.analysis;
  return [
    a.vet_visit.length ? el('section', { class: 'soon' }, el('div', {}, el('h2', {}, '建議近期安排看診'), el('p', {}, '以下狀況不算緊急，但請近期帶牠給獸醫檢查。飲食建議不能取代看診。')), bullets(a.vet_visit)) : null,
    a.reminders.length ? el('section', { class: 'soon' }, el('h2', {}, '請先再確認'), bullets(a.reminders)) : null,
    section('辨', '辨證：可能的體質', '綜合照片與問卷推測的體質傾向，不是疾病診斷。',
      el('p', { class: 'summary' }, a.summary), el('div', { class: 'row' }, a.patterns.map(pattern)),
      !data.explain_reviewed && a.patterns.some(p => p.explain) ? el('p', { class: 'small' }, '證型的白話解釋是草稿，尚未經獸醫確認。') : null),
    looking(data), asking(data),
    section('養', '食養：調整飲食', '根據可能的體質，從飲食知識庫整理。', a.diet.length ? el('div', { class: 'row' }, a.diet.map(diet)) : el('p', {}, '這次沒有可引用的飲食建議。')),
    el('section', {}, el('h2', { class: 'plain' }, '推薦商品'), el('p', { class: 'small' }, '依營養需求挑選，不是中獸醫處方。'),
      a.products.length ? el('div', { class: 'row' }, a.products.map(product)) : el('p', {}, '沒有符合條件的商品。')),
    el('section', { class: 'closing' }, el('h2', { class: 'plain' }, '注意事項'), bullets([...a.warnings, a.disclaimer])),
  ];
}
const plainText = data => [
  el('section', {}, el('p', { class: 'note' }, '目前讀不到完整的分析資料，先顯示文字版報告。'), el('p', { class: 'text' }, data.text || '這次分析沒有附上文字報告。')),
  looking(data), asking(data),
];

function actions(data) {
  const print = el('button', { type: 'button' }, '列印或存成 PDF');
  print.addEventListener('click', () => window.print());
  const versions = data.versions.length > 1 ? el('details', { class: 'versions' }, el('summary', {}, '這次檢查的其他版本'),
    el('ul', {}, data.versions.map((v, i) => el('li', {}, v.id === data.health_advice_request_id ? `第 ${i + 1} 份 · ${moment(v.created_at)}（目前這份）`
      : el('a', { href: `/report.html?id=${encodeURIComponent(v.id)}` }, `第 ${i + 1} 份 · ${moment(v.created_at)}`))))) : null;
  return el('nav', { ariaLabel: '後續操作' }, print, el('a', { class: 'button plain', href: '/' }, '回到檢查頁'), versions);
}
function render(data) {
  $('#date').textContent = `分析日期：${day(data.created_at)}`;
  if (data.pet.name) { $('#pet-name').textContent = `${data.pet.name}的`; $('#pet-name').hidden = false; document.title = `${data.pet.name}的體質調養報告`; }
  $('#facts').replaceChildren(...data.pet.facts.map(fact => el('span', {}, fact)));
  $(data.pet.facts[0] === '貓' ? '#portrait-cat' : '#portrait-dog').removeAttribute('hidden');
  const body = !data.analysis ? plainText(data) : data.analysis.status === 'referral' ? referral(data) : full(data);
  const limits = data.notes.length ? el('section', { class: 'closing' }, el('h2', { class: 'plain' }, '這份報告的限制'), bullets(data.notes)) : null;
  $('#report').replaceChildren(...[...body, limits, actions(data)].filter(Boolean));
}
function fail(message) {
  $('#report').replaceChildren(el('p', { class: 'note' }, message), el('nav', {}, el('a', { class: 'button plain', href: '/' }, '回到檢查頁')));
}
// 列印時把出處展開，印完恢復原狀。
let opened = [];
addEventListener('beforeprint', () => { opened = [...document.querySelectorAll('.sources:not([open])')]; for (const d of opened) d.open = true; });
addEventListener('afterprint', () => { for (const d of opened) d.open = false; });

const id = new URLSearchParams(location.search).get('id');
if (!id) fail('網址沒有指定報告，請從檢查頁開啟。');
else try {
  const response = await fetch(`/api/health-advice-requests/${encodeURIComponent(id)}/report-view`);
  const data = await response.json();
  if (response.ok) render(data); else fail(data.error?.message || '暫時無法讀取報告。');
} catch { fail('無法連接本機服務，請確認服務已啟動後重新整理。'); }
