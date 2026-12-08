function unitFields(input) {
  const value = id => (input[id] || '').trim();
  const unit = {make:value('make'), model:value('model'), stock:value('stock'), serial:value('serial'), division:value('division')};
  if (!unit.make || !unit.model || !unit.serial) throw Error('Enter the make, model, and full serial number.');
  if (!/^[A-Za-z0-9][A-Za-z0-9_-]*$/.test(unit.stock)) throw Error('Enter the stock number exactly, including any leading zeros.');
  // A unit attached to a machine prints by its own stock number and names that machine.
  unit.attachedTo = value('attachedTo');
  if (unit.attachedTo) {
    if (!/^[A-Za-z0-9][A-Za-z0-9_-]*$/.test(unit.attachedTo) || unit.attachedTo.toUpperCase() === unit.stock.toUpperCase())
      throw Error('Enter the stock number of the machine this unit is attached to.');
    if (input.attachments.length || value('amount')) throw Error('An attached unit prints without a price or an attachment list.');
  }
  const seen = new Set([unit.stock.toUpperCase()]);
  unit.attachments = [];
  const amounts = [value('amount')];
  for (const row of input.attachments){
    const stock=row.stock.trim();
    if(!/^[A-Za-z0-9][A-Za-z0-9_-]*$/.test(stock)) throw Error('Enter a stock number for each attachment.');
    if(seen.has(stock.toUpperCase())) throw Error('Each stock number can appear only once.');
    seen.add(stock.toUpperCase()); unit.attachments.push(stock);
    amounts.push(row.amount.trim());
  }
  let totalCents=0;
  for(const amount of amounts){
    if(!amount && !unit.attachments.length) continue;
    if(!/^\$?(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d{1,2})?$/.test(amount))
      throw Error('Enter the CDK MSRP with Options for the machine and each included attachment.');
    const [whole,fraction='']=amount.replace(/[$,]/g,'').split('.');
    const cents=Number(whole)*100+Number(fraction.padEnd(2,'0'));
    if(cents<=1 || cents>=999999900) throw Error('Enter a valid standard price for each stock number.');
    totalCents+=cents;
    if(totalCents>=999999900) throw Error('The total exceeds the website’s standard price range.');
  }
  unit.price=amounts[0] ? (totalCents/100).toLocaleString('en-US',{style:'currency',currency:'USD',minimumFractionDigits:totalCents%100?2:0,maximumFractionDigits:2}) : '—';
  const url = new URL(input.url);
  if (url.protocol !== 'https:' || url.username || url.password) throw Error('Expected a verified HTTPS unit listing.');
  unit.url = url.href;
  unit.dealerName = input.dealerName;
  unit.logo = input.logo;
  return unit;
}
function drawStockNumbers(numbers){
  for (let px=26;px>=18;px--){
    ctx.font='650 '+px+'px Roboto';
    const lines=[''];
    for(const number of numbers){
      const i=lines.length-1, next=lines[i] ? lines[i]+'  ·  '+number : number;
      if(ctx.measureText(next).width>333 && lines[i]) lines.push(number); else lines[i]=next;
    }
    if((lines.length===2 && px>24) || lines.length>2 || lines.some(line=>ctx.measureText(line).width>333)) continue;
    lines.forEach((line,i)=>fit(line,18,(lines.length===2?200:204)+i*22,333,px,px,650));
    return;
  }
  throw Error('The attachment list exceeds one label at readable size. No stock numbers have been omitted.');
}
async function render(unit) {
  ctx.fillStyle = '#fff'; ctx.fillRect(0,0,559,266);
  ctx.fillStyle = '#000';
  if(unit.attachments.length){
    fit(unit.make.toUpperCase(),18,13,330,24,16,650);
    fit(unit.model,16,38,338,43,20,800);
    ctx.fillRect(18,79,332,2);
    fit('PACKAGE MSRP',18,91,170,18,16,700);
    fit('MACHINE STOCK',192,91,160,18,16,650);
    fit(unit.price,17,114,168,33,19,700);
    fit(unit.stock,191,114,162,32,17,700);
    fit('SERIAL',18,155,64,16,16,650);
    fit(unit.serial,82,151,270,24,15,620);
    fit('ATTACHMENT STOCK NUMBERS',18,182,333,17,17,650);
    drawStockNumbers(unit.attachments);
  } else {
  fit(unit.make.toUpperCase(),18,17,330,28,16,650);
  fit(unit.model,16,51,338,54,20,800);
  ctx.fillRect(18,107,332,2);
  if(unit.attachedTo){
    // No price here: the package price is on the machine's label.
    fit('STOCK NUMBER',18,124,160,18,18,650);
    fit(unit.stock,17,148,160,34,17,700);
    fit('ATTACHED TO',188,124,160,18,18,650);
    fit(unit.attachedTo,187,148,165,34,17,700);
  } else {
    fit('MSRP',18,124,150,18,18,650);
    fit(unit.price,17,148,154,34,19,700);
    fit('STOCK NUMBER',188,124,160,18,18,650);
    fit(unit.stock,187,148,165,34,17,700);
  }
  fit('SERIAL NUMBER',18,198,330,18,18,650);
  fit(unit.serial,17,223,337,28,16,620);
  }
  ctx.fillRect(363,17,2,232);
  const mid=457;
  await drawBrand(unit.dealerName,unit.logo,mid,27);
  fit('View Online',mid,54,168,16,16,700,'center');
  const qr = qrcode(0,'M');
  qr.addData(unit.url,'Byte'); qr.make();
  const modules=qr.getModuleCount();
  // Fit the symbol and its four-module white margin between the two captions.
  const pitch=Math.min(5, Math.floor(166/(modules+8)), Math.floor(132/modules));
  if (pitch<3) throw Error('This stock number makes the QR code too dense for this label.');
  const span=modules*pitch, qx=Math.round(mid-span/2), qy=Math.round(149-span/2);
  for(let row=0;row<modules;row++) for(let col=0;col<modules;col++)
    if(qr.isDark(row,col)) ctx.fillRect(qx+col*pitch,qy+row*pitch,pitch,pitch);
  fit('Equipment Details',mid,232,179,13,12,600,'center');
  const pixels=ctx.getImageData(0,0,559,266);
  for(let i=0;i<pixels.data.length;i+=4){
    const ink=pixels.data[i]<158 ? 0 : 255;
    pixels.data[i]=pixels.data[i+1]=pixels.data[i+2]=ink;
  }
  ctx.putImageData(pixels,0,0);
}

const ready = loadAssets('equipment');
async function label(input) { await ready; await render(unitFields(input)); return zebraFile(); }
