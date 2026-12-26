/** Stand-in for uPlot in jsdom, which has no canvas: a 1000 px wide plot with the same cursor hooks. */
type Hook = (u: FakeUPlot) => void

export const PLOT_WIDTH = 1000

export default class FakeUPlot {
  static tzDate = (date: Date) => date
  over = document.createElement('div')
  cursor: { left: number; top: number; idx: number | null } = { left: -10, top: -10, idx: null }
  private hooks: Hook[]
  private xs: number[]

  constructor(options: { hooks?: { setCursor?: Hook[] } }, data: ArrayLike<number>[], host: HTMLElement) {
    this.hooks = options.hooks?.setCursor ?? []
    this.xs = Array.from(data[0])
    this.over.className = 'u-over'
    this.over.getBoundingClientRect = () => ({ left: 0, top: 0, width: PLOT_WIDTH, height: 200 }) as DOMRect
    // Like uPlot itself: mouse events only.
    this.over.addEventListener('mousemove', (e) => this.setCursor({ left: e.clientX, top: e.clientY }))
    this.over.addEventListener('mouseleave', () => this.setCursor({ left: -10, top: -10 }))
    host.append(this.over)
  }

  private span() {
    return this.xs.length > 1 ? this.xs[this.xs.length - 1] - this.xs[0] : 0
  }

  valToPos(value: number, scale: string) {
    if (scale !== 'x') return 10
    return this.span() ? ((value - this.xs[0]) / this.span()) * PLOT_WIDTH : PLOT_WIDTH / 2
  }

  setCursor({ left, top }: { left: number; top: number }) {
    const at = this.xs[0] + (left / PLOT_WIDTH) * this.span()
    const idx = left < 0 ? null : this.xs.reduce((best, x, i) => (Math.abs(x - at) < Math.abs(this.xs[best] - at) ? i : best), 0)
    this.cursor = { left, top, idx }
    for (const hook of this.hooks) hook(this)
  }

  setSize() {}
  setScale() {}
  destroy() {
    this.over.remove()
  }
}
