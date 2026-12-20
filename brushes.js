// 筆刷資料與卡片插圖 — 首頁 index.html 與詳情頁 detail.html 共用
// 新增筆刷：複製一筆並更新欄位。把 url 換成正式筆刷檔的網址或相對路徑。
// art：卡片縮圖樣式；preview：畫出來的效果圖；intro：簡短介紹；best：適合畫什麼。
// url：指向 brushes/ 底下的真實筆刷檔（相對路徑）。
const categories = ['全部', '水彩', '鉛筆素描', '漫畫網點', '植物印章', '其他'];

const brushes = [
  { id: 'morning-wash', name: '晨霧水彩', english: 'Morning Mist Wash', category: '水彩', format: '.brush', keywords: ['淡彩', '暈染', '紫色', '水彩', '天空', 'watercolor', 'watercolour'], art: 'wash', url: 'brushes/morning-wash.brush', preview: 'brushes/previews/morning-wash.png',
    intro: '筆尖柔軟、邊緣會沉澱出水彩特有的深色輪廓，輕壓淡、重壓濃，疊加時帶一點濕混效果。',
    best: '風景暈染、淡彩插畫、背景色塊，以及帶霧氣的紫色天空。' },
  { id: 'graphite', name: '石墨手稿', english: 'Soft Graphite', category: '鉛筆素描', format: '.brush', keywords: ['鉛筆', '素描', '線稿', '速寫', '打稿', 'pencil', 'sketch'], art: 'graphite', url: 'brushes/graphite.brush', preview: 'brushes/previews/graphite.png',
    intro: '顆粒感明顯的鉛筆筆觸，輕壓出淺灰、重壓出深色石墨，自帶隨機抖動，像真的畫在紙上。',
    best: '人物線稿、速寫打稿、陰影排線與手繪感草圖。' },
  { id: 'halftone', name: '復古漫畫網點', english: 'Retro Halftone', category: '漫畫網點', format: '.brush', keywords: ['漫畫', '點陣', '印刷', '復古', '灰階', 'comic', 'dots'], art: 'dots', url: 'brushes/halftone.brush', preview: 'brushes/previews/halftone.png',
    intro: '一格一格的清晰圓點，間距固定、不隨壓力變形，重疊塗抹會自然加深濃度。',
    best: '漫畫印刷質感、復古海報、灰階漸層與網底效果。' },
  { id: 'fern', name: '林間蕨葉', english: 'Woodland Fern', category: '植物印章', format: '.brush', keywords: ['葉子', '植栽', '植物', '蕨類', '印章', 'botanical', 'stamp'], art: 'fern', url: 'brushes/fern.brush', preview: 'brushes/previews/fern.png',
    intro: '印章型筆刷，輕點一下就蓋出一片蕨葉剪影，隨機旋轉與散佈讓排列不像制圖。',
    best: '植物插畫、圖框裝飾、森林場景與手帳拼貼。' },
  { id: 'peach-bloom', name: '蜜桃暈染', english: 'Peach Bloom', category: '水彩', format: '.brush', keywords: ['暖色', '橘色', '暈染', '腮紅', '光暈', 'watercolor', 'watercolour'], art: 'peach', url: 'brushes/peach-bloom.brush', preview: 'brushes/previews/peach-bloom.png',
    intro: '比晨霧更柔順的圓形暈開，壓力控制大小與濃淡，邊緣沒有沉澱，過渡非常平滑。',
    best: '腮紅暈染、暖色系背景、花瓣與夢幻光暈。' },
  { id: 'paper-grain', name: '柔光紙紋', english: 'Soft Paper Grain', category: '其他', format: '.brush', keywords: ['紙張', '紋理', '顆粒', '底紋', '質感', 'texture', 'paper'], art: 'grain', url: 'brushes/paper-grain.brush', preview: 'brushes/previews/paper-grain.png',
    intro: '細緻顆粒的面狀筆刷，以散佈方式鋪出紙張紋理，反覆疊加也不會結塊。',
    best: '紙張底紋、顆粒質感、插畫上色前的打底。' },
];

const palettes = {
  wash: ['#eae0f2', '#644586', '#efe4f6'],
  graphite: ['#e9e5de', '#514d49', '#eeeae3'],
  dots: ['#f1dfe8', '#893c62', '#f7e3ed'],
  fern: ['#e1e9db', '#3e6247', '#e8f0e1'],
  peach: ['#f4e2d5', '#914d36', '#f8e9df'],
  grain: ['#e8e1f1', '#5f4f82', '#efe9f7'],
};

