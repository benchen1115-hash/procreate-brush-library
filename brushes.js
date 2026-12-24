// 筆刷資料與卡片插圖 — 首頁 index.html 與詳情頁 detail.html 共用
// 新增筆刷：複製一筆並更新欄位。把 url 換成正式筆刷檔的網址或相對路徑。
// art：卡片縮圖樣式；preview：畫出來的效果圖；intro：簡短介紹；best：適合畫什麼。
// url：指向 brushes/ 底下的真實筆刷檔（相對路徑）。
const categories = ['全部', '水彩', '鉛筆素描', '漫畫網點', '植物印章', '其他'];

const brushes = [
  // ── 水彩 ──────────────────────────────────────────────
  { id: 'morning-wash', name: '晨霧水彩', english: 'Morning Mist Wash', category: '水彩', format: '.brush', keywords: ['淡彩', '暈染', '紫色', '水彩', '天空', 'watercolor', 'watercolour'], art: 'wash', url: 'brushes/morning-wash.brush', preview: 'brushes/previews/morning-wash.png',
    intro: '筆尖柔軟、邊緣會沉澱出水彩特有的深色輪廓，輕壓淡、重壓濃，顏料不會畫一畫就用完。',
    best: '風景暈染、淡彩插畫、背景色塊，以及帶霧氣的紫色天空。' },
  { id: 'peach-bloom', name: '蜜桃暈染', english: 'Peach Bloom', category: '水彩', format: '.brush', keywords: ['暖色', '橘色', '暈染', '腮紅', '光暈', 'watercolor', 'watercolour'], art: 'peach', url: 'brushes/peach-bloom.brush', preview: 'brushes/previews/peach-bloom.png',
    intro: '濃實核心＋柔順暈開，外圍帶一點淡沉澱與細顆粒，過渡平滑卻不死板。',
    best: '腮紅暈染、暖色系背景、花瓣與夢幻光暈。' },
  { id: 'tidal-wash', name: '潮汐渲染', english: 'Tidal Wash', category: '水彩', format: '.brush', keywords: ['渲染', '海洋', '藍色', '水彩', '濕邊', 'watercolor'], art: 'wash', url: 'brushes/tidal-wash.brush', preview: 'brushes/previews/tidal-wash.png',
    intro: '散布幅度更大、濕邊沉澱最強的一支水彩，一筆就能畫出顏料在紙上推擠的深色邊界。',
    best: '海面與湖水、大面積渲染、需要明顯水痕的濕畫法。' },
  { id: 'ink-bloom', name: '墨韻渲染', english: 'Ink Bloom', category: '水彩', format: '.brush', keywords: ['墨', '水墨', '黑色', '飛白', '渲染', 'ink'], art: 'ink', url: 'brushes/ink-bloom.brush', preview: 'brushes/previews/ink-bloom.png',
    intro: '濃墨中心帶飛白破口，邊緣有毛細滲出的細碎突起，畫起來像墨在宣紙上暈開。',
    best: '水墨風格插畫、題字背景、深色塊面與寫意筆觸。' },
  { id: 'pond-ripple', name: '池塘漣漪', english: 'Pond Ripple', category: '水彩', format: '.brush', keywords: ['水紋', '漣漪', '同心圓', '裝飾', 'water'], art: 'wave', url: 'brushes/pond-ripple.brush', preview: 'brushes/previews/pond-ripple.png',
    intro: '筆尖本身是同心波紋，蓋下去直接出現一圈圈水痕，重疊時會互相交錯。',
    best: '水面表現、抽象背景、裝飾性紋樣與呼吸感留白。' },
  { id: 'dawn-mist', name: '破曉薄霧', english: 'Dawn Mist', category: '水彩', format: '.brush', keywords: ['噴槍', '柔霧', '漸層', '空氣感', '淡', 'airbrush'], art: 'peach', url: 'brushes/dawn-mist.brush', preview: 'brushes/previews/dawn-mist.png',
    intro: '非常柔的高斯暈開，單次濃度刻意壓低，靠疊加慢慢堆出空氣感，不會一筆就結塊。',
    best: '逆光薄霧、膚色打底、柔焦背景與光線過渡。' },

  // ── 鉛筆素描 ──────────────────────────────────────────
  { id: 'graphite', name: '石墨手稿', english: 'Soft Graphite', category: '鉛筆素描', format: '.brush', keywords: ['鉛筆', '素描', '線稿', '速寫', '打稿', 'pencil', 'sketch'], art: 'graphite', url: 'brushes/graphite.brush', preview: 'brushes/previews/graphite.png',
    intro: '顆粒感明顯的鉛筆筆觸，輕壓出淺灰、重壓出深色石墨，自帶隨機抖動，像真的畫在紙上。',
    best: '人物線稿、速寫打稿、陰影排線與手繪感草圖。' },
  { id: 'soft-lead', name: '柔芯鉛筆', english: 'Lead Holder', category: '鉛筆素描', format: '.brush', keywords: ['鉛筆', '柔', '線稿', '2B', 'pencil'], art: 'graphite', url: 'brushes/soft-lead.brush', preview: 'brushes/previews/soft-lead.png',
    intro: '筆鋒更順、抖動更小的鉛筆，間距緊湊所以線條連續，壓力決定粗細與深淺。',
    best: '乾淨線稿、產品草圖、需要穩定線條的描邊。' },
  { id: 'chalk-pastel', name: '粉彩筆', english: 'Pastel Chalk', category: '鉛筆素描', format: '.brush', keywords: ['粉彩', '色鉛筆', '顆粒', '粗糙', 'chalk', 'pastel'], art: 'chalk', url: 'brushes/chalk-pastel.brush', preview: 'brushes/previews/chalk-pastel.png',
    intro: '邊緣破碎、內部有孔隙的粉狀筆觸，只在紙的凸點附著，留下明顯的飛白。',
    best: '粉彩插畫、粗糙質感上色、速寫與色塊堆疊。' },
  { id: 'crayon-doodle', name: '蠟筆塗鴉', english: 'Crayon Doodle', category: '鉛筆素描', format: '.brush', keywords: ['蠟筆', '塗鴉', '童趣', '紙紋', 'crayon'], art: 'chalk', url: 'brushes/crayon-doodle.brush', preview: 'brushes/previews/crayon-doodle.png',
    intro: '高對比顆粒的蠟筆，用力越重附著越多，反覆塗抹會逐漸把紙紋填滿。',
    best: '兒童風插畫、手帳塗鴉、筆記標註與溫暖質感。' },
  { id: 'charcoal-smudge', name: '炭筆抹擦', english: 'Charcoal Smudge', category: '鉛筆素描', format: '.brush', keywords: ['炭筆', '抹擦', '柔', '陰影', 'charcoal'], art: 'chalk', url: 'brushes/charcoal-smudge.brush', preview: 'brushes/previews/charcoal-smudge.png',
    intro: '沿筆觸方向拉長的柔霧筆尖，像用手指抹開炭粉，適合做大面積的柔和陰影。',
    best: '素描抹擦、陰影過渡、氛圍感背景與柔焦效果。' },

  // ── 漫畫網點 ──────────────────────────────────────────
  { id: 'halftone', name: '復古漫畫網點', english: 'Retro Halftone', category: '漫畫網點', format: '.brush', keywords: ['漫畫', '點陣', '印刷', '復古', '灰階', 'comic', 'dots'], art: 'dots', url: 'brushes/halftone.brush', preview: 'brushes/previews/halftone.png',
    intro: '一格一格的清晰圓點，間距固定、不隨壓力變形，重疊塗抹會自然加深濃度。',
    best: '漫畫印刷質感、復古海報、灰階漸層與網底效果。' },
  { id: 'halftone-fine', name: '細密網點', english: 'Fine Halftone', category: '漫畫網點', format: '.brush', keywords: ['網點', '細', '灰階', '印刷', 'halftone'], art: 'dots', url: 'brushes/halftone-fine.brush', preview: 'brushes/previews/halftone-fine.png',
    intro: '同一套網點但點更小、排得更緊，遠看像均勻的灰，近看才看得見顆粒。',
    best: '細膩灰階、膚色網點、印刷感底紋與漸層過渡。' },
  { id: 'star-sparkle', name: '星芒高光', english: 'Star Sparkle', category: '漫畫網點', format: '.brush', keywords: ['星芒', '高光', '閃耀', '裝飾', 'sparkle'], art: 'star', url: 'brushes/star-sparkle.brush', preview: 'brushes/previews/star-sparkle.png',
    intro: '四道光芒的星形印章，輕點一下就放一顆高光，散布讓大小與位置不會整齊排列。',
    best: '眼神高光、魔法效果、閃亮裝飾與夢幻氛圍。' },
  { id: 'spray-mist', name: '噴濺霧點', english: 'Spray Mist', category: '漫畫網點', format: '.brush', keywords: ['噴漆', '霧點', '噴濺', '街頭', 'spray'], art: 'star', url: 'brushes/spray-mist.brush', preview: 'brushes/previews/spray-mist.png',
    intro: '中心密集、外圍散開的隨機點群，還帶一層淡霧，像壓罐噴漆的氣勢。',
    best: '街頭塗鴉、噴漆質感、斑駁老舊效果與空氣顆粒。' },
  { id: 'ink-splatter', name: '墨點飛濺', english: 'Ink Splatter', category: '漫畫網點', format: '.brush', keywords: ['墨點', '飛濺', 'splatter', '隨機', '裝飾'], art: 'star', url: 'brushes/ink-splatter.brush', preview: 'brushes/previews/ink-splatter.png',
    intro: '大小不一的實心飛沫印章，一次蓋出一整群，比一顆顆點快而且更自然。',
    best: '水墨飛濺、血跡與污漬、張力構圖與背景破格。' },

  // ── 植物印章 ──────────────────────────────────────────
  { id: 'fern', name: '林間蕨葉', english: 'Woodland Fern', category: '植物印章', format: '.brush', keywords: ['葉子', '植栽', '植物', '蕨類', '印章', 'botanical', 'stamp'], art: 'fern', url: 'brushes/fern.brush', preview: 'brushes/previews/fern.png',
    intro: '印章型筆刷，輕點一下就蓋出一片蕨葉剪影，隨機旋轉與散佈讓排列不像制圖。',
    best: '植物插畫、圖框裝飾、森林場景與手帳拼貼。' },
  { id: 'fern-sprig', name: '細葉枝影', english: 'Fern Sprig', category: '植物印章', format: '.brush', keywords: ['細葉', '枝條', '植物', '小枝', 'botanical'], art: 'fern', url: 'brushes/fern-sprig.brush', preview: 'brushes/previews/fern-sprig.png',
    intro: '同一片蕨葉但尺寸小、散布更亂，適合一次鋪出一整叢而不會每片都一樣大。',
    best: '草叢、邊框點綴、碎花紋樣與背景植被。' },
  { id: 'blossom-stamp', name: '五瓣花印', english: 'Blossom Stamp', category: '植物印章', format: '.brush', keywords: ['花', '花瓣', '印章', '春天', 'floral'], art: 'blossom', url: 'brushes/blossom-stamp.brush', preview: 'brushes/previews/blossom-stamp.png',
    intro: '五瓣小花剪影，中心略深，隨機散佈與大小變化讓整片花看起來是自然掉落的。',
    best: '碎花圖案、春季插畫、包裝底紋與可愛風裝飾。' },
  { id: 'leaf-stamp', name: '葉片印', english: 'Leaf Stamp', category: '植物印章', format: '.brush', keywords: ['葉子', '葉脈', '植物', '印章', 'leaf'], art: 'leaf', url: 'brushes/leaf-stamp.brush', preview: 'brushes/previews/leaf-stamp.png',
    intro: '水滴形葉片帶中肋與側脈，葉脈會透出底下的紙色，蓋出來不會是一坨死黑。',
    best: '樹葉飄落、植物圖鑑風格、季節插畫與賀卡。' },
  { id: 'moss-dots', name: '苔蘚點印', english: 'Moss Dots', category: '植物印章', format: '.brush', keywords: ['苔蘚', '斑點', '苔痕', '綠', 'texture'], art: 'blossom', url: 'brushes/moss-dots.brush', preview: 'brushes/previews/moss-dots.png',
    intro: '細小顆粒以極大散布鋪開，一點一點堆出苔痕與地衣那種毛茸茸的表面。',
    best: '苔石、老牆斑駁、地面質感與自然風化效果。' },

  // ── 其他 ──────────────────────────────────────────────
  { id: 'paper-grain', name: '柔光紙紋', english: 'Soft Paper Grain', category: '其他', format: '.brush', keywords: ['紙張', '紋理', '顆粒', '底紋', '質感', 'texture', 'paper'], art: 'grain', url: 'brushes/paper-grain.brush', preview: 'brushes/previews/paper-grain.png',
    intro: '細緻顆粒的面狀筆刷，以散佈方式鋪出紙張紋理，反覆疊加也不會結塊。',
    best: '紙張底紋、顆粒質感、插畫上色前的打底。' },
  { id: 'round-pen', name: '圓頭筆', english: 'Round Pen', category: '其他', format: '.brush', keywords: ['圓頭', '線條', '中鋒', '描線', 'pen'], art: 'stroke', url: 'brushes/round-pen.brush', preview: 'brushes/previews/round-pen.png',
    intro: '邊緣乾淨的實心圓筆尖，壓力只影響粗細不影響透明度，畫出來是穩定飽和的線。',
    best: '描線、俐落線稿、插畫勾邊與需要乾淨邊緣的形狀。' },
  { id: 'marker-bold', name: '粗頭馬克筆', english: 'Bold Marker', category: '其他', format: '.brush', keywords: ['馬克筆', '粗', '標題', '手寫', 'marker'], art: 'stroke', url: 'brushes/marker-bold.brush', preview: 'brushes/previews/marker-bold.png',
    intro: '幾乎不受壓力影響的粗圓頭，一筆就是飽和色塊，收尾也不會變淡。',
    best: '標題字、重點標註、色塊平塗與海報字體。' },
  { id: 'flat-brush', name: '扁平刷', english: 'Flat Brush', category: '其他', format: '.brush', keywords: ['扁刷', '刷毛', '筆觸', '油畫', 'flat brush'], art: 'stroke', url: 'brushes/flat-brush.brush', preview: 'brushes/previews/flat-brush.png',
    intro: '橫向寬刷帶縱向刷毛條紋，筆鋒末端會分叉，畫過去留下一條條刷痕。',
    best: '厚塗上色、筆觸感背景、書法感橫掃與顏料堆疊。' },
  { id: 'acrylic-knife', name: '壓克力刮刀', english: 'Acrylic Knife', category: '其他', format: '.brush', keywords: ['壓克力', '刮刀', '厚塗', '顏料', 'palette knife'], art: 'stroke', url: 'brushes/acrylic-knife.brush', preview: 'brushes/previews/acrylic-knife.png',
    intro: '斜向刮刀痕的厚塗筆尖，邊緣會堆料變深，一次蓋出有立體感的顏料塊。',
    best: '厚塗風景、顏料質感、抽象筆觸與強烈的表面起伏。' },
  { id: 'spiral-doodle', name: '渦旋塗鴉', english: 'Spiral Doodle', category: '其他', format: '.brush', keywords: ['渦旋', '螺旋', '塗鴉', '裝飾', 'doodle'], art: 'spiral', url: 'brushes/spiral-doodle.brush', preview: 'brushes/previews/spiral-doodle.png',
    intro: '筆尖本身就是一條螺旋線，輕點就出現一組渦旋，隨機散布像手繪的塗鴉記號。',
    best: '手帳裝飾、夢境與漩渦意象、童趣圖紋與留白點綴。' },
  { id: 'grid-paper', name: '方格紙', english: 'Grid Paper', category: '其他', format: '.brush', keywords: ['方格', '格線', '筆記', '紙', 'grid'], art: 'grid', url: 'brushes/grid-paper.brush', preview: 'brushes/previews/grid-paper.png',
    intro: '整片方格線的片狀筆刷，一筆就鋪出方格底，格線粗細與間距固定不隨壓力改變。',
    best: '筆記底紙、建築草圖、UI 網格與設計稿背景。' },
  { id: 'washi-tape', name: '和紙纖維', english: 'Washi Fibers', category: '其他', format: '.brush', keywords: ['和紙', '纖維', '膠帶', '拼貼', 'washi'], art: 'grain', url: 'brushes/washi-tape.brush', preview: 'brushes/previews/washi-tape.png',
    intro: '交織的纖維線加上一層紙面霧底，蓋出來像撕開的和紙膠帶斷面。',
    best: '手帳拼貼、包裝質感、邊界裝飾與溫潤的紙感背景。' },
  { id: 'lace-scallop', name: '蕾絲花邊', english: 'Lace Scallop', category: '其他', format: '.brush', keywords: ['蕾絲', '花邊', '扇貝', '邊飾', 'lace'], art: 'grid', url: 'brushes/lace-scallop.brush', preview: 'brushes/previews/lace-scallop.png',
    intro: '上緣為波浪的扇貝邊印章，沿著一條線蓋過去就是一整排花邊。',
    best: '卡片邊飾、服飾蕾絲、可愛風分隔線與甜美裝飾。' },

  // ── 第二批：水彩 ──────────────────────────────────────
  { id: 'salt-bloom', name: '鹽花渲染', english: 'Salt Bloom', category: '水彩', format: '.brush', keywords: ['鹽花', '撒鹽', '水彩', '斑塊', '顆粒', 'watercolor'], art: 'wash', url: 'brushes/salt-bloom.brush', preview: 'brushes/previews/salt-bloom.png',
    intro: '濕畫法撒鹽的效果：顏料被推開成一圈圈空斑，斑塊邊緣留著更深的濃邊。',
    best: '星空、礦石結晶、斑駁牆面與需要偶然感的水彩背景。' },
  { id: 'cloud-veil', name: '雲霧面紗', english: 'Cloud Veil', category: '水彩', format: '.brush', keywords: ['雲', '霧', '柔', '空氣', '淡', 'cloud'], art: 'wash', url: 'brushes/cloud-veil.brush', preview: 'brushes/previews/cloud-veil.png',
    intro: '邊界完全沒有硬線的團塊筆尖，一層一疊才會浮出形狀，像雲慢慢聚起來。',
    best: '雲朵、煙霧、柔焦過渡與大面積的空氣鋪色。' },

  // ── 第二批：鉛筆素描 ──────────────────────────────────
  { id: 'cross-hatch', name: '交叉排線', english: 'Cross Hatch', category: '鉛筆素描', format: '.brush', keywords: ['排線', '交叉', '陰影', '素描', 'hatch'], art: 'hatch', url: 'brushes/cross-hatch.brush', preview: 'brushes/previews/cross-hatch.png',
    intro: '筆尖本身就是兩組交錯的細線，一筆就畫出素描的排線網，重疊會自然加深。',
    best: '陰影排線、鋼筆風插畫、復古版畫與立體感塑造。' },
  { id: 'conte-sketch', name: '孔版色粉', english: 'Conte Sketch', category: '鉛筆素描', format: '.brush', keywords: ['色粉', '孔版', '顆粒', '稜筆', 'conte'], art: 'chalk', url: 'brushes/conte-sketch.brush', preview: 'brushes/previews/conte-sketch.png',
    intro: '顆粒密集均勻的實心稜筆，附著扎實卻仍透出紙齒，比粉彩筆更乾脆。',
    best: '快速寫生、暗部壓深、人物明暗與俐落的素描筆觸。' },

  // ── 第二批：漫畫網點 ──────────────────────────────────
  { id: 'glitter-dust', name: '亮粉塵埃', english: 'Glitter Dust', category: '漫畫網點', format: '.brush', keywords: ['亮粉', '閃粉', '細點', 'bling', 'glitter'], art: 'glitter', url: 'brushes/glitter-dust.brush', preview: 'brushes/previews/glitter-dust.png',
    intro: '極細的星點以大散布撒開，遠看是一層微微發亮的薄膜，近看才是一顆顆亮粉。',
    best: '亮片指甲、夢幻濾鏡、亮部細節與節慶閃爍感。' },
  { id: 'speed-lines', name: '速度線', english: 'Speed Lines', category: '漫畫網點', format: '.brush', keywords: ['速度線', '集中線', '動態', '漫畫', 'speed'], art: 'speed', url: 'brushes/speed-lines.brush', preview: 'brushes/previews/speed-lines.png',
    intro: '筆尖是一撮尾端漸細的橫向細線，拖過去直接帶出漫畫的速度感與風壓。',
    best: '奔跑與衝刺、動作戲張力、風向表現與分鏡節奏。' },

  // ── 第二批：植物印章 ──────────────────────────────────
  { id: 'clover-stamp', name: '四葉草印', english: 'Clover Stamp', category: '植物印章', format: '.brush', keywords: ['四葉草', '幸運', '草', '印章', 'clover'], art: 'blossom', url: 'brushes/clover-stamp.brush', preview: 'brushes/previews/clover-stamp.png',
    intro: '四片帶心形凹口的葉，隨機旋轉與大小讓整片草地看起來是自然生長的。',
    best: '幸運主題、草皮點綴、春季插畫與手帳角落小裝飾。' },
  { id: 'petal-fall', name: '花瓣雨', english: 'Petal Fall', category: '植物印章', format: '.brush', keywords: ['花瓣', '飄落', '春天', '花', 'petal'], art: 'blossom', url: 'brushes/petal-fall.brush', preview: 'brushes/previews/petal-fall.png',
    intro: '水滴形花瓣帶中肋，散布幅度最大，一拖就下起一場花瓣雨。',
    best: '櫻花飄落、夢境氛圍、婚禮卡片與柔美的動態構圖。' },

  // ── 第二批：其他 ──────────────────────────────────────
  { id: 'marble-vein', name: '大理石紋', english: 'Marble Vein', category: '其他', format: '.brush', keywords: ['大理石', '石紋', '脈絡', '紋理', 'marble'], art: 'marble', url: 'brushes/marble-vein.brush', preview: 'brushes/previews/marble-vein.png',
    intro: '扭曲交錯的石紋脈絡，主脈清楚、細脈岔出，平鋪就能做出石材表面。',
    best: '石材背景、大理石紋桌面、質感包裝與高級感底圖。' },
  { id: 'rain-streak', name: '雨絲', english: 'Rain Streak', category: '其他', format: '.brush', keywords: ['雨', '雨絲', '天氣', '垂直', 'rain'], art: 'rain', url: 'brushes/rain-streak.brush', preview: 'brushes/previews/rain-streak.png',
    intro: '長短粗細不一的垂直細線，一筆鋪出整片雨幕，方向固定不會亂翹。',
    best: '雨天場景、窗玻璃水痕、哭泣氛圍與垂直向的背景肌理。' },
  { id: 'chevron-weave', name: '人字織紋', english: 'Chevron Weave', category: '其他', format: '.brush', keywords: ['人字', '織紋', '編織', '布料', 'chevron'], art: 'grid', url: 'brushes/chevron-weave.brush', preview: 'brushes/previews/chevron-weave.png',
    intro: 'V 形重複的織紋筆尖，一拖就織出一片布面，格線與角度完全固定。',
    best: '布料質感、毛衣針法、地毯紋樣與幾何底圖。' },
  { id: 'torn-paper', name: '撕紙邊', english: 'Torn Paper', category: '其他', format: '.brush', keywords: ['撕紙', '紙邊', '拼貼', '破損', 'torn'], art: 'grain', url: 'brushes/torn-paper.brush', preview: 'brushes/previews/torn-paper.png',
    intro: '上下緣破損、帶纖維毛邊的長條紙帶，蓋過去就是一條手撕的紙膠帶。',
    best: '剪貼簿、手撕邊框、拼貼構圖與復古剪報風。' },
];

