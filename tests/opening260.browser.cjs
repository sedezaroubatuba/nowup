// The active opening is V490/V527 video, not the retired V260 animation.
const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),{chromium}=require('playwright');
const read=p=>fs.readFileSync(path.join(__dirname,'..',p),'utf8');
const code=read('static/opening490.js'),css=read('static/opening490.css');
const source=read('templates/opening260.html').match(/<section id="nowup-opening490"[\s\S]*?<\/section>/);
assert.ok(source,'active opening section must exist');
async function setup({preview=false,reducedMotion=false,fail=false,scope='nowup',history=[]}={}){
 const browser=await chromium.launch({headless:true,...(process.env.NOWUP_CHROME_EXECUTABLE?{executablePath:process.env.NOWUP_CHROME_EXECUTABLE}:{})});
 const page=await browser.newPage({viewport:{width:390,height:844},reducedMotion:reducedMotion?'reduce':'no-preference'});
 const intro=source[0].replace(/\{\{opening490_scope\}\}/g,scope).replace(/\{\{'1' if request.query_params.get\('abertura'\)=='1' else '0'\}\}/g,preview?'1':'0').replace(/\{\{'NowUp' if opening490_scope=='nowup' else 'Sede Zero'\}\}/g,scope==='nowup'?'NowUp':'Sede Zero');
 // Deterministic media lifecycle: no dependency on codecs or video downloads.
 await page.addInitScript(({fail,history})=>{
  if(history.length&&!localStorage.getItem('nowup-opening-rolling527'))localStorage.setItem('nowup-opening-rolling527',JSON.stringify(history));
  HTMLMediaElement.prototype.play=function(){if(fail)return Promise.reject(new Error('offline'));queueMicrotask(()=>this.dispatchEvent(new Event('playing')));return Promise.resolve()};
  HTMLMediaElement.prototype.pause=function(){};HTMLMediaElement.prototype.load=function(){};
 },{fail,history});
 await page.route('https://nowup.local/**',r=>r.request().resourceType()==='document'?r.fulfill({contentType:'text/html; charset=utf-8',body:`<html><head><meta charset="utf-8"><style>${css}</style></head><body><main><h1>Lojas</h1><button>Comprar</button></main>${intro}<script>${code}</script></body></html>`}):r.fulfill({status:200,contentType:'video/mp4',body:''}));
 await page.goto('https://nowup.local/');return {browser,page};
}
test('video opening is fixed, uses its scoped asset and can finish',async()=>{const {browser,page}=await setup();try{
 const node=page.locator('#nowup-opening490');await node.waitFor({state:'visible'});
 assert.equal(await node.evaluate(e=>getComputedStyle(e).position),'fixed');
 assert.equal(await node.locator('video').getAttribute('src'),'/static/opening490-nowup.mp4');
 await node.locator('video').evaluate(v=>v.dispatchEvent(new Event('ended')));
 assert.equal(await node.count(),0);await page.getByRole('button',{name:'Comprar',exact:true}).click();
 }finally{await browser.close()}});
test('skip closes and reload does not replay',async()=>{const {browser,page}=await setup();try{
 await page.getByRole('button',{name:'Pular abertura'}).click();
 assert.equal(await page.locator('#nowup-opening490').count(),0);
 await page.reload();assert.equal(await page.locator('#nowup-opening490').count(),0);
 }finally{await browser.close()}});
test('explicit preview can replay after skip',async()=>{const {browser,page}=await setup({preview:true});try{
 await page.getByRole('button',{name:'Pular abertura'}).click();await page.reload();
 await page.locator('#nowup-opening490').waitFor({state:'visible'});
 }finally{await browser.close()}});
test('reduced motion and failed video never block shopping',async()=>{for(const options of [{reducedMotion:true},{fail:true}]){
 const {browser,page}=await setup(options);try{await page.locator('#nowup-opening490').waitFor({state:'detached'});await page.getByRole('button',{name:'Comprar',exact:true}).click()}finally{await browser.close()}
 }});
test('three recent openings block another, preview remains available',async()=>{const history=[Date.now()-3000,Date.now()-2000,Date.now()-1000];for(const preview of [false,true]){
 const {browser,page}=await setup({history,preview});try{await page.locator('#nowup-opening490').waitFor({state:preview?'visible':'detached'})}finally{await browser.close()}
 }});
