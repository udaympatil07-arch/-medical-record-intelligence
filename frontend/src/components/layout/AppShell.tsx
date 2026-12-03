import { useState, type ReactNode } from 'react';
import {
  Activity,
  AlertTriangle,
  BarChart3,
  BookOpen,
  FileSearch,
  FolderUp,
  LayoutDashboard,
  Menu,
  Network,
  PlayCircle,
  Share2,
  ShieldAlert,
  UserCheck,
  UserPlus,
  X,
} from 'lucide-react';
import { cn } from '@/lib/cn';

export type NavRouteId =
  | 'dashboard'
  | 'patient'
  | 'upload'
  | 'library'
  | 'radar'
  | 'evidence'
  | 'collaboration'
  | 'scenarios'
  | 'benchmarks';

export interface ShellPatientSummary {
  id: string;
  name: string;
  mrn: string;
  ageLabel: string;
  openAlertsCount: number;
  hasIdentityWarning?: boolean;
}

interface NavItem {
  id: NavRouteId;
  label: string;
  icon: ReactNode;
  badgeCount?: number;
  badgeTone?: 'high' | 'medium' | 'teal';
}

interface AppShellProps {
  activeRoute: NavRouteId;
  onNavigate: (route: NavRouteId) => void;
  onReturnToLanding?: () => void;
  patients: ShellPatientSummary[];
  activePatientId: string;
  onSelectPatient: (patientId: string) => void;
  onOpenAddPatient?: () => void;
  totalOpenAlerts: number;
  isLiveBackend?: boolean;
  backendModeLabel?: string;
  children: ReactNode;
}