// 第三批：沿用共用欄位，筆觸圖和筆尖圖各自由筆刷檔生成。
for (const [id,name,english,category,art,words,intro,best] of [
  ['backrun-wash','回流水痕','Backrun Wash','水彩','wash','水痕 回流 濕畫法 水彩 watercolor',
    '淡色中心被一圈不規則的濃色水線包住，模擬濕水彩回流留下的邊痕。','花瓣、雲影、濕畫法與斑斕底色。'],
  ['matte-gouache','厚刷水粉','Matte Gouache','水彩','peach','水粉 不透明 霧面 平塗 gouache',
    '偏方的筆尖帶細碎邊緣，中間濃實，適合像水粉一樣鋪上平整的色塊。','插畫打底、海報配色、疊色與植物色塊。'],
  ['mechanical-pencil','精描鉛筆','Mechanical Pencil','鉛筆素描','graphite','鉛筆 線稿 自動鉛筆 細線 pencil',
    '偏窄的實芯筆尖保留輕微顆粒，適合用小尺寸勾出俐落細線。','小字註記、五官細節、草圖輪廓與細排線。'],
  ['stipple-pen','點描筆','Stipple Pen','鉛筆素描','dots','點描 點畫 陰影 stipple',
    '大小不同的細點從中心向外散開，可用重疊的次數控制陰影深淺。','點描素描、復古印刷插畫與柔和的顆粒陰影。'],
  ['lightning-stamp','雷光印章','Lightning Stamp','漫畫網點','star','閃電 雷光 特效 lightning bolt',
    '一道幾何閃電，旁邊帶兩道短小的電光。','漫畫情緒符號、貼紙與閃電圖案。'],
  ['focus-burst','放射集中線','Focus Burst','漫畫網點','speed','集中線 放射 速度 漫畫 burst',
    '不等長的放射線向中央聚攏，留下可放人物、物品或文字的空白。','主角登場、表情特寫、重點分鏡與漫畫標題。'],
  ['pine-sprig','松針枝印','Pine Sprig','植物印章','fern','松針 松枝 植物 冬天 pine',
    '一根細枝兩側長滿斜出的針葉，可以單印或多層疊成松枝。','冬季賀卡、森林背景、松枝邊框。'],
  ['eucalyptus-stamp','尤加利枝印','Eucalyptus Stamp','植物印章','leaf','尤加利 桉樹 植物 印章 eucalyptus',
    '圓葉沿彎曲枝條交替排列，保留枝條和葉片之間的空隙。','花藝構圖、手帳裝飾、植物圖鑑與包裝圖案。'],
  ['dry-brush-rake','乾刷飛白','Dry Brush Rake','其他','stroke','乾刷 飛白 排刷 dry brush',
    '多條不等長的刷毛痕沿筆觸延伸，中間留下透出底色的斷裂。','木紋、粗糙邊緣、乾刷書寫與厚塗收尾。'],
  ['denim-weave','丹寧織紋','Denim Weave','其他','grid','丹寧 牛仔布 織紋 布料 denim',
    '交織格紋上有斜向的亮暗節奏，拉開看得到牛仔布的斜紋。','丹寧服裝、布料樣本與紡織背景。'],
  ['postmark-stamp','復古郵戳','Postmark Stamp','其他','spiral','郵戳 郵件 手帳 復古 postmark',
    '兩道圓環包著三條短線，帶顆粒質感，不含日期或文字，可自行加字。','剪貼簿、明信片裝飾與復古拼貼。'],
  ['cobble-pattern','卵石拼紋','Cobble Pattern','其他','marble','卵石 石道 石牆 紋理 cobble',
    '大小不一的碎石輪廓彼此相接，留下清楚的石縫；適合以印章方式排列。','石板路、花園牆面、場景草圖與不規則底紋。'],
]) {
  brushes.push({id,name,english,category,art,keywords:words.split(' '),intro,best,format:'.brush',
    url:`brushes/${id}.brush`,preview:`brushes/previews/${id}.png`});
}

