import { useEffect, useId, useState } from 'react'
import { searchPlaces, type Place } from '../lib/api'

interface Props { label: string; value: Place | null; onChange: (place: Place | null) => void }

export function PlaceInput({ label, value, onChange }: Props) {
  const id = useId()
  const [text, setText] = useState(value?.label ?? '')
  const [results, setResults] = useState<Place[]>([])
  const [active, setActive] = useState(0)
  const [open, setOpen] = useState(false)
  const [note, setNote] = useState('')

  useEffect(() => {
    if (value || text.trim().length < 3) {
      setResults([])
      setNote('')
      return
    }
    const abort = new AbortController()
    const timer = setTimeout(async () => {
      try {
        const places = await searchPlaces(text.trim(), abort.signal)
        setResults(places)
        setActive(0)
        setNote(places.length ? '' : 'No place found. Try a city and state.')
      } catch (error) {
        if (!abort.signal.aborted) setNote((error as Error).message)
      }
    }, 250)
    return () => { clearTimeout(timer); abort.abort() }
  }, [text, value])

  function choose(place: Place) {
    setText(place.label)
    setOpen(false)
    onChange(place)
  }

  function onKeyDown(event: React.KeyboardEvent) {
    if (!open || !results.length) return
    if (event.key === 'ArrowDown') setActive((active + 1) % results.length)
    else if (event.key === 'ArrowUp') setActive((active - 1 + results.length) % results.length)
    else if (event.key === 'Enter') choose(results[active])
    else if (event.key === 'Escape') setOpen(false)
    else return
    event.preventDefault()
  }

  const showList = open && results.length > 0
  return (
    <div className="field place">
      <label htmlFor={id}>{label}</label>
      <input
        id={id} value={text} placeholder="City or address" autoComplete="off"
        role="combobox" aria-expanded={showList} aria-controls={`${id}-list`} aria-autocomplete="list"
        aria-activedescendant={showList ? `${id}-${active}` : undefined}
        onChange={(event) => { setText(event.target.value); setOpen(true); if (value) onChange(null) }}
        onFocus={(event) => { setOpen(true); event.target.select() }}
        onBlur={() => setOpen(false)}
        onKeyDown={onKeyDown}
      />
      {showList && (
        <ul id={`${id}-list`} role="listbox" aria-label={label}>
          {results.map((place, i) => (
            <li
              key={place.label} id={`${id}-${i}`} role="option" aria-selected={i === active}
              onMouseDown={(event) => { event.preventDefault(); choose(place) }} onMouseEnter={() => setActive(i)}
            >{place.label}</li>
          ))}
        </ul>
      )}
      {open && note && <p className="hint" role="status">{note}</p>}
    </div>
  )
}
