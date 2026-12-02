const canvas = document.querySelector('canvas');
const ctx = canvas.getContext('2d', {willReadFrequently:true});
async function loadAssets() {
  await Promise.all([400,550,600,620,650,700,750,800].map(w => document.fonts.load(w+' 22px Roboto')));
}
async function drawBrand(dealerName, logo, x, y) {
  if (logo) {
    const img = new Image();
    img.src = 'dealer-logo.png';
    await img.decode();
    const scale = Math.min(146/img.width, 36/img.height);
    const w = Math.round(img.width*scale), h = Math.round(img.height*scale);
    ctx.drawImage(img,Math.round(x-w/2),Math.round(y-h/2),w,h);
  } else {
    fit(dealerName, x, y-8, 154, 18, 12, 700, 'center');
  }
}
function fit(text, x, y, width, size, minimum, weight, align='left') {
  for (let px = size; px >= minimum; px--) {
    ctx.font = weight + ' ' + px + 'px Roboto';
    const metrics = ctx.measureText(text);
    if (metrics.width <= width) {
      ctx.textAlign = align;
      ctx.fillText(text,x,y+metrics.actualBoundingBoxAscent);
      ctx.textAlign = 'left';
      return;
    }
  }
  throw Error('“' + text + '” is too long for this stock at a legible size.');
}
function zebraFile(){
  const {width,height}=canvas, stride=Math.ceil(width/8);
  const bytes=new Uint8Array(stride*height), data=ctx.getImageData(0,0,width,height).data;
  for(let y=0;y<height;y++) for(let x=0;x<width;x++)
    if(data[4*(y*width+x)]===0) bytes[y*stride+(x>>3)] |= 128>>(x%8);
  const hex=Array.from(bytes,b=>b.toString(16).padStart(2,'0')).join('').toUpperCase();
  return '^XA\n^LH0,0^FO0,0^GFA,'+bytes.length+','+bytes.length+','+stride+','+hex+'^FS\n^PQ1^XZ\n';
}
