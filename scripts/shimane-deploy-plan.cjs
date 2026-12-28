'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const files=[
  "shimane/unified.css",
  "shimane/unified.js",
  "shimane/spot-candidates.json",
  "shimane/hourly/adapter.js",
  "shimane/hourly/app.js",
  "shimane/hourly/styles.css",
  "shimane/tide/HA-2026.json",
  "shimane/tide/HA-2027.json",
  "shimane/tide/SK-2026.json",
  "shimane/tide/SK-2027.json",
  "shimane/hourly/koura.html",
  "shimane/hourly/kumura.html",
  "shimane/hourly/hane.html",
  "shimane/hourly/senjo.html",
  "shimane/hourly/otsuka.html",
  "shimane-koura.html",
  "shimane-kumura.html",
  "shimane-hane.html",
  "shimane-senjo.html",
  "shimane-otsuka.html"
];
const root=files.filter(p=>!p.includes('/'));
assert.equal(files.length,20);assert.equal(new Set(files).size,20);
for(const p of files){assert.match(p,/^shimane(?:\/|-(?:koura|kumura|hane|senjo|otsuka)\.html$)/);const st=fs.lstatSync(p);assert.ok(st.isFile()&&!st.isSymbolicLink()&&st.size>0,p);if(p.endsWith('.html')&&!root.includes(p))assert.match(fs.readFileSync(p,'utf8'),/noindex,follow/);}
const c=require('../shimane/spot-candidates.json');assert.equal(c.status,'preview');assert.equal(c.includeInKansaiRanking,false);assert.ok(c.spots.every(s=>s.marineProbe.approved===false&&s.weatherProbe.approved===false));
const modes=process.argv.slice(2);if(modes[0]==='prepare'){const out=modes[1];assert.ok(out);fs.mkdirSync(out,{recursive:true});for(const p of files){const dst=out+'/'+p;fs.mkdirSync(require('node:path').dirname(dst),{recursive:true});if(root.includes(p)){
  // The tracked top-level pages now reflect indexed production. A legacy preview
  // package must still be noindex and cannot include production analytics.
  let h=fs.readFileSync(p,'utf8');
  const marker='<meta name="robots" content="noindex,follow">';
  if(!h.includes(marker)){assert.ok(!/<meta[^>]*name="robots"/i.test(h));assert.equal(h.split('</head>').length,2);h=h.replace('</head>',marker+'</head>');}
  const tracking=/<script id="ks-regional-ga4">[\s\S]*?<\/script>\n?/g;
  h=h.replace(tracking,'');assert.ok(!h.includes('ks-regional-ga4'));assert.equal(h.split(marker).length,2);
  fs.writeFileSync(dst,h,'utf8');
}else fs.copyFileSync(p,dst);}fs.writeFileSync(out+'/manifest.tsv',files.map(p=>crypto.createHash('sha256').update(fs.readFileSync(out+'/'+p)).digest('hex')+'\t'+p).join('\n')+'\n');}
else if(modes[0]==='preflight'){const rows=fs.readFileSync(modes[1],'utf8').split(/\r?\n/).map(l=>l.trim()).filter(Boolean).map(l=>l.replace(/\/$/,'').split('/').pop());assert.ok(rows.includes('index.html')&&rows.includes('isonoura.html'),'unexpected or incomplete FTP root listing; refusing writes');const collisions=['shimane',...root].filter(n=>rows.includes(n));assert.equal(collisions.length,0,'existing destination; refuse all writes: '+collisions.join(','));console.log('SHIMANE_UPLOAD_PREFLIGHT_OK');}
else if(modes[0]==='files')console.log(files.join('\n'));
else throw Error('prepare DIRECTORY | preflight ROOT_LIST | files');
