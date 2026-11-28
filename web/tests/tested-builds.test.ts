import {expect,it} from 'vitest'
import {testedBuilds} from '../src/tested-builds'
import type {Run} from '../src/state'
it('links only completed validation artifacts on the matching native architecture',()=>{
  const run={jobs:[{name:'kernel / Validate 6.12.119 · arm64',conclusion:'success'}],
    artifacts:['linux-6.12.119-arm64-minimal','linux-6.12.119-amd64-minimal','raw-linux-6.12.119-arm64-minimal']
      .map(name=>({name,expired:false,size:55}))} as Run
  expect(testedBuilds([run]).map(x=>x.asset.name)).toEqual(['linux-6.12.119-arm64-minimal'])
  run.artifacts[0].expired=true
  expect(testedBuilds([run])).toEqual([])
})
