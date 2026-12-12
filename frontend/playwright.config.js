import { defineConfig } from '@playwright/test';
export default defineConfig({
  testDir:'./e2e',timeout:30000,use:{baseURL:'http://127.0.0.1:4173',screenshot:'only-on-failure'},
  projects:[{name:'desktop',use:{viewport:{width:1280,height:900}}},{name:'mobile',use:{viewport:{width:375,height:812},hasTouch:true}}],
  webServer:{command:'npm run dev -- --host 127.0.0.1 --port 4173',url:'http://127.0.0.1:4173',reuseExistingServer:false},
});
