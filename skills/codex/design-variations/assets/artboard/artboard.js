const $ = id => document.getElementById(id);
const canvas = $("canvas");
const world = $("world");
const help = document.querySelector("dialog");
const icons = {
  bubble:"M5 4h14a2 2 0 012 2v10a2 2 0 01-2 2h-9l-6 4v-4a2 2 0 01-1-2V6a2 2 0 012-2Z",
  pointer: "M4 3l16 10-7 1-4 7z",
  hand: "M6 12V6a1.7 1.7 0 0 1 3.4 0v5-7a1.7 1.7 0 0 1 3.4 0v7-6a1.7 1.7 0 0 1 3.4 0v7-4a1.7 1.7 0 0 1 3.4 0v6a7.5 7.5 0 0 1-13 5L2 13a1.8 1.8 0 0 1 2.6-2l1.4 1",
  plus: "M5 12h14M12 5v14", minus: "M5 12h14",
  fit: "M8 4H4v4m12-4h4v4M4 16v4h4m8 0h4v-4",
  grid: "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
  split: "M3 4h7v16H3zM14 4h7v16h-7z",
  link: "M9 15l6-6m-4-2 2-2a4.25 4.25 0 0 1 6 6l-2 2m-4 4-2 2a4.25 4.25 0 0 1-6-6l2-2",
  close: "M6 6l12 12M6 18 18 6",
  download: "M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4"
};
function icon(button, name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg","svg");
  svg.setAttribute("viewBox","0 0 24 24");
  svg.setAttribute("aria-hidden","true");
  svg.innerHTML = '<path fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round" d="'+icons[name]+'"/>';
  button.prepend(svg);
  button.setAttribute("aria-label", button.getAttribute("aria-label") || button.title || button.textContent);
}
document.querySelectorAll("[data-icon]").forEach(button => icon(button, button.dataset.icon));
$("project").textContent = board.title;
for (const item of board.screens) $("screen").add(new Option(item.title, item.id));
$("screen").disabled = board.screens.length === 1;
// A size is a separate annotation and layout space for the same live prototypes.
// The authored size keeps its original screen ID for existing links and pins.
const presets = [[320,568],[360,800],[375,667],[390,844],[412,915],[430,932],
  [768,1024],[1024,768],[1280,720],[1366,768],[1440,900],[1920,1080]];
const layouts = board.screens.flatMap(screen => {
  const alternatives = presets.filter(([w,h]) => w !== screen.width || h !== screen.height);
  return [[screen.width,screen.height], ...alternatives].map(([width,height],i) => ({
    ...screen, width, height, screen,
    id: i === 0 ? screen.id : screen.id+"@"+width+"x"+height,
    label: width+" × "+height
  }));
});
let page, frames, visible, camera, storageKey, moved = false;
let hand = false, space = false, picking = false;
let messageTimer;
const picks = new Set();
const pointers = new Map();
const clamp = n => Math.max(.04, Math.min(n, 3));
const overview = () => visible === frames;
const viewport = () => ({ width: canvas.clientWidth, height: Math.max(120, canvas.clientHeight - 70) });

function notify(message) {
  $("status").textContent = message;
  clearTimeout(messageTimer);
  messageTimer = setTimeout(() => $("status").textContent = "", 2400);
}

