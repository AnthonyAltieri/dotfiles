// Fictional local player. All six treatments share the same tracks and transport.
const tracks = [
  ["Solar Drift","Mira Vale",246,0],
  ["Soft Focus","The Lumen Club",207,162],
  ["Night Garden","Iris Bay",222,84],
  ["Blue Hour","Aiko North",264,235],
  ["Six Lines","Hollow Sun",175,315],
  ["Afterimage","Mira Vale",218,44],
  ["Still Water","Atlas Wave",301,190]
];
const icons = {
  play:"M7 4v16l13-8z", pause:"M5 4h5v16H5zM14 4h5v16h-5z",
  prev:"M5 5h2v14H5zM19 5 8 12l11 7z", next:"M17 5h2v14h-2zM5 5l11 7-11 7z",
  heart:"M12 21 3.5 12.5C-3 5 6-1 12 6c6-7 15 0 8.5 6.5Z",
  shuffle:"M3 6h2c6 0 8 12 14 12h2m-3-3 3 3-3 3M3 18h2q2 0 5-4m4-5q2-3 5-3h2m-3-3 3 3-3 3",
  repeat:"M3 11V9a3 3 0 013-3h15m-3-3 3 3-3 3M21 13v2a3 3 0 01-3 3H3m3 3-3-3 3-3",
  queue:"M3 5h18M3 11h10M3 17h10m4-5v9l6-4.5z", close:"M6 6l12 12M6 18 18 6",
  bars:"M4 10v4m4-8v12m4-15v18m4-14v10m4-8v6"
};
function glyph(name) {
  const fill = ["play","pause","prev","next"].includes(name) ? "currentColor" : "none";
  return '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="'+fill+'" stroke="currentColor" stroke-linejoin="round" stroke-linecap="round" stroke-width="1.75" d="'+icons[name]+'"/></svg>';
}
function control(name, label) {
  return '<button class="'+name+'" aria-label="'+label+'">'+glyph(name)+'</button>';
}

