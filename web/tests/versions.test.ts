import {expect,it} from 'vitest'
import {compareUpstream} from '../src/versions'
it('compares numeric components, release candidates and distribution suffixes',()=>{
  expect(compareUpstream('6.9.90-generic','6.10')).toBe(-1)
  expect(compareUpstream('7.4-rc4','7.4')).toBe(-1)
  expect(compareUpstream('7.3.6-arm64-xxtxtop','7.3.6')).toBe(0)
  expect(compareUpstream('8.0.0','7.3.6')).toBe(1)
  expect(compareUpstream('x','7.3.6')).toBeUndefined()
})
