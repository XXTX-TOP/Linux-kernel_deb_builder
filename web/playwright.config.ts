import {defineConfig} from '@playwright/test'
export default defineConfig({
  testDir:'./e2e', fullyParallel:true, retries:0,
  use:{baseURL:'http://127.0.0.1:4177', launchOptions:{executablePath:process.env.CHROMIUM_EXECUTABLE_PATH||undefined}},
  webServer:{command:'npm run dev -- --host 127.0.0.1 --port 4177 --strictPort',url:'http://127.0.0.1:4177',reuseExistingServer:!process.env.CI},
})