function createFrame(frame) {
  const el = document.createElement("section");
  el.className = frame.chosen ? "frame chosen" : "frame";
  el.dataset.id = frame.id;
  el.innerHTML = '<div class="caption"><b></b><span></span><button></button></div><div class="surface"><iframe></iframe></div>';
  el.querySelector("b").textContent = frame.chosen ? "★" : frame.id.toUpperCase();
  el.querySelector("span").textContent = frame.title;
  const action = el.querySelector("button");
  action.title = "Focus " + frame.title;
  icon(action, "fit");
  action.onclick = () => { if (!picking) navigate([frame.id]); };
  el.ondblclick = event => {
    if (!picking && event.target.closest(".caption")) navigate([frame.id]);
  };
  el.onclick = () => {
    if (!picking) return;
    if (picks.has(frame.id)) picks.delete(frame.id);
    else picks.add(frame.id);
    el.classList.toggle("selected", picks.has(frame.id));
    $("show").disabled = picks.size < 2;
    $("count").textContent = picks.size ? picks.size + " selected" : "Pick frames";
  };
  const iframe = el.querySelector("iframe");
  iframe.width = page.width;
  iframe.height = page.height;
  iframe.title = frame.title;
  iframe.onload = () => {
    const doc = iframe.contentDocument;
    if (!doc) return;
    doc.addEventListener("keydown", e => { if (e.key === "Shift" || !doc.querySelector("dialog[open]")) onKey(e); });
    doc.addEventListener("keyup", releaseModifier);
    doc.addEventListener("wheel", e => {
      if (e.ctrlKey || e.metaKey) {
        const box = iframe.getBoundingClientRect();
        const scale = box.width / page.width;
        wheel(e, box.left + e.clientX * scale, box.top + e.clientY * scale);
      }
    }, { passive:false });
  };
  iframe.src = frame.src;
  world.append(el);
  return { ...frame, el, iframe, x:0, y:0 };
}

// Apply every input delta immediately, but paint and persist only once per frame.
let pendingRender = null;
function scheduleRender() {
  if (pendingRender === null) pendingRender = requestAnimationFrame(render);
}
function flushRender() {
  if (pendingRender !== null) render();
}
window.addEventListener("pagehide", flushRender);

// World coordinates remain in product pixels. Only the content scales with the camera.
function render() {
  if (pendingRender !== null) {
    cancelAnimationFrame(pendingRender);
    pendingRender = null;
  }
  const size = viewport();
  const { x, y, z } = camera;
  world.style.setProperty("--scale", z);
  for (const frame of visible) {
    Object.assign(frame.el.style, {
      transform: "translate(" + (x+frame.x*z) + "px," + (y+frame.y*z) + "px)",
      width: page.width*z+"px", height: page.height*z+"px"
    });
  }
  const spacing = 15 * 2 ** (Math.log2(z) - Math.floor(Math.log2(z)));
  canvas.style.backgroundSize = spacing+"px "+spacing+"px";
  canvas.style.backgroundPosition = x+"px "+y+"px";
  const label = Math.round(z*100)+"%";
  if ($("zoom").textContent !== label) $("zoom").textContent = label;
  $("arrange").disabled = !overview();
  if (overview()) {
    const positions = frames.map(f => [f.id, f.x, f.y]);
    try { localStorage.setItem(storageKey, JSON.stringify({camera, positions, moved, ...size})); }
    catch { /* A blocked storage area still permits ephemeral use. */ }
  }
}

function fit() {
  const { width, height } = viewport();
  const left = Math.min(...visible.map(f => f.x));
  const top = Math.min(...visible.map(f => f.y));
  const w = Math.max(...visible.map(f => f.x)) + page.width - left;
  const h = Math.max(...visible.map(f => f.y)) + page.height - top;
  const z = clamp(Math.min((width - 48)/w, (height - 70)/h, 1.5));
  camera = {x:(width-w*z)/2-left*z, y:(height-h*z)/2+18-top*z, z};
  render();
}

function arrange() {
  if (overview()) moved = false;
  const { width, height } = viewport();
  let best = 0, columns = 1;
  for (let n=1; n<=visible.length; n++) {
    const rows = Math.ceil(visible.length/n);
    const scale = Math.min((width-48-(n-1)*28)/(n*page.width), (height-70-(rows-1)*62)/(rows*page.height));
    if (scale > best) { best = scale; columns = n; }
  }
  const scale = clamp(Math.min(best,1.5));
  visible.forEach((f,i) => {
    f.x = (i%columns)*(page.width+28/scale);
    f.y = Math.floor(i/columns)*(page.height+62/scale);
  });
  fit();
}