// Draw an original screen-printed landscape. Irregular shorelines are deterministic.
function landscape() {
  let ridges = "";
  const colors = ["#f9743a","#d53e2f","#8a3351","#493264","#192944","#101f32"];
  colors.forEach((color,i) => {
    let d="M0 530";
    for (let x=0; x<=500; x+=2) {
      const slope = i%2 ? x : 500-x;
      const y = 185+i*37 + .24*slope + 28*Math.sin(x/56+i*3) + 12*Math.cos(x/22+i)
        + 4*Math.cos(x/8+i) + 2*Math.sin(x/3+i) + 2*Math.sin(x*11);
      d+="L"+x+" "+Math.round(y);
    }
    ridges+='<path d="'+d+'V530Z" fill="'+color+'"/>';
  });
  return '<svg class="art" viewBox="0 0 500 500" preserveAspectRatio="xMidYMid slice" aria-hidden="true">'+
    '<defs><linearGradient id="sky" x2="0" y2="100%"><stop stop-color="#ff602d"/><stop offset=".56" stop-color="#ffc96d"/><stop offset="1" stop-color="#ffd993"/></linearGradient>'+
    '<filter id="grain"><feTurbulence type="fractalNoise" baseFrequency=".75" numOctaves="3" stitchTiles="stitch"/></filter></defs>'+
    '<path fill="url(#sky)" d="M0 0h500v500H0z"/><circle cx="265" cy="206" r="133" fill="#fff0ac"/>'+ridges+
    '<path fill="#0c1929" d="M0 352q90 22 227 96t273-87v139H0z"/>'+
    '<path fill="none" stroke="#312733" stroke-width="3" d="M108 129q8-4 14 4 4-10 14-11m14-18q5-3 9 3 4-7 11-7m-82 6q5-3 9 3 4-7 11-7"/>'+
    '<path filter="url(#grain)" opacity=".28" style="mix-blend-mode:overlay" d="M0 0h500v500H0z"/></svg>';
}
const artwork = landscape();
const mode = location.hash.slice(1);
document.body.className = "mode-"+mode;
const main = document.querySelector("main");
const modal = document.querySelector("dialog");
const love = control("heart","Save track");
const queue = control("queue","Open queue");
const cover = '<div class="cover">'+artwork+'</div>';
const title = '<div class="track"><div><h1></h1><p></p></div>'+love+'</div>';
const transport = '<div class="transport">'+control("shuffle","Shuffle")+control("prev","Previous track")+control("play","Play")+control("next","Next track")+control("repeat","Repeat")+'</div>';
const waves = Array.from({length:70}, (_,i) => {
  const h = 12+Math.abs(62*Math.sin(i*1.91)*Math.cos(i*.12))+18*Math.abs(Math.cos(i*4));
  return '<i style="height:'+h+'%"></i>';
}).join("");
const time = '<div class="seek"><div class="wave">'+waves+'</div><input type="range" aria-label="Seek" min="0"><div class="times"><span></span><span></span></div></div>';
const head = '<header>'+glyph("bars")+'<strong>Now playing</strong>'+queue+'</header>';
const list = '<div class="list"><header><strong>Up next</strong>'+queue+'</header><div class="rows"></div></div>';
const mini = '<button class="peek queue"><small>Up next</small><span></span>'+glyph("queue")+'</button>';
const layouts = {
  a: head+cover+title+time+transport+mini,
  b: cover+head+'<article>'+title+transport+time+'</article>',
  c: '<header><strong>Side A</strong>'+queue+'</header>'+title+'<div class="record">'+cover+'</div>'+time+transport,
  d: '<header><strong>Listening</strong>'+love+'</header><article>'+cover+'<div><h1></h1><p></p></div></article>'+time+transport+list,
  e: head+'<small>STEREO &nbsp; / &nbsp; VOL. 01</small>'+title+time+transport+'<article>'+cover+'<div><small>Album</small><strong>Overland</strong></div></article>',
  chosen: head+cover+title+time+transport+mini
};
main.innerHTML = layouts[mode] || layouts.a;
const get = selector => main.querySelector(selector);
let index = 0, seconds = 81, playing = false, repeat = false, shuffled = false;
const liked = new Set();
const format = n => Math.floor(n/60)+":"+String(Math.floor(n%60)).padStart(2,"0");
const at = offset => (index + offset*(shuffled ? 3 : 1) + tracks.length) % tracks.length;
function updateTime() {
  const duration = tracks[index][2];
  get("input").value = seconds;
  get(".times span").textContent = format(seconds);
  get(".times span:last-child").textContent = format(duration);
  get(".seek").style.setProperty("--progress", seconds/duration*100+"%");
  get(".wave").querySelectorAll("i").forEach((bar,i) => bar.classList.toggle("past",i < 70*seconds/duration));
}
function showTrack() {
  const [song,artist,duration,hue] = tracks[index];
  get("h1").textContent = song;
  get("p").textContent = artist;
  get(".cover").style.filter = "hue-rotate("+hue+"deg)";
  get("input").max = duration;
  get(".heart").setAttribute("aria-pressed",liked.has(index));
  get(".play").innerHTML = glyph(playing ? "pause" : "play");
  get(".play").setAttribute("aria-label", playing ? "Pause" : "Play");
  if (get(".peek")) get(".peek span").textContent = tracks[at(1)][0]+" · "+tracks[at(1)][1];
  for (const container of document.querySelectorAll(".rows, #songs")) {
    container.replaceChildren();
    for (let k=1; k<tracks.length; k++) {
      const n=at(k);
      const [name, by, length, color] = tracks[n];
      const row=document.createElement("button");
      row.innerHTML='<i style="filter:hue-rotate('+color+'deg)"></i><span>'+name+'<small>'+by+'</small></span><time>'+format(length)+'</time>';
      row.onclick = () => { modal.close(); choose(n); };
      container.append(row);
    }
  }
  updateTime();
}
function choose(i) { index=i; seconds=0; showTrack(); }
get(".play").onclick = () => { playing = !playing; showTrack(); };
get(".next").onclick = () => choose(at(1));
get(".prev").onclick = () => choose(at(-1));
get(".heart").onclick = () => {
  if (liked.has(index)) liked.delete(index);
  else liked.add(index);
  showTrack();
};
get(".shuffle").onclick = e => {
  shuffled = !shuffled;
  e.currentTarget.setAttribute("aria-pressed",shuffled);
  showTrack();
};
get(".repeat").onclick = e => {
  repeat = !repeat;
  e.currentTarget.setAttribute("aria-pressed",repeat);
};
get("input").oninput = e => { seconds = Number(e.target.value); updateTime(); };
main.querySelectorAll(".queue").forEach(el => el.onclick = () => modal.showModal());
modal.querySelector("button").innerHTML = glyph("close");
modal.querySelector("button").onclick = () => modal.close();
setInterval(() => {
  if (!playing) return;
  seconds++;
  if (seconds >= tracks[index][2]) choose(repeat ? index : at(1));
  else updateTime();
},1000);
showTrack();
