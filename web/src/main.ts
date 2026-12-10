import {createApp} from 'vue'
import {createRouter,createWebHashHistory} from 'vue-router'
import App from './App.vue'
import Overview from './views/Overview.vue'
import Catalog from './views/Catalog.vue'
import Builder from './views/Builder.vue'
import Tools from './views/Tools.vue'
import './style.css'

const routes = [
  {path:'/', component: Overview, name:'dashboard'},
  {path:'/organization', component:()=>import('./views/Organization.vue'), name:'organization'},
  {path:'/platforms', component:()=>import('./views/Platforms.vue'), name:'platforms'},
  {path:'/openwrt', component:()=>import('./views/OpenWrt.vue'), name:'openwrt'},
  {path:'/analytics', component:()=>import('./views/Analytics.vue'), name:'analytics'},
  {path:'/lab', component:()=>import('./views/Lab.vue'), name:'lab'},
  {path:'/build', component:Builder, name:'build'},
  ...['downloads','actions','releases'].map(section=>({path:'/'+section,component:Catalog,name:section,props:{section}})),
  ...['configs','security','benchmarks','compatibility','installation','docs','community'].map(section=>({path:'/'+section,component:Tools,name:section,props:{section}})),
  {path:'/:pathMatch(.*)*',redirect:'/'}
]
const router = createRouter({history:createWebHashHistory(),routes,scrollBehavior:()=>({top:0})})
createApp(App).use(router).mount('#app')
if (import.meta.env.PROD && 'serviceWorker' in navigator) window.addEventListener('load', () => {
  navigator.serviceWorker.register('./sw.js').catch(() => { /* navigation remains usable without offline support */ })
})
