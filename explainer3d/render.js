// usage: node render.js projdir out.mp4 [t1,t2,...]  (with times -> PNG stills only)
const {chromium}=require('playwright'); const {spawn}=require('child_process'); const fs=require('fs'); const path=require('path');
const [proj,out,times]=process.argv.slice(2); const tl=JSON.parse(fs.readFileSync(path.join(proj,'timeline.json')));
(async()=>{const b=await chromium.launch({args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist']});
 const p=await b.newPage({viewport:{width:1080,height:1920}}); p.on('pageerror',e=>console.log('ERR',e.message)); p.on('console',m=>{if(m.type()==='error')console.log('CON',m.text())});
 await p.goto(`http://localhost:8765/${path.basename(proj)}/scene.html`); await p.waitForFunction('window.ready'); await p.evaluate(t=>window.setup(t),tl);
 if(times){for(const t of times.split(',')){await p.evaluate(t=>window.frame(t),+t); await p.screenshot({path:`${out}_${t}.png`});} await b.close(); return;}
 const ff=spawn('ffmpeg',['-y','-loglevel','error','-f','image2pipe','-framerate','30','-c:v','mjpeg','-i','-',...(process.env.F0?[]:['-i',path.join(proj,'audio.wav')]),
   '-c:v','libx264','-preset','veryfast','-crf','19','-pix_fmt','yuv420p',...(process.env.F0?['-an']:['-af','loudnorm=I=-14:TP=-1.5:LRA=11','-ar','48000','-c:a','aac','-b:a','160k','-shortest']),'-movflags','+faststart',out],{stdio:['pipe','inherit','inherit']});
 const N=Math.ceil(tl.total*30); const t0=Date.now(); const F0=+(process.env.F0||0), F1=+(process.env.F1||N);
 for(let i=F0;i<Math.min(N,F1);i++){await p.evaluate(t=>window.frame(t),i/30); const buf=await p.screenshot({type:'jpeg',quality:92});
   if(!ff.stdin.write(buf)) await new Promise(r=>ff.stdin.once('drain',r)); if(i%300===0) console.log(i,'/',N,((Date.now()-t0)/1000).toFixed(0)+'s');}
 ff.stdin.end(); await new Promise(r=>ff.on('close',r)); await b.close(); console.log('done',out);})();
