import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import {
  CalendarDays,
  CheckCircle2,
  Eye,
  EyeOff,
  Home,
  Loader2,
  LockKeyhole,
  LogOut,
  Mail,
  MapPin,
  Phone,
  Save,
  Sprout,
  UserRound,
} from 'lucide-react'
import { useAuth, userInitials } from '../contexts/AuthContext.jsx'
import { pcodeMap, useLanguage } from '../contexts/LanguageContext.jsx'
import { changePassword, updateProfile } from '../lib/session.js'

const ROLES = ['farmer', 'agronomist', 'researcher', 'other']

const inputClass =
  'mt-1.5 w-full rounded-xl border border-(--ag-line) bg-(--ag-bg) px-3.5 py-2.5 text-sm text-(--ag-text) outline-none transition focus:border-(--ag-accent) focus:ring-2 focus:ring-(--ag-accent)/20'

function formatDate(iso) {
  if (!iso) return '—'
  try {
    return new Date(iso).toLocaleDateString(undefined, {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
    })
  } catch {
    return '—'
  }
}

export default function ProfilePage() {
  const { t, language } = useLanguage()
  const { user, refreshUser, updateUser, signOut } = useAuth()
  const navigate = useNavigate()

  const [form, setForm] = useState({
    display_name: '',
    role: 'farmer',
    phone: '',
    region: '',
    township: '',
    farm_name: '',
    farm_size_acres: '',
    primary_crops: '',
    bio: '',
  })
  const [saving, setSaving] = useState(false)
  const [profileNotice, setProfileNotice] = useState({ text: '', error: false })

  const [pwForm, setPwForm] = useState({
    currentPassword: '',
    newPassword: '',
    confirmPassword: '',
  })
  const [showPw, setShowPw] = useState(false)
  const [pwSaving, setPwSaving] = useState(false)
  const [pwNotice, setPwNotice] = useState({ text: '', error: false })

  useEffect(() => {
    refreshUser()
  }, [refreshUser])

  useEffect(() => {
    if (!user) return
    setForm({
      display_name: user.display_name || '',
      role: user.role || 'farmer',
      phone: user.phone || '',
      region: user.region || '',
      township: user.township || '',
      farm_name: user.farm_name || '',
      farm_size_acres:
        user.farm_size_acres !== null && user.farm_size_acres !== undefined
          ? String(user.farm_size_acres)
          : '',
      primary_crops: user.primary_crops || '',
      bio: user.bio || '',
    })
  }, [user])

  const regions = Object.entries(pcodeMap[language] || pcodeMap.en)

  const handleProfileSubmit = async (event) => {
    event.preventDefault()
    setProfileNotice({ text: '', error: false })

    if (form.display_name.trim().length < 2) {
      setProfileNotice({ text: t('profile.errName'), error: true })
      return
    }

    const parsedSize =
      form.farm_size_acres.trim() === '' ? null : Number(form.farm_size_acres)
    if (parsedSize !== null && (Number.isNaN(parsedSize) || parsedSize < 0)) {
      setProfileNotice({ text: t('profile.errFarmSize'), error: true })
      return
    }

    setSaving(true)
    try {
      const updated = await updateProfile({
        display_name: form.display_name.trim(),
        role: form.role,
        phone: form.phone.trim() || null,
        region: form.region || null,
        township: form.township.trim() || null,
        farm_name: form.farm_name.trim() || null,
        farm_size_acres: parsedSize,
        primary_crops: form.primary_crops.trim() || null,
        bio: form.bio.trim() || null,
      })
      updateUser(updated)
      setProfileNotice({ text: t('profile.saved'), error: false })
    } catch (error) {
      setProfileNotice({ text: error.message, error: true })
    } finally {
      setSaving(false)
    }
  }

  const handlePasswordSubmit = async (event) => {
    event.preventDefault()
    setPwNotice({ text: '', error: false })

    if (pwForm.newPassword.length < 8) {
      setPwNotice({ text: t('profile.errPasswordLength'), error: true })
      return
    }
    if (pwForm.newPassword !== pwForm.confirmPassword) {
      setPwNotice({ text: t('profile.errPasswordMatch'), error: true })
      return
    }

    setPwSaving(true)
    try {
      const res = await changePassword({
        currentPassword: pwForm.currentPassword,
        newPassword: pwForm.newPassword,
      })
      setPwForm({ currentPassword: '', newPassword: '', confirmPassword: '' })
      setPwNotice({ text: res.message || t('profile.passwordSaved'), error: false })
    } catch (error) {
      setPwNotice({ text: error.message, error: true })
    } finally {
      setPwSaving(false)
    }
  }

  const handleSignOut = () => {
    signOut()
    navigate('/')
  }

  return (
    <div className="mx-auto max-w-4xl space-y-5">
      <section className="rounded-3xl border border-(--ag-line) bg-(--ag-card) p-6 sm:p-7">
        <div className="flex flex-col gap-5 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-center gap-4">
            <div className="grid h-16 w-16 shrink-0 place-items-center rounded-2xl bg-mint-200 text-xl font-extrabold text-myanglow-forest">
              {userInitials(user)}
            </div>
            <div className="min-w-0">
              <h1 className="truncate text-2xl font-extrabold text-(--ag-text)">
                {user?.display_name || t('profile.title')}
              </h1>
              <p className="mt-1 flex items-center gap-1.5 text-sm text-(--ag-muted)">
                <Mail size={14} className="shrink-0" />
                <span className="truncate">{user?.email || '—'}</span>
              </p>
              <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-(--ag-muted)">
                <span className="inline-flex items-center gap-1">
                  <CalendarDays size={13} /> {t('profile.memberSince')}: {formatDate(user?.created_at)}
                </span>
                {user?.last_login_at ? (
                  <span>
                    {t('profile.lastLogin')}: {formatDate(user.last_login_at)}
                  </span>
                ) : null}
              </div>
            </div>
          </div>

          <div className="flex flex-wrap gap-2">
            <Link
              to="/"
              className="inline-flex items-center gap-2 rounded-xl border border-(--ag-line) bg-(--ag-bg) px-4 py-2.5 text-xs font-semibold text-(--ag-text) transition hover:border-(--ag-accent)"
            >
              <Home size={15} /> {t('nav.landing')}
            </Link>
            <button
              type="button"
              onClick={handleSignOut}
              className="inline-flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 px-4 py-2.5 text-xs font-semibold text-red-700 transition hover:bg-red-100"
            >
              <LogOut size={15} /> {t('nav.signOut')}
            </button>
          </div>
        </div>
      </section>

      <section className="rounded-3xl border border-(--ag-line) bg-(--ag-card) p-6 sm:p-7">
        <div className="mb-5 flex items-center gap-2.5">
          <UserRound size={20} className="text-(--ag-accent)" />
          <div>
            <h2 className="text-lg font-bold text-(--ag-text)">{t('profile.detailsTitle')}</h2>
            <p className="text-xs text-(--ag-muted)">{t('profile.detailsSubtitle')}</p>
          </div>
        </div>

        <form onSubmit={handleProfileSubmit} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <label className="block text-xs font-semibold uppercase tracking-wide text-(--ag-muted)">
              {t('profile.fullName')}
              <input
                type="text"
                required
                minLength={2}
                maxLength={100}
                value={form.display_name}
                onChange={(e) => setForm((f) => ({ ...f, display_name: e.target.value }))}
                className={inputClass}
              />
            </label>

            <label className="block text-xs font-semibold uppercase tracking-wide text-(--ag-muted)">
              {t('profile.role')}
              <select
                value={form.role}
                onChange={(e) => setForm((f) => ({ ...f, role: e.target.value }))}
                className={inputClass}
              >
                {ROLES.map((r) => (
                  <option key={r} value={r}>
                    {t(`profile.role.${r}`)}
                  </option>
                ))}
              </select>
            </label>

            <label className="block text-xs font-semibold uppercase tracking-wide text-(--ag-muted)">
              <span className="inline-flex items-center gap-1">
                <Phone size={12} /> {t('profile.phone')}
              </span>
              <input
                type="tel"
                maxLength={30}
                value={form.phone}
                onChange={(e) => setForm((f) => ({ ...f, phone: e.target.value }))}
                placeholder="+95 9..."
                className={inputClass}
              />
            </label>

            <label className="block text-xs font-semibold uppercase tracking-wide text-(--ag-muted)">
              <span className="inline-flex items-center gap-1">
                <MapPin size={12} /> {t('profile.region')}
              </span>
              <select
                value={form.region}
                onChange={(e) => setForm((f) => ({ ...f, region: e.target.value }))}
                className={inputClass}
              >
                <option value="">{t('profile.selectRegion')}</option>
                {regions.map(([code, name]) => (
                  <option key={code} value={code}>
                    {name}
                  </option>
                ))}
              </select>
            </label>

            <label className="block text-xs font-semibold uppercase tracking-wide text-(--ag-muted)">
              {t('profile.township')}
              <input
                type="text"
                maxLength={100}
                value={form.township}
                onChange={(e) => setForm((f) => ({ ...f, township: e.target.value }))}
                placeholder={t('profile.townshipPlaceholder')}
                className={inputClass}
              />
            </label>

            <label className="block text-xs font-semibold uppercase tracking-wide text-(--ag-muted)">
              <span className="inline-flex items-center gap-1">
                <Sprout size={12} /> {t('profile.farmName')}
              </span>
              <input
                type="text"
                maxLength={120}
                value={form.farm_name}
                onChange={(e) => setForm((f) => ({ ...f, farm_name: e.target.value }))}
                placeholder={t('profile.farmNamePlaceholder')}
                className={inputClass}
              />
            </label>

            <label className="block text-xs font-semibold uppercase tracking-wide text-(--ag-muted)">
              {t('profile.farmSize')}
              <input
                type="number"
                step="0.1"
                min="0"
                max="1000000"
                value={form.farm_size_acres}
                onChange={(e) => setForm((f) => ({ ...f, farm_size_acres: e.target.value }))}
                placeholder="e.g. 10.5"
                className={inputClass}
              />
            </label>

            <label className="block text-xs font-semibold uppercase tracking-wide text-(--ag-muted)">
              {t('profile.primaryCrops')}
              <input
                type="text"
                maxLength={255}
                value={form.primary_crops}
                onChange={(e) => setForm((f) => ({ ...f, primary_crops: e.target.value }))}
                placeholder={t('profile.primaryCropsPlaceholder')}
                className={inputClass}
              />
            </label>
          </div>

          <label className="block text-xs font-semibold uppercase tracking-wide text-(--ag-muted)">
            {t('profile.bio')}
            <textarea
              rows={3}
              maxLength={1000}
              value={form.bio}
              onChange={(e) => setForm((f) => ({ ...f, bio: e.target.value }))}
              placeholder={t('profile.bioPlaceholder')}
              className={inputClass}
            />
          </label>

          {profileNotice.text ? (
            <p
              role={profileNotice.error ? 'alert' : 'status'}
              className={`flex items-center gap-2 rounded-xl px-4 py-3 text-sm font-medium ${
                profileNotice.error
                  ? 'border border-red-200 bg-red-50 text-red-700'
                  : 'border border-(--ag-line) bg-(--ag-ok-bg) text-(--ag-accent)'
              }`}
            >
              {!profileNotice.error ? <CheckCircle2 size={16} /> : null}
              {profileNotice.text}
            </p>
          ) : null}

          <div className="flex justify-end">
            <button
              type="submit"
              disabled={saving}
              className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-emerald-700 disabled:opacity-60"
            >
              {saving ? <Loader2 size={16} className="animate-spin" /> : <Save size={16} />}
              {saving ? t('profile.saving') : t('profile.saveChanges')}
            </button>
          </div>
        </form>
      </section>

      <section className="rounded-3xl border border-(--ag-line) bg-(--ag-card) p-6 sm:p-7">
        <div className="mb-5 flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <LockKeyhole size={20} className="text-(--ag-accent)" />
            <div>
              <h2 className="text-lg font-bold text-(--ag-text)">{t('profile.securityTitle')}</h2>
              <p className="text-xs text-(--ag-muted)">{t('profile.securitySubtitle')}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => setShowPw((prev) => !prev)}
            className="inline-flex items-center gap-1.5 rounded-xl border border-(--ag-line) px-3 py-1.5 text-xs font-semibold text-(--ag-muted) transition hover:text-(--ag-text)"
          >
            {showPw ? <EyeOff size={14} /> : <Eye size={14} />}
            {showPw ? t('profile.hidePasswords') : t('profile.showPasswords')}
          </button>
        </div>

        <form onSubmit={handlePasswordSubmit} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-3">
            <label className="block text-xs font-semibold uppercase tracking-wide text-(--ag-muted)">
              {t('profile.currentPassword')}
              <input
                type={showPw ? 'text' : 'password'}
                required
                autoComplete="current-password"
                value={pwForm.currentPassword}
                onChange={(e) => setPwForm((f) => ({ ...f, currentPassword: e.target.value }))}
                className={inputClass}
              />
            </label>

            <label className="block text-xs font-semibold uppercase tracking-wide text-(--ag-muted)">
              {t('profile.newPassword')}
              <input
                type={showPw ? 'text' : 'password'}
                required
                minLength={8}
                autoComplete="new-password"
                value={pwForm.newPassword}
                onChange={(e) => setPwForm((f) => ({ ...f, newPassword: e.target.value }))}
                className={inputClass}
              />
            </label>

            <label className="block text-xs font-semibold uppercase tracking-wide text-(--ag-muted)">
              {t('profile.confirmPassword')}
              <input
                type={showPw ? 'text' : 'password'}
                required
                minLength={8}
                autoComplete="new-password"
                value={pwForm.confirmPassword}
                onChange={(e) => setPwForm((f) => ({ ...f, confirmPassword: e.target.value }))}
                className={inputClass}
              />
            </label>
          </div>

          {pwNotice.text ? (
            <p
              role={pwNotice.error ? 'alert' : 'status'}
              className={`flex items-center gap-2 rounded-xl px-4 py-3 text-sm font-medium ${
                pwNotice.error
                  ? 'border border-red-200 bg-red-50 text-red-700'
                  : 'border border-(--ag-line) bg-(--ag-ok-bg) text-(--ag-accent)'
              }`}
            >
              {!pwNotice.error ? <CheckCircle2 size={16} /> : null}
              {pwNotice.text}
            </p>
          ) : null}

          <div className="flex justify-end">
            <button
              type="submit"
              disabled={pwSaving}
              className="inline-flex items-center gap-2 rounded-xl border border-(--ag-line) bg-(--ag-card-2) px-5 py-2.5 text-sm font-semibold text-(--ag-text) transition hover:border-(--ag-accent) disabled:opacity-60"
            >
              {pwSaving ? <Loader2 size={16} className="animate-spin" /> : <LockKeyhole size={16} />}
              {pwSaving ? t('profile.updatingPassword') : t('profile.updatePassword')}
            </button>
          </div>
        </form>
      </section>
    </div>
  )
}
