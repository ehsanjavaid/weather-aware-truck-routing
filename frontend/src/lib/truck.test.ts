import { expect, test } from 'vitest'
import type { Route } from './api'
import { truckPosition } from './truck'

const departure = '2026-01-01T00:00:00+00:00'
const route = {
  checkpoints: [{ eta: departure }, { eta: '2026-01-01T02:00:00+00:00' }, { eta: '2026-01-01T03:00:00+00:00' }],
  stretches: [{ line: [[0, 0], [1, 0], [1, 1]] }, { line: [[1, 1], [3, 1]] }],
} as unknown as Route

test.each([
  [0, [0, 0]],
  [0.5, [0.5, 0]],
  [1.5, [1, 0.5]], // follows the corner instead of cutting across
  [2.5, [2, 1]],
  [40, [3, 1]], // stays at the destination after arrival
])('at hour %s the truck is at %s', (hour, position) => {
  const [lon, lat] = truckPosition(route, departure, hour)
  expect(lon).toBeCloseTo(position[0])
  expect(lat).toBeCloseTo(position[1])
})
