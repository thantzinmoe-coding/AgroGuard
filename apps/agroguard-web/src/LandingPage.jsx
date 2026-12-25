import {
  Activity,
  ArrowRight,
  Bot,
  CheckCircle2,
  ChevronDown,
  Eye,
  EyeOff,
  LayoutDashboard,
  Leaf,
  LineChart,
  Loader2,
  LockKeyhole,
  LogOut,
  Mail,
  Radar,
  ScanSearch,
  Sparkles,
  Sprout,
  TimerReset,
  TrendingUp,
  UserRound,
  X,
} from 'lucide-react'
import { useEffect, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { useAuth, userInitials } from './contexts/AuthContext.jsx'
import { login, signup } from './lib/session.js'
import Logo from './components/Logo.jsx'

const capabilities = [
  {
    icon: Radar,
    title: 'Satellite crop intelligence',
    description: 'Turn NDVI vegetation signals into clear field-health insights and seasonal trends.',
  },
  {
    icon: Sprout,
    title: 'Smart crop recommendations',
    description: 'Match soil, rainfall, and temperature conditions with suitable crops and yield estimates.',
  },
  {
    icon: ScanSearch,
    title: 'Plant disease detection',
    description: 'Upload a leaf image and receive an easy-to-understand health assessment and guidance.',
  },
  {
    icon: Bot,
    title: 'Agriculture AI assistant',
    description: 'Give farmers one place to ask questions and make confident, data-supported decisions.',
  },
]

const signals = [
  { label: 'Vegetation health', value: '0.71', icon: Leaf },
  { label: 'Crop condition match', value: '94%', icon: Sparkles },
  { label: 'Field insights', value: 'Sample', icon: LineChart },
]

const impactHighlights = [
  {
    icon: Activity,
    title: 'Earlier field awareness',
    description: 'Bring satellite, climate, and crop-health signals together so changes are easier to notice and understand.',
  },
  {
    icon: TimerReset,
    title: 'Faster daily decisions',
    description: 'Replace scattered checks with one clear workspace for recommendations, diagnosis, and practical next steps.',
  },
  {
    icon: TrendingUp,
    title: 'Stronger growing plans',
    description: 'Use regional history and live field indicators to plan crops with more context and confidence.',
  },
]

function AuthModal({ mode, onModeChange, onClose, onSuccess }) {
  const { setAuthenticatedSession } = useAuth()
  const [fullName, setFullName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [message, setMessage] = useState('')
  const [failed, setFailed] = useState(false)
  const [busy, setBusy] = useState(false)

  const resetMode = (nextMode, notice = '') => {
    setPassword('')
    setConfirmPassword('')
    setFailed(false)
    setMessage(notice)
    onModeChange(nextMode)
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    setFailed(false)
    setMessage('')

    const cleanEmail = email.trim().toLowerCase()
    if (!cleanEmail) {
      setFailed(true)
      setMessage('Please enter your email address.')
      return
    }

    if (mode === 'signup') {
      if (fullName.trim().length < 2) {
        setFailed(true)
        setMessage('Please enter your full name (at least 2 characters).')
        return
      }
      if (password.length < 8) {
        setFailed(true)
        setMessage('Password must be at least 8 characters long.')
        return
      }
      if (password !== confirmPassword) {
        setFailed(true)
        setMessage('Passwords do not match.')
        return
      }
    }

    setBusy(true)
    try {
      const authBody =
        mode === 'signin'
          ? await login({ email: cleanEmail, password })
          : await signup({
              displayName: fullName.trim(),
              email: cleanEmail,
              password,
            })
      setAuthenticatedSession(authBody.access_token, authBody.user, authBody.refresh_token)
      onSuccess()
    } catch (error) {
      setFailed(true)
      setMessage(error.message)
    } finally {
      setBusy(false)
    }
  }

  const heading = mode === 'signin' ? 'Welcome back' : 'Create your account'
  const subheading =
    mode === 'signin'
      ? 'Sign in with your email and password to continue to your farm dashboard.'
      : 'Start monitoring your fields with a real email and password.'

  return (
    <div
      className="fixed inset-0 z-[100] flex items-start justify-center overflow-y-auto bg-myanglow-navy/45 p-4 backdrop-blur-md sm:items-center"
      onMouseDown={onClose}
    >
      <section
        role="dialog"
        aria-modal="true"
        aria-label="AgroGuard authentication"
        className="relative my-auto w-full max-w-md overflow-hidden rounded-[2rem] border border-white/80 bg-white p-5 shadow-[0_30px_100px_rgba(20,26,22,0.3)] sm:p-7"
        onMouseDown={(event) => event.stopPropagation()}
      >
        <div className="absolute -right-16 -top-16 h-40 w-40 rounded-full bg-myanglow-lime/20 blur-2xl" />
        <button
          type="button"
          onClick={onClose}
          aria-label="Close authentication"
          className="absolute right-5 top-5 grid h-10 w-10 place-items-center rounded-xl text-slate-500 transition hover:bg-myanglow-sage/40 hover:text-myanglow-navy"
        >
          <X size={19} />
        </button>

        <div className="relative">
          <Logo className="h-14 w-14" />
          <p className="mt-5 text-xs font-semibold uppercase tracking-[0.35em] text-myanglow-medium">
            AgroGuard account
          </p>
          <h2 className="mt-2 text-2xl font-semibold text-myanglow-navy sm:text-3xl">{heading}</h2>
          <p className="mt-2 text-sm leading-6 text-slate-500">{subheading}</p>

          <div className="mt-5 grid grid-cols-2 rounded-2xl bg-myanglow-sage/35 p-1">
            <button
              type="button"
              onClick={() => resetMode('signin')}
              className={`rounded-xl px-4 py-2.5 text-sm font-semibold transition ${
                mode === 'signin' ? 'bg-white text-myanglow-forest shadow-sm' : 'text-slate-500'
              }`}
            >
              Sign in
            </button>
            <button
              type="button"
              onClick={() => resetMode('signup')}
              className={`rounded-xl px-4 py-2.5 text-sm font-semibold transition ${
                mode === 'signup' ? 'bg-white text-myanglow-forest shadow-sm' : 'text-slate-500'
              }`}
            >
              Sign up
            </button>
          </div>

          <form onSubmit={handleSubmit} className="mt-4 space-y-3">
            {mode === 'signup' ? (
              <label className="block text-sm font-semibold text-myanglow-navy">
                Full name
                <span className="mt-1.5 flex items-center gap-3 rounded-2xl border border-myanglow-sage bg-white px-4 focus-within:border-myanglow-medium focus-within:ring-4 focus-within:ring-myanglow-sage/30">
                  <UserRound size={17} className="shrink-0 text-myanglow-medium" />
                  <input
                    required
                    minLength={2}
                    maxLength={100}
                    type="text"
                    autoComplete="name"
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Your full name"
                    className="w-full border-0 bg-transparent py-3 text-sm font-normal outline-none"
                  />
                </span>
              </label>
            ) : null}

            <label className="block text-sm font-semibold text-myanglow-navy">
              Email address
              <span className="mt-1.5 flex items-center gap-3 rounded-2xl border border-myanglow-sage bg-white px-4 focus-within:border-myanglow-medium focus-within:ring-4 focus-within:ring-myanglow-sage/30">
                <Mail size={17} className="shrink-0 text-myanglow-medium" />
                <input
                  required
                  name="email"
                  type="email"
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@example.com"
                  className="w-full border-0 bg-transparent py-3 text-sm font-normal outline-none"
                />
              </span>
            </label>

            <label className="block text-sm font-semibold text-myanglow-navy">
              Password
              <span className="mt-1.5 flex items-center gap-3 rounded-2xl border border-myanglow-sage bg-white px-4 focus-within:border-myanglow-medium focus-within:ring-4 focus-within:ring-myanglow-sage/30">
                <LockKeyhole size={17} className="shrink-0 text-myanglow-medium" />
                <input
                  required
                  minLength={mode === 'signup' ? 8 : 1}
                  type={showPassword ? 'text' : 'password'}
                  autoComplete={mode === 'signin' ? 'current-password' : 'new-password'}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder={mode === 'signup' ? 'At least 8 characters' : 'Enter your password'}
                  className="w-full border-0 bg-transparent py-3 text-sm font-normal outline-none"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((prev) => !prev)}
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                  className="text-slate-400 transition hover:text-myanglow-navy"
                >
                  {showPassword ? <EyeOff size={17} /> : <Eye size={17} />}
                </button>
              </span>
            </label>

            {mode === 'signup' ? (
              <label className="block text-sm font-semibold text-myanglow-navy">
                Confirm password
                <span className="mt-1.5 flex items-center gap-3 rounded-2xl border border-myanglow-sage bg-white px-4 focus-within:border-myanglow-medium focus-within:ring-4 focus-within:ring-myanglow-sage/30">
                  <LockKeyhole size={17} className="shrink-0 text-myanglow-medium" />
                  <input
                    required
                    minLength={8}
                    type={showPassword ? 'text' : 'password'}
                    autoComplete="new-password"
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    placeholder="Re-enter your password"
                    className="w-full border-0 bg-transparent py-3 text-sm font-normal outline-none"
                  />
                </span>
              </label>
            ) : null}

            {message ? (
              <p
                role={failed ? 'alert' : 'status'}
                className={`rounded-xl px-4 py-3 text-sm ${
                  failed
                    ? 'border border-red-200 bg-red-50 font-semibold text-red-700'
                    : 'border border-emerald-200 bg-emerald-50 text-myanglow-forest'
                }`}
              >
                {message}
              </p>
            ) : null}

            <button
              type="submit"
              disabled={busy}
              className="flex w-full items-center justify-center gap-2 rounded-2xl bg-emerald-500 px-5 py-3.5 text-sm font-semibold text-white shadow-sm transition hover:-translate-y-0.5 hover:bg-emerald-600 active:bg-emerald-700 disabled:opacity-60"
            >
              {busy ? <Loader2 size={17} className="animate-spin" /> : null}
              {mode === 'signin' ? 'Sign in' : 'Create account'}
            </button>
          </form>
        </div>
      </section>
    </div>
  )
}

function safeNextPath(search) {
  const raw = new URLSearchParams(search).get('next') || ''
  if (raw.startsWith('/') && !raw.startsWith('//') && raw !== '/') return raw
  return '/dashboard'
}

function LandingPage() {
  const navigate = useNavigate()
  const location = useLocation()
  const { isAuthenticated, user, signOut } = useAuth()
  const [authMode, setAuthMode] = useState(null)

  useEffect(() => {
    if (isAuthenticated) {
      setAuthMode(null)
      return
    }
    const requested = new URLSearchParams(location.search).get('auth')
    if (requested === 'signin' || requested === 'signup') {
      setAuthMode(requested)
    }
  }, [isAuthenticated, location.search])

  const openAuth = (mode = 'signin') => {
    if (isAuthenticated) {
      navigate('/dashboard')
      return
    }
    setAuthMode(mode)
  }

  const handleDashboardAction = () => {
    if (isAuthenticated) {
      navigate('/dashboard')
    } else {
      setAuthMode('signup')
    }
  }

  return (
    <main className="min-h-screen overflow-hidden bg-[#f4f6f3] text-myanglow-navy">
      <section className="relative min-h-screen">
        <div className="absolute -left-20 top-52 h-56 w-56 rounded-full border border-myanglow-soft/30" />
        <div className="absolute -left-12 top-60 h-40 w-40 rounded-full border border-myanglow-soft/30" />

        <div className="relative mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <nav className="flex min-h-24 w-full flex-wrap items-center justify-between gap-4 py-6 sm:min-h-28 sm:py-9">
            <div className="flex items-center gap-4">
              <Logo className="h-14 w-14 sm:h-16 sm:w-16" rounded="rounded-[1.2rem]" />
              <div>
                <p className="text-sm font-bold uppercase tracking-[0.5em] text-myanglow-medium">AgroGuard</p>
                <p className="mt-1 text-xs text-slate-500 sm:text-sm">Intelligence for every field</p>
              </div>
            </div>

            <div className="flex items-center gap-3 text-sm font-medium text-slate-600 sm:gap-5 lg:gap-8">
              <a href="#capabilities" className="hidden transition hover:text-myanglow-forest md:inline">
                Capabilities
              </a>
              <a href="#impact" className="hidden transition hover:text-myanglow-forest md:inline">
                Impact
              </a>

              {isAuthenticated ? (
                <div className="flex items-center gap-2 sm:gap-3">
                  <button
                    type="button"
                    onClick={() => navigate('/profile')}
                    className="inline-flex items-center gap-2.5 rounded-2xl border border-myanglow-sage bg-white px-3 py-2 text-sm font-semibold text-myanglow-navy shadow-xs transition hover:border-myanglow-soft hover:bg-myanglow-sage/30"
                    title="View profile"
                  >
                    <span className="grid h-8 w-8 place-items-center rounded-xl bg-mint-200 text-xs font-bold text-myanglow-forest">
                      {userInitials(user)}
                    </span>
                    <span className="hidden max-w-36 truncate sm:inline">
                      {user?.display_name || user?.email || 'Profile'}
                    </span>
                  </button>
                  <button
                    type="button"
                    onClick={() => navigate('/dashboard')}
                    className="inline-flex items-center gap-2 rounded-2xl bg-emerald-500 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-emerald-600 active:bg-emerald-700 sm:px-5 sm:py-3"
                  >
                    <LayoutDashboard size={16} />
                    <span>Dashboard</span>
                  </button>
                  <button
                    type="button"
                    onClick={signOut}
                    aria-label="Sign out"
                    title="Sign out"
                    className="inline-flex h-10 w-10 items-center justify-center rounded-2xl border border-myanglow-sage bg-white text-slate-500 transition hover:border-red-200 hover:bg-red-50 hover:text-red-700 sm:h-11 sm:w-11"
                  >
                    <LogOut size={17} />
                  </button>
                </div>
              ) : (
                <button
                  type="button"
                  onClick={() => openAuth('signin')}
                  className="rounded-2xl bg-emerald-500 px-5 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-emerald-600 active:bg-emerald-700 sm:px-6 sm:py-3.5 sm:text-base"
                >
                  Sign in
                </button>
              )}
            </div>
          </nav>

          <div className="grid items-center gap-12 pb-14 pt-5 lg:grid-cols-[minmax(0,0.92fr)_minmax(0,1.08fr)] lg:pb-16 lg:pt-7">
            <div className="max-w-2xl">
              <div className="inline-flex items-center gap-2 rounded-full border border-myanglow-sage bg-white px-4 py-2 text-xs font-semibold uppercase tracking-[0.2em] text-myanglow-forest shadow-sm backdrop-blur">
                <Sparkles size={14} />
                {isAuthenticated && user?.display_name
                  ? `Signed in as ${user.display_name}`
                  : 'Built for smarter farming'}
              </div>

              <h1 className="mt-7 text-5xl font-semibold leading-[1.05] tracking-tight text-myanglow-navy sm:text-6xl lg:text-7xl">
                From field data to
                <span className="mt-2 block text-myanglow-forest">better harvests.</span>
              </h1>

              <p className="mt-7 max-w-xl text-base leading-8 text-slate-600 sm:text-lg">
                One intelligent workspace that combines satellite monitoring, crop recommendations,
                disease detection, market calculations, and practical AI guidance for farmers.
              </p>

              <div className="mt-8 flex flex-col gap-3 sm:flex-row">
                <button
                  id="open-agroguard"
                  type="button"
                  onClick={handleDashboardAction}
                  className="inline-flex items-center justify-center gap-2 rounded-2xl bg-emerald-500 px-6 py-3.5 text-sm font-semibold text-white shadow-sm transition hover:-translate-y-0.5 hover:bg-emerald-600 active:bg-emerald-700"
                >
                  {isAuthenticated ? (
                    <>
                      Go to dashboard <ArrowRight size={16} />
                    </>
                  ) : (
                    'Explore the dashboard'
                  )}
                </button>
                <a
                  href="#capabilities"
                  className="inline-flex items-center justify-center gap-2 rounded-2xl border border-myanglow-sage bg-white px-6 py-3.5 text-sm font-semibold text-myanglow-navy transition hover:bg-myanglow-sage/35"
                >
                  See how it works <ChevronDown size={17} />
                </a>
              </div>

              <div className="mt-8 flex flex-wrap gap-x-6 gap-y-3 text-sm text-slate-600">
                {['Farmer focused', 'Data informed', 'Mobile ready'].map((item) => (
                  <span key={item} className="inline-flex items-center gap-2">
                    <CheckCircle2 size={16} className="text-myanglow-medium" /> {item}
                  </span>
                ))}
              </div>
            </div>

            <div className="relative mx-auto w-full max-w-2xl lg:mx-0">
              <div className="absolute -inset-5 rounded-[2.5rem] bg-myanglow-lime/15 blur-2xl" />
              <div className="relative rounded-[2rem] border border-white/90 bg-white p-4 shadow-[0_35px_90px_rgba(20,26,22,0.14)] backdrop-blur-xl sm:p-6">
                <div className="flex items-center justify-between border-b border-myanglow-sage/60 pb-4">
                  <div>
                    <p className="text-xs font-semibold uppercase tracking-[0.24em] text-myanglow-medium">Field intelligence</p>
                    <h2 className="mt-2 text-xl font-semibold text-myanglow-navy">Example farm overview</h2>
                  </div>
                  <span className="inline-flex items-center gap-2 rounded-full bg-myanglow-sage/50 px-3 py-1.5 text-xs font-semibold text-myanglow-darkGreen">
                    <span className="h-2 w-2 rounded-full bg-slate-400" /> Illustration
                  </span>
                </div>

                <div className="mt-5 grid gap-3 sm:grid-cols-3">
                  {signals.map(({ label, value, icon: Icon }) => (
                    <div key={label} className="rounded-2xl border border-myanglow-sage/70 bg-white p-4 shadow-sm">
                      <div className="flex items-center justify-between text-myanglow-forest">
                        <Icon size={18} />
                        <span className="text-[0.65rem] font-semibold uppercase tracking-wider text-slate-400">Example</span>
                      </div>
                      <p className="mt-5 text-2xl font-semibold text-myanglow-navy">{value}</p>
                      <p className="mt-1 text-xs text-slate-500">{label}</p>
                    </div>
                  ))}
                </div>

                <div className="mt-4 grid gap-4 sm:grid-cols-[1.25fr_0.75fr]">
                  <div className="overflow-hidden rounded-2xl border border-myanglow-sage/70 bg-[#f4f6f3] p-5">
                    <div className="flex items-center justify-between">
                      <div>
                        <p className="text-xs font-semibold uppercase tracking-wider text-myanglow-medium">Vegetation trend</p>
                        <p className="mt-2 text-sm text-slate-600">Example vegetation trend (illustration, not real data)</p>
                      </div>
                      <Radar size={24} className="text-myanglow-forest" />
                    </div>
                    <div className="mt-7 flex h-24 items-end gap-2">
                      {[38, 47, 43, 61, 72, 84, 78, 92].map((height, index) => (
                        <div key={index} className="flex-1 rounded-t-md bg-myanglow-forest/80" style={{ height: `${height}%` }} />
                      ))}
                    </div>
                  </div>

                  <div className="rounded-2xl bg-myanglow-navy p-5 text-white">
                    <Sprout size={25} className="text-myanglow-bright-lime" />
                    <p className="mt-7 text-xs uppercase tracking-[0.2em] text-slate-400">Example result</p>
                    <p className="mt-2 text-3xl font-semibold">Rice</p>
                    <p className="mt-2 text-sm text-myanglow-sage">sample match score</p>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section id="capabilities" className="relative flex min-h-screen scroll-mt-0 items-center bg-white py-12 sm:py-14">
        <div className="mx-auto w-full max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="max-w-2xl">
            <p className="text-xs font-semibold uppercase tracking-[0.3em] text-myanglow-medium">One connected platform</p>
            <h2 className="mt-4 text-3xl font-semibold leading-tight text-myanglow-navy sm:text-4xl">
              Everything needed to understand the field and act faster.
            </h2>
          </div>

          <div className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {capabilities.map(({ icon: Icon, title, description }, index) => (
              <article
                key={title}
                className="group rounded-[1.6rem] border border-myanglow-sage/80 bg-white p-6 shadow-[0_14px_40px_rgba(20,26,22,0.06)] transition hover:-translate-y-1 hover:shadow-[0_20px_50px_rgba(20,26,22,0.1)]"
              >
                <div className="flex items-center justify-between">
                  <span className="grid h-12 w-12 place-items-center rounded-2xl bg-myanglow-sage/45 text-myanglow-forest transition group-hover:bg-myanglow-forest group-hover:text-white">
                    <Icon size={22} />
                  </span>
                  <span className="text-xs font-semibold text-myanglow-grayGreen">0{index + 1}</span>
                </div>
                <h3 className="mt-6 text-lg font-semibold text-myanglow-navy">{title}</h3>
                <p className="mt-3 text-sm leading-6 text-slate-500">{description}</p>
              </article>
            ))}
          </div>
        </div>
      </section>

      <section id="impact" className="flex min-h-screen scroll-mt-0 items-center py-8 sm:py-10">
        <div className="mx-auto w-full max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="impact-panel relative overflow-hidden rounded-[2rem] bg-myanglow-navy px-6 py-8 text-white shadow-[0_30px_80px_rgba(20,26,22,0.2)] sm:px-8 lg:px-10 lg:py-9">
            <div className="impact-orb absolute -right-20 -top-24 h-72 w-72 rounded-full bg-myanglow-lime/15 blur-3xl" />
            <div className="impact-orb impact-orb-delayed absolute -bottom-28 left-1/3 h-64 w-64 rounded-full bg-myanglow-soft/10 blur-3xl" />

            <div className="relative grid gap-8 lg:grid-cols-[1.1fr_0.9fr] lg:items-end">
              <div className="impact-reveal max-w-2xl">
                <p className="text-xs font-semibold uppercase tracking-[0.3em] text-myanglow-bright-lime">Connected field impact</p>
                <h2 className="mt-3 text-3xl font-semibold leading-tight sm:text-4xl">Turn field signals into confident action.</h2>
                <p className="mt-3 max-w-2xl text-sm leading-6 text-myanglow-sage sm:text-base">
                  AgroGuard combines satellite monitoring, crop recommendations, disease support, and AI guidance in one approachable platform.
                </p>
              </div>

              <div className="impact-reveal impact-reveal-delayed grid grid-cols-3 gap-3">
                {[
                  ['4', 'connected tools'],
                  ['ASEAN', 'price data'],
                  ['1', 'simple workspace'],
                ].map(([value, label]) => (
                  <div key={label} className="rounded-2xl border border-white/10 bg-white/10 p-3 text-center backdrop-blur-sm">
                    <p className="text-xl font-semibold text-myanglow-bright-lime sm:text-2xl">{value}</p>
                    <p className="mt-1 text-xs leading-5 text-myanglow-sage">{label}</p>
                  </div>
                ))}
              </div>
            </div>

            <div className="relative mt-6 grid gap-3 md:grid-cols-3">
              {impactHighlights.map(({ icon: Icon, title, description }, index) => (
                <article
                  key={title}
                  className="impact-card rounded-[1.25rem] border border-white/10 bg-white/[0.07] p-4 backdrop-blur-sm"
                  style={{ animationDelay: `${180 + index * 120}ms` }}
                >
                  <div className="grid h-10 w-10 place-items-center rounded-xl bg-myanglow-bright-lime text-myanglow-navy">
                    <Icon size={19} />
                  </div>
                  <h3 className="mt-3 text-base font-semibold">{title}</h3>
                  <p className="mt-1.5 text-xs leading-5 text-myanglow-sage sm:text-sm">{description}</p>
                </article>
              ))}
            </div>

            <div className="impact-reveal impact-reveal-delayed relative mt-6 flex flex-col gap-3 border-t border-white/10 pt-5 sm:flex-row sm:items-center sm:justify-between">
              <p className="max-w-xl text-sm leading-6 text-myanglow-sage">
                Start with your field overview, then explore the tools that matter most for today’s farming decisions.
              </p>
              <button
                type="button"
                onClick={handleDashboardAction}
                className="inline-flex shrink-0 items-center justify-center gap-2 rounded-2xl bg-myanglow-bright-lime px-6 py-3.5 text-sm font-semibold text-myanglow-navy transition hover:-translate-y-1 hover:bg-white"
              >
                {isAuthenticated ? 'Return to dashboard' : 'Launch dashboard'}
              </button>
            </div>
          </div>
        </div>
      </section>

      {authMode && !isAuthenticated ? (
        <AuthModal
          mode={authMode}
          onModeChange={setAuthMode}
          onClose={() => setAuthMode(null)}
          onSuccess={() => {
            setAuthMode(null)
            navigate(safeNextPath(location.search), { replace: true })
          }}
        />
      ) : null}
    </main>
  )
}

export default LandingPage