const studioBrushes = [
  ['blotted-watercolor','吸水紙暈染','Blotted Watercolor','水彩','wash','吸水 紙紋 水彩 watercolor','紙面吸水後的斑駁暈染，中心濃淡不均、外緣較柔。','岩壁、秋葉和帶乾濕變化的水彩色塊。'],
  ['water-bead-stamp','水珠點染','Water Beads','水彩','wave','水珠 水滴 點染 水彩 drop','以不規則濃邊、淡中心和留白高光表現圓潤水珠。','露珠、玻璃水痕、雨後葉片。'],
  ['ricepaper-wash','宣紙淡染','Rice Paper Wash','水彩','wash','宣紙 淡墨 墨染 紙齒 rice paper','渲染面保留纖維狀斑點，邊緣有輕微滲開。','淡墨遠山、背景鋪色與紙上暈墨。'],
  ['broken-pencil','斷續草稿','Broken Pencil','鉛筆素描','graphite','鉛筆 草稿 斷線 飛白 sketch','短線之間留下細小斷點，拖曳時可疊出手繪線跡。','快速草圖、素描陰影和舊紙上的線稿。'],
  ['fine-pen-hatch','鋼筆細排','Fine Pen Hatching','鉛筆素描','hatch','鋼筆 排線 細線 hatch','整齊的斜向平行線，線寬稍有差異。','漫畫陰影、線刻畫和物件暗面。'],
  ['broad-chalk','寬面粉筆','Broad Chalk','鉛筆素描','chalk','粉筆 黑板 粉彩 塗抹 chalk','用寬闊筆面鋪色，留下密集粉粒和缺口。','黑板字底色、大面積素描鋪調和乾粉肌理。'],
  ['speech-balloon','對話泡泡印','Speech Balloon','漫畫網點','stroke','對話框 文字框 漫畫 氣泡 speech','空心橢圓框帶一條小尾巴，保留空白供自行加字。','對話框、手帳註記及漫畫人物台詞。'],
  ['impact-frame','驚訝爆框印','Impact Frame','漫畫網點','star','爆框 驚訝 對話 漫畫 impact','空心鋸齒框，大小不一的尖角讓輪廓更有動感。','擬聲詞、重點標題和漫畫驚訝場面。'],
  ['line-screentone','半色調斜線','Line Screentone','漫畫網點','hatch','網紋 斜線 漫畫 印刷 screentone','斜線由細到粗過渡，提供不像圓點網底的層次。','印刷網紋、漫畫暗面和復古底紋。'],
  ['ginkgo-stamp','銀杏葉印','Ginkgo Leaf','植物印章','leaf','銀杏 葉脈 秋天 葉子 ginkgo','扇形葉緣中央有一道缺口，細葉脈由葉柄向外延伸。','秋季插畫、信紙和植物圖鑑。'],
  ['reed-stamp','蘆葦枝印','Reed Stem','植物印章','fern','蘆葦 草 濕地 植物 reed','細長枝條連著狹長枝葉和飽滿穗頭。','水邊風景、野地剪影和手帳印章。'],
  ['camellia-stamp','山茶花印','Camellia Stamp','植物印章','blossom','山茶 花朵 花瓣 植物 camellia','同心瓣紋圍繞花心，和原有的五瓣小花不同。','花卉插畫、賀卡和植物拼貼。'],
  ['calligraphy-chisel','斜尖書法筆','Chisel Calligraphy','其他','stroke','書法 扁尖 筆尖 字體 calligraphy','斜切平頭筆尖隨筆畫方向拉出不同寬度。','英文字母、標題手寫和斜尖練字。'],
  ['square-marker','實心方頭筆','Square Marker','其他','stroke','方頭 麥克筆 實心 色塊 marker','偏方的實心筆尖，線段末端保留較平的收尾。','圖示、色塊、大字和粗輪廓。'],
  ['rough-burlap','粗麻布紋','Rough Burlap','其他','grid','粗麻 交織 纖維 布料 burlap','粗細紗線交織，孔隙比丹寧織紋更醒目。','麻袋、畫布和粗布材質。'],
  ['checkerboard','棋盤格印','Checkerboard','其他','grid','棋盤 方格 黑白 幾何 checker','方格以交錯實色排列，可直接蓋出一張小棋盤。','格紋貼紙、幾何圖案和圖示底板。'],
  ['bamboo-basketry','竹編斜紋','Bamboo Basketry','其他','grid','竹編 編織 竹籃 basketry','斜向交錯的條帶，保留竹篾的平行細紋。','竹籃、席面和手作圖案。'],
  ['hand-stitches','手縫虛線','Hand Stitches','其他','stroke','針腳 虛線 手縫 布料 stitch','段段短線角度略偏，像手縫時留下的針腳。','手帳邊框、布料拼貼和服裝草圖。'],
];
for (const [id,name,english,category,art,words,intro,best] of studioBrushes) {
  brushes.push({id,name,english,category,art,keywords:words.split(' '),intro,best,format:'.brush',release:'studio',
    url:`brushes/${id}.brush`,preview:`brushes/previews/${id}.png`});
}