function restore() {
  let saved;
  try { saved = JSON.parse(localStorage.getItem(storageKey)); } catch { return false; }
  const view = saved?.camera;
  if (!Array.isArray(saved?.positions) || !view || ![view.x, view.y, view.z].every(Number.isFinite) || view.z !== clamp(view.z)) return false;
  const points = frames.map(f => saved.positions.find(p => Array.isArray(p) && p[0] === f.id));
  if (points.some(p => !p || !Number.isFinite(p[1]) || !Number.isFinite(p[2]))) return false;
  frames.forEach((f,i) => { [,f.x,f.y] = points[i]; });
  camera = view;
  moved = saved.moved === true;
  if (saved.width === viewport().width && saved.height === viewport().height) render();
  else resizeBoard();
  return true;
}

function selectMode(enabled) {
  picking = enabled;
  picks.clear();
  frames.forEach(f => f.el.classList.remove("selected"));
  canvas.classList.toggle("picking",enabled);
  $("prompt").hidden = !enabled;
  $("show").disabled = true;
  $("count").textContent = "Pick frames";
  $("compare").setAttribute("aria-pressed", enabled);
  if (enabled) { setHand(false); world.dispatchEvent(new Event("end-notes")); }
}
function navigate(ids = [], id = page.id) {
  const target = "#" + [id,...ids].join("/");
  if (location.hash !== target) history.pushState(null,"",target);
  openView();
}
function openView() {
  flushRender();
  const [screenId,...ids] = location.hash.slice(1).split("/");
  const next = layouts.find(s => s.id === screenId) || layouts[0];
  if (page !== next) {
    const changedScreen = page?.screen !== next.screen;
    page = next;
    storageKey = ["board", board.id, page.id, page.width, page.height].join(":");
    if (changedScreen) {
      $("screen").value = page.screen.id;
      document.title = board.title + " / " + page.title;
      $("size").replaceChildren();
      for (const layout of layouts.filter(l => l.screen === page.screen)) {
        const label = layout.label + (layout.id === page.screen.id ? " · Default" : "");
        $("size").add(new Option(label,layout.id));
      }
      world.replaceChildren();
      frames = page.frames.map(createFrame);
    } else {
      for (const {iframe} of frames) {
        iframe.width = page.width;
        iframe.height = page.height;
      }
    }
    $("size").value = page.id;
    canvas.classList.toggle("wide-frame",page.width >= 768);
  }
  selectMode(false);
  const matching = screenId === page.id ? frames.filter(f => ids.includes(f.id)) : [];
  visible = matching.length ? matching : frames;
  for (const frame of frames) frame.el.hidden = !visible.includes(frame);
  $("back").hidden = overview();
  $("compare").hidden = !overview() || frames.length < 2;
  $("export").hidden = visible.length !== 1;
  $("details").textContent = visible.length+(visible.length===1?" frame":" frames");
  if (!overview() || !restore()) arrange();
  world.dispatchEvent(new Event("view"));
}