const ellipse = (x,y,rx,ry,opacity) => `<ellipse cx="${x}" cy="${y}" rx="${rx}" ry="${ry}" opacity="${opacity}"/>`;
const leaf = (x,y,angle,scale) => `<path transform="translate(${x} ${y}) rotate(${angle}) scale(${scale})" d="M0 0C9-16 26-20 41-11 31 0 16 5 0 0Z"/>`;
function artwork(art, n) {
  const rough = `rough-${n}`, dot = `dot-${n}`;
  const wash = `<g transform="rotate(-14 180 83)" filter="url(#${rough})">${[[166,88,95,29,.27],[201,70,68,27,.27],[175,90,74,34,.26],[212,87,57,27,.22],[150,85,64,17,.37],[190,69,78,13,.22],[164,103,67,9,.18]].map(args => ellipse(...args)).join('')}</g>`;
  const pencil = `<g stroke="currentColor" fill="none" stroke-linecap="round" filter="url(#${rough})">${Array.from({length:26},(_,i) => `<path d="M${91+i*4} ${125-Math.sin(i*.2)*10} q${13-i*.6} ${-26-i%4*3} ${40+i%5*3} ${-76+i*.85}" opacity="${.24+i%5*.12}" stroke-width="${.55+i%4*.31}"/>`).join('')}<path d="M107 112q40-24 160-55M130 121q51-28 105-36M112 96q64-23 139-40" opacity=".44"/></g>`;
  const dots = `<g transform="rotate(-13 180 80)"><rect x="82" y="36" width="207" height="90" rx="45" fill="url(#${dot})"/><ellipse cx="193" cy="81" rx="87" ry="41" fill="none" stroke="currentColor" stroke-dasharray="1 5" opacity=".6"/><path d="M99 66h155M112 106h160" stroke="currentColor" stroke-width=".6" opacity=".22"/></g>`;
  const fern = `<g transform="rotate(18 180 85)"><path d="M145 152Q168 80 216 20M181 135q28-35 65-45" stroke="currentColor" fill="none" stroke-width="1.7"/>${Array.from({length:8},(_,i) => leaf(151+i*7,137-i*14,-20-i*3,1.14-i*.105)+leaf(151+i*7,135-i*14,197+i*3,1.02-i*.092)).join('')}${leaf(207,31,-46,.45)}${leaf(201,113,-26,.61)}${leaf(209,107,220,.53)}${leaf(224,99,-25,.50)}${leaf(232,96,219,.37)}</g>`;
  const peach = `<g filter="url(#${rough})">${[[150,82,48,36,.23],[190,85,61,42,.25],[212,78,52,33,.22],[172,63,50,21,.18],[199,91,40,25,.31],[158,97,31,24,.16],[228,59,28,17,.2]].map(args => ellipse(...args)).join('')}</g><g opacity=".36">${ellipse(107,70,2,2,1)}${ellipse(267,106,3,3,1)}${ellipse(277,96,1.5,1.5,1)}${ellipse(91,100,2,2,1)}</g>`;
  const grain = `<g transform="rotate(-12 180 81)" filter="url(#${rough})"><path d="M90 45q88-17 185 0v78q-91 18-185-2Z" opacity=".25"/><path d="M96 42q88-13 178 1v77q-93 15-178-3Z" fill="url(#${dot})"/><path d="M112 58q72-14 143-9m-150 51q79 12 157-6m-148 16q82 7 147-7" stroke="currentColor" opacity=".35" fill="none"/></g>`;
  return `<svg viewBox="0 0 360 164" aria-hidden="true"><defs><filter id="${rough}" x="-20%" y="-30%" width="140%" height="160%"><feTurbulence type="fractalNoise" baseFrequency=".12 .24" numOctaves="3" seed="7" result="grain"/><feDisplacementMap in="SourceGraphic" in2="grain" scale="${art === 'graphite' ? 3 : 11}"/></filter><pattern id="${dot}" width="${art === 'grain' ? 4 : 9}" height="${art === 'grain' ? 5 : 9}" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="${art === 'grain' ? .6 : 2.5}" fill="currentColor" opacity=".65"/></pattern></defs><g fill="currentColor">${({wash,graphite:pencil,dots,fern,peach,grain})[art] || wash}</g></svg>`;
}

// 依 id 找筆刷（詳情頁用）
function findBrush(id) {
  return brushes.find(b => b.id === id) || null;
}
