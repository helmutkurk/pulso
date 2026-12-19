import uPlot from 'uplot'
import type { ChartColors } from './chartColors'

/** x-axis settings for unix-second charts: profile zone and 24-hour labels. */
export function timeOptions(timeZone: string | undefined): Pick<uPlot.Options, 'tzDate'> {
  return timeZone ? { tzDate: (ts) => uPlot.tzDate(new Date(ts * 1000), timeZone) } : {}
}

const pad = (n: number) => String(n).padStart(2, '0')

export function axis(c: ChartColors, size?: number): uPlot.Axis {
  return { stroke: c.textFaint, grid: { stroke: c.grid, width: 1 }, ticks: { stroke: c.grid }, font: '12px system-ui', ...(size === undefined ? {} : { size }) }
}

/** Clock labels, with the day and month on ticks that fall on midnight or span days. */
export function timeAxis(c: ChartColors, timeZone: string | undefined, daily = false): uPlot.Axis {
  return {
    ...axis(c),
    space: daily ? 70 : 56,
    // Daily series: never split a day, which would print the same date twice.
    ...(daily ? { incrs: [1, 2, 5, 7, 14, 30, 61, 91, 182, 365].map((days) => days * 86400) } : {}),
    values: (_u, splits, _i, _space, incr) =>
      splits.map((s) => {
        const d = timeZone ? uPlot.tzDate(new Date(s * 1000), timeZone) : new Date(s * 1000)
        const day = `${d.getDate()} ${d.toLocaleString('en-GB', { month: 'short' })}`
        if (daily || incr >= 86400) return day
        if (incr < 60) return `${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`
        return d.getHours() === 0 && d.getMinutes() === 0 ? day : `${pad(d.getHours())}:${pad(d.getMinutes())}`
      }),
  }
}
