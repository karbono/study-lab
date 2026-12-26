"use strict";
// Colour of a course. Text and bars get the closest tone that can still be read on each theme.
window.studyPaint = function(color, node = document.documentElement) {
  if (!/^#[a-f0-9]{6}$/i.test(color)) color = "#1f8a70";
  const rgb = [1,3,5].map(i => parseInt(color.slice(i,i+2),16));
  const light = c => c.map(v => (v /= 255) <= .03928 ? v/12.92 : ((v+.055)/1.055)**2.4).reduce((n,v,i) => n+v*[.2126,.7152,.0722][i],0);
  const ratio = (a,b) => { const [x,y] = [light(a),light(b)].sort((m,n) => n-m); return (x+.05)/(y+.05); };
  const tone = (back, toward, need) => {
    for (let k = 0; k <= 1; k += .05) {
      const c = rgb.map(v => Math.round(v+(toward-v)*k));
      if (ratio(c,back) >= need) return `rgb(${c})`;
    }
    return toward ? "#fff" : "#000";
  };
  const white = [255,255,255], ink = [17,19,24];
  const rWhite = ratio(rgb, white), rInk = ratio(rgb, ink);
  let fillColor = color, onCourse = "#fff";
  if (rWhite >= 4.5) {
    onCourse = "#fff";
  } else if (rInk >= 4.5) {
    onCourse = "#111318";
  } else if (rInk >= rWhite) {
    // Mid-luminance sliver: nudge fill slightly lighter until dark ink reaches AA (>= 4.6).
    onCourse = "#111318";
    fillColor = tone(ink, 255, 4.6);
  } else {
    onCourse = "#fff";
    fillColor = tone(white, 0, 4.6);
  }
  // The colour glides from one course to another, but the first one of the page is there from the start.
  const first = node === document.documentElement && !window.studyPaint.done;
  if (first) { window.studyPaint.done = true; node.style.transition = "none"; }
  for (const [name,value] of Object.entries({
    "--course": fillColor, "--on-course": onCourse,
    // Same surfaces as the tokens in style.css: the lightest panel, and the empty meter track.
    "--tone-dark": tone([41,51,58],255,4.7), "--glow-dark": tone([24,32,37],255,4.6), "--tone-light": tone([230,234,241],0,4.6),
    "--bar-dark": tone([16,19,26],255,3), "--bar-light": tone([230,234,241],0,3),
  })) node.style.setProperty(name,value);
  if (first) { void node.offsetWidth; node.style.transition = ""; }
  return fillColor;
};
window.studyStyle = function(meta, custom) {
  const style = {...{icon:"SL",short:"Study Lab",color:"#3b6fe0"},...meta?.appearance,...custom};
  style.color = studyPaint(style.color);
  document.title = style.short;
  return style;
};