const labBrushes = [
  ['sponge-wash','海綿拓染','Sponge Wash','水彩','wash','海綿 渲染 孔隙 watercolor','像海綿拓印的水彩，有不規則的孔隙與斑駁塊面。','苔蘚、斑駁牆面和大面積不均勻鋪色。'],
  ['glow-ring','逆光暈環','Backlit Halo','水彩','wave','光圈 暈環 水圈 halo','細環外有較淡的暈邊，中心留白。','逆光、肥皂泡、水面和光效插畫。'],
  ['twin-lead','雙線素描','Twin Lead','鉛筆素描','graphite','雙線 素描 鉛筆 排線 pencil','兩個細芯上下分布，橫拉可並行，縱向則會重疊。','並行線條、速寫、排線和裝飾線。'],
  ['graphite-rubbing','石墨拓擦','Graphite Rubbing','鉛筆素描','chalk','石墨 拓印 擦痕 顆粒 graphite','寬而柔的石墨筆面，夾雜深淺不一的紙齒。','暗部打底、鉛筆暈擦和素描紙紋。'],
  ['exclaim-stamp','驚嘆符印','Exclamation Stamp','漫畫網點','star','驚嘆號 表情 漫畫 exclamation','簡潔粗實的驚嘆號印章，下方帶圓鈍的點。','分鏡、手帳重點和貼紙。'],
  ['comic-puff','漫畫煙團','Comic Puff','漫畫網點','stroke','煙團 雲朵 漫畫 puff','由一串弧線組成的空心煙團，帶兩道小尾線。','漫畫煙塵、思考線框與手繪符號。'],
  ['maple-stamp','楓葉印','Maple Leaf','植物印章','leaf','楓葉 秋天 葉脈 maple','鋸齒葉緣和由葉柄放射的主葉脈。','秋季插畫、落葉、植物標本。'],
  ['wheat-stamp','麥穗印','Wheat Stem','植物印章','fern','麥穗 麥粒 植物 wheat','麥粒交錯排列，末端有細長的芒。','田野風景、穀物包裝及手帳裝飾。'],
  ['split-quill','飛白羽毛筆','Split Quill','其他','stroke','羽毛筆 飛白 手寫 書法 quill','斜尖筆面留出一道淺槽，轉向時線條粗細不同。','手寫字、斜筆掃線與古典裝飾。'],
  ['dash-dot','長短虛線','Dash and Dot','其他','hatch','點畫線 虛線 長短 邊框 dash','長線與小圓點交替，蓋印或橫向拖曳可形成裝飾帶。','版面分隔、手帳裁切線與製圖練習。'],
  ['leather-grain','皮革細紋','Leather Grain','其他','grain','皮革 皺紋 紋理 材質 leather','聚散不一的小塊紋路，較平滑區域留有細微顆粒。','皮革包、書封及材質練習。'],
  ['hex-tile','六角磁磚','Hex Tile','其他','grid','磁磚 六角 蜂巢 格子 hex','規整的細邊六角格，可疊印成區塊紋樣。','場景地磚、拼貼和幾何裝飾。'],
];
for (const [id,name,english,category,art,words,intro,best] of labBrushes) {
  brushes.push({id,name,english,category,art,keywords:words.split(' '),intro,best,format:'.brush',release:'lab',
    url:`brushes/${id}.brush`,preview:`brushes/previews/${id}.png`});
}

const atelierBrushes = [
  ['coffee-ring','咖啡漬圈','Coffee Ring','水彩','wash','咖啡 漬圈 水痕 渲染 ring','深淺兩道不規則濃邊，中心留下淺淡積色，像杯底留下的圓痕。','復古手帳、咖啡主題插畫與圓形底紋。'],
  ['indigo-dip','藍染浸暈','Indigo Dip','水彩','wave','藍染 浸染 布紋 分層 indigo','色階一層層往外淡出，保留布料交織的細微紋理。','染布、和風背景與漸層色塊。'],
  ['wet-on-wet','濕上加濕','Wet on Wet','水彩','wash','濕畫 暈開 柔邊 水彩 bleed','極柔的散開染斑，沒有明顯輪廓，適合疊出空氣感。','天空、霧氣、柔光背景與大面積底色。'],
  ['aurora','極光薄染','Aurora Veil','水彩','wave','極光 光帶 夢幻 條帶 aurora','随波形起伏的柔光帶，帶細密直向絲紋。','夜空、光效、夢境插畫與抽象背景。'],
  ['iridescent','珠光暈染','Iridescent Bloom','水彩','wash','珠光 虹彩 同心 顆粒 pearl','細密同心波紋摻著零星亮點，像水面上的珠光。','泡泡、貝殼、光暈與奇幻質感。'],
  ['silverpoint','銀尖筆','Silverpoint','鉛筆素描','graphite','銀尖 細線 金屬 素描 silverpoint','極細而銳利的金屬芯，附有零散亮粒，線條清爽。','精細素描、珠寶草圖與乾淨線稿。'],
  ['charcoal-block','炭條側鋒','Charcoal Block','鉛筆素描','chalk','炭條 側鋒 粗獷 裂痕 charcoal','寬扁炭塊側面擦出來的粗礪色面，帶斜向裂口。','靜物暗面、大幅素描與張力背景。'],
  ['tri-hatch','三向排線','Triple Hatch','鉛筆素描','hatch','三向 交叉 排線 網陰影 hatch','三組不同角度的細線交織，疊出緊密陰影。','體塊暗部、版畫感與精細陰影。'],
  ['eraser','橡皮提亮','Eraser Lift','鉛筆素描','chalk','橡皮 擦亮 提白 擦屑 eraser','柔邊擦拭痕搭配細小擦屑，用來把深色『擦』回來。','高光提亮、雲霧與鉛筆畫修飾。'],
  ['contour-lead','輪廓軟芯','Contour Lead','鉛筆素描','graphite','輪廓 軟芯 橢圓 紙齒 contour','偏扁的柔軟筆芯，留得住素描紙的顆粒感。','人體輪廓、速寫與柔和陰影。'],
  ['dot-gradient','漸層網點','Gradient Dots','漫畫網點','dots','漸層 網點 張力 漫畫 screentone','單枚印記內由大點遞減到小點，可直接排出明暗過渡。','漫畫暗面、情緒特寫與印刷感背景。'],
  ['heart-burst','愛心泡泡印','Heart Burst','漫畫網點','star','愛心 泡泡 光點 手帳 heart','空心愛心外圍散著小光點，蓋印即可成為裝飾。','卡片、貼紙、分鏡與手帳標記。'],
  ['motion-swish','速度弧線','Motion Swish','漫畫網點','speed','速度線 弧線 動作 漫畫 motion','四道粗細不一的平行弧線，順著手勢拉出方向感。','動作分鏡、飛馳效果與動態裝飾。'],
  ['panel-frame','分鏡框印','Panel Frame','漫畫網點','ink','分鏡 漫畫 框線 方格 panel','厚實的直角漫畫框，角落附兩道短裝飾線。','漫畫分鏡、四格排版與手帳框格。'],
  ['wave-tone','波浪網點','Wave Screentone','漫畫網點','hatch','波浪 網紋 印刷 條紋 wave','隨正弦起伏的細波浪線，排在一起會形成流動網底。','水景、布料暗面與復古印刷底紋。'],
  ['lotus-stamp','蓮花印','Lotus Stamp','植物印章','blossom','蓮花 花瓣 花心 印章 lotus','多層尖瓣輪廓襯著實心花心與一道水平水線。','水面插畫、卡片、禪意手帳。'],
  ['rose-stamp','玫瑰印','Rose Spiral','植物印章','blossom','玫瑰 螺旋 花瓣 花印 rose','由內向外舒展的螺旋花瓣線，簡約又有花形辨識度。','花束卡片、包裝紙與植物拼貼。'],
  ['cactus-stamp','仙人掌印','Cactus Stamp','植物印章','fern','仙人掌 沙漠 刺 植物 cactus','掌狀莖連同兩側短臂，莖上帶細刺與小絮點。','沙漠場景、盆栽貼紙與手帳印章。'],
  ['acorn-stamp','橡果印','Acorn Stamp','植物印章','leaf','橡果 果實 帽殼 秋天 acorn','飽滿果實配上格紋帽殼與短柄，秋日氣息明確。','秋季插畫、森林標本與包裝裝飾。'],
  ['vine-corner','藤蔓角花','Vine Corner','植物印章','fern','藤蔓 卷鬚 角花 裝飾 vine','彎曲主藤兩側長出小葉，適合蓋在版面角落。','請柬邊角、手帳框飾與花邊。'],
  ['gold-leaf','金箔貼片','Gold Leaf','其他','glitter','金箔 貼片 碎裂 金屬 foil','不規則多邊形的碎箔片聚散分布，留下自然的縫隙。','金色點綴、賀卡、拼貼與畫框裝飾。'],
  ['seal-stamp','朱印方章','Seal Stamp','其他','spiral','朱印 方章 篆刻 郵印 seal','粗框方章內有相互銜接的篆刻線，不含文字。','落款、封蠟感裝飾與和風卡片。'],
  ['seigaiha','青海波','Seigaiha','其他','wave','青海波 波浪 同心 半圓 和風','層疊的同心半圓波紋，是經典的和風幾何紋樣。','和風布紋、背景填充與包裝紙。'],
  ['music-note','音符印','Music Note','其他','grain','音符 八分音符 旋律 手帳 music','雙八分音符連桿與兩枚厚實符頭，可直接蓋印。','樂譜裝飾、手帳記錄與貼紙。'],
];
for (const [id,name,english,category,art,words,intro,best] of atelierBrushes) {
  brushes.push({id,name,english,category,art,keywords:words.split(' '),intro,best,format:'.brush',release:'atelier',
    url:`brushes/${id}.brush`,preview:`brushes/previews/${id}.png`});
}

