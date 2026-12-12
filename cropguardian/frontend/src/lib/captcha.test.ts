import { http, HttpResponse } from 'msw'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { makeChallenge, server } from '../../tests/msw'
import {
  fetchAndSolve,
  MIN_ELAPSED_MS,
  remainingWaitMs,
  setCaptchaMinElapsedForTests,
  solveChallenge,
} from './captcha'

describe('wait before submitting', () => {
  it('waits out the rest of the minimum when solving was quick', () => {
    expect(remainingWaitMs(1000, 1500)).toBe(MIN_ELAPSED_MS - 500)
  })

  it('does not wait once the minimum has passed', () => {
    expect(remainingWaitMs(1000, 1000 + MIN_ELAPSED_MS)).toBe(0)
    expect(remainingWaitMs(1000, 60_000)).toBe(0)
  })

  it('never exceeds the minimum, whatever the device clock says', () => {
    // a clock running hours behind or ahead must not change the wait: only elapsed time counts
    const sixHoursMs = 6 * 3600 * 1000
    expect(remainingWaitMs(sixHoursMs, sixHoursMs)).toBe(MIN_ELAPSED_MS)
    expect(remainingWaitMs(5, 5)).toBe(MIN_ELAPSED_MS)
  })

  it('caps the wait at the minimum if a reading goes backwards', () => {
    expect(remainingWaitMs(5000, 4000)).toBe(MIN_ELAPSED_MS)
  })
})

describe('proof-of-work solver', () => {
  it('finds the number and returns the base64 payload the server verifies', async () => {
    const ch = makeChallenge(23)
    const payload = JSON.parse(atob(await solveChallenge(ch)))
    expect(payload).toMatchObject({
      number: 23,
      salt: ch.salt,
      challenge: ch.challenge,
      signature: ch.signature,
      issued_at: ch.issued_at,
      expires_at: ch.expires_at,
    })
  })

  it('gives up cleanly when the challenge cannot be solved', async () => {
    const ch = { ...makeChallenge(7), maxnumber: 3 }
    await expect(solveChallenge(ch)).rejects.toThrow('captcha-unsolvable')
  })

  it('stops when aborted', async () => {
    const controller = new AbortController()
    controller.abort()
    await expect(solveChallenge(makeChallenge(40), controller.signal)).rejects.toMatchObject({
      name: 'AbortError',
    })
  })
})

describe('fetch and solve against a skewed device clock', () => {
  afterEach(() => {
    vi.restoreAllMocks()
    setCaptchaMinElapsedForTests(0)
  })

  it('finishes promptly when the device clock is 6 hours behind the server', async () => {
    // the challenge is issued "now" by the server; the device believes it is 6 h earlier
    const ch = { ...makeChallenge(9), issued_at: Math.floor(Date.now() / 1000) }
    server.use(http.get('*/api/v1/captcha/challenge', () => HttpResponse.json(ch)))
    const realNow = Date.now()
    vi.spyOn(Date, 'now').mockReturnValue(realNow - 6 * 3600 * 1000)
    setCaptchaMinElapsedForTests(50)
    const started = performance.now()
    const payload = JSON.parse(atob(await fetchAndSolve()))
    expect(payload.number).toBe(9)
    expect(performance.now() - started).toBeLessThan(2000)
  })

  it('still waits the minimum after the challenge arrives when solving is instant', async () => {
    server.use(http.get('*/api/v1/captcha/challenge', () => HttpResponse.json(makeChallenge(0))))
    setCaptchaMinElapsedForTests(120)
    const started = performance.now()
    await fetchAndSolve()
    expect(performance.now() - started).toBeGreaterThanOrEqual(110)
  })

  it('rejects when aborted during the wait', async () => {
    server.use(http.get('*/api/v1/captcha/challenge', () => HttpResponse.json(makeChallenge(0))))
    setCaptchaMinElapsedForTests(200)
    const controller = new AbortController()
    const pending = fetchAndSolve(controller.signal)
    setTimeout(() => controller.abort(), 60)
    await expect(pending).rejects.toMatchObject({ name: 'AbortError' })
  })
})