function zoom(factor, x = viewport().width/2, y = viewport().height/2, dx = 0, dy = 0) {
  const z = clamp(camera.z*factor);
  const ratio = z/camera.z;
  camera = { z, x:x-(x-camera.x)*ratio+dx, y:y-(y-camera.y)*ratio+dy };
  scheduleRender();
}
function wheel(e, x, y) {
  e.preventDefault();
  if (e.ctrlKey || e.metaKey) zoom(Math.exp(-e.deltaY*.01),x,y-canvas.offsetTop);
  else zoom(1,0,0,-e.deltaX,-e.deltaY);
}
canvas.addEventListener("wheel", e => wheel(e, e.clientX, e.clientY), {passive:false});
function setHand(enabled) {
  if (enabled) world.dispatchEvent(new Event("end-notes"));
  hand = enabled;
  canvas.classList.toggle("hand",hand || space);
  $("pan").setAttribute("aria-pressed",hand);
  $("pointer").setAttribute("aria-pressed",!hand);
}
canvas.onpointerdown = e => {
  if (e.defaultPrevented || e.button || e.target.closest("button") || pointers.size >= 2) return;
  const el = e.target.closest(".frame");
  if (el && picking) return;
  const frame = !hand && !space && el ? visible.find(f => f.el === el) : null;
  if (frame && !overview()) return;
  pointers.set(e.pointerId, {x:e.clientX, y:e.clientY, frame});
  e.target.setPointerCapture(e.pointerId);
  canvas.classList.add("moving");
};
canvas.onpointermove = e => {
  const p = pointers.get(e.pointerId);
  if (!p) return;
  const dx=e.clientX-p.x, dy=e.clientY-p.y;
  const other = [...pointers.values()].find(v => v !== p);
  if (other) {
    const distance = (x,y) => Math.max(1,Math.hypot(x-other.x,y-other.y));
    zoom(distance(e.clientX,e.clientY)/distance(p.x,p.y), (p.x+other.x)/2, (p.y+other.y)/2-canvas.offsetTop, dx/2, dy/2);
    p.frame = other.frame = null;
  } else if (p.frame) {
    moved = true;
    p.frame.x += dx/camera.z;
    p.frame.y += dy/camera.z;
    scheduleRender();
  } else zoom(1,0,0,dx,dy);
  p.x=e.clientX;
  p.y=e.clientY;
};
canvas.onlostpointercapture = e => {
  if (!pointers.delete(e.pointerId) || pointers.size) return;
  canvas.classList.remove("moving");
  flushRender();
};

function onKey(e) {
  if (document.querySelector("dialog[open]") || e.ctrlKey || e.metaKey || e.altKey) return;
  if (e.key === "Shift" && !e.repeat) return quickNote(true);
  if (e.target.closest?.("input,textarea,select,[contenteditable]")) return;
  if (e.key === " " && !e.target.closest?.("button, a")) {
    e.preventDefault();
    space = true;
    setHand(hand);
  }
  if (e.key === "c") $("comments").click();
  if (e.key === "Escape") {
    if (canvas.classList.contains("quick-note") || drag) return cancelGesture();
    if (canvas.classList.contains("noting")) return $("done").click();
    if (picking) selectMode(false);
    else if (!overview()) navigate();
    else setHand(false);
  }
  if (e.key === "v") setHand(false);
  if (e.key === "h") setHand(true);
  if (e.key === "0") fit();
  if (e.key === "1") zoom(1/camera.z);
  if (e.key === "-" || e.key === "+") zoom(e.key === "-" ? .8 : 1.25);
}
function releaseModifier(e) {
  if (e.key === "Shift") quickNote(false);
  if (e.key === " " || e.type === "blur") { space = false; setHand(hand); }
}
window.onkeydown = onKey;
window.onkeyup = releaseModifier;
window.onblur = releaseModifier;
$("pointer").onclick = () => setHand(false);
$("pan").onclick = () => setHand(true);
$("out").onclick = () => zoom(.8);
$("in").onclick = () => zoom(1.25);
$("zoom").onclick = () => zoom(1/camera.z);
$("fit").onclick = fit;
$("arrange").onclick = arrange;
$("size").onchange = () => {
  navigate(overview() ? [] : visible.map(f => f.id), $("size").value);
  $("size").blur();
};
$("screen").onchange = () => navigate([], $("screen").value);
$("back").onclick = () => navigate();
$("compare").onclick = () => selectMode(!picking);
$("cancel").onclick = () => selectMode(false);
$("show").onclick = () => navigate([...picks]);
$("help").onclick = () => help.showModal();
help.querySelector("button").onclick = () => help.close();
$("copy").onclick = async () => {
  const url = new URL(location.href);
  if (overview()) url.hash = page.id;
  try { await navigator.clipboard.writeText(url.href); notify("Link copied"); }
  catch { window.prompt("Copy this link",url.href); }
};
window.onhashchange = openView;
function resizeBoard() {
  if (overview() && moved) fit();
  else arrange();
}
window.onresize = resizeBoard;
openView();
