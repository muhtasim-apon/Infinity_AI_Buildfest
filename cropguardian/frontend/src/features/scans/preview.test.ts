import { afterEach, expect, it } from 'vitest'
import { clearScanPhoto, rememberScanPhoto, scanPhoto } from './preview'

afterEach(clearScanPhoto)

it('retains only the most recent result photo and clears it at the session boundary', () => {
  const first = new Blob(['first'], { type: 'image/jpeg' })
  const second = new Blob(['second'], { type: 'image/jpeg' })
  rememberScanPhoto('a', first)
  expect(scanPhoto('a')).toBe(first)
  expect(scanPhoto('unknown')).toBeUndefined()
  rememberScanPhoto('b', second)
  expect(scanPhoto('a')).toBeUndefined()
  expect(scanPhoto('b')).toBe(second)
  clearScanPhoto()
  expect(scanPhoto('b')).toBeUndefined()
})
