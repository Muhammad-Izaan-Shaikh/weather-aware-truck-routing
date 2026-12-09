import { useEffect, useId, useRef, useState } from 'react'
import { searchPlaces } from '../api'
import type { Place } from '../types'

interface Props {
  label: string
  value: Place | null
  onChange: (p: Place | null) => void
  placeholder?: string
}

/** Text box with place suggestions. The trip can only be planned from a picked suggestion,
 *  so a typo never silently routes to the wrong town. */
export default function PlaceInput({ label, value, onChange, placeholder }: Props) {
  const id = useId()
  const [text, setText] = useState(value?.label ?? '')
  const [items, setItems] = useState<Place[]>([])
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(0)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const skip = useRef(false)

  useEffect(() => {
    if (value && value.label !== text) setText(value.label)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value])

  useEffect(() => {
    if (skip.current) {
      skip.current = false
      return
    }
    const q = text.trim()
    if (q.length < 2 || q === value?.label) {
      setItems([])
      return
    }
    const ctl = new AbortController()
    const t = setTimeout(() => {
      setBusy(true)
      searchPlaces(q, ctl.signal)
        .then((r) => {
          setItems(r)
          setActive(0)
          setOpen(true)
          setErr(r.length ? '' : 'No places found')
        })
        .catch((e) => e.name !== 'AbortError' && setErr(e.message))
        .finally(() => setBusy(false))
    }, 280)
    return () => {
      clearTimeout(t)
      ctl.abort()
    }
  }, [text, value?.label])

  const pick = (p: Place) => {
    skip.current = true
    setText(p.label)
    setOpen(false)
    setItems([])
    setErr('')
    onChange(p)
  }

  return (
    <div className="field place">
      <label htmlFor={id}>{label}</label>
      <input
        id={id}
        value={text}
        placeholder={placeholder}
        autoComplete="off"
        role="combobox"
        aria-expanded={open}
        aria-controls={`${id}-list`}
        className={value ? 'picked' : ''}
        onChange={(e) => {
          setText(e.target.value)
          if (value) onChange(null)
        }}
        onFocus={() => items.length && setOpen(true)}
        onBlur={() => setTimeout(() => setOpen(false), 150)}
        onKeyDown={(e) => {
          if (!open || !items.length) return
          if (e.key === 'ArrowDown') setActive((a) => Math.min(items.length - 1, a + 1))
          else if (e.key === 'ArrowUp') setActive((a) => Math.max(0, a - 1))
          else if (e.key === 'Enter') pick(items[active])
          else if (e.key === 'Escape') setOpen(false)
          else return
          e.preventDefault()
        }}
      />
      {busy && <span className="spin" aria-hidden />}
      {open && items.length > 0 && (
        <ul id={`${id}-list`} role="listbox" className="suggest">
          {items.map((p, i) => (
            <li
              key={p.label}
              role="option"
              aria-selected={i === active}
              className={i === active ? 'on' : ''}
              onMouseDown={(e) => {
                e.preventDefault()
                pick(p)
              }}
              onMouseEnter={() => setActive(i)}
            >
              {p.label}
            </li>
          ))}
        </ul>
      )}
      {err && !open && <small className="hint warn">{err}</small>}
    </div>
  )
}