const atlasBrushes = [
  ['tea-stain','茶漬染','Tea Stain','水彩','wash','茶漬 水痕 暖褐 暈染 tea','不規則的深褐外圈包著淡茶色沉積，邊緣會隨紙紋滲出零星小點，像杯底擱久留下的圓痕。','復古手帳、羊皮紙底紋、咖啡與茶主題插畫。'],
  ['alcohol-ink','酒精墨流','Alcohol Ink','水彩','ink','酒精墨 流動 脈絡 染色 alcohol','墨色在酒精帶出的紋路間流動，形成細密分岔與深淺交錯的有機脈絡。','抽象流體畫、染料質感、夢幻背景與大理石紋。'],
  ['granulation','礦物顆粒','Granulation','水彩','grain','顆粒 沉澱 礦物 粗紋 granulation','顏料沉積在紙張凹處，留下均勻又有層次的粗粒感，堆疊時更明顯。','岩石、土壤、天空顆粒與水彩紙紋練習。'],
  ['lift-edge','吸邊提色','Lift Edge','水彩','peach','吸邊 提色 單側 淡出 lift','一側濃、一側淡的斜向筆觸，像沒乾時用紙吸走一半顏色，過渡自然又有方向感。','光影交界、雲層亮面、留白過渡與體塊塑形。'],
  ['bloom-burst','開花水痕','Bloom Burst','水彩','wash','開花 水痕 花瓣 暈開 bloom','中心柔濃、外圍綻放七道不規則水痕，一筆就有花朵在水中散開的層次。','花卉背景、水彩暈染示範與夢境光斑。'],
  ['mist-layer','薄霧疊染','Mist Layer','水彩','rain','薄霧 柔霧 水平 疊染 mist','低濃度的橫向柔霧帶，反覆疊加也不易結塊，適合一層層堆出空氣距離。','山嵐、清晨煙霧、遠景柔化與氛圍底色。'],
  ['wet-edge-arc','新月水痕','Wet Edge Arc','水彩','wave','新月 水痕 濕邊 弧線 arc','半月形濕邊濃積在弧上，內側只留淡淡水色，蓋在畫面上像一滴水剛擴散開。','水面漣漪、圓形構圖、月相與裝飾性水痕。'],
  ['pigment-pool','顏料積池','Pigment Pool','水彩','ink','積池 沉澱 濃邊 水彩 pool','外圈深、中心厚實的顏料積聚，帶不規則毛邊與細顆粒，重量感很強。','深色焦點、夜空量塊、濃墨主體與陰影積色。'],
  ['wash-gradient','漸層刷染','Wash Gradient','水彩','wash','漸層 刷染 橫向 平塗 gradient','從左到右由濃轉淡的寬幅刷染，摻著細微刷毛絲紋，一筆就能鋪出明暗。','天空漸層、背景打底、海面與大面積色塊。'],
  ['sun-bleach','日曬退色','Sun Bleach','水彩','chalk','日曬 退色 斑駁 留白 bleach','色塊中被曬出零散淺洞與不規則退色，保留淡淡底色的同時帶出舊纸感。','老照片、復古海報、舊布與時光感背景。'],
  ['carbon-pencil','碳精筆','Carbon Pencil','鉛筆素描','graphite','碳精 深黑 細粒 素描 carbon','筆芯 Soft 而黑，帶均勻細碳粒，壓重時接近純黑、輕壓則是灰調。','靜物素描、深線稿、陰影加重與版畫感線條。'],
  ['colored-pencil','色鉛筆','Colored Pencil','鉛筆素描','chalk','色鉛筆 蠟質 顆粒 疊色 colored','蠟質顆粒會在紙齒上聚成小塊，反覆疊色能做出飽和度高卻仍看見紙紋的色面。','色鉛插畫、植物上色、手帳標註與混色練習。'],
  ['hatch-fan','扇形排線','Fan Hatch','鉛筆素描','hatch','扇形 排線 放射 陰影 hatch','以同一端點放射出去的細密排線，角度與間距整齊，帶手繪鉛筆的輕微粗細差異。','體塊暗部、透視放射線、服飾褶皺與版畫陰影。'],
  ['cross-stipple','交叉點描','Cross Stipple','鉛筆素描','dots','點描 交叉 網陰影 stipple','兩組斜向細點交錯，近看是獨立墨點、遠看形成綿密灰面，不會結成死黑。','素描過渡、復古插畫陰影、版畫點描與紙感紋理。'],
  ['wood-grain-lead','木紋鉛芯','Wood Grain Lead','鉛筆素描','stroke','木紋 鉛芯 條紋 直向 wood','橢圓筆芯內帶縱向波動的木紋絲路，畫長線時會留下自然的深淺節奏。','木質紋理、木器寫生、自然材質與手工感線條。'],
  ['sketch-flick','挑筆勾線','Sketch Flick','鉛筆素描','graphite','挑筆 勾線 飛白 速寫 flick','一頭尖、一頭收的扁長墨蹟，順勢甩出即成帶飛白的速度線，起收筆很俐落。','速寫衣褶、頭髮髮梢、動作線與手寫批註。'],
  ['soft-blend','棉棒暈擦','Soft Blend','鉛筆素描','chalk','棉棒 暈擦 柔化 擦開 blend','扁長柔霧筆尖，像用棉棒順著筆勢把炭粉抹開，只留下淡淡過渡而不加新線。','陰影柔化、雲霧、肌膚過渡與素描抹擦。'],
  ['charcoal-dust','炭粉撲','Charcoal Dust','鉛筆素描','chalk','炭粉 撲 粉狀 顆粒 dust','一次蓋下數百粒大小不一的炭粉，中心密、外圍散，適合快速鋪出粗獷粉質。','炭筆背景、粗粒陰影、街頭質感與噴灑效果。'],
  ['graphite-sharpen','削尖鉛芯','Sharpened Graphite','鉛筆素描','graphite','削尖 細芯 精準 線稿 sharp','中心是銳利深芯，外圈帶一圈淡淡削痕，適合需要精準控制的細線與小細節。','精細線稿、珠寶設計、建築細節與微小文字。'],
  ['paper-tooth','紙齒擦痕','Paper Tooth','鉛筆素描','grain','紙齒 擦痕 粗糙 留白 tooth','只附著在凸起的紙齒上，留下斷續不均的擦痕，越輕越能看見紙的纤维。','粗糙紙感、布面擦色、復古肌理與淡陰影。'],
  ['question-stamp','問號印','Question Mark','漫畫網點','star','問號 符號 對話 漫畫 question','粗筆問號印章，帶圓潤轉折，蓋在角色旁邊就能直接表達疑惑。','漫畫表情、手帳標記、貼紙與對話裝飾。'],
  ['bang-word','擬聲爆框','Bang Burst','漫畫網點','star','擬聲 爆框 尖角 漫畫 bang','二十道銳角向外爆開的中空爆炸框，留白處可手寫擬聲詞或對話。','動作分鏡、衝擊場面、擬聲字與海報標題。'],
  ['sweat-drop','汗滴印','Sweat Drop','漫畫網點','peach','汗滴 水滴 表情 漫畫 sweat','一滴飽滿淚珠加上旁邊兩道短線，是漫畫裡最經典的尷尬與緊張符號。','角色表情、搞笑分鏡、貼紙與情緒標註。'],
  ['sleep-z','睡眠 Z 印','Sleep Z','漫畫網點','star','睡眠 Z 睡覺 漫畫 sleep','由小到大三枚 Z 沿斜線飄起，象徵熟睡與放空，蓋印即可使用。','睡眠場景、放鬆氛圍、手帳與可愛貼紙。'],
  ['dot-mesh','菱格網點','Diamond Mesh','漫畫網點','dots','菱格 交錯 網點 印刷 mesh','錯位排列的圓點構成菱形網底，點距穩定，大面積鋪設也不會顯得雜亂。','漫畫網底、印刷底紋、包裝紙與服裝花紋。'],
  ['halftone-ring','圓環網點','Halftone Ring','漫畫網點','dots','圓環 同心 點陣 印刷 ring','四圈由外而內遞減的點陣，形成同心圓焦點，適合當集中線的柔化版本。','視覺焦點、背景聚焦、復古海報與特效光圈。'],
  ['comic-cross','注意力叉印','Attention Cross','漫畫網點','star','叉印 注意力 記號 醒目 cross','兩道粗斜叉搭配角落短線，用來強調重點或標記出錯的位置。','重點提示、錯題標記、分鏡指示與手帳符號。'],
  ['speed-dash','斜向速度線','Speed Dash','漫畫網點','speed','速度線 斜線 動作 漫畫 speed','多條粗細交替的平行斜線，沿筆勢重複排開就有衝刺與移動的張力。','奔馳分鏡、動作特效、風切感與動態背景。'],
  ['burst-star','銳角星爆','Burst Star','漫畫網點','star','星爆 銳角 閃光 衝擊 burst','二十八道長短交錯的銳角星形，實心蓋印，比較圓的星芒更有爆發力。','衝擊特效、魔法閃光、貼紙與能量爆發。'],
  ['tone-mist','霧面網點','Tone Mist','漫畫網點','grain','霧面 網點 灰階 柔化 mist','細小墨點聚成柔霧狀灰面，內側濃、外緣淡，是漫畫網點與噴漆之間的質感。','情緒陰影、柔焦灰階、霧氣與夢境分鏡。'],
  ['monstera','龜背葉印','Monstera','植物印章','leaf','龜背葉 裂葉 熱帶 植物 monstera','大片裂葉剪影連同葉柄，葉面上留有多處裂口與孔洞，熱帶氣息明確。','熱帶植物插畫、卡片、包裝紙與室內裝飾。'],
  ['lavender','薰衣草枝','Lavender Sprig','植物印章','fern','薰衣草 花穗 枝條 植物 lavender','細直花莖兩側交錯長出小花苞，蓋一次就是一整串瘦長花穗。','花草卡、香氛包裝、手帳拼貼與田園風裝飾。'],
  ['sunflower','向日葵印','Sunflower','植物印章','blossom','向日葵 花瓣 花盤 太陽 sunflower','十二片尖瓣環繞實心花盤，形狀飽滿，適合單獨當主花或重複排成花田。','夏日插畫、包裝主視覺、貼紙與花束配置。'],
  ['tulip','鬱金香印','Tulip','植物印章','blossom','鬱金香 杯狀 花莖 春天 tulip','三瓣杯狀花冠連同長莖與兩片捲葉，線條簡潔，很好辨認。','春季卡片、花園記錄、手帳與文具圖案。'],
  ['pine-cone','松果印','Pine Cone','植物印章','leaf','松果 鱗片 森林 秋天 pine','由下而上交疊的弧形鱗片排成錐狀，看似複雜但一蓋就成型。','秋日森林、標本收集、包裝與自然主題手帳。'],
  ['mushroom','蘑菇印','Mushroom','植物印章','leaf','蘑菇 傘蓋 菌摺 森林 mushroom','圓傘蘑菇配上菌褶線與厚短菌柄，帶童話感又保留植物標本的俐落。','森林插畫、童書、貼紙與秋日手帳。'],
  ['ivy-leaf','常春藤葉','Ivy Leaf','植物印章','leaf','常春藤 掌狀葉 藤蔓 ivy','五角掌狀葉片連同短柄，輪廓深刻明顯，適合沿邊框連續排列。','邊框花紋、攀援植物、請柬與古典標本。'],
  ['bamboo-leaf','竹葉印','Bamboo Leaves','植物印章','fern','竹葉 細長 東方 植物 bamboo','兩三片細長竹葉順著同一枝斜向伸展，筆鋒收得尖，有書畫的清爽感。','和風卡片、水墨配置、屏風感背景與角落點綴。'],
  ['berry-branch','漿果枝印','Berry Branch','植物印章','blossom','漿果 枝條 果實 手帳 berry','分岔細枝上簇生四枚圓漿果，果實輪廓飽滿，枝葉與果實一次蓋齊。','秋冬花環、食物插畫、卡片與包裝角落。'],
  ['lotus-pod','蓮蓬印','Lotus Pod','植物印章','blossom','蓮蓬 蓮花 池畔 植物 lotus','杯狀蓮蓬上帶整齊孔洞，下方連著長莖，與蓮花印搭配很合適。','池塘風景、禪意卡片、和風紋樣與標本頁。'],
  ['washi-tape-stripe','紙膠帶條','Washi Tape','其他','stroke','紙膠帶 斜條 拼貼 手帳 washi','略歪的斜向長條帶細微纖維，半透明感適合模仿貼在手帳上的紙膠帶。','手帳拼貼、版面分隔、包裝裝飾與便條標記。'],
  ['postage-stamp','郵票齒孔','Postage Stamp','其他','grid','郵票 齒孔 方框 復古 postage','外框帶齒孔感，內側再圍一圈細框，可直接當小小郵票框使用。','明信片、旅行手帳、信件裝飾與貼紙框。'],
  ['folder-tab','標籤頁框','Folder Tab','其他','grid','標籤頁 資料夾 索引 框線 tab','資料夾輪廓加上凸起標籤，一筆蓋出可書寫的分類框。','筆記索引、檔案分類、手帳分頁與資訊圖。'],
  ['arrow-sketch','手繪箭頭','Sketch Arrow','其他','stroke','箭頭 指示 手繪 線條 arrow','略帶抖動的微彎箭身與兩筆箭羽，指向明確卻不僵硬。','流程圖、筆記標註、簡報手寫感與引導視線。'],
  ['constellation-map','星座連線','Constellation','其他','grid','星座 連線 星點 夜空 constellation','六枚方星由細線串起成星座，蓋印就有觀星圖的靜謐感。','夜空背景、天文手帳、卡片與神祕風裝飾。'],
  ['cork-texture','軟木紋','Cork Texture','其他','grain','軟木 顆粒 板紋 材質 cork','深淺不一的橢圓軟木碎粒聚成圓形色塊，帶自然孔隙。','軟木板、留言牆、咖啡館氛圍與材質練習。'],
  ['terrazzo','水磨石','Terrazzo','其他','grain','水磨石 碎石 幾何 材質 terrazzo','不規則多邊形碎石片錯落分布在圓形內，像磨平的水磨石表面。','包裝紙、室內設計、背景花紋與文創圖案。'],
  ['chain-link','鐵鍊紋','Chain Link','其他','grid','鐵鍊 鏈條 環扣 工業 chain','相互銜接的橢圓鏈環沿斜向延展，可接連蓋出長鍊。','工業風裝飾、吊牌、分鏡邊框與五金描繪。'],
  ['fabric-pleat','布料褶皺','Fabric Pleat','其他','hatch','布料 褶皺 垂墜 條紋 pleat','隨波形起伏的細密直褶，排列起來像垂墜布簾被光掃過。','衣料暗面、窗簾、布紋背景與服裝設計圖。'],
  ['clip-paper','迴紋針印','Paper Clip','其他','stroke','迴紋針 文具 手帳 辦公 clip','一圈圈轉進去的細長迴紋針輪廓，蓋在紙角立刻有文具感。','手帳拼貼、文件標記、便利貼裝飾與文具插畫。'],
];
for (const [id,name,english,category,art,words,intro,best] of atlasBrushes) {
  brushes.push({id,name,english,category,art,keywords:words.split(' '),intro,best,format:'.brush',release:'atlas',
    url:`brushes/${id}.brush`,preview:`brushes/previews/${id}.png`});
}

