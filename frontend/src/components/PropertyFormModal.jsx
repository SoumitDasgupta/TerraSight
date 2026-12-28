import { useState } from 'react'
import { X } from 'lucide-react'

const EMPTY = {
  name: '',
  address: '',
  city: 'Bhopal',
  lat: '',
  lon: '',
  price: '',
  currency: 'INR',
  area_sqft: '',
  property_type: 'residential',
  status: 'evaluating',
  data_source: 'user_entered',
  notes: '',
  shortlisted: false,
}

export default function PropertyFormModal({ initial = null, defaultCoords = null, onClose, onSave }) {
  const [form, setForm] = useState(() => {
    if (initial) {
      return {
        name: initial.name || '',
        address: initial.address || '',
        city: initial.city || '',
        lat: String(initial.lat ?? ''),
        lon: String(initial.lon ?? ''),
        price: initial.price != null ? String(initial.price) : '',
        currency: initial.currency || 'INR',
        area_sqft: initial.area_sqft != null ? String(initial.area_sqft) : '',
        property_type: initial.property_type || 'residential',
        status: initial.status || 'evaluating',
        data_source: initial.data_source || 'user_entered',
        notes: initial.notes || '',
        shortlisted: Boolean(initial.shortlisted),
      }
    }
    return {
      ...EMPTY,
      lat: defaultCoords ? String(defaultCoords.lat.toFixed(5)) : '23.24500',
      lon: defaultCoords ? String(defaultCoords.lon.toFixed(5)) : '77.41200',
    }
  })
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)

  const set = (k, v) => setForm((prev) => ({ ...prev, [k]: v }))

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')
    const lat = Number(form.lat)
    const lon = Number(form.lon)
    if (form.name.trim().length < 2) {
      setError('Enter a property name (at least 2 characters).')
      return
    }
    if (!Number.isFinite(lat) || lat < -90 || lat > 90) {
      setError('Latitude must be a number between -90 and 90.')
      return
    }
    if (!Number.isFinite(lon) || lon < -180 || lon > 180) {
      setError('Longitude must be a number between -180 and 180.')
      return
    }
    const price = form.price.trim() === '' ? null : Number(form.price)
    const areaSqft = form.area_sqft.trim() === '' ? null : Number(form.area_sqft)
    if (price !== null && (!Number.isFinite(price) || price < 0)) {
      setError('Price must be a non-negative number.')
      return
    }
    if (areaSqft !== null && (!Number.isFinite(areaSqft) || areaSqft <= 0)) {
      setError('Area (sq ft) must be greater than 0.')
      return
    }

    setSaving(true)
    try {
      await onSave({
        name: form.name.trim(),
        address: form.address.trim(),
        city: form.city.trim(),
        lat,
        lon,
        price,
        currency: form.currency,
        area_sqft: areaSqft,
        property_type: form.property_type,
        status: form.status,
        data_source: form.data_source,
        notes: form.notes.trim(),
        shortlisted: form.shortlisted,
      })
      onClose()
    } catch (err) {
      setError(err.message)
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="ts-modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="prop-modal-title">
      <div className="ts-modal">
        <div className="ts-card-head">
          <h2 id="prop-modal-title" style={{ margin: 0, fontSize: 15 }}>
            {initial ? 'Edit Property Record' : 'Add Property Candidate'}
          </h2>
          <button type="button" className="ts-btn ts-btn--sm" onClick={onClose} aria-label="Close modal">
            <X size={14} />
          </button>
        </div>

        <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
          <div className="ts-field">
            <label htmlFor="pf-name">Property name *</label>
            <input
              id="pf-name"
              className="ts-input"
              required
              value={form.name}
              onChange={(e) => set('name', e.target.value)}
              placeholder="e.g. Shahpura Corner Plot"
            />
          </div>

          <div className="ts-form-grid">
            <div className="ts-field">
              <label htmlFor="pf-address">Address / locality</label>
              <input
                id="pf-address"
                className="ts-input"
                value={form.address}
                onChange={(e) => set('address', e.target.value)}
                placeholder="Street or landmark"
              />
            </div>
            <div className="ts-field">
              <label htmlFor="pf-city">City</label>
              <input
                id="pf-city"
                className="ts-input"
                value={form.city}
                onChange={(e) => set('city', e.target.value)}
                placeholder="Bhopal"
              />
            </div>
          </div>

          <div className="ts-form-grid">
            <div className="ts-field">
              <label htmlFor="pf-lat">Latitude (WGS84) *</label>
              <input
                id="pf-lat"
                className="ts-input"
                required
                value={form.lat}
                onChange={(e) => set('lat', e.target.value)}
              />
            </div>
            <div className="ts-field">
              <label htmlFor="pf-lon">Longitude (WGS84) *</label>
              <input
                id="pf-lon"
                className="ts-input"
                required
                value={form.lon}
                onChange={(e) => set('lon', e.target.value)}
              />
            </div>
          </div>

          <div className="ts-form-grid">
            <div className="ts-field">
              <label htmlFor="pf-price">Price ({form.currency}, optional)</label>
              <input
                id="pf-price"
                className="ts-input"
                type="number"
                min="0"
                step="any"
                value={form.price}
                onChange={(e) => set('price', e.target.value)}
                placeholder="e.g. 9500000"
              />
            </div>
            <div className="ts-field">
              <label htmlFor="pf-area">Area (sq ft, optional)</label>
              <input
                id="pf-area"
                className="ts-input"
                type="number"
                min="1"
                step="any"
                value={form.area_sqft}
                onChange={(e) => set('area_sqft', e.target.value)}
                placeholder="e.g. 1800"
              />
            </div>
          </div>

          <div className="ts-form-grid">
            <div className="ts-field">
              <label htmlFor="pf-type">Property type</label>
              <select
                id="pf-type"
                className="ts-select"
                value={form.property_type}
                onChange={(e) => set('property_type', e.target.value)}
              >
                <option value="residential">Residential</option>
                <option value="land">Land / Plot</option>
                <option value="commercial">Commercial</option>
                <option value="mixed_use">Mixed use</option>
                <option value="other">Other</option>
              </select>
            </div>
            <div className="ts-field">
              <label htmlFor="pf-source">Data source disclosure</label>
              <select
                id="pf-source"
                className="ts-select"
                value={form.data_source}
                onChange={(e) => set('data_source', e.target.value)}
              >
                <option value="user_entered">User-entered</option>
                <option value="demo">Demo / sample</option>
                <option value="public_open">Public / open data</option>
                <option value="licensed">Licensed feed</option>
              </select>
            </div>
          </div>

          <div className="ts-field">
            <label htmlFor="pf-notes">Due-diligence notes</label>
            <textarea
              id="pf-notes"
              className="ts-textarea"
              rows={3}
              value={form.notes}
              onChange={(e) => set('notes', e.target.value)}
              placeholder="Road width, drainage observations, questions for seller, title check reminders…"
            />
          </div>

          <label style={{ display: 'flex', alignItems: 'center', gap: 7, fontSize: 12, cursor: 'pointer' }}>
            <input
              type="checkbox"
              checked={form.shortlisted}
              onChange={(e) => set('shortlisted', e.target.checked)}
            />
            Pin to shortlist for side-by-side comparison
          </label>

          {error && (
            <div className="ts-disclaimer" role="alert" style={{ borderColor: 'rgba(248,113,113,.45)', color: '#fca5a5' }}>
              {error}
            </div>
          )}

          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8, marginTop: 4 }}>
            <button type="button" className="ts-btn" onClick={onClose}>
              Cancel
            </button>
            <button type="submit" className="ts-btn ts-btn--primary" disabled={saving}>
              {saving ? 'Saving…' : initial ? 'Save Changes' : 'Add Property'}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}