export function AppShell({
  activeRoute,
  onNavigate,
  onReturnToLanding,
  patients,
  activePatientId,
  onSelectPatient,
  onOpenAddPatient,
  totalOpenAlerts,
  isLiveBackend = false,
  backendModeLabel = 'Connecting to FastAPI backend…',
  children,
}: AppShellProps) {
  const [mobileNavOpen, setMobileNavOpen] = useState(false);

  const activePatient = patients.find((p) => p.id === activePatientId) ?? patients[0];

  const navGroups: { title: string; items: NavItem[] }[] = [
    {
      title: 'Record Workspace',
      items: [
        { id: 'patient', label: 'Patient Workspace', icon: <UserCheck className="h-4 w-4" />, badgeCount: activePatient?.openAlertsCount, badgeTone: 'medium' },
        { id: 'dashboard', label: 'Review Overview', icon: <LayoutDashboard className="h-4 w-4" /> },
        { id: 'upload', label: 'Upload & Ingestion', icon: <FolderUp className="h-4 w-4" /> },
        { id: 'library', label: 'Library & NL Search', icon: <BookOpen className="h-4 w-4" /> },
      ],
    },
    {
      title: 'Evidence & Reconciliation',
      items: [
        {
          id: 'radar',
          label: 'Error Radar',
          icon: <AlertTriangle className="h-4 w-4" />,
          badgeCount: totalOpenAlerts > 0 ? totalOpenAlerts : undefined,
          badgeTone: 'high',
        },
        { id: 'evidence', label: 'Evidence, Graph & Audit', icon: <Network className="h-4 w-4" /> },
      ],
    },
    {
      title: 'Handover & Access',
      items: [
        { id: 'collaboration', label: 'Handover & Portal', icon: <Share2 className="h-4 w-4" /> },
      ],
    },
    {
      title: 'Simulation & Metrics',
      items: [
        { id: 'scenarios', label: 'Near-Miss & Detective', icon: <PlayCircle className="h-4 w-4" /> },
        { id: 'benchmarks', label: 'Validation & Benchmarks', icon: <BarChart3 className="h-4 w-4" /> },
      ],
    },
  ];

  const handleSelectNav = (id: NavRouteId) => {
    onNavigate(id);
    setMobileNavOpen(false);
  };

  const sidebarContent = (
    <div className="flex h-full flex-col justify-between bg-[#142B29] text-white">
      <div className="space-y-4 overflow-y-auto px-3 py-4">
        {/* Compact Evidence Trail Motif inside Forest Charcoal Rail */}
        <div className="rounded-lg border border-[#284A47] bg-[#0E201E] px-3 py-2.5">
          <p className="text-[10px] font-semibold uppercase tracking-wider text-[#C2D94E]">
            Evidence Trail
          </p>
          <p className="mt-1 font-mono text-[10px] leading-4 text-[#D3DDD9]">
            Source → Fact → Issue → Review
          </p>
        </div>

        {navGroups.map((group) => (
          <div key={group.title}>
            <p className="px-2.5 text-[10px] font-semibold uppercase tracking-wider text-[#9DB2AD]">
              {group.title}
            </p>
            <ul className="mt-1 space-y-0.5">
              {group.items.map((item) => {
                const isActive = activeRoute === item.id;
                return (
                  <li key={item.id}>
                    <button
                      type="button"
                      onClick={() => handleSelectNav(item.id)}
                      aria-current={isActive ? 'page' : undefined}
                      className={cn(
                        'relative flex w-full items-center justify-between gap-2 rounded-md px-2.5 py-2 text-left text-[13px] font-medium transition-colors cursor-pointer',
                        'focus:outline-none focus-visible:ring-2 focus-visible:ring-[#C2D94E]',
                        isActive
                          ? 'bg-[#22433F] text-white'
                          : 'text-[#D3DDD9] hover:bg-[#1D3A37] hover:text-white'
                      )}
                    >
                      {isActive ? (
                        <span
                          aria-hidden="true"
                          className="absolute left-0 top-1.5 bottom-1.5 w-0.5 rounded-r bg-[#C2D94E]"
                        />
                      ) : null}
                      <span className="flex min-w-0 items-center gap-2.5">
                        <span className={cn('shrink-0', isActive ? 'text-[#C2D94E]' : 'text-[#9DB2AD]')}>
                          {item.icon}
                        </span>
                        <span className="truncate">{item.label}</span>
                      </span>
                      {typeof item.badgeCount === 'number' && item.badgeCount > 0 ? (
                        <span
                          className={cn(
                            'rounded px-1.5 py-0.5 font-mono text-[10px] font-semibold tabular-nums',
                            item.badgeTone === 'high'
                              ? 'bg-[#FDECEA] text-[#C62828]'
                              : 'bg-[#FFF4E0] text-[#9A5B00]'
                          )}
                        >
                          {item.badgeCount}
                        </span>
                      ) : null}
                    </button>
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </div>

      <div className="border-t border-[#284A47] bg-[#0E201E] p-3">
        <div className="flex items-center gap-1.5">
          <span
            className={cn(
              'inline-block h-2 w-2 rounded-full',
              isLiveBackend ? 'bg-[#C2D94E]' : 'bg-[#F3D7A4]'
            )}
          />
          <p className="text-[11px] font-semibold text-white">
            {isLiveBackend ? 'FastAPI Backend Connected' : 'Backend Disconnected'}
          </p>
        </div>
        <p className="mt-0.5 text-[11px] leading-4 text-[#B5C5C1]">
          {backendModeLabel}
        </p>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen flex-col bg-[#F4F7F4] text-[#132321]">
      {/* Compact Deep Forest Charcoal Top Bar */}
      <header className="sticky top-0 z-30 border-b border-[#284A47] bg-[#142B29] text-white">
        <div className="flex h-13 items-center justify-between gap-3 px-4 lg:px-5">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileNavOpen((v) => !v)}
              aria-label={mobileNavOpen ? 'Close navigation menu' : 'Open navigation menu'}
              className="rounded-md p-1.5 text-white hover:bg-[#1D3A37] focus:outline-none focus-visible:ring-2 focus-visible:ring-[#C2D94E] lg:hidden cursor-pointer"
            >
              {mobileNavOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>

            <button
              type="button"
              onClick={() => onNavigate('dashboard')}
              className="flex items-center gap-2.5 text-left focus:outline-none focus-visible:ring-2 focus-visible:ring-[#C2D94E] rounded-md cursor-pointer"
            >
              <div className="flex h-7 w-7 items-center justify-center rounded-md bg-[#C2D94E] text-[#132321]">
                <Activity className="h-4 w-4" aria-hidden="true" />
              </div>
              <div className="flex items-center gap-2.5">
                <span className="text-base font-bold tracking-tight text-white">
                  Medical Record Intelligence
                </span>
                <span className="hidden h-3.5 w-px bg-[#335C58] sm:inline-block" aria-hidden="true" />
                <span className="hidden text-xs text-[#C2D1CD] xl:inline">
                  Clinical Evidence-Tracing Workspace
                </span>
              </div>
            </button>

            <span className="hidden items-center gap-1.5 rounded border border-[#F3D7A4] bg-[#FFF4E0] px-2 py-0.5 text-[11px] font-semibold text-[#7D4A00] md:inline-flex">
              <AlertTriangle className="h-3 w-3 text-[#B26A00]" aria-hidden="true" />
              Synthetic &amp; de-identified only
            </span>
          </div>

          {/* Active patient record context + new patient + search shortcut */}
          <div className="flex items-center gap-2.5">
            {patients.length > 0 ? (
              <div className="flex items-center gap-2">
                <label htmlFor="global-patient-select" className="hidden text-xs text-[#C2D1CD] sm:inline">
                  Chart:
                </label>
                <select
                  id="global-patient-select"
                  value={activePatientId}
                  onChange={(e) => onSelectPatient(e.target.value)}
                  className="h-8 max-w-[215px] rounded-md border border-[#335C58] bg-[#0E201E] px-2.5 text-xs font-medium text-white focus:outline-none focus-visible:ring-2 focus-visible:ring-[#C2D94E]"
                >
                  {patients.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name} ({p.mrn})
                    </option>
                  ))}
                </select>
                {activePatient?.hasIdentityWarning ? (
                  <button
                    type="button"
                    onClick={() => onNavigate('patient')}
                    className="hidden items-center gap-1 rounded border border-[#F5C2BF] bg-[#FDECEA] px-2 py-0.5 text-[11px] font-semibold text-[#C62828] hover:bg-[#FADBD8] md:inline-flex cursor-pointer"
                  >
                    <ShieldAlert className="h-3 w-3" aria-hidden="true" />
                    ID Check
                  </button>
                ) : null}
              </div>
            ) : (
              <span className="hidden text-xs text-[#C2D1CD] sm:inline">No patients yet</span>
            )}

            {onOpenAddPatient ? (
              <button
                type="button"
                onClick={onOpenAddPatient}
                title="Create a new patient chart"
                className="inline-flex items-center gap-1.5 rounded-md border border-[#AFC63E] bg-[#C2D94E] px-2.5 py-1.5 text-xs font-semibold text-[#132321] hover:bg-[#B6CE40] focus:outline-none focus-visible:ring-2 focus-visible:ring-[#C2D94E] cursor-pointer"
              >
                <UserPlus className="h-3.5 w-3.5" aria-hidden="true" />
                <span>New Patient</span>
              </button>
            ) : null}

            <button
              type="button"
              onClick={() => onNavigate('library')}
              title="Open Natural-Language Record Search"
              className="hidden items-center gap-1.5 rounded-md border border-[#335C58] bg-[#1D3A37] px-2.5 py-1.5 text-xs font-medium text-white hover:bg-[#274B47] focus:outline-none focus-visible:ring-2 focus-visible:ring-[#C2D94E] sm:inline-flex cursor-pointer"
            >
              <FileSearch className="h-3.5 w-3.5 text-[#C2D94E]" aria-hidden="true" />
              <span>Search</span>
            </button>

            {onReturnToLanding ? (
              <button
                type="button"
                onClick={onReturnToLanding}
                className="hidden items-center rounded-md border border-[#335C58] px-2.5 py-1.5 text-xs font-medium text-[#D3DDD9] hover:bg-[#1D3A37] hover:text-white focus:outline-none focus-visible:ring-2 focus-visible:ring-[#C2D94E] md:inline-flex cursor-pointer"
              >
                Intro
              </button>
            ) : null}
          </div>
        </div>

        {/* Mobile persistent synthetic banner */}
        <div className="flex items-center justify-between border-t border-[#284A47] bg-[#FFF4E0] px-4 py-1 text-[11px] font-semibold text-[#7D4A00] md:hidden">
          <span>Prototype — synthetic data only</span>
          <span>Non-diagnostic</span>
        </div>
      </header>

      <div className="flex flex-1">
        {/* Desktop Compact Forest Charcoal Rail */}
        <aside className="hidden w-60 shrink-0 border-r border-[#0E201E] bg-[#142B29] lg:block">
          <div className="sticky top-13 h-[calc(100vh-3.25rem)]">{sidebarContent}</div>
        </aside>

        {/* Mobile Drawer */}
        {mobileNavOpen ? (
          <div className="fixed inset-0 z-40 flex lg:hidden">
            <div
              className="fixed inset-0 bg-[#142B29]/50"
              onClick={() => setMobileNavOpen(false)}
              aria-hidden="true"
            />
            <aside className="relative z-10 w-68 max-w-[85vw] border-r border-[#0E201E] bg-[#142B29] shadow-xl">
              <div className="flex h-13 items-center justify-between border-b border-[#284A47] px-4 text-white">
                <span className="text-sm font-bold">MediTrace</span>
                <button
                  type="button"
                  onClick={() => setMobileNavOpen(false)}
                  aria-label="Close menu"
                  className="rounded-md p-1 text-[#C2D1CD] hover:bg-[#1D3A37] hover:text-white"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
              <div className="h-[calc(100vh-3.25rem)]">{sidebarContent}</div>
            </aside>
          </div>
        ) : null}

        {/* Main Workspace */}
        <div className="flex min-w-0 flex-1 flex-col">
          <main className="mx-auto w-full max-w-[1400px] flex-1 px-4 py-5 sm:px-6 lg:px-8">
            {children}
          </main>

          <footer className="border-t border-[#D9E1DC] bg-white px-4 py-2.5 text-xs text-[#64736F] sm:px-6 lg:px-8">
            <div className="mx-auto flex max-w-[1400px] flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <ShieldAlert className="h-4 w-4 shrink-0 text-[#142B29]" aria-hidden="true" />
                <span>
                  <strong>Prototype — synthetic data only.</strong> MediTrace organises record evidence for human review; it does not diagnose or recommend treatment. Qualified healthcare professionals retain clinical responsibility.
                </span>
              </div>
              <span className="font-mono text-[11px]">Evidence-First Clinical Trace</span>
            </div>
          </footer>
        </div>
      </div>
    </div>
  );
}
