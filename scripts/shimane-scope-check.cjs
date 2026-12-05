'use strict';
const {execFileSync}=require('node:child_process'),assert=require('node:assert/strict');
const base=process.argv[2],head=process.argv[3];assert.match(base,/^[a-f0-9]{40}$/);assert.match(head,/^[a-f0-9]{40}$/);
const allowed=p=>/^shimane\//.test(p)||/^shimane-(koura|kumura|hane|senjo|otsuka)\.html$/.test(p)||['docs/SHIMANE_CANDIDATE_AUDIT.md','scripts/fetch-shimane-tides.cjs','scripts/shimane-browser-smoke.cjs','scripts/shimane-scope-check.cjs','tests/shimane-preview.test.cjs','tests/shimane-tides.test.cjs','.github/workflows/shimane-preview-tests.yml','.github/workflows/deploy-shimane-preview-only.yml','.github/workflows/deploy-shimane-review-only.yml','.github/workflows/deploy-shimane-access-only.yml','.github/workflows/deploy-shimane-shared-forecast-only.yml','.github/workflows/deploy-shimane-resilience-only.yml','scripts/shimane-deploy-plan.cjs'].includes(p);
const rows=execFileSync('git',['diff','--name-status','--no-renames',base+'...'+head],{encoding:'utf8'}).trim().split('\n').filter(Boolean);
assert.ok(rows.length,'empty diff');
for(const row of rows){const [status,p,...extra]=row.split('\t');assert.ok(['A','M'].includes(status)&&allowed(p)&&!extra.length,'out of Shimane scope: '+row);}
console.log('SHIMANE_SCOPE_OK '+rows.length+' added/modified Shimane-only paths');
