import type { Route } from './api'

/** Where the truck is `hour` hours after departure, following the road between checkpoints. */
export function truckPosition(route: Route, departure: string, hour: number): [number, number] {
  const now = Date.parse(departure) + hour * 3_600_000
  const { checkpoints, stretches } = route
  const next = checkpoints.findIndex((checkpoint) => Date.parse(checkpoint.eta) > now)
  if (next === -1) return stretches.at(-1)!.line.at(-1)!
  if (next === 0) return stretches[0].line[0]

  const start = Date.parse(checkpoints[next - 1].eta), end = Date.parse(checkpoints[next].eta)
  const line = stretches[next - 1].line
  const lengths = line.slice(1).map((point, i) => Math.hypot(point[0] - line[i][0], point[1] - line[i][1]))
  let left = ((now - start) / (end - start)) * lengths.reduce((sum, length) => sum + length, 0)
  for (let i = 0; i < lengths.length; i++) {
    if (left <= lengths[i] && lengths[i] > 0) {
      const part = left / lengths[i]
      return [line[i][0] + (line[i + 1][0] - line[i][0]) * part, line[i][1] + (line[i + 1][1] - line[i][1]) * part]
    }
    left -= lengths[i]
  }
  return line.at(-1)!
}
