const prefix = 'xxtx-kernel:' + new URL(self.registration.scope).pathname + ':'
const name = prefix + '__REVISION__'
const shell = __SHELL_FILES__
self.addEventListener('install', event => {
  event.waitUntil((async()=>{
    const cache=await caches.open(name)
    await cache.addAll(shell)
    const keys=['versions','releases','builds','statistics','compatibility','benchmarks','security','configs','lab']
    await Promise.allSettled(keys.map(key=>cache.add('api/v1/'+key+'.json')))
    await self.skipWaiting()
  })())
})
self.addEventListener('activate', event => {
  event.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(k=>k.startsWith(prefix)&&k!==name).map(k=>caches.delete(k)))).then(()=>self.clients.claim()))
})
self.addEventListener('fetch', event => {
  const req=event.request, url=new URL(req.url)
  if(req.method!=='GET'||!url.href.startsWith(self.registration.scope)) return
  const relative=url.href.slice(self.registration.scope.length).split('?')[0]
  if(relative.startsWith('api/v1/') && relative.endsWith('.json')){
    event.respondWith((async()=>{
      const cache=await caches.open(name)
      try{const res=await fetch(req);if(res.ok)await cache.put(req,res.clone());return res}
      catch(err){const saved=await cache.match(req);if(saved)return saved;throw err}
    })())
  }else if(req.mode==='navigate'||shell.includes(relative)){
    event.respondWith(caches.open(name).then(async cache=>(await cache.match(req.mode==='navigate'?'index.html':req)) || fetch(req)))
  }
})
