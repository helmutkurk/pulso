import {
  Activity, AlarmClock, Armchair, ArrowLeftRight, Battery, BedDouble, BookOpen, CalendarCheck, CalendarDays, Car, ChartColumn,
  ChartSpline, Check, ChevronLeft, ChevronRight, CircleAlert, CircleCheck, CircleDashed, CircleHelp, CircleOff, CircleX,
  Clock, Contrast, Database, Download, Ellipsis, FileText, Flame, Footprints, FlaskConical, Gauge, Grid3x3, HardDrive, Heart,
  HeartPulse, House, Lightbulb, ListChecks, type LucideIcon, Moon, NotebookPen, RadioTower, RefreshCw, Repeat, Scale,
  ShieldCheck, Smile, SlidersHorizontal, Sparkles, Sunrise, Target, Thermometer, EqualApproximately, Timer, TrendingUp, TriangleAlert,
  Upload, UserRound, Users, Watch, Waves, Wind, X, Zap,
} from 'lucide-react'

/** The one icon set of the app (Lucide, ISC). Screens name an icon by meaning, never import the library. */
const ICONS = {
  today: House, sleep: Moon, heart: Heart, hrv: HeartPulse, activity: Zap, trends: TrendingUp, science: FlaskConical,
  sync: RefreshCw, more: Ellipsis, history: CalendarDays, report: FileText, journal: NotebookPen, alarm: AlarmClock,
  pulse: Activity, why: CircleHelp, check: Check, half: Contrast, triangle: TriangleAlert, tilde: EqualApproximately,
  dashed: CircleDashed, close: X, prev: ChevronLeft, next: ChevronRight,
  alert: CircleAlert, ok: CircleCheck, fail: CircleX, off: CircleOff, clock: Clock, timer: Timer, bed: BedDouble,
  wake: Sunrise, wind: Wind, lungs: Waves, temperature: Thermometer, flame: Flame, steps: Footprints, gauge: Gauge,
  seated: Armchair, target: Target, scale: Scale, repeat: Repeat, compare: ArrowLeftRight, chart: ChartSpline,
  bars: ChartColumn, grid: Grid3x3, calendarCheck: CalendarCheck, insight: Lightbulb, shield: ShieldCheck, list: ListChecks,
  watch: Watch, battery: Battery, live: RadioTower, upload: Upload, download: Download, database: Database,
  disk: HardDrive, profile: UserRound, settings: SlidersHorizontal, book: BookOpen, sparkles: Sparkles, smile: Smile, car: Car, company: Users,
} satisfies Record<string, LucideIcon>

export type IconName = keyof typeof ICONS

interface IconProps {
  name: IconName
  size?: number
  className?: string
}

export function Icon({ name, size = 20, className }: IconProps) {
  const Glyph = ICONS[name]
  return <Glyph className={className} size={size} strokeWidth={1.8} aria-hidden="true" focusable="false" />
}
