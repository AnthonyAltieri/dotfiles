// Snapshot a self-contained, same-origin prototype at its authored viewport.
$("export").onclick = async () => {
  const frame = visible[0];
  const doc = frame.iframe.contentDocument;
  try {
    const clone = doc.documentElement.cloneNode(true);
    const styles = [...doc.styleSheets].map(sheet =>
      Array.from(sheet.cssRules, rule => rule.cssText).join("\n")
    ).join("\n");
    clone.querySelectorAll("style, link").forEach(node => node.remove());
    const css = doc.createElement("style");
    css.textContent = styles + "\n*{animation:none!important;transition:none!important;scrollbar-width:none!important}";
    clone.querySelector("head").append(css);
    const source = doc.querySelectorAll("body, body *");
    clone.querySelectorAll("body, body *").forEach((node,i) => {
      const original = source[i];
      if (original.scrollTop || original.scrollLeft) {
        for (const child of node.children) child.style.translate = -original.scrollLeft+"px "+-original.scrollTop+"px";
      }
      if (node.tagName === "INPUT") node.setAttribute("value", original.value);
    });
    clone.querySelectorAll("script").forEach(node => node.remove());
    const html = new XMLSerializer().serializeToString(clone);
    const {width,height} = page;
    const svg = '<svg xmlns="http://www.w3.org/2000/svg" width="'+width+'" height="'+height+'"><foreignObject width="100%" height="100%">'+html+'</foreignObject></svg>';
    const image = new Image();
    image.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(svg);
    await image.decode();
    const output = document.createElement("canvas");
    output.width = width;
    output.height = height;
    output.getContext("2d").drawImage(image,0,0);
    const link = document.createElement("a");
    link.download = page.id+"-"+frame.id+".png";
    link.href = output.toDataURL();
    link.click();
  } catch {
    notify("Export unavailable. Capture the frame in your browser.");
  }
};