const christmasBrushes = [
  ['snow-wash','雪地暈染','Snow Wash','水彩','rain','雪地 柔霧 淡藍 聖誕 snow','柔白偏藍的雪面暈染，摻著細小冰粒，重壓聚成厚雪、輕壓像飄在空氣裡的霜氣。','冬日風景、雪景卡片、聖誕背景與留白過渡。'],
  ['mulled-wine','熱紅酒染','Mulled Wine','水彩','peach','熱紅酒 酒漬 香料 聖誕 mulled','深酒紅邊緣沉積出濃厚濕邊，摻著丁香與肉桂般的細小深色微粒，暖意很足。','節慶餐桌插畫、紅酒標籤、手帳聖誕頁與暖色底紋。'],
  ['fir-wash','松針淡彩','Fir Wash','水彩','fern','松針 冷杉 淡彩 綠色 fir','斜向刷開的松綠色塊摻著細密針葉絲紋，一筆就有冷杉枝掃過的清爽節奏。','聖誕花環底色、松枝插畫、節慶卡與冬日包裝。'],
  ['candle-glow','燭光暖暈','Candle Glow','水彩','glitter','燭光 暖光 金橘 光暈 candle','中央是通透的焰形亮核，外圍兩圈暖金柔光慢慢散開，適合疊在深色畫面上。','燭光氛圍、夜色插畫、聖誕卡光效與溫暖聚焦。'],
  ['frost-pencil','霜花鉛筆','Frost Pencil','鉛筆素描','graphite','霜花 冰晶 鉛筆 窗戶 frost','六向冰晶分枝搭配細鉛粉，像在低溫玻璃上輕輕描出的霜紋，細節銳利又帶粉質。','冬日窗景、冰雪素描、聖誕卡邊角與結晶紋理。'],
  ['knit-sketch','毛衣織紋','Knit Sketch','鉛筆素描','hatch','毛衣 針織 織紋 冬季 knit','交錯排列的 V 形針目，整齊帶手繪粗細變化，接連鋪開就是一整片毛衣織面。','毛線衣插畫、圍巾毯子、冬日服裝設計與布料紋理。'],
  ['charcoal-snow','炭筆雪夜','Charcoal Snow','鉛筆素描','grain','炭筆 雪夜 留白 顆粒 charcoal','粗粒炭黑中散落不規則留白雪點，深淺對比強烈，一筆就能帶出夜雪的質感。','雪夜天空、街景速寫、版畫感插畫與深色背景。'],
  ['ribbon-leads','緞帶鉛線','Ribbon Lead','鉛筆素描','stroke','緞帶 波浪 雙線 鉛筆 ribbon','兩道平行波浪細線搭配斜向縫線，像用鉛筆順手勾勒出垂墜的禮物緞帶。','禮物包裝素描、卡片裝飾、蝴蝶結草稿與手繪分隔線。'],
  ['snowflake-stamp','雪花印章','Snowflake Stamp','漫畫網點','star','雪花 六角 結晶 印章 snowflake','六角對稱的結晶雪花，主軸帶兩組分叉與中心小六邊，單枚或散布都清晰。','聖誕卡、冬日貼紙、包装紙與冰雪特效。'],
  ['ornament-bauble','聖誕球印','Ornament Bauble','漫畫網點','dots','聖誕球 吊飾 圓球 留白 bauble','圓潤吊飾球連同吊帽與吊環，球面上留一道高光，一蓋就成型。','聖誕樹裝飾、卡片主視覺、貼紙與節慶排版。'],
  ['jingle-bell','鈴鐺印','Jingle Bell','漫畫網點','glitter','鈴鐺 聖誕 鈴舌 印章 bell','厚實鈴身加上腰帶橫線與圓鈴舌，輪廓俐落，重複排列像一串搖晃的鈴鐺。','節慶標題裝飾、卡片花邊、貼紙與手帳標記。'],
  ['candy-cane','拐杖糖印','Candy Cane','漫畫網點','spiral','拐杖糖 條紋 紅白 聖誕 candy','J 形杖身帶 45 度斜向留白條紋，像經典紅白拐杖糖，方向明確又好辨認。','聖誕包装、甜點插畫、角落裝飾與節慶小花紋。'],
  ['holly-sprig','冬青枝印','Holly Sprig','植物印章','leaf','冬青 鋸齒葉 漿果 聖誕 holly','三片鋸齒冬青葉簇生三粒圓漿果，連同短莖一次蓋齊，是最經典的聖誕葉材。','花環、卡片角飾、禮物標籤與節慶邊框。'],
  ['mistletoe','槲寄生印','Mistletoe','植物印章','fern','槲寄生 圓葉 白果 親吻 mistletoe','兩對橢圓葉沿莖對生，中央簇著三粒漿果，線條柔和，適合點綴留白處。','聖誕卡、婚禮請柬、手帳拼貼與溫柔花飾。'],
  ['fir-branch','冷杉枝印','Fir Branch','植物印章','fern','冷杉 松枝 針葉 森林 fir','主枝兩側層層張開細密松針，外輪廓自然收成錐形，比一般松針更厚實。','花環骨幹、聖誕樹插畫、包装角落與冬日標本頁。'],
  ['poinsettia','一品紅印','Poinsettia','植物印章','blossom','一品紅 聖誕紅 尖瓣 花朵 poinsettia','外八內六兩層交錯尖瓣，中心留一粒花蕊，綻放感強，單蓋就是一朵聖誕紅。','聖誕花束、卡片主花、貼紙與節慶包裝主視覺。'],
  ['gingerbread','薑餅人印','Gingerbread','其他','peach','薑餅人 糖霜 餅乾 聖誕 gingerbread','圓頭張手的薑餅人剪影，留白糖霜扣子與表情，帶手作烘焙的可愛感。','聖誕餅乾包装、卡片、貼紙與親子手作記錄。'],
  ['gift-box','禮物盒印','Gift Box','其他','grid','禮物盒 緞帶 蝴蝶結 禮物 gift','方盒上十字留白緞帶，頂端雙耳蝴蝶結一次成型，蓋在卡片上立刻有送禮感。','禮物標籤、手帳裝飾、卡片角落與包装圖案。'],
  ['bethlehem-star','伯利恒星印','Bethlehem Star','其他','star','伯利恒星 星芒 聖誕 夜空 star','八道長短交替星芒配中心亮點與細射線，比較圓潤的星光更有節慶儀式感。','聖誕樹頂星、夜空卡片、海報標題與金色點綴。'],
  ['stocking','聖誕襪印','Stocking','其他','ink','聖誕襪 毛邊 吊環 壁爐 stocking','寬襪口帶斜向留白毛邊，襪身彎出翹起的腳尖，上方還有可掛起的吊環。','壁爐場景、卡片插畫、禮物袋標籤與節慶手帳。'],
];
for (const [id,name,english,category,art,words,intro,best] of christmasBrushes) {
  brushes.push({id,name,english,category,art,keywords:words.split(' '),intro,best,format:'.brush',release:'christmas',
    url:`brushes/${id}.brush`,preview:`brushes/previews/${id}.png`});
}

