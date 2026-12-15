function drawLine(canvas, labels, series) {
  const dpr = window.devicePixelRatio || 1;
  const w = canvas.clientWidth, h = canvas.clientHeight;
  canvas.width = w * dpr; canvas.height = h * dpr;
  const ctx = canvas.getContext('2d');
  ctx.scale(dpr, dpr);
  ctx.clearRect(0, 0, w, h);
  const all = series.flatMap(s => s.data);
  const max = Math.max(...all, 0.001);
  const padL = 44, padB = 24, padT = 12, padR = 8;
  const iw = w - padL - padR, ih = h - padT - padB;
  ctx.strokeStyle = 'rgba(20,20,20,.15)';
  ctx.fillStyle = '#141414';
  ctx.font = '11px "Courier New",monospace';
  for (let i = 0; i <= 4; i++) {
    const y = padT + ih - (ih * i) / 4;
    ctx.beginPath(); ctx.moveTo(padL, y); ctx.lineTo(w - padR, y); ctx.stroke();
    ctx.fillText((max * i / 4).toFixed(2), 4, y + 4);
  }
  const colors = ['#e63b2e', '#141414', '#ffc700'];
  series.forEach((s, si) => {
    ctx.strokeStyle = colors[si % colors.length];
    ctx.lineWidth = 2;
    ctx.beginPath();
    s.data.forEach((v, i) => {
      const x = padL + (iw * i) / Math.max(labels.length - 1, 1);
      const y = padT + ih - (ih * v) / max;
      i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
    });
    ctx.stroke();
  });
  ctx.fillStyle = '#141414';
  labels.forEach((l, i) => {
    if (labels.length > 12 && i % Math.ceil(labels.length / 12) !== 0) return;
    const x = padL + (iw * i) / Math.max(labels.length - 1, 1);
    ctx.fillText(l.slice(5), x - 12, h - 8);
  });
}

function drawBars(canvas, labels, values, color) {
  const dpr = window.devicePixelRatio || 1;
  const w = canvas.clientWidth, h = canvas.clientHeight;
  canvas.width = w * dpr; canvas.height = h * dpr;
  const ctx = canvas.getContext('2d');
  ctx.scale(dpr, dpr);
  ctx.clearRect(0, 0, w, h);
  const max = Math.max(...values, 0.001);
  const padL = 44, padB = 40, padT = 12, padR = 8;
  const iw = w - padL - padR, ih = h - padT - padB;
  const bw = (iw / labels.length) * 0.6;
  ctx.fillStyle = '#141414';
  ctx.font = '11px "Courier New",monospace';
  for (let i = 0; i <= 4; i++) {
    const y = padT + ih - (ih * i) / 4;
    ctx.fillText((max * i / 4).toFixed(2), 4, y + 4);
  }
  labels.forEach((l, i) => {
    const v = values[i];
    const x = padL + (iw * i) / labels.length + (iw / labels.length - bw) / 2;
    const bh = (ih * v) / max;
    const g = ctx.createLinearGradient(0, padT + ih - bh, 0, padT + ih);
    g.addColorStop(0, color || '#e63b2e'); g.addColorStop(1, '#ffc700');
    ctx.fillStyle = g;
    ctx.fillRect(x, padT + ih - bh, bw, bh);
    ctx.fillStyle = '#141414';
    const label = l.length > 14 ? l.slice(0, 13) + '…' : l;
    ctx.fillText(label, x + bw / 2 - 24, h - 24);
    ctx.fillText(v.toFixed(2), x + bw / 2 - 14, h - 10);
  });
}

document.addEventListener('DOMContentLoaded', () => {
  const daily = document.getElementById('chart-daily');
  if (daily) {
    const d = JSON.parse(daily.dataset.daily);
    drawLine(daily, d.map(x => x.date), [
      { data: d.map(x => x.spend) },
      { data: d.map(x => x.savings) },
    ]);
  }
  const feat = document.getElementById('chart-feature');
  if (feat) {
    const f = JSON.parse(feat.dataset.feature);
    drawBars(feat, f.map(x => x.feature), f.map(x => x.saved), '#e63b2e');
  }
  const model = document.getElementById('chart-model');
  if (model) {
    const m = JSON.parse(model.dataset.model);
    drawBars(model, m.map(x => x.model), m.map(x => x.spend), '#141414');
  }
});
