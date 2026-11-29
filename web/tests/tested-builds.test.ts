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

it('shows each architecture at its verified attempt and links the bound validation job',()=>{
  const run={native_artifact_index:true,jobs:[
    {id:3,name:'Validate 7.3.4 · amd64',conclusion:'success'},
    {id:4,name:'Validate 7.3.4 · amd64',conclusion:'failure'},
    {id:5,name:'Validate 7.3.4 · arm64',conclusion:'success'}
  ],artifacts:[
    {name:'linux-7.3.4-amd64',size:25,expired:false,validated_job:3},
    {name:'linux-7.3.4-amd64-attempt-2',size:25,expired:false},
    {name:'linux-7.3.4-arm64',size:25,expired:false},
    {name:'linux-7.3.4-arm64-attempt-2',size:25,expired:false,validated_job:5}
  ]} as Run
  expect(testedBuilds([run]).map(x=>[x.asset.name,x.job.id])).toEqual([['linux-7.3.4-amd64',3],['linux-7.3.4-arm64-attempt-2',5]])
})
