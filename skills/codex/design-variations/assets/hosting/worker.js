function validComment(note) {
  const text = (value, max) => typeof value === "string" && value.trim().length > 0 && value.length <= max;
  return note && text(note.id,36) && /^[a-f0-9-]{36}$/.test(note.id) &&
    text(note.screen,64) && text(note.frame,64) && text(note.target,160) && text(note.message,1200) &&
    [note.x,note.y,note.w,note.h].every(n => Number.isInteger(n) && n>=0 && n<=16384) &&
    note.w > 0 && note.h > 0;
}

// Access is inherited from the private Site. Only deployments can add design replies.
async function comments(request, db) {
  if (request.method === "GET") {
    const {results} = await db.prepare("SELECT * FROM comments ORDER BY rowid").all();
    return Response.json(results,{headers:{"Cache-Control":"no-store"}});
  }
  if (request.method !== "POST") return new Response(null,{status:405});
  if (request.headers.get("content-type") !== "application/json") return new Response(null,{status:415});
  const note = await request.json().catch(() => null);
  if (!validComment(note)) return new Response(null,{status:400});
  const {id, screen, frame, target, x, y, w, h, message} = note;
  await db.prepare("INSERT INTO comments (id,screen,frame,target,x,y,w,h,message) VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO NOTHING")
    .bind(id,screen,frame,target,x,y,w,h,message).run();
  return Response.json({id});
}
export default {
  async fetch(request, env) {
    const {pathname} = new URL(request.url);
    if (pathname === "/api/comments") return comments(request,env.DB);
    const file = files[pathname === "/" ? "/index.html" : pathname];
    if (!file) return new Response("Not found",{status:404});
    const [type, data] = file;
    return new Response(Uint8Array.from(atob(data), c => c.charCodeAt(0)), {
      headers: { "Content-Type":type, "Cache-Control":"no-cache" }
    });
  }
};
