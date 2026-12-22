function setupTryBrush(brush, params = {}) {
  const panel = document.querySelector('#try-brush');
  const canvas = panel.querySelector('canvas');
  const summary = panel.querySelector('summary');
  const tools = panel.querySelector('fieldset');
  const size = panel.querySelector('#try-size');
  const opacity = panel.querySelector('#try-opacity');
  const color = panel.querySelector('#try-color');
  const mode = panel.querySelector('#try-mode');
  const paper = panel.querySelector('#try-paper');
  const preset = panel.querySelector('#try-preset');
  const undo = panel.querySelector('#try-undo');
  const clear = panel.querySelector('#try-clear');
  const save = panel.querySelector('#try-save');
  const status = panel.querySelector('#try-status');
  const ctx = canvas.getContext('2d', {willReadFrequently: true});
  const dab = document.createElement('canvas');
  dab.width = dab.height = 384;
  const ink = dab.getContext('2d');
  const shape = new Image();
  const history = [];
  let active = null;
  let loading = false;
  let ready = false;
  let painted = false;

  panel.hidden = false;
  document.querySelector('#try-open').addEventListener('click', () => {
    panel.open = true;
    summary.focus({preventScroll:true});
    panel.scrollIntoView({block:'start'});
  });

  const clamp = (n, lo, hi) => Math.min(hi, Math.max(lo, n));
  const setting = (key, fallback, lo, hi) =>
    Number.isFinite(params[key]) ? clamp(params[key],lo,hi) : fallback;
  const spacing = setting('spacing',.13,.035,1.8);
  const pressureSize = setting('pressureSize',.35,0,1);
  const pressureOpacity = setting('pressureOpacity',.25,0,1);
  const updateOutputs = () => {
    panel.querySelector('output[for="try-size"]').value = size.value;
    panel.querySelector('output[for="try-opacity"]').value = opacity.value + '%';
  };
  const applyPreset = () => {
    size.value = String(Math.round(clamp(46+(1-pressureSize)*52, 24, 148)));
    opacity.value = String(Math.round(clamp(98-pressureOpacity*42, 42, 100)));
    mode.value = spacing >= 1 ? 'dab' : 'stroke';
    updateOutputs();
    if (ready) status.textContent = '已依這支筆刷的檔案參數還原建議尺寸、濃度與模式。';
  };
  applyPreset();

  function recolor() {
    ink.globalCompositeOperation = 'source-over';
    ink.clearRect(0,0,dab.width,dab.height);
    ink.drawImage(shape,0,0,dab.width,dab.height);
    ink.globalCompositeOperation = 'source-in';
    ink.fillStyle = color.value;
    ink.fillRect(0,0,dab.width,dab.height);
  }
  function updateControls() {
    undo.disabled = !history.length || Boolean(active);
    clear.disabled = !painted || Boolean(active);
    save.disabled = !painted || Boolean(active);
  }
  async function load() {
    if (!panel.open || loading || ready) return;
    if (!ctx || !ink) {
      status.textContent = '這個瀏覽器不支援試畫板，你仍可查看上方的筆觸示意。';
      return;
    }
    loading = true;
    status.textContent = '正在載入筆尖…';
    shape.src = `brushes/masks/${brush.id}.webp`;
    try {
      await shape.decode();
      recolor();
      ready = true;
      tools.disabled = false;
      canvas.setAttribute('aria-disabled','false');
      status.textContent = '可用手指、滑鼠或觸控筆試畫。想滾動頁面時，請在畫板外滑動。';
      updateControls();
    } catch {
      status.textContent = '筆尖圖無法載入。請檢查網路後，關閉再打開試畫板。';
    } finally {
      loading = false;
    }
  }
  panel.addEventListener('toggle',load);
  if (panel.open) load();
  color.addEventListener('input',() => { if (ready) recolor(); });
  for (const input of [size,opacity]) {
    input.addEventListener('input', updateOutputs);
  }
  preset.addEventListener('click', applyPreset);
  const isDark = hex => {
    const n = parseInt(hex.slice(1),16);
    return .299*(n>>16) + .587*((n>>8)&255) + .114*(n&255) < 128;
  };
  paper.addEventListener('change', () => {
    const value = paper.value;
    canvas.className = value === 'transparent' ? 'paper-clear'
      : value === '#2a2635' ? 'paper-dark'
      : value === '#f5ecda' ? 'paper-warm' : 'paper-white';
    const darkPaper = value === '#2a2635';
    if (darkPaper && isDark(color.value)) color.value = '#f2e7ff';
    if (!darkPaper && !isDark(color.value)) color.value = '#543b81';
    if (ready) recolor();
  });

  function point(event, box) {
    return {
      x:clamp((event.clientX-box.left)*canvas.width/box.width,-128,canvas.width+128),
      y:clamp((event.clientY-box.top)*canvas.height/box.height,-128,canvas.height+128),
      p:event.pointerType === 'pen' ? clamp(event.pressure,.08,1) : .75,
    };
  }
  function diameter(p) { return Number(size.value)*(1-pressureSize*(1-p)*.72); }
  function step(p) { return Math.max(2.5,diameter(p)*spacing); }
  function stamp(x,y,p) {
    const d = diameter(p);
    ctx.globalAlpha = Number(opacity.value)/100*(1-pressureOpacity*(1-p));
    ctx.drawImage(dab,x-d/2,y-d/2,d,d);
    ctx.globalAlpha = 1;
  }
  function saveHistory() {
    history.push({pixels:ctx.getImageData(0,0,canvas.width,canvas.height),painted});
    if (history.length > 10) history.shift();
  }
  canvas.addEventListener('pointerdown',event => {
    if (!ready || active || event.button !== 0) return;
    const box = canvas.getBoundingClientRect();
    if (!box.width || !box.height) return;
    const first = point(event,box);
    saveHistory();
    painted = true;
    stamp(first.x,first.y,first.p);
    if (mode.value === 'stroke') {
      active = {id:event.pointerId,prev:first,remaining:step(first.p)};
      try { canvas.setPointerCapture(event.pointerId); }
      catch { /* The pointer may already have ended on some touch devices. */ }
    }
    updateControls();
  });
  canvas.addEventListener('pointermove',event => {
    if (!active || event.pointerId !== active.id) return;
    const box = canvas.getBoundingClientRect();
    if (!box.width || !box.height) return;
    const coalesced = event.getCoalescedEvents?.() || [];
    for (const sample of coalesced.length ? coalesced : [event]) {
      const a = active.prev, b = point(sample,box);
      const dx = b.x-a.x, dy = b.y-a.y, length = Math.hypot(dx,dy);
      let next = active.remaining;
      while (next <= length && length > 0) {
        const t = next/length, p = a.p+(b.p-a.p)*t;
        stamp(a.x+dx*t,a.y+dy*t,p);
        next += step(p);
      }
      active.prev = b;
      active.remaining = next-length;
    }
  });
  for (const name of ['pointerup','pointercancel','lostpointercapture','pointerleave']) {
    canvas.addEventListener(name,event => {
      if (!active || event.pointerId !== active.id) return;
      if (name === 'pointerleave' && canvas.hasPointerCapture(event.pointerId)) return;
      active = null;
      updateControls();
    });
  }
  undo.addEventListener('click',() => {
    const last = history.pop();
    if (!last) return;
    ctx.putImageData(last.pixels,0,0);
    painted = last.painted;
    updateControls();
  });
  clear.addEventListener('click',() => {
    if (!painted) return;
    saveHistory();
    ctx.clearRect(0,0,canvas.width,canvas.height);
    painted = false;
    updateControls();
  });
  save.addEventListener('click',() => {
    const image = document.createElement('canvas');
    image.width = canvas.width; image.height = canvas.height;
    const out = image.getContext('2d');
    if (paper.value !== 'transparent') {
      out.fillStyle = paper.value;
      out.fillRect(0,0,image.width,image.height);
    }
    out.drawImage(canvas,0,0);
    image.toBlob(blob => {
      if (!blob) { status.textContent = '目前無法匯出試畫圖。'; return; }
      const link = document.createElement('a');
      link.href = URL.createObjectURL(blob);
      link.download = `${brush.id}-nib-sketch.png`;
      document.body.append(link);
      link.click();
      link.remove();
      setTimeout(() => URL.revokeObjectURL(link.href),1000);
      status.textContent = '已送出 PNG 下載。';
    },'image/png');
  });
}
