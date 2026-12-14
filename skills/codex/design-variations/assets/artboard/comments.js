const note = $("note");
const log = $("log");
const form = note.querySelector("form");
const outline = document.createElement("div");
outline.className = "outline";
let notes = [], draft, drag;

// Shift temporarily exposes the frame surface. Pointer capture owns a drag
// even when the modifier is released before the mouse button.
function quickNote(enabled) {
  if (enabled && (picking || space || drag || pointers.size)) return;
  canvas.classList.toggle("quick-note",enabled);
  if (!enabled && !drag && !note.open) outline.remove();
}
function cancelGesture() {
  drag = null;
  quickNote(false);
}
function commentMode(enabled) {
  cancelGesture();
  if (enabled) {
    selectMode(false);
    setHand(false);
    refreshNotes();
  }
  canvas.classList.toggle("noting",enabled);
  $("guidance").hidden = !enabled;
  $("comments").setAttribute("aria-pressed",enabled);
  outline.remove();
}
$("comments").onclick = () => commentMode(!canvas.classList.contains("noting"));
$("done").onclick = () => commentMode(false);
world.addEventListener("end-notes", () => commentMode(false));
world.addEventListener("view", () => { cancelGesture(); drawPins(); });
$("dismiss").onclick = () => note.close();
note.onclose = () => { outline.remove(); draft = null; };
log.querySelector("button").onclick = () => log.close();

function mark(frame, box) {
  Object.assign(outline.style, {
    left: box.x/page.width*100+"%", top: box.y/page.height*100+"%",
    width: box.w/page.width*100+"%", height: box.h/page.height*100+"%"
  });
  if (outline.parentNode !== frame.el) frame.el.append(outline);
}
function showNote(frame, item) {
  quickNote(false);
  mark(frame,item);
  $("location").textContent = page.title+" / "+frame.title+" · "+page.label;
  form.hidden = !!item.message;
  $("thread").hidden = !form.hidden;
  if (form.hidden) {
    const reply = board.replies[item.id];
    const thread = $("thread");
    thread.firstChild.textContent = item.target+"\n"+item.message;
    thread.querySelector("strong").textContent = reply ? (reply.status==="addressed" ? "Addressed" : "Needs clarification") : "Open";
    thread.lastChild.textContent = reply?.text || "";
  } else {
    draft = {id:crypto.randomUUID(), screen:page.id, frame:frame.id, ...item};
    $("target").textContent = item.target;
    $("error").textContent = "";
    form.reset();
  }
  note.showModal();
  const { left, right } = outline.getBoundingClientRect();
  const w = note.offsetWidth;
  const x = left > w+28 ? left-w-16 : right+w+28 < innerWidth ? right+16 : (innerWidth-w)/2;
  note.style.left = x+"px";
  if (!form.hidden) $("message").focus();
}
function drawPins() {
  world.querySelectorAll(".pin").forEach(pin => pin.remove());
  notes.forEach((item,i) => {
    const frame = visible.find(f => f.id === item.frame && page.id === item.screen);
    if (!frame) return;
    const pin = document.createElement("button");
    pin.className = "pin";
    pin.classList.toggle("answered",!!board.replies[item.id]);
    pin.textContent = i+1;
    pin.title = frame.title+" · "+item.message;
    pin.style.left = Math.min(96,(item.x+item.w)/page.width*100)+"%";
    pin.style.top = Math.max(2,item.y/page.height*100)+"%";
    pin.onclick = e => { e.stopPropagation(); showNote(frame,item); };
    frame.el.append(pin);
  });
  $("history").textContent = "Notes ("+notes.length+")";
}
$("history").onclick = () => {
  const list = log.querySelector("section");
  list.textContent = notes.length ? "" : "No comments yet";
  notes.forEach((item,i) => {
    const button = document.createElement("button");
    const screen = layouts.find(s => s.id === item.screen);
    const frame = screen?.frames.find(f => f.id === item.frame);
    button.textContent = (i+1)+" · "+(screen ? screen.title+" · "+screen.label : item.screen)+" / "+(frame?.title || item.frame)+" · "+(board.replies[item.id]?.status || "open")+"\n"+item.message;
    button.disabled = !frame;
    button.onclick = () => {
      log.close();
      history.pushState(null,"","#"+item.screen+"/"+item.frame);
      openView();
      showNote(visible[0],item);
    };
    list.append(button);
  });
  log.showModal();
};
let requestNumber = 0;
async function refreshNotes() {
  const current = ++requestNumber;
  try {
    const response = await fetch("/api/comments",{cache:"no-store"});
    if (!response.ok) throw new Error();
    const result = await response.json();
    if (requestNumber !== current) return;
    notes = result;
    drawPins();
  } catch {
    if (canvas.classList.contains("noting")) notify("Cannot load comments. Check the connection.");
  }
}
form.onsubmit = async event => {
  event.preventDefault();
  const message = $("message").value.trim();
  if (!message || !draft) return;
  const item = {...draft, message};
  $("post").disabled = true;
  try {
    const response = await fetch("/api/comments", {
      method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(item)
    });
    if (!response.ok) throw new Error();
    if (draft?.id === item.id) note.close();
    notify("Saved. Ask Codex to check the artboard comments when ready.");
    await refreshNotes();
  } catch {
    $("error").textContent = "Couldn’t confirm the post. Try again.";
  } finally { $("post").disabled = false; }
};