// 合輯（.brushset）— 與 tools/make_brushes.py 產生的檔案對應
const brushsets = [
  { file: 'brushroom-collection.brushset', slug: 'all', name: '全集合輯', count: brushes.length, note: '一次收齊所有筆刷', featured: true },
  { file: 'brushroom-starter.brushset', slug: 'starter', name: '入門十支', count: 10, note: '第一次試畫，從這組開始', featured: true },
  { file: 'nib-atlas.brushset', slug: 'atlas', name: 'Nib 圖鑑合輯', count: atlasBrushes.length, note: '茶漬、酒精墨、擬聲印章與植物圖鑑等 50 支新作', featured: true },
  { file: 'nib-christmas.brushset', slug: 'christmas', name: 'Nib 聖誕特輯', count: christmasBrushes.length, note: '雪花、拐杖糖、冬青與禮物盒等 20 支節慶筆刷', featured: true },
  { file: 'nib-atelier.brushset', slug: 'atelier', name: 'Nib 工坊合輯', count: atelierBrushes.length, note: '咖啡漬、藍染、金箔與和風印花', featured: true },
  { file: 'nib-lab.brushset', slug: 'lab', name: 'Nib 試畫合輯', count: labBrushes.length, note: '海綿、楓葉、飛白與六角磁磚' },
  { file: 'nib-studio.brushset', slug: 'studio', name: 'Nib 新作合輯', count: studioBrushes.length, note: '水珠、漫畫印章與竹編紋' },
  { file: 'brushroom-watercolor.brushset', slug: 'watercolor', name: '水彩', note: '渲染、水痕與水粉' },
  { file: 'brushroom-pencil.brushset', slug: 'pencil', name: '鉛筆素描', note: '細線、粉彩與點描' },
  { file: 'brushroom-halftone.brushset', slug: 'halftone', name: '漫畫網點', note: '網點、閃電與集中線' },
  { file: 'brushroom-botanical.brushset', slug: 'botanical', name: '植物印章', note: '花瓣、松針與尤加利' },
  { file: 'brushroom-misc.brushset', slug: 'misc', name: '其他', note: '乾刷、厚塗與紋樣' },
];

for (const set of brushsets) {
  if (categories.slice(1).includes(set.name)) set.count = brushes.filter(b => b.category === set.name).length;
}

const palettes = {
  wash: ['#eae0f2', '#644586', '#efe4f6'],
  peach: ['#f4e2d5', '#914d36', '#f8e9df'],
  ink: ['#e6e2ee', '#2c2740', '#efeaf6'],
  wave: ['#dfeef0', '#2f6b74', '#eaf5f6'],
  graphite: ['#e9e5de', '#514d49', '#eeeae3'],
  chalk: ['#f4e7e0', '#9a5f47', '#faefe9'],
  dots: ['#f1dfe8', '#893c62', '#f7e3ed'],
  star: ['#f6edd6', '#a4761d', '#fbf5e6'],
  fern: ['#e1e9db', '#3e6247', '#e8f0e1'],
  blossom: ['#f7e3ea', '#a4405f', '#fdeef3'],
  leaf: ['#e2eee2', '#356b46', '#ecf5ec'],
  grain: ['#e8e1f1', '#5f4f82', '#efe9f7'],
  stroke: ['#e2e9f4', '#2f4f86', '#ecf1f9'],
  grid: ['#e6e8f2', '#4a5580', '#eff1f8'],
  spiral: ['#ece4f6', '#6a45a3', '#f4eefb'],
  hatch: ['#e9e6e1', '#3f3c44', '#f1eee9'],
  glitter: ['#f7efdc', '#9a7a2c', '#fdf7e8'],
  speed: ['#e3e9f3', '#3a5a8c', '#eef2fa'],
  marble: ['#eceae9', '#5c5a63', '#f5f4f3'],
  rain: ['#e0e8f2', '#3c5f86', '#eaf1f9'],
};

const ellipse = (x,y,rx,ry,opacity) => `<ellipse cx="${x}" cy="${y}" rx="${rx}" ry="${ry}" opacity="${opacity}"/>`;
const leaf = (x,y,angle,scale) => `<path transform="translate(${x} ${y}) rotate(${angle}) scale(${scale})" d="M0 0C9-16 26-20 41-11 31 0 16 5 0 0Z"/>`;
const spark = (x,y,s) => `<path transform="translate(${x} ${y}) scale(${s})" d="M0-15C1-5 5-1 15 0 5 1 1 5 0 15-1 5-5 1-15 0-5-1-1-5 0-15Z"/>`;
const flower = (x,y,s,r) => `<g transform="translate(${x} ${y}) rotate(${r}) scale(${s})">${Array.from({length:5},(_,i)=>`<ellipse cx="0" cy="-14" rx="7.5" ry="14" transform="rotate(${i*72})"/>`).join('')}<circle r="5.5" fill="#fff" opacity=".6"/></g>`;

