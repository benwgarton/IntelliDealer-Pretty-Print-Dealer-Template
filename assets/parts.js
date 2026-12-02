function priceDate(timeZone, date=new Date()){
  const priceDateFormatter=new Intl.DateTimeFormat("en-US",{month:"short",year:"2-digit",timeZone});
  const fields=priceDateFormatter.formatToParts(date);
  return fields.find(f=>f.type==='month').value+" '"+fields.find(f=>f.type==='year').value;
}
function formatPrice(s){
  if(!/^\$?(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d{1,2})?$/.test(s)) throw Error('Enter the retail price in dollars and cents.');
  const n=Number(s.replace(/[$,]/g,''));
  if(!Number.isSafeInteger(Math.round(n*100))) throw Error('The retail price exceeds the supported range.');
  return n.toLocaleString('en-US',{style:'currency',currency:'USD'});
}
function partFields(input){
  const p={};
  for(const key of ['make','part','store','bin','description','detail','fitment','xref','xrefPrice','price','division']) p[key]=input[key] || '';
  if(!p.store.trim()) throw Error('Enter the store for this shelf location.');
  if(!p.make.trim()) throw Error('Enter the manufacturer.');
  if(!p.part.trim() || p.part.trim()!==p.part || !/^[0-9A-Z. $/+%\-]+$/.test(p.part))
    throw Error('Use an exact Code 39 part number: uppercase letters, digits, spaces, or - . $ / + %.');
  if(p.detail && !p[p.detail].trim()) throw Error('Enter the verified '+(p.detail==='xref'?'cross-reference':'fitment')+' or choose None.');
  p.price=formatPrice(p.price.trim());
  p.priceDate=priceDate(input.timeZone);
  p.dealerName=input.dealerName;
  p.logo=input.logo;
  p.xrefPrice=p.detail==='xref' && p.xrefPrice.trim() ? formatPrice(p.xrefPrice.trim()) : '';
  return p;
}
function barcode(part){
  const target={}; JsBarcode(target,part,{format:'CODE39',mod43:false,displayValue:false});
  const raw=target.encodings[0].data;
  const available=535;
  // Keep each narrow bar at least two thermal dots and a ten-module quiet zone on both sides.
  let bars=raw, pitch=Math.min(3,Math.floor(available/(bars.length+20)));
  if(pitch<2){
    bars=raw.replace(/111|000/g,m=>m.slice(0,2));
    pitch=Math.floor(available/(bars.length+20));
  }
  if(pitch<2) throw Error('This part number needs wider stock for a readable Code 39 barcode.');
  return {bars,pitch};
}
async function render(p){
  const {bars,pitch}=barcode(p.part);
  ctx.fillStyle='#fff';ctx.fillRect(0,0,559,266);ctx.fillStyle='#000';
  fit(p.make.toUpperCase(),18,17,193,28,16,650);
  fit(p.store.trim().toUpperCase(),349,10,130,15,13,650,'right');
  fit(p.bin.trim()?'Bin '+p.bin.trim():'Bin unassigned',349,26,136,20,13,700,'right');
  fit(p.part,16,48,333,48,21,800);
  ctx.fillRect(18,98,332,2);
  if(p.detail){
    fit(p.detail==='fitment'?'FITS':'CROSS-REFERENCE',18,111,330,17,17,650);
    const reference=p[p.detail].trim();
    const caption=p.xrefPrice ? reference+'  ·  '+p.xrefPrice : reference;
    ctx.font='650 20px Roboto';
    if(p.xrefPrice && ctx.measureText(caption).width>334){
      fit(reference,17,130,334,24,16,650);
      fit(p.xrefPrice,18,156,332,20,16,650);
    }else{
      fit(caption,17,135,334,27,16,650);
    }
  }else if(p.description.trim()){
    fit(p.description.trim(),18,119,333,25,16,550);
  }
  ctx.fillRect(363,16,2,146);
  const mid=456;
  await drawBrand(p.dealerName,p.logo,mid,52);
  fit('PRICE  ·  '+p.priceDate,mid,103,164,17,17,650,'center');
  fit(p.price,mid,129,165,38,20,750,'center');
  const start=Math.max(12,Math.round((559-(bars.length+20)*pitch)/2))+10*pitch;
  for(let i=0;i<bars.length;i++) if(bars[i]==='1') ctx.fillRect(start+i*pitch,180,pitch,58);
  const image=ctx.getImageData(0,0,559,266);
  for(let i=0;i<image.data.length;i+=4){
    const v=image.data[i]<158?0:255;
    image.data[i]=image.data[i+1]=image.data[i+2]=v;
  }
  ctx.putImageData(image,0,0);
}

const ready = loadAssets('parts');
async function label(input) { await ready; await render(partFields(input)); return zebraFile(); }
