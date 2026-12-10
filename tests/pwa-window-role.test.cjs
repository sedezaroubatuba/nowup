const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync('static/nowup-push-sw.js', 'utf8');
const origin = 'https://nowupbrasil.com';
async function click(destination, existing) {
  const handlers = {}, calls = [];
  const windows = existing.map(path => ({
    url: origin + path,
    navigate: async target => {calls.push(['navigate',path,target]);return true;},
    focus: async () => {calls.push(['focus',path]);}
  }));
  vm.runInNewContext(source, {
    URL, self: {location:{origin},addEventListener:(name,fn)=>{handlers[name]=fn;}},
    clients:{matchAll:async()=>windows,openWindow:async url=>{calls.push(['open',url]);}}
  });
  let task;
  handlers.notificationclick({notification:{data:{url:destination},close(){}},waitUntil(p){task=p;}});
  await task;
  return calls;
}
test('merchant notifications never hijack customer windows', async () => {
  assert.deepEqual(await click('/painel',['/','/cliente','/entrar?tipo=cliente']),[['open',origin+'/painel']]);
  assert.deepEqual(await click('/painel',['/','/app/lojista']),[['navigate','/app/lojista',origin+'/painel'],['focus','/app/lojista']]);
});
test('customer notifications never hijack merchant or admin windows', async () => {
  assert.deepEqual(await click('/app',['/painel','/entrar?tipo=profissional','/admin/super']),[['open',origin+'/app']]);
});
test('standalone storefronts retain distinct contexts', async () => {
  assert.deepEqual(await click('/p/loja-a/pedidos',['/p/loja-b/menu','/painel']),[['open',origin+'/p/loja-a/pedidos']]);
  assert.deepEqual(await click('/p/loja-a/pedidos',['/p/loja-a/menu']),[['navigate','/p/loja-a/menu',origin+'/p/loja-a/pedidos'],['focus','/p/loja-a/menu']]);
});
