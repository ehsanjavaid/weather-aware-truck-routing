import type { Heatmap } from './api'
import { RISKS } from './risk'

/**
 * Paints the weather grid as one smooth image. Everything that does not depend on the hour (which grid cells
 * affect a pixel, and how much) is worked out once, so moving the slider only blends numbers and looks up colours.
 */

const PIXELS_PER_CELL = 10
const STEPS = 256

const toRgb = (hex: string) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16))

/**
 * Colour and opacity for severity 0-4. Severity 1.0 to 2.0 is the whole Moderate band, so the pure Moderate colour
 * sits at 1.5 and colours blend at the band edges. The map then agrees with the risk colours on the routes.
 */
const STOPS = [0.5, 1.5, 2.5, 3.5, 4]
const OPACITY = [0.22, 0.5, 0.62, 0.72, 0.8]

const PALETTE = (() => {
  const colors = RISKS.map((risk) => toRgb(risk.color))
  const palette = new Uint8ClampedArray((STEPS + 1) * 4)
  for (let i = 0; i <= STEPS; i++) {
    const severity = Math.max(STOPS[0], (i / STEPS) * 4)
    const low = Math.min(3, STOPS.findLastIndex((stop) => stop <= severity))
    const part = (severity - STOPS[low]) / (STOPS[low + 1] - STOPS[low])
    const mix = (from: number, to: number) => from + (to - from) * part
    for (let c = 0; c < 3; c++) palette[i * 4 + c] = mix(colors[low][c], colors[low + 1][c])
    palette[i * 4 + 3] = mix(OPACITY[low], OPACITY[low + 1]) * 255
  }
  return palette
})()

export class HeatPainter {
  readonly canvas = document.createElement('canvas')
  private readonly context: CanvasRenderingContext2D
  private readonly image: ImageData
  private readonly values: Float32Array
  private readonly corners: Int32Array // 4 cell numbers per pixel, -1 outside the corridor
  private readonly weights: Float32Array // 4 per pixel, adding up to 1 inside the corridor
  private readonly fade: Float32Array // 1 inside the corridor, 0 beyond its edge

  constructor(private readonly heat: Heatmap) {
    const width = (this.canvas.width = heat.cols * PIXELS_PER_CELL)
    const height = (this.canvas.height = heat.rows * PIXELS_PER_CELL)
    this.context = this.canvas.getContext('2d')!
    this.image = this.context.createImageData(width, height)
    this.values = new Float32Array(heat.cells.length)
    this.corners = new Int32Array(width * height * 4)
    this.weights = new Float32Array(width * height * 4)
    this.fade = new Float32Array(width * height)

    const cellAt = new Map(heat.cells.map(([row, col], i) => [row * heat.cols + col, i]))
    const find = (row: number, col: number) =>
      row < 0 || col < 0 || row >= heat.rows || col >= heat.cols ? -1 : (cellAt.get(row * heat.cols + col) ?? -1)

    for (let y = 0, pixel = 0; y < height; y++) {
      for (let x = 0; x < width; x++, pixel++) {
        const col = (x + 0.5) / PIXELS_PER_CELL - 0.5
        const row = (y + 0.5) / PIXELS_PER_CELL - 0.5
        const c = Math.floor(col), r = Math.floor(row)
        const right = col - c, down = row - r
        const cells = [find(r, c), find(r, c + 1), find(r + 1, c), find(r + 1, c + 1)]
        const parts = [(1 - right) * (1 - down), right * (1 - down), (1 - right) * down, right * down]
        const covered = parts.reduce((sum, part, i) => sum + (cells[i] < 0 ? 0 : part), 0)
        this.fade[pixel] = Math.min(1, covered * covered * 1.6)
        for (let i = 0; i < 4; i++) {
          this.corners[pixel * 4 + i] = cells[i]
          this.weights[pixel * 4 + i] = cells[i] < 0 || !covered ? 0 : parts[i] / covered
        }
      }
    }
  }

  /** `hour` can be a fraction: the forecast is blended between hours so playback does not jump. */
  paint(hour: number) {
    const { heat, values, corners, weights, fade, image } = this
    const before = Math.floor(hour), part = hour - before
    for (let i = 0; i < values.length; i++) {
      const hours = heat.severity[i]
      const after = hours[Math.min(before + 1, hours.length - 1)]
      values[i] = hours[before] + (after - hours[before]) * part
    }
    const pixels = image.data
    for (let pixel = 0, k = 0; pixel < fade.length; pixel++, k += 4) {
      if (!fade[pixel]) continue
      let severity = 0
      for (let i = k; i < k + 4; i++) if (corners[i] >= 0) severity += values[corners[i]] * weights[i]
      const color = Math.round((severity / 4) * STEPS) * 4
      pixels[k] = PALETTE[color]
      pixels[k + 1] = PALETTE[color + 1]
      pixels[k + 2] = PALETTE[color + 2]
      pixels[k + 3] = PALETTE[color + 3] * fade[pixel]
    }
    this.context.putImageData(image, 0, 0)
  }
}