// Read the underlying document without forwarding the gesture to any controls.
function point(e, frame) {
  const rect = frame.iframe.getBoundingClientRect();
  return {
    x: Math.min(page.width-1,Math.max(0,Math.floor((e.clientX-rect.left)*page.width/rect.width))),
    y: Math.min(page.height-1,Math.max(0,Math.floor((e.clientY-rect.top)*page.height/rect.height)))
  };
}
function elementBox(frame,{x,y}) {
  const hit = frame.iframe.contentDocument?.elementFromPoint(x,y);
  const el = hit?.closest("button,a,input,select,textarea,[role=button],[data-comment]") || hit;
  if (!el) return null;
  const r = el.getBoundingClientRect();
  const left = Math.max(0,Math.floor(r.left)), top = Math.max(0,Math.floor(r.top));
  const title = el.dataset.comment || el.getAttribute("aria-label") || el.innerText?.trim().slice(0,80) || el.id || el.getAttribute("class");
  return {x:left,y:top,w:Math.min(page.width,Math.ceil(r.right))-left,h:Math.min(page.height,Math.ceil(r.bottom))-top,
    target: [el.localName,title].filter(Boolean).join(" · ").slice(0,160)};
}
function selectionRect(e) {
  const { x, y } = drag.start;
  return new DOMRect(Math.min(x,e.clientX), Math.min(y,e.clientY),
    Math.abs(x-e.clientX), Math.abs(y-e.clientY));
}

// Inside starts belong to that frame. A margin start uses the largest overlap.
function selectedRegion(rect) {
  let best = null, area = 0;
  for (const frame of drag.frame ? [drag.frame] : visible) {
    const bounds = frame.iframe.getBoundingClientRect();
    const left = Math.max(rect.left,bounds.left), top = Math.max(rect.top,bounds.top);
    const right = Math.min(rect.right,bounds.right), bottom = Math.min(rect.bottom,bounds.bottom);
    const overlap = Math.max(0,right-left) * Math.max(0,bottom-top);
    if (overlap <= area) continue;
    area = overlap;
    const x = Math.floor((left-bounds.left)/bounds.width*page.width);
    const y = Math.floor((top-bounds.top)/bounds.height*page.height);
    const w = Math.ceil((right-bounds.left)/bounds.width*page.width)-x;
    const h = Math.ceil((bottom-bounds.top)/bounds.height*page.height)-y;
    best = {frame, box:{x,y,w,h,target:"Region"}};
  }
  return best;
}

// Capture on the canvas before its pan handler, including gaps between frames.
canvas.addEventListener("pointerdown",e => {
  if (!canvas.matches(".noting,.quick-note") || space || e.button || e.target.closest("button")) return;
  e.preventDefault();
  if (drag) return;
  const surface = e.target.closest(".surface");
  const frame = visible.find(f => f.el.contains(surface));
  canvas.setPointerCapture(e.pointerId);
  drag = {frame,bounds:canvas.getBoundingClientRect(),start:{x:e.clientX,y:e.clientY},pointer:e.pointerId};
  outline.remove();
}, true);
canvas.addEventListener("pointermove",e => {
  if (drag) {
    if (e.pointerId !== drag.pointer) return;
    const rect = selectionRect(e);
    const {bounds} = drag;
    Object.assign(outline.style, {
      left: rect.left-bounds.left+"px", top: rect.top-bounds.top+"px",
      width: rect.width+"px", height: rect.height+"px"
    });
    if (outline.parentNode !== canvas) canvas.append(outline);
    return;
  }
  if (!canvas.matches(".noting,.quick-note") || space || note.open) return;
  const surface=e.target.closest(".surface");
  const frame = visible.find(f => f.el.contains(surface));
  const box = frame && elementBox(frame,point(e,frame));
  if (box) mark(frame,box);
  else outline.remove();
});
canvas.addEventListener("pointerup",e => {
  if (drag?.pointer !== e.pointerId) return;
  const rect = selectionRect(e);
  const {frame} = drag;
  const click = Math.max(rect.width,rect.height) < 5;
  const result = click ? null : selectedRegion(rect);
  drag=null;
  outline.remove();
  if (result) return showNote(result.frame,result.box);
  if (!click) return notify("Drag across part of a frame to leave a comment.");
  const box = frame && elementBox(frame,point(e,frame));
  if (box) showNote(frame,box);
});
canvas.addEventListener("lostpointercapture",e => {
  if (drag?.pointer === e.pointerId) cancelGesture();
});
window.addEventListener("blur", cancelGesture);
window.addEventListener("focus", refreshNotes);
refreshNotes();
