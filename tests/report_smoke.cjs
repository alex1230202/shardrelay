const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
const assert=require('node:assert/strict');
const {pathToFileURL}=require('node:url');
const p=require('node:path');
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROMIUM,args:['--no-sandbox','--no-zygote','--single-process']});
 try{
  const page=await browser.newPage();
  for(const w of [390,1280]){
   await page.setViewportSize({width:w,height:900});
   await page.goto(pathToFileURL(p.resolve(process.argv[2])).href);
   assert.equal(await page.locator('tbody tr').count(),4);
   assert.deepEqual(await page.locator('.score').allTextContents(),['72','9/96','96/96']);
   assert(await page.evaluate(()=>document.body.scrollWidth<=innerWidth));
   if(w===1280&&process.argv[3])await page.screenshot({path:process.argv[3]});
   console.log('PASS report '+w+'px');
  }
 } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
