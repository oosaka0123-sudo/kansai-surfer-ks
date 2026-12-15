const { test } = require("node:test");
const assert = require("node:assert/strict");
const vm = require("node:vm");
const fs = require("node:fs");
const source = fs.readFileSync(require("node:path").join(__dirname,"../local-support/app.js"),"utf8");
function harness(response={ok:true,success:true}) {
  const events={}, calls=[], fields={kind:"shop",shop:"Test shop",category:"Cafe",spot:"Isonoura",location:"Test address",social:"",details:"Test details",name:"Test",email:"test@example.invalid",website:"",captcha:"",consent:"on"};
  const submit={disabled:true},status={textContent:""},q={textContent:""},recommend={checked:false};
  const f={elements:{captcha:{set value(v){fields.captcha=v;}}},reportValidity:()=>true,reset(){fields.kind="shop";},querySelector(){return recommend;},addEventListener(n,fn){events[n]=fn;}};
  class FormDataMock extends Map {constructor(form){super(form?Object.entries(fields):[]);}}
  const document={getElementById(id){return {"ls-form":f,"ls-submit":submit,"ls-status":status,"ls-question":q}[id];},querySelectorAll(){return [{addEventListener(n,fn){events.recommend=fn;}}];}};
  const fetch=async(url,options)=>{calls.push({url,options});return {ok:response.ok,json:async()=>({success:response.success})};};
  vm.runInNewContext(source,{document,FormData:FormDataMock,fetch,Math,Number,String,Object,Error});
  const answer=()=>{const [a,b]=q.textContent.match(/\d+/g).map(Number);return String(a+b);};
  const send=()=>events.submit({preventDefault(){}});
  return {fields,submit,status,calls,answer,send,events,recommend};
}
test("store application sends the existing contact contract",async()=>{const h=harness();h.fields.captcha=h.answer();await h.send();assert.equal(h.calls.length,1);const {url,options}=h.calls[0];assert.equal(url,"/contact.php");assert.equal(options.method,"POST");assert.equal(options.body.get("purpose"),"other");assert.match(options.body.get("message"),/SURF LOCAL LINK/);assert.match(options.body.get("message"),/Test shop/);assert.equal(options.body.get("captcha"),options.body.get("captcha_answer"));assert.equal(h.submit.disabled,false);assert.match(h.status.textContent,/ありがとうございます/);});
test("recommendation path",async()=>{const h=harness();h.events.recommend();assert.equal(h.recommend.checked,true);h.fields.kind="recommend";h.fields.captcha=h.answer();await h.send();assert.match(h.calls[0].options.body.get("message"),/推薦/);});
test("incorrect captcha and honeypot do not send",async()=>{const h=harness();h.fields.captcha="0";await h.send();assert.equal(h.calls.length,0);h.fields.captcha=h.answer();h.fields.website="bot";await h.send();assert.equal(h.calls.length,0);});
test("server failure is not presented as successful",async()=>{const h=harness({ok:true,success:false});h.fields.captcha=h.answer();await h.send();assert.equal(h.calls.length,1);assert.match(h.status.textContent,/確認できません/);assert.equal(h.submit.disabled,false);});
