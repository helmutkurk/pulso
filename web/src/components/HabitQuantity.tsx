import { useState, type FormEvent } from 'react'
import type { JournalHabit } from '../api/types'
import styles from '../screens/Journal.module.css'

const PRESETS = [
  { name: 'Beer', volume: '330', abv: '4.5' },
  { name: 'Shot of aguardiente', volume: '30', abv: '29' },
  { name: 'Wine', volume: '150', abv: '12' },
  { name: 'Cocktail', volume: '', abv: '' },
]

export function HabitQuantity({ habit, save }: {
  habit: JournalHabit
  save: (amount: number | null, unit: string | null) => void
}) {
  const alcohol = habit.name.toLowerCase() === 'alcohol'
  const [amount, setAmount] = useState(habit.amount?.toString() ?? '')
  const [unit, setUnit] = useState(habit.unit ?? '')
  const [presets, setPresets] = useState(PRESETS)
  const [selected, setSelected] = useState(0)
  const [servings, setServings] = useState('1')
  const preset = presets[selected]
  const estimate = Number(preset.volume) * Number(preset.abv) / 100 * 0.789 / 10 * Number(servings)
  const valid = preset.volume !== '' && preset.abv !== '' && servings !== '' &&
    Number(preset.volume) > 0 && Number(preset.abv) > 0 && Number(preset.abv) <= 100 &&
    Number(servings) > 0 && Number.isFinite(estimate)
  function submit(event: FormEvent) {
    event.preventDefault()
    save(amount === '' ? null : Number(amount), unit || null)
  }
  function edit(field: 'volume' | 'abv', value: string) {
    setPresets(presets.map((item, index) => index === selected ? { ...item, [field]: value } : item))
  }
  return <div className={styles.form}>
    <form className={styles.form} onSubmit={submit} aria-label={`${habit.name} quantity`}>
      <label>Amount (optional)<input className={styles.input} type="number" min="0" step="any" value={amount}
        onChange={(event) => setAmount(event.target.value)} /></label>
      {alcohol ? <p>{habit.unit}</p> : <label>Unit label<input className={styles.input} maxLength={80}
        required={amount !== ''} value={unit} onChange={(event) => setUnit(event.target.value)} /></label>}
      <button className={styles.button} type="submit">Save quantity</button>
      <p className={styles.muted}>Leave blank for unknown quantity; zero is an explicit amount.</p>
    </form>
    {alcohol && <details className={styles.why}><summary>Estimate standard drinks</summary>
      <p className={styles.muted}>Estimate: volume in ml × ABV / 100 × 0.789 / 10. ABV is entered as a percentage. Serving sizes and recipes vary; edit the preset to match your drink. This is not a safe drinking limit.</p>
      <label>Drink<select className={styles.input} value={selected} onChange={(event) => setSelected(Number(event.target.value))}>
        {presets.map((item, index) => <option key={item.name} value={index}>{item.name}</option>)}
      </select></label>
      <label>Volume (ml)<input className={styles.input} type="number" min="0" step="any" value={preset.volume} onChange={(event) => edit('volume', event.target.value)} /></label>
      <label>ABV (%)<input className={styles.input} type="number" min="0" max="100" step="any" value={preset.abv} onChange={(event) => edit('abv', event.target.value)} /></label>
      <label>Servings<input className={styles.input} type="number" min="0" step="any" value={servings} onChange={(event) => setServings(event.target.value)} /></label>
      <p>{valid ? `${estimate.toFixed(2)} estimated standard drinks` : 'Enter volume, ABV and servings to estimate.'}</p>
      <button className={styles.button} type="button" disabled={!valid || (amount !== '' && !Number.isFinite(Number(amount)))}
        onClick={() => setAmount(String(Math.round(((Number(amount) || 0) + estimate) * 100) / 100))}>Add estimate to amount</button>
      <p className={styles.muted}>Add each drink, then save the total quantity above. Preset edits last while this editor is open.</p>
    </details>}
  </div>
}