function artwork(art, n) {
  const rough = `rough-${n}`, dot = `dot-${n}`;
  const wash = `<g transform="rotate(-14 180 83)" filter="url(#${rough})">${[[166,88,95,29,.27],[201,70,68,27,.27],[175,90,74,34,.26],[212,87,57,27,.22],[150,85,64,17,.37],[190,69,78,13,.22],[164,103,67,9,.18]].map(args => ellipse(...args)).join('')}</g>`;
  const pencil = `<g stroke="currentColor" fill="none" stroke-linecap="round" filter="url(#${rough})">${Array.from({length:26},(_,i) => `<path d="M${91+i*4} ${125-Math.sin(i*.2)*10} q${13-i*.6} ${-26-i%4*3} ${40+i%5*3} ${-76+i*.85}" opacity="${.24+i%5*.12}" stroke-width="${.55+i%4*.31}"/>`).join('')}<path d="M107 112q40-24 160-55M130 121q51-28 105-36M112 96q64-23 139-40" opacity=".44"/></g>`;
  const dots = `<g transform="rotate(-13 180 80)"><rect x="82" y="36" width="207" height="90" rx="45" fill="url(#${dot})"/><ellipse cx="193" cy="81" rx="87" ry="41" fill="none" stroke="currentColor" stroke-dasharray="1 5" opacity=".6"/><path d="M99 66h155M112 106h160" stroke="currentColor" stroke-width=".6" opacity=".22"/></g>`;
  const fern = `<g transform="rotate(18 180 85)"><path d="M145 152Q168 80 216 20M181 135q28-35 65-45" stroke="currentColor" fill="none" stroke-width="1.7"/>${Array.from({length:8},(_,i) => leaf(151+i*7,137-i*14,-20-i*3,1.14-i*.105)+leaf(151+i*7,135-i*14,197+i*3,1.02-i*.092)).join('')}${leaf(207,31,-46,.45)}${leaf(201,113,-26,.61)}${leaf(209,107,220,.53)}${leaf(224,99,-25,.50)}${leaf(232,96,219,.37)}</g>`;
  const peach = `<g filter="url(#${rough})">${[[150,82,48,36,.23],[190,85,61,42,.25],[212,78,52,33,.22],[172,63,50,21,.18],[199,91,40,25,.31],[158,97,31,24,.16],[228,59,28,17,.2]].map(args => ellipse(...args)).join('')}</g><g opacity=".36">${ellipse(107,70,2,2,1)}${ellipse(267,106,3,3,1)}${ellipse(277,96,1.5,1.5,1)}${ellipse(91,100,2,2,1)}</g>`;
  const grain = `<g transform="rotate(-12 180 81)" filter="url(#${rough})"><path d="M90 45q88-17 185 0v78q-91 18-185-2Z" opacity=".25"/><path d="M96 42q88-13 178 1v77q-93 15-178-3Z" fill="url(#${dot})"/><path d="M112 58q72-14 143-9m-150 51q79 12 157-6m-148 16q82 7 147-7" stroke="currentColor" opacity=".35" fill="none"/></g>`;
  const ink = `<g filter="url(#${rough})"><path d="M56 120q58-72 130-60t122-48" stroke="currentColor" fill="none" stroke-width="27" stroke-linecap="round" opacity=".88"/><path d="M74 142q72-44 154-30" stroke="currentColor" fill="none" stroke-width="9" stroke-linecap="round" opacity=".5"/><ellipse cx="250" cy="134" rx="17" ry="12" opacity=".72"/><ellipse cx="288" cy="120" rx="6" ry="5" opacity=".5"/><ellipse cx="112" cy="52" rx="7" ry="6" opacity=".45"/></g>`;
  const waveArt = `<g fill="none" stroke="currentColor" stroke-linecap="round"><ellipse cx="180" cy="80" rx="33" ry="15" stroke-width="3.4" opacity=".85"/><ellipse cx="180" cy="80" rx="65" ry="30" stroke-width="2.6" opacity=".6"/><ellipse cx="180" cy="80" rx="99" ry="46" stroke-width="2" opacity=".4"/><ellipse cx="180" cy="80" rx="133" ry="62" stroke-width="1.4" opacity=".22"/><path d="M44 134q38-14 76 0t76 0 76 0" stroke-width="2.2" opacity=".38"/></g>`;
  const chalk = `<g filter="url(#${rough})"><rect x="66" y="48" width="228" height="66" rx="16" fill="url(#${dot})" opacity=".85"/><rect x="78" y="58" width="204" height="46" rx="13" fill="currentColor" opacity=".18"/><path d="M88 76h186M96 96h170" stroke="currentColor" stroke-width="7" stroke-linecap="round" opacity=".42"/></g><g opacity=".55">${ellipse(98,134,4,2.5,1)}${ellipse(144,143,2.5,2,1)}${ellipse(248,136,4.5,2.5,1)}${ellipse(290,127,2,2,1)}${ellipse(74,124,3,2,1)}</g>`;
  const starArt = `<g>${spark(118,72,1.55)}${spark(212,50,.95)}${spark(256,106,1.25)}${spark(158,120,.7)}${spark(294,60,.6)}${spark(74,110,.55)}</g>`;
  const blossom = `<g>${[[112,66,1.05,-12],[184,52,.8,22],[244,84,1.2,-30],[146,116,.9,14],[214,128,.72,-8],[292,120,.6,30]].map(([x,y,s,r])=>flower(x,y,s,r)).join('')}</g>`;
  const leafArt = `<g>${[[104,64,-28,1.15],[158,102,18,1.35],[214,54,-42,.95],[258,112,26,1.05],[128,124,42,.8],[300,88,-14,.75]].map(([x,y,a,s])=>leaf(x,y,a,s)).join('')}</g>`;
  const strokeArt = `<g fill="none" stroke="currentColor" stroke-linecap="round"><path d="M54 116q70-54 148-48t106-44" stroke-width="23" opacity=".92"/><path d="M62 141q86-31 178-17" stroke-width="7" opacity=".55"/><path d="M94 60q60-25 122-15" stroke-width="3.5" opacity=".4"/></g>`;
  const gridArt = `<g stroke="currentColor" fill="none" stroke-width="1.3" opacity=".72">${Array.from({length:7},(_,i)=>`<path d="M${74+i*32} 32v100"/>`).join('')}${Array.from({length:4},(_,i)=>`<path d="M74 ${32+i*33}h192"/>`).join('')}<path d="M74 132 266 32" stroke-width="4.5" opacity=".5"/></g>`;
  const spiralArt = `<g fill="none" stroke="currentColor" stroke-linecap="round"><path d="M180 82a9 9 0 1 1-9 9a18 18 0 1 1 18-18a27 27 0 1 1-27 27a36 36 0 1 1 36-36a45 45 0 1 1-45 45" stroke-width="4.2" opacity=".9"/><path d="M92 130a6 6 0 1 1-6 6a12 12 0 1 1 12-12a18 18 0 1 1-18 18" stroke-width="2.6" opacity=".5"/></g>`;
  const hatchArt = `<g transform="rotate(-12 180 82)" stroke="currentColor" fill="none" stroke-linecap="round">${Array.from({length:13},(_,i)=>`<path d="M${78+i*13} 134 L${142+i*13} 32" stroke-width="${1.1+(i%3)*.5}" opacity="${.5+(i%4)*.12}"/>`).join('')}${Array.from({length:11},(_,i)=>`<path d="M${112+i*15} 134 L${54+i*15} 42" stroke-width="${1+(i%2)*.6}" opacity=".4"/>`).join('')}</g>`;
  const glitterArt = `<g>${Array.from({length:46},(_,i)=>{const a=i*2.399, r=Math.sqrt((i+1)/46)*112; return ellipse((180+Math.cos(a)*r*1.28).toFixed(1), (82+Math.sin(a)*r*0.60).toFixed(1), 1.1+(i%4)*.8, 1.1+(i%4)*.8, .42+(i%3)*.2)}).join('')}${spark(120,64,.7)}${spark(238,96,.55)}</g>`;
  const speedArt = `<g stroke="currentColor" fill="none" stroke-linecap="round">${Array.from({length:9},(_,i)=>`<path d="M${68+((i*37)%58)} ${44+i*10}h${112+((i*53)%88)}" stroke-width="${1.4+(i%3)*1.1}" opacity="${.34+(i%4)*.16}"/>`).join('')}</g>`;
  const marbleArt = `<g fill="none" stroke="currentColor" stroke-linecap="round"><path d="M52 130q62-18 98-54t112-30" stroke-width="4.6" opacity=".82"/><path d="M60 140q70-8 118-46t106-38" stroke-width="1.6" opacity=".48"/><path d="M94 38q46 30 80 34t86 42" stroke-width="2.2" opacity=".55"/><path d="M150 42q18 26 44 34M238 98q20 12 32 30M120 96q16 14 22 30" stroke-width="1.2" opacity=".4"/></g>`;
  const rainArt = `<g stroke="currentColor" fill="none" stroke-linecap="round">${Array.from({length:22},(_,i)=>`<path d="M${74+((i*29)%204)} ${36+((i*17)%72)}l${(i%3)-1} ${18+((i*13)%34)}" stroke-width="${.9+(i%3)*.6}" opacity="${.34+(i%4)*.16}"/>`).join('')}</g>`;
  const artMap = { wash, ink, wave: waveArt, chalk, star: starArt, blossom, leaf: leafArt,
                   stroke: strokeArt, grid: gridArt, spiral: spiralArt,
                   hatch: hatchArt, glitter: glitterArt, speed: speedArt,
                   marble: marbleArt, rain: rainArt,
                   graphite: pencil, dots, fern, peach, grain };
  const dotSize = art === 'grain' ? 4 : 9;
  const dotR = art === 'grain' ? .6 : 2.5;
  return `<svg viewBox="0 0 360 164" aria-hidden="true"><defs><filter id="${rough}" x="-20%" y="-30%" width="140%" height="160%"><feTurbulence type="fractalNoise" baseFrequency=".12 .24" numOctaves="3" seed="7" result="grain"/><feDisplacementMap in="SourceGraphic" in2="grain" scale="${art === 'graphite' ? 3 : 11}"/></filter><pattern id="${dot}" width="${dotSize}" height="${dotSize}" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="${dotR}" fill="currentColor" opacity=".65"/></pattern></defs><g fill="currentColor">${artMap[art] || wash}</g></svg>`;
}

// 依 id 找筆刷（詳情頁用）
function findBrush(id) {
  return brushes.find(b => b.id === id) || null;
}
